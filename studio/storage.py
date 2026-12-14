import json
import os
import shutil
import string
import sys
from pathlib import Path

FOLDER = "Manicule"
OLD_FOLDER = "Essay Builder"


def documents():
    if sys.platform == "win32":
        try:
            import ctypes

            buffer = ctypes.create_unicode_buffer(1024)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0 and buffer.value:
                return Path(buffer.value)
        except Exception:
            pass
    return Path.home() / "Documents"


def same(a, b):
    try:
        return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))
    except OSError:
        return os.path.normcase(str(a)) == os.path.normcase(str(b))


def migrate(old, new):
    old, new = Path(old), Path(new)
    if new.exists() or not old.is_dir():
        return new, None
    try:
        os.rename(old, new)
    except OSError as error:
        return old, f"Kept {old}, it could not be moved to {new}: {error}"
    return new, f"Moved {old} to {new}"


def clouds():
    found = []
    seen = set()

    def add(kind, name, root):
        try:
            root = Path(root)
            if not root.is_dir():
                return
            key = str(root.resolve()).lower()
        except OSError:
            return
        if key in seen:
            return
        seen.add(key)
        found.append({"kind": kind, "name": name, "root": str(root), "path": str(root / FOLDER)})

    if os.environ.get("OneDriveCommercial"):
        add("onedrive", "OneDrive (school or work)", os.environ["OneDriveCommercial"])
    for key in ("OneDriveConsumer", "OneDrive"):
        if os.environ.get(key):
            add("onedrive", "OneDrive", os.environ[key])
    home = Path.home()
    if sys.platform == "win32":
        for letter in string.ascii_uppercase:
            drive = Path(f"{letter}:\\My Drive")
            try:
                if drive.is_dir():
                    add("gdrive", "Google Drive", drive)
            except OSError:
                pass
    for candidate in (home / "Google Drive" / "My Drive", home / "My Drive", home / "Google Drive"):
        add("gdrive", "Google Drive", candidate)
    for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("APPDATA")):
        info = Path(base or "") / "Dropbox" / "info.json"
        try:
            data = json.loads(info.read_text(encoding="utf-8")) if base and info.is_file() else {}
        except (OSError, ValueError):
            data = {}
        for kind in ("personal", "business"):
            if isinstance(data.get(kind), dict) and data[kind].get("path"):
                add("dropbox", "Dropbox", data[kind]["path"])
    add("dropbox", "Dropbox", home / "Dropbox")
    add("icloud", "iCloud Drive", home / "iCloudDrive")
    cloud = home / "Library" / "CloudStorage"
    if cloud.is_dir():
        for item in sorted(cloud.iterdir()):
            name = item.name.lower()
            if name.startswith("onedrive"):
                add("onedrive", "OneDrive", item)
            elif name.startswith("googledrive"):
                add("gdrive", "Google Drive", item / "My Drive" if (item / "My Drive").is_dir() else item)
            elif name.startswith("dropbox"):
                add("dropbox", "Dropbox", item)
    add("icloud", "iCloud Drive", home / "Library" / "Mobile Documents" / "com~apple~CloudDocs")
    return found


def cloud_of(path):
    try:
        target = Path(path).resolve()
    except OSError:
        return None
    for item in clouds():
        root = Path(item["root"]).resolve()
        if target == root or root in target.parents:
            return item
    return None


class Storage:
    def __init__(self, data, fallback):
        self.file = Path(data) / "storage.json"
        self.fallback = fallback
        self.moved = {}

    def chosen(self):
        try:
            value = json.loads(self.file.read_text(encoding="utf-8")).get("essays")
        except (OSError, ValueError):
            return None
        return Path(value) if value else None

    def settle(self, base):
        old, new = Path(base) / OLD_FOLDER, Path(base) / FOLDER
        found, note = migrate(old, new)
        if note:
            print(note, flush=True)
        if note and found == new:
            self.moved[str(old)] = str(new)
        return found

    def renamed(self, picked):
        if picked.name.lower() != OLD_FOLDER.lower() or not any(same(picked.parent, base) for base in (documents(), Path.home() / "Documents")):
            return picked
        new = picked.parent / FOLDER
        if picked.is_dir() and new.exists():
            return picked
        found = self.settle(picked.parent)
        if found == new:
            try:
                self.remember(new)
            except OSError as error:
                print(f"Could not update {self.file}: {error}", flush=True)
        return found

    def initial(self):
        picked = self.chosen()
        if picked:
            return self.renamed(picked)
        if self.fallback:
            return Path(self.fallback)
        legacy = self.settle(Path.home() / "Documents")
        if legacy.is_dir() and any(legacy.rglob("*.txt")):
            return legacy
        return self.settle(documents())

    def describe(self, current):
        current = Path(current)
        cloud = cloud_of(current)
        local = documents() / FOLDER
        home = cloud_of(local)
        options = []
        for item in clouds():
            if home and home["root"] == item["root"]:
                item = dict(item, path=str(local))
            options.append(dict(item, exists=Path(item["path"]).is_dir()))
        plain = local if not home else Path.home() / "Documents" / FOLDER
        if not cloud_of(plain):
            options.append({"kind": "local", "name": "This computer", "root": str(plain.parent), "path": str(plain), "exists": plain.is_dir()})
        count = sum(1 for _ in current.rglob("*.txt")) if current.is_dir() else 0
        return {
            "current": str(current),
            "cloud": cloud["kind"] if cloud else None,
            "service": cloud["name"] if cloud else None,
            "chosen": self.chosen() is not None,
            "count": count,
            "options": options,
        }

    def move(self, old, new, skip=()):
        old, new = Path(old), Path(new)
        moved = {}
        if not old.is_dir() or old.resolve() == new.resolve():
            return moved
        new.mkdir(parents=True, exist_ok=True)
        blocked = {Path(item).resolve() for item in skip} | {new.resolve(), *new.resolve().parents}
        for item in sorted(old.iterdir()):
            if item.resolve() in blocked or item.name.startswith("."):
                continue
            target = new / item.name
            number = 2
            while target.exists():
                target = new / (f"{item.stem} {number}{item.suffix}" if item.is_file() else f"{item.name} {number}")
                number += 1
            try:
                shutil.move(str(item), str(target))
            except OSError:
                continue
            moved[str(item)] = str(target)
        try:
            old.rmdir()
        except OSError:
            pass
        return moved

    def choose(self, path):
        target = Path(path)
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".manicule-check"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        self.remember(target)
        return target

    def remember(self, target):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        temp = self.file.with_name(f".{self.file.name}.saving")
        temp.write_text(json.dumps({"essays": str(target)}, indent=1), encoding="utf-8")
        os.replace(temp, self.file)
