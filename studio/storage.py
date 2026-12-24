import json
import os
import re
import shutil
import sys
from pathlib import Path

import cloudsync

FOLDER = "Manicule"
OLD_FOLDER = "Essay Builder"
MY_DRIVE = {
    "My Drive",
    "Meine Ablage",
    "Mi unidad",
    "Mon Drive",
    "Il mio Drive",
    "Meu Drive",
    "Mijn Drive",
    "M\u00f3j dysk",
    "\u041c\u043e\u0439 \u0434\u0438\u0441\u043a",
    "\u041c\u0456\u0439 \u0434\u0438\u0441\u043a",
    "\u30de\u30a4\u30c9\u30e9\u30a4\u30d6",
    "\ub0b4 \ub4dc\ub77c\uc774\ube0c",
    "\u6211\u7684\u4e91\u7aef\u786c\u76d8",
    "\u6211\u7684\u96f2\u7aef\u786c\u789f",
    "\u0645\u0644\u0641\u0627\u062a\u064a",
}
NOT_MY_DRIVE = {"Shared drives", "Other computers", "Shared with me"}


def home():
    given = os.environ.get("MANICULE_HOME")
    return Path(given) if given else Path.home()


def documents():
    if os.environ.get("MANICULE_HOME"):
        return home() / "Documents"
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


def my_drive(volume):
    volume = Path(volume)
    try:
        inside = [item for item in volume.iterdir() if item.name[:1] not in ".$" and item.is_dir()]
    except OSError:
        return None
    named = [item for item in inside if item.name in MY_DRIVE]
    left = named or [item for item in inside if item.name not in NOT_MY_DRIVE and item.name != "System Volume Information"]
    return left[0] if len(left) == 1 or named else None


def rows(file, table):
    import sqlite3
    from contextlib import closing

    try:
        with closing(sqlite3.connect(f"{Path(file).as_uri()}?mode=ro", uri=True, timeout=0.5)) as base:
            base.row_factory = sqlite3.Row
            return [dict(row) for row in base.execute(f"SELECT * FROM {table}")]
    except sqlite3.Error:
        return []


def local_data():
    base = home()
    if os.environ.get("MANICULE_HOME"):
        return base / "AppData" / "Local", base / "AppData" / "Roaming"
    return Path(os.environ.get("LOCALAPPDATA") or base / "AppData" / "Local"), Path(os.environ.get("APPDATA") or base / "AppData" / "Roaming")


def dropboxes():
    local, roaming = local_data()
    files = [local / "Dropbox" / "info.json", roaming / "Dropbox" / "info.json", home() / ".dropbox" / "info.json"]
    files += sorted((local / "Packages").glob("DropboxInc.Dropbox_*/LocalCache/Local/Dropbox/info.json"))
    found = []
    for file in files:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for kind, name in (("personal", "Dropbox"), ("business", "Dropbox (work)")):
            if isinstance(data, dict) and isinstance(data.get(kind), dict) and data[kind].get("path"):
                found.append((name, data[kind]["path"]))
    return found


def google_folders():
    base = home()
    found = []
    for folder in (local_data()[0], base / "Library" / "Application Support"):
        file = folder / "Google" / "DriveFS" / "root_preference_sqlite.db"
        if not file.is_file():
            continue
        for row in rows(file, "roots"):
            place = str(row.get("last_seen_absolute_path") or "").removeprefix("\\\\?\\")
            if place:
                own = row["is_my_drive"] if row.get("is_my_drive") is not None else Path(place).name.split(" (")[0] in MY_DRIVE
                found.append((place, not own))
        found += [(drive, None) for drive in (str(row.get("last_mount_point") or "") for row in rows(file, "media") if row.get("fs_type") == 10) if drive]
    found += [(mount, None) for kind, mount in cloudsync.look("mounts") or [] if kind == "gdrive"]
    found += [(root, None) for root, label in cloudsync.look("volumes") or [] if label == "Google Drive"]
    out = []
    for place, shared in found:
        if shared is None:
            place = f"{place[0]}:\\" if re.fullmatch(r"[A-Za-z]:?", place) else place
            place = place if Path(place).name in MY_DRIVE else my_drive(place)
        if place:
            out.append((place, bool(shared)))
    return out


def sync_folders():
    local, roaming = local_data()
    base = home()
    found = []
    try:
        found.append(("box", (local / "Box" / "Box" / "data" / "shell" / "sync_root_folder.txt").read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        pass
    for file in (
        roaming / "Nextcloud" / "nextcloud.cfg",
        base / "Library" / "Preferences" / "Nextcloud" / "nextcloud.cfg",
        base / ".config" / "Nextcloud" / "nextcloud.cfg",
    ):
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        found += [
            ("nextcloud", place.strip())
            for place in re.findall(r"^\d+\\(?:Folders|Multifolders|FoldersWithPlaceholders)\\[^\\\n]+\\localPath=(.+)$", text, re.M)
        ]
    file = local / "SynologyDrive" / "data" / "db" / "sys.sqlite"
    if file.is_file():
        syncs = {row.get("id") for row in rows(file, "connection_table") if row.get("conn_type") == 1}
        found += [("synology", str(row.get("sync_folder") or "")) for row in rows(file, "session_table") if row.get("conn_id") in syncs]
    return [(kind, place) for kind, place in found if place]


def work(root):
    label = Path(root).name
    return label if label.lower().startswith("onedrive - ") else "OneDrive (school or work)"


def clouds():
    found = []
    seen = set()
    base = home()

    def add(kind, name, root, signed=None, shared=False):
        try:
            root = Path(root).resolve()
            if not root.is_dir():
                return
        except OSError:
            return
        key = os.path.normcase(str(root))
        if key in seen or any(item["kind"] == kind and (holds(root, item["root"]) or holds(item["root"], root)) for item in found):
            return
        seen.add(key)
        item = {"kind": kind, "name": name, "root": str(root), "path": str(root / FOLDER)}
        found.append({**item, **({"signed": signed} if signed is not None else {}), **({"shared": True} if shared else {})})

    accounts = cloudsync.look("accounts")
    for account, folder in sorted(accounts or [], key=lambda item: (item[0] != "Personal", item[0])):
        add("onedrive", "OneDrive" if account == "Personal" else work(folder), folder, True)
    for ident, folder in cloudsync.look("registered") or []:
        kind = cloudsync.kind_of(ident)
        if kind == "onedrive":
            add(kind, Path(folder).name, folder, shared=True)
        elif kind:
            add(kind, cloudsync.NAMES[kind], folder)
    left = {"signed": False if accounts is not None else None, "shared": bool(accounts)}
    if os.environ.get("OneDriveCommercial"):
        add("onedrive", work(os.environ["OneDriveCommercial"]), os.environ["OneDriveCommercial"], **left)
    for name in ("OneDriveConsumer", "OneDrive"):
        if os.environ.get(name):
            add("onedrive", "OneDrive", os.environ[name], **left)
    add("onedrive", "OneDrive", base / "OneDrive", **left)
    try:
        named = sorted(item for item in base.iterdir() if item.name.lower().startswith("onedrive - "))
    except OSError:
        named = []
    for item in named:
        add("onedrive", item.name, item, **left)
    for folder, shared in google_folders():
        add("gdrive", "Google Drive", folder, shared=shared)
    for candidate in (base / "Google Drive" / "My Drive", base / "My Drive", base / "Google Drive"):
        add("gdrive", "Google Drive", candidate)
    boxes = dropboxes()
    for name, folder in boxes:
        add("dropbox", name, folder)
    if not boxes:
        add("dropbox", "Dropbox", base / "Dropbox", left["signed"])
    add("icloud", "iCloud Drive", base / "iCloudDrive")
    for kind, folder in sync_folders():
        add(kind, cloudsync.NAMES[kind], folder)
    for kind, mount in cloudsync.look("mounts") or []:
        if kind == "pcloud":
            add(kind, cloudsync.NAMES[kind], f"{mount[0]}:\\" if re.fullmatch(r"[A-Za-z]:?", mount) else mount)
    for kind, name in (
        ("box", "Box"),
        ("nextcloud", "Nextcloud"),
        ("mega", "MEGA"),
        ("mega", "MEGAsync"),
        ("synology", "SynologyDrive"),
        ("pcloud", "pCloudDrive"),
        ("pcloud", "pCloud Drive"),
    ):
        add(kind, cloudsync.NAMES[kind], base / name)
    try:
        provided = sorted((base / "Library" / "CloudStorage").iterdir())
    except OSError:
        provided = []
    for item in provided:
        kind = cloudsync.kind_of(item.name) or ("gdrive" if item.name.startswith("GoogleDrive") else None)
        account = item.name.partition("-")[2]
        if kind == "onedrive":
            add(kind, "OneDrive" if account in ("", "Personal") else f"OneDrive - {account}", item)
        elif kind == "gdrive":
            add(kind, "Google Drive", my_drive(item) or item)
        elif kind:
            add(kind, cloudsync.NAMES[kind], item)
    add("icloud", "iCloud Drive", base / "Library" / "Mobile Documents" / "com~apple~CloudDocs")
    return found


def holds(root, path):
    root, path = (os.path.normcase(str(item)).rstrip(os.sep) + os.sep for item in (root, path))
    return path.startswith(root)


def documents_in(folder):
    return sum(1 for path, _ in cloudsync.entries(folder) if path.lower().endswith(".txt"))


def landing(root):
    root = Path(root)
    number = 1
    while True:
        target = root / (FOLDER if number == 1 else f"{FOLDER} {number}")
        try:
            if not target.exists() or (target.is_dir() and (not any(target.iterdir()) or documents_in(target))):
                return target
        except OSError:
            pass
        number += 1


def cloud_of(path, found=None):
    try:
        target = Path(path).resolve()
    except OSError:
        return None
    around = [item for item in (clouds() if found is None else found) if holds(item["root"], target)]
    return max(around, key=lambda item: len(item["root"]), default=None)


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
        if picked.name.lower() != OLD_FOLDER.lower() or not any(same(picked.parent, base) for base in (documents(), home() / "Documents")):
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
        legacy = self.settle(home() / "Documents")
        if legacy.is_dir() and any(legacy.rglob("*.txt")):
            return legacy
        return self.settle(documents())

    def describe(self, current, open_path=None):
        current = Path(current)
        everywhere = clouds()
        cloud = cloud_of(current, everywhere)
        local = documents() / FOLDER
        home_cloud = cloud_of(local, everywhere)
        found = [item for item in everywhere if not item.get("shared") or item is cloud]
        options = []
        for item in found:
            if home_cloud and home_cloud["root"] == item["root"]:
                item = dict(item, path=str(local))
            options.append(dict(item, exists=Path(item["path"]).is_dir()))
        plain = local if not home_cloud else home() / "Documents" / FOLDER
        if not cloud_of(plain, everywhere):
            options.append({"kind": "local", "name": "This computer", "root": str(plain.parent), "path": str(plain), "exists": plain.is_dir()})
        count = sum(1 for _ in current.rglob("*.txt")) if current.is_dir() else 0
        services = []
        for item in found:
            target = current if item is cloud else landing(item["root"])
            service = {"kind": item["kind"], "name": item["name"], "root": item["root"], "used": item is cloud, "target": str(target)}
            services.append({**service, "signed": item.get("signed"), "there": 0 if item is cloud else documents_in(target)})
        return {
            "current": str(current),
            "cloud": cloud["kind"] if cloud else None,
            "service": cloud["name"] if cloud else None,
            "chosen": self.chosen() is not None,
            "count": count,
            "options": options,
            "services": services,
            "offers": cloudsync.offers(found),
            "sync": cloudsync.state(cloud, current, open_path),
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
