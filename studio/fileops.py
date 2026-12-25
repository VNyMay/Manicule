import base64
import binascii
import errno
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import browse
import cloudsync
import conflicts
import ebfile
import history
import record
import storage

BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
SIDECARS = (".board.json", ".record.jsonl", ".maps.jsonl", ".evidence", ".linked", ".received.json")
COPY_CAP = 5000
ASSET_SCAN = 4000
TAKE_CAP = 200 * 1024 * 1024
OUTSIDE = "This can't be changed here"
UNDO = {}
MOVE_CAP = 50000
HOLD_CAP = 2 * 1024 * 1024 * 1024
KEEP_DAYS = 30
OWN = ("manicule", "essay builder", "essays")
OPENED = set()
SYSTEM = ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData", "LOCALAPPDATA", "APPDATA")
SYSTEM_POSIX = ("/System", "/usr", "/bin", "/sbin", "/etc", "/Library", "/private", "/proc", "/dev", "/var")
ANCHORS = []
MOVING = "storage.moving"
LITTER = {"desktop.ini", "thumbs.db", ".ds_store"}
CLOUD_ERRORS = {*range(358, 399), 404, 405, 426, 434, 475}


class Refused(ValueError):
    pass


def root(app):
    base = Path(app.ESSAYS)
    base.mkdir(parents=True, exist_ok=True)
    return base.resolve()


def kept_out(app):
    return {Path(app.DATA).resolve(), Path(app.BACKUPS).resolve()}


def unseen(path):
    try:
        info = os.stat(path, follow_symlinks=False)
    except OSError:
        return True
    return browse.unseen(path.name, info)


def inside(app, path):
    base = root(app)
    return path == base or base in path.parents


def key(path):
    return os.path.normcase(str(path))


def fenced(app):
    out = set(kept_out(app))
    names = [os.environ.get(name) for name in SYSTEM] if sys.platform == "win32" else list(SYSTEM_POSIX)
    for name in names:
        if not name:
            continue
        try:
            out.add(Path(name).resolve())
        except (OSError, RuntimeError):
            pass
    return out


def anchors(app):
    if not ANCHORS:
        found = {Path.home().resolve()}
        try:
            found |= {Path(item["path"]) for item in browse.places(root(app))["places"]}
        except Exception:
            pass
        ANCHORS.append(found)
    return ANCHORS[0] | {root(app)}


def hidden_on_the_way(path, stop=None):
    for step in [path, *path.parents]:
        if step == Path(step.anchor) or step == stop:
            return False
        if unseen(step):
            return True
    return False


def walled(app, path):
    try:
        temp = Path(tempfile.gettempdir()).resolve()
    except (OSError, RuntimeError):
        temp = None
    if temp and (temp == path or temp in path.parents):
        return any(wall == path or wall in path.parents for wall in kept_out(app)) or hidden_on_the_way(path, temp)
    return any(wall == path or wall in path.parents for wall in fenced(app)) or hidden_on_the_way(path)


def opened_over(path, strict):
    return any(key(folder) in OPENED for folder in (path.parents if strict else [path, *path.parents]))


def reachable(app, path, target):
    if walled(app, path):
        return False
    if target:
        if path == Path(path.anchor) and path.anchor.rstrip("\\/").upper() == os.environ.get("SystemDrive", "").upper():
            return False
        return opened_over(path, False) or any(path in Path(folder).parents and path != Path(path.anchor) for folder in list(OPENED))
    return path not in anchors(app) and path != Path(path.anchor) and opened_over(path, True)


def remember_opened(app, path):
    if not inside(app, path) and not walled(app, path):
        OPENED.add(key(path))


def guarded(app, raw, want="any", allow_root=False):
    try:
        path = browse.clean(raw, want)
    except ValueError as error:
        raise Refused(str(error))
    base = root(app)
    if path == base:
        if allow_root:
            return path
        raise Refused(OUTSIDE)
    if base not in path.parents:
        if not reachable(app, path, allow_root):
            raise Refused(OUTSIDE)
        return path
    blocked = kept_out(app)
    for step in [path, *path.parents]:
        if step == base:
            break
        if step in blocked or unseen(step):
            raise Refused(OUTSIDE)
    return path


def readable(raw, want="any"):
    try:
        path = browse.clean(raw, want)
    except ValueError as error:
        raise Refused(str(error))
    if unseen(path):
        raise Refused("That file is hidden")
    return path


def clean_name(raw):
    name = BAD_NAME.sub("", str(raw or "")).strip().rstrip(". ")[:120].strip()
    if not name or name.startswith(".") or name.split(".")[0].strip().lower() in RESERVED:
        raise Refused("Choose another name")
    return name


def essay(path):
    return path.suffix.lower() == ".txt"


def sidecar(path, names):
    lower = path.name.lower()
    for ending in SIDECARS:
        if lower.endswith(ending) and f"{lower[: -len(ending)]}.txt" in names:
            return True
    return f"{conflicts.owner(path.name).lower()}.txt" in names


def free(folder, stem, suffix=""):
    target = folder / f"{stem}{suffix}"
    number = 2
    while target.exists():
        target = folder / f"{stem} {number}{suffix}"
        number += 1
    return target


def split(path):
    if path.is_dir():
        return path.name, ""
    return path.stem, path.suffix


def essays_in(path):
    if path.is_dir():
        return sorted(path.rglob("*.txt"))
    return [path] if essay(path) else []


def describe(app, item, mine, drawn=None):
    path = Path(item["path"])
    item["mine"] = mine
    if not item.get("dir") and essay(path):
        item["title"] = app.essay_title(path)
        item["thumb"] = app.thumb_url(path, drawn)
    return item


def changeable(app, path, target):
    try:
        guarded(app, str(path), "any", target)
    except Refused:
        return False
    return True


def listing(app, raw, peek=False, **asked):
    answer = browse.listing(raw, **asked)
    base = root(app)
    here = Path(answer["path"])
    if not peek:
        remember_opened(app, here)
    own = here == base or base in here.parents
    mine = changeable(app, here, True)
    names = {name.lower() for name in os.listdir(here)}
    blocked = kept_out(app)
    fixed = set() if own else anchors(app)
    late = cloudsync.waiting(here)
    drawn = app.thumb_names()
    items = []
    for item in answer["items"]:
        path = Path(item["path"])
        if path in blocked or sidecar(path, names):
            continue
        items.append(describe(app, item, mine and path not in fixed, drawn))
        if item["name"] in late or essay(path) and any(f"{path.stem}{end}" in late for end in SIDECARS):
            item["waiting"] = True
    answer["items"] = items
    answer["mine"] = mine
    answer["root"] = str(base)
    answer["crumbs"] = [dict(crumb, mine=changeable(app, Path(crumb["path"]), True)) for crumb in answer["crumbs"]]
    return answer


def recent(app):
    base = root(app)
    items = []
    seen = set()
    for raw in app.STATE.everything()[:60]:
        try:
            path = browse.clean(raw, "file")
            info = path.stat()
        except (ValueError, OSError):
            continue
        key = os.path.normcase(str(path))
        if key in seen:
            continue
        seen.add(key)
        item = {
            "name": path.name,
            "path": str(path),
            "dir": False,
            "modified": int(info.st_mtime),
            "size": info.st_size,
            "kind": browse.kind_of(path),
            "ext": path.suffix.lower().lstrip("."),
        }
        items.append(describe(app, item, base in path.parents or changeable(app, path, False)))
        if len(items) >= 30:
            break
    return {"path": "", "name": "Recent", "parent": "", "crumbs": [], "items": items, "more": False, "mine": False, "root": str(base), "virtual": "recent"}


def places(app):
    base = root(app)
    found = browse.places(base)
    wanted = {"desktop": 2, "documents": 3, "downloads": 4}
    out = [{"id": "essays", "name": "Manicule", "path": str(base), "icon": "essays"}, {"id": "recent", "name": "Recent", "path": "", "icon": "clock"}]
    out += sorted((item for item in found["places"] if item["id"] in wanted), key=lambda item: wanted[item["id"]])
    around = storage.clouds()
    ready = [item["name"] for item in around if item.get("signed") is not False and not item.get("shared")]
    connect = {} if storage.cloud_of(base, around) else {"connect": ready[0] if len(ready) == 1 else "Cloud drive"}
    return {"places": out, "root": str(base), "open": str(app.STATE.path or ""), "home": str(Path.home()), **connect}


def move_thumb(app, old, new):
    app.STATE.thumb_done()
    for source, fresh in list(app.thumb_moves(old, new)):
        try:
            source.replace(fresh)
        except OSError:
            pass


def move_versions(app, old, new):
    app.anchor.move(old, new)
    source = app.versions_folder(old)
    target = app.versions_folder(new)
    if not source.is_dir() or source == target:
        return
    try:
        if target.exists():
            history.merge(source, target)
        else:
            brought(source, target)
    except OSError:
        pass


def walked(folder):
    for where, folders, files in os.walk(folder):
        folders[:] = [name for name in folders if not link(Path(where) / name)]
        for name in files:
            yield Path(where) / name


def carry_assets(source, target):
    if source.parent == target.parent:
        return
    try:
        text = target.read_text(encoding="utf-8-sig")
    except OSError:
        return
    count = 0
    for file in walked(source.parent):
        count += 1
        if count > ASSET_SCAN:
            break
        if not file.is_file() or essay(file) or link(file) or file.name.startswith("."):
            continue
        rel = file.relative_to(source.parent)
        if any(part.lower().endswith(SIDECARS) or part.startswith(".") for part in rel.parts):
            continue
        if rel.as_posix() not in text and str(rel) not in text:
            continue
        dest = target.parent / rel
        if dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, dest)


def carried(source, target):
    source, target = Path(source), Path(target)
    try:
        os.rename(source, target)
        return
    except OSError as error:
        if error.errno != errno.EXDEV and getattr(error, "winerror", None) not in CLOUD_ERRORS:
            if os.name == "nt" and error.winerror == 5 and source.is_dir():
                raise PermissionError(errno.EACCES, "In use", str(source), 32) from error
            raise
    if target.exists() or target.is_symlink():
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(target))
    try:
        copied(source, target)
        if not matches(source, target):
            raise OSError(errno.EIO, os.strerror(errno.EIO), str(target))
    except OSError:
        wipe_quietly(target)
        raise
    try:
        wipe(source)
    except OSError:
        for file in files_of(target):
            twin = source / file.relative_to(target) if target.is_dir() else source
            if not twin.exists():
                copied(file, twin)
        wipe_quietly(target)
        raise


def brought(source, target):
    try:
        carried(source, target)
    except OSError:
        try:
            if not target.exists():
                copied(source, target)
        except OSError:
            wipe_quietly(target)


def wipe_quietly(path):
    try:
        if path.exists() or path.is_symlink():
            wipe(path)
    except OSError:
        pass


def relocate(app, source, target):
    state = app.STATE
    lone = source.is_file()
    found = [(old, target / old.relative_to(source)) for old in essays_in(source)] if not lone else ([(source, target)] if essay(source) else [])
    with state.lock, state.save_lock:
        carried(source, target)
        for old, new in found:
            move_versions(app, old, new)
            move_thumb(app, old, new)
        if lone and essay(source):
            app.carry(source, target, move=True)
            carry_assets(source, target)
        if state.path is not None:
            current = Path(state.path)
            if current == source or source in current.parents:
                state.path = target / current.relative_to(source) if current != source else target
        moved = {str(source): str(target)}
        base = root(app)
        if base in source.parents and base in target.parents:
            alias = Path(app.ESSAYS) / source.relative_to(base)
            if str(alias) != str(source):
                moved[str(alias)] = str(Path(app.ESSAYS) / target.relative_to(base))
        app.shift_paths(moved)
    return moved


def new_folder(app, parent, name=None):
    folder = guarded(app, parent, "dir", allow_root=True)
    wanted = clean_name(name) if name else "New folder"
    target = free(folder, wanted)
    target.mkdir()
    return {"made": str(target)}


def take(app, parent, name, data):
    folder = guarded(app, parent, "dir", allow_root=True)
    clean = clean_name(name)
    try:
        raw = base64.b64decode(str(data or ""), validate=True)
    except (ValueError, binascii.Error):
        raise Refused("Could not read that file")
    if len(raw) > TAKE_CAP:
        raise Refused("That file is too big to bring in")
    stem, suffix = os.path.splitext(clean)
    if ebfile.is_bundle(clean):
        return {"made": str(unbundle(app, folder, clean, raw))}
    target = free(folder, stem, suffix)
    with open(target, "xb") as out:
        out.write(raw)
    return {"made": str(target)}


def unbundle(app, folder, name, raw):
    with tempfile.TemporaryDirectory() as place:
        source = Path(place) / name
        source.write_bytes(raw)
        checked = ebfile.verify(source)
        made = ebfile.unpack(source, folder)
        ebfile.receive(source, made, checked)
    app.fresh_versions(made)
    return made.parent


def rename(app, raw, name):
    source = guarded(app, raw)
    clean = clean_name(name)
    if essay(source) and clean.lower().endswith(".txt"):
        clean = clean[:-4].strip()
        clean = clean_name(clean)
    if essay(source):
        target = source.with_name(f"{clean}.txt")
    elif source.is_file() and not Path(clean).suffix and source.suffix:
        target = source.with_name(f"{clean}{source.suffix}")
    else:
        target = source.with_name(clean)
    if target == source:
        return {"moved": {}, "path": str(source)}
    if target.exists() and os.path.normcase(str(target)) != os.path.normcase(str(source)):
        raise Refused(f"There is already something called {target.name if not essay(target) else target.stem} here")
    return {"moved": relocate(app, source, target), "path": str(target)}


def move(app, paths, dest):
    folder = guarded(app, dest, "dir", allow_root=True)
    picked = [guarded(app, raw) for raw in paths or []]
    tops = [path for path in picked if not any(other in path.parents for other in picked)]
    if any(source == folder or source in folder.parents for source in tops):
        raise Refused("A folder can't go inside itself")
    moved = {}
    for source in tops:
        if source.parent == folder:
            continue
        stem, suffix = split(source)
        try:
            moved.update(relocate(app, source, free(folder, stem, suffix)))
        except OSError as error:
            if not moved:
                raise
            return {"moved": moved, "failed": plain(error)}
    return {"moved": moved}


def link(path):
    try:
        return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())
    except OSError:
        return True


def left_out(where, names):
    return [name for name in names if name.startswith(".") or unseen(Path(where) / name) or link(Path(where) / name)]


def count_files(path):
    total = 0
    for where, folders, files in os.walk(path):
        folders[:] = [name for name in folders if name not in left_out(where, [name])]
        total += len(folders) + len(files)
        if total > COPY_CAP:
            raise Refused("That folder is too big to copy here")
    return total


def copy_one(app, source, folder):
    stem, suffix = split(source)
    if source.parent == folder:
        base = re.sub(r" copy( \d+)?$", "", stem)
        target = free(folder, f"{base} copy", suffix)
    else:
        target = free(folder, stem, suffix)
    if source.is_dir():
        count_files(source)
        try:
            shutil.copytree(source, target, ignore=left_out, symlinks=True)
        except OSError:
            shutil.rmtree(target, ignore_errors=True)
            raise
        for item in target.rglob("*.txt"):
            app.fresh_versions(item)
    else:
        shutil.copy2(source, target)
        if essay(source):
            app.carry(source, target)
            app.fresh_versions(target)
            copy_history(app, source, target)
            carry_assets(source, target)
    return str(target)


def copy_history(app, source, target):
    versions = app.versions_folder(source)
    if versions.is_dir() and not app.versions_folder(target).exists():
        try:
            shutil.copytree(versions, app.versions_folder(target))
        except OSError:
            shutil.rmtree(app.versions_folder(target), ignore_errors=True)
    for name, fresh in app.thumb_moves(source, target):
        if not fresh.exists():
            try:
                shutil.copy2(name, fresh)
            except OSError:
                pass


def copy(app, paths, dest):
    folder = guarded(app, dest, "dir", allow_root=True)
    sources = [readable(raw) for raw in paths or []]
    if any(source == folder or source in folder.parents for source in sources):
        raise Refused("A folder can't go inside itself")
    made = []
    for source in sources:
        try:
            made.append(copy_one(app, source, folder))
        except OSError as error:
            if not made:
                raise
            return {"made": made, "failed": plain(error)}
    return {"made": made}


def hold(app, path):
    state = app.STATE
    token = f"{int(time.time() * 1000)}-{secrets.token_hex(3)}"
    place = Path(app.DATA) / "deleted" / token
    place.mkdir(parents=True, exist_ok=True)
    (place / "origin.json").write_text(json.dumps({"path": str(path)}), encoding="utf-8")
    found = essays_in(path)
    lone = path.is_file()
    if lone and essay(path):
        state.thumb_done()
    thumbs = [(file, f"thumb{at}{file.suffix}") for at, file in app.thumb_files(path)] if lone and essay(path) else []
    with state.lock, state.save_lock:
        try:
            carried(path, place / path.name)
        except OSError:
            if not (place / path.name).exists():
                shutil.rmtree(place, ignore_errors=True)
            raise
        state.unbook(path)
        if lone and essay(path):
            versions = app.versions_folder(path)
            if versions.is_dir():
                brought(versions, place / "versions")
            app.carry(path, place / "sidecars" / path.name, move=True)
            for file, label in thumbs:
                try:
                    shutil.move(str(file), str(place / label))
                except OSError:
                    pass
    gone = {str(item) for item in found}
    if lone and essay(path):
        state.forget(path)
    elif gone:
        app.write_json(app.RECENT, [item for item in state.stored() if item not in gone])
    return token


def too_far(app, path):
    try:
        if os.stat(path).st_dev == os.stat(app.DATA).st_dev:
            return False
        total = 0
        for file in files_of(path):
            total += file.stat().st_size
            if total > HOLD_CAP:
                return True
    except OSError:
        return False
    return False


def trash(app, paths):
    state = app.STATE
    picked = [guarded(app, raw) for raw in paths or []]
    if state.path is not None:
        current = Path(state.path)
        if any(current == path or path in current.parents for path in picked):
            raise Refused("Close this document before deleting it")
    picked = [path for path in picked if not any(other in path.parents for other in picked)]
    for path in picked:
        if too_far(app, path):
            raise Refused("That is too big to delete from here")
    tokens = []
    for path in picked:
        try:
            tokens.append(hold(app, path))
        except OSError as error:
            if not tokens:
                raise
            return {"undo": tokens, "failed": plain(error)}
    return {"undo": tokens}


def windows_keeps(path, size):
    import ctypes
    import winreg

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer") as key:
                if winreg.QueryValueEx(key, "NoRecycleFiles")[0]:
                    return False
        except OSError:
            pass
    buffer = ctypes.create_unicode_buffer(64)
    if not ctypes.windll.kernel32.GetVolumeNameForVolumeMountPointW(str(Path(path).anchor), buffer, 64):
        return False
    guid = buffer.value.rstrip("\\").rsplit("Volume", 1)[-1]
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume\{guid}") as key:
            nuke = winreg.QueryValueEx(key, "NukeOnDelete")[0]
            room = winreg.QueryValueEx(key, "MaxCapacity")[0] * 1024 * 1024
    except OSError:
        return False
    return not nuke and size < room


def shell_delete(paths):
    import ctypes
    from ctypes import wintypes

    class Operation(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("wFunc", wintypes.UINT),
            ("pFrom", wintypes.LPCWSTR),
            ("pTo", wintypes.LPCWSTR),
            ("fFlags", ctypes.c_ushort),
            ("fAnyOperationsAborted", wintypes.BOOL),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", wintypes.LPCWSTR),
        ]

    listed = "".join(f"{path}\0" for path in paths) + "\0"
    operation = Operation(None, 3, listed, None, 0x0040 | 0x0010 | 0x0004 | 0x0400 | 0x4000, False, None, None)
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))


def windows_bin(paths):
    kept = [path for path in paths if windows_keeps(path, sum(file.stat().st_size for file in files_of(path)))]
    if kept:
        shell_delete(kept)


def mac_bin(paths):
    script = ["on run argv", "repeat with item in argv", 'tell application "Finder" to delete (POSIX file (item as text))', "end repeat", "end run"]
    subprocess.run(["osascript", *[part for line in script for part in ("-e", line)], *map(str, paths)], capture_output=True, timeout=120)


def recycle(paths):
    fake = os.environ.get("MANICULE_TRASH")
    if fake:
        place = Path(fake)
        place.mkdir(parents=True, exist_ok=True)
        for path in paths:
            stem, suffix = split(path)
            shutil.move(str(path), str(free(place, stem, suffix)))
    elif sys.platform == "win32":
        windows_bin(paths)
    elif sys.platform == "darwin":
        mac_bin(paths)
    elif shutil.which("gio"):
        subprocess.run(["gio", "trash", "--", *map(str, paths)], capture_output=True, timeout=120)


def keeps(path):
    if os.environ.get("MANICULE_TRASH"):
        return True
    if sys.platform == "win32":
        try:
            return windows_keeps(path, sum(file.stat().st_size for file in files_of(path)))
        except Exception:
            return False
    return sys.platform == "darwin" or (sys.platform != "win32" and bool(shutil.which("gio")))


def wipe(path):
    path = Path(path)
    if link(path):
        try:
            path.unlink()
        except OSError:
            os.rmdir(path)
        return
    if path.is_dir():
        for child in path.iterdir():
            wipe(child)
        path.rmdir()
        return
    try:
        path.unlink()
    except PermissionError:
        os.chmod(path, stat.S_IWRITE)
        path.unlink()


def stamped(hold):
    try:
        return int(hold.name.split("-")[0]) / 1000
    except ValueError:
        return 0


def expire(folder, now=None, days=KEEP_DAYS):
    folder = Path(folder)
    if not folder.is_dir():
        return 0
    now = time.time() if now is None else now
    gone = 0
    for hold in sorted(folder.iterdir()):
        if not hold.is_dir() or link(hold) or now - stamped(hold) < days * 86400:
            continue
        items = [item for item in hold.iterdir() if item.name not in ("origin.json", "restored.json")]
        kept = [item for item in items if keeps(item)]
        if kept:
            try:
                recycle(kept)
            except Exception:
                pass
            if any(item.exists() or item.is_symlink() for item in kept):
                continue
        try:
            wipe(hold)
            gone += 1
        except OSError:
            pass
    return gone


def restored(target, folder_like=False):
    def taken(path):
        if path.exists() or path.is_symlink():
            return True
        if folder_like or not essay(path):
            return False
        return any(item.exists() for item in ebfile.sidecars(path).values())

    if not taken(target):
        return target
    stem, suffix = (target.name, "") if folder_like else (target.stem, target.suffix)
    number = 1
    while True:
        candidate = target.with_name(f"{stem} (restored{'' if number == 1 else f' {number}'}){suffix}")
        if not taken(candidate):
            return candidate
        number += 1


def held_folder(app):
    return Path(app.DATA) / "deleted"


def held_hold(app, token):
    clean = re.sub(r"[^\w-]", "", str(token or ""))
    if not clean:
        raise Refused("That is not there any more")
    return held_folder(app) / clean


def held_origin(hold):
    try:
        origin = json.loads((hold / "origin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return Path(origin["path"]) if isinstance(origin, dict) and isinstance(origin.get("path"), str) else None


def bytes_in(path):
    total = 0
    for file in [path] if path.is_file() else walked(path):
        try:
            total += file.stat().st_size
        except OSError:
            pass
    return total


def held_order(token):
    head = token.split("-", 1)[0]
    return int(head) if head.isdigit() else 0


def deleted(app):
    folder = held_folder(app)
    items = []
    for hold in sorted(folder.iterdir()) if folder.is_dir() else []:
        origin = held_origin(hold) if hold.is_dir() and not link(hold) else None
        item = hold / origin.name if origin else None
        if not item or not (item.exists() or item.is_symlink()):
            continue
        entry = {
            "name": origin.name,
            "path": str(item),
            "dir": item.is_dir(),
            "modified": int(stamped(hold)),
            "size": bytes_in(item),
            "token": hold.name,
            "origin": str(origin),
            "from": str(origin.parent),
            "deleted": True,
            "mine": False,
        }
        if not entry["dir"]:
            entry["kind"] = browse.kind_of(item)
            entry["ext"] = item.suffix.lower().lstrip(".")
            if essay(item):
                entry["title"] = app.essay_title(item)
        items.append(entry)
    items.sort(key=lambda entry: (entry["modified"], held_order(entry["token"])), reverse=True)
    used = bytes_in(folder) if folder.is_dir() else 0
    return {"path": "", "name": "Recently deleted", "parent": "", "crumbs": [], "items": items, "more": False, "mine": False, "root": str(root(app)), "virtual": "deleted", "used": used, "days": KEEP_DAYS}


def restore(app, tokens, dest=None):
    into = guarded(app, dest, "dir", allow_root=True) if dest else None
    done, missing, failed = [], [], 0
    for token in tokens or []:
        hold = held_hold(app, token)
        origin = held_origin(hold)
        if origin is None:
            failed += 1
            continue
        if into is None and not origin.parent.is_dir():
            missing.append(hold.name)
            continue
        try:
            done.append(app.STATE.untrash(hold.name, into))
        except (OSError, ValueError, KeyError):
            failed += 1
    return {"restored": done, "missing": missing, "failed": failed}


def forget_held(app, tokens):
    gone = 0
    for token in tokens or []:
        hold = held_hold(app, token)
        if hold.parent != held_folder(app) or not hold.is_dir() or link(hold):
            continue
        wipe(hold)
        gone += 1
    return {"gone": gone}


def empty_held(app):
    folder = held_folder(app)
    return forget_held(app, [hold.name for hold in folder.iterdir()] if folder.is_dir() else [])


def retire(paths):
    paths = [Path(path) for path in paths if Path(path).exists() or Path(path).is_symlink()]
    if not paths:
        return 0
    try:
        recycle(paths)
    except Exception:
        pass
    stamp = date.today().isoformat()
    left = 0
    for path in paths:
        if not (path.exists() or path.is_symlink()):
            continue
        stem, suffix = split(path)
        try:
            os.replace(path, free(path.parent, f"{stem} (moved {stamp})", suffix))
        except OSError:
            left += 1
    return left


def digest(path):
    hashed = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            hashed.update(chunk)
    return hashed.hexdigest()


def links_out(where, names):
    return [name for name in names if link(Path(where) / name)]


def contents(source, dest, app):
    blocked = kept_out(app) | {dest.resolve(), *dest.resolve().parents}
    try:
        return [item for item in sorted(source.iterdir()) if item.resolve() not in blocked and not link(item)]
    except OSError:
        return []


def files_of(item):
    if item.is_file():
        return [item]
    return [file for file in walked(item) if not link(file) and file.is_file()]


def matches(item, copy):
    for file in files_of(item):
        twin = copy / file.relative_to(item) if item.is_dir() else copy
        try:
            if not twin.is_file() or twin.stat().st_size != file.stat().st_size or digest(twin) != digest(file):
                return False
        except OSError:
            return False
    return True


def family(item):
    late = conflicts.owner(item.name)
    if late:
        return late, item.name[len(late) :]
    ending = next((end for end in (*SIDECARS, ".txt") if item.name.lower().endswith(end)), "")
    return item.name[: len(item.name) - len(ending)], ending


def taken(folder, stem):
    return any((folder / f"{stem}{end}").exists() for end in (".txt", *SIDECARS))


def joined(app, items, dest, root):
    sets, busy, pairs, same, clash = {}, {item.name.lower() for item in items}, [], [], False
    for item in items:
        stem, ending = family(item)
        sets.setdefault((stem.lower(), bool(ending)), []).append((item, stem, ending))
    for (_, document), found in sets.items():
        plain_targets = [(item, dest / item.name) for item, _, _ in found]
        if not (taken(dest, found[0][1]) if document else plain_targets[0][1].exists()):
            pairs += plain_targets
        elif all(matches(item, target) for item, target in plain_targets):
            same += plain_targets
        elif document:
            number = 2
            while taken(dest, f"{found[0][1]} {number}") or any(f"{found[0][1]} {number}{end}".lower() in busy for end in (".txt", *SIDECARS)):
                number += 1
            pairs += [(item, dest / f"{stem} {number}{ending}") for item, stem, ending in found]
            busy |= {f"{stem} {number}{ending}".lower() for _, stem, ending in found}
        elif all(item.is_dir() and target.is_dir() for item, target in plain_targets):
            more, again, stuck = joined(app, contents(plain_targets[0][0], root, app), plain_targets[0][1], root)
            pairs, same, clash = pairs + more, same + again, clash or stuck
        else:
            clash = clash or plain_targets[0][0].name.lower() not in LITTER
    return pairs, same, clash


def copied(item, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if item.is_dir():
        shutil.copytree(item, target, ignore=links_out)
    else:
        shutil.copy2(item, target)


def attached(app, docs):
    for old, new in docs:
        move_versions(app, old, new)
        move_thumb(app, old, new)


def replaced(alias, source, pairs, dest):
    moved = {}
    for item, target in [*pairs, (source, dest)]:
        moved[str(item)] = str(target)
        if alias != source and (item == source or source in item.parents):
            moved[str(alias / item.relative_to(source))] = str(target)
    return moved


def shifted(app, dest, pairs, same, olds, made):
    state = app.STATE
    alias = Path(app.ESSAYS)
    source = alias.resolve()
    journal = Path(app.DATA) / MOVING
    docs = [(old, target / old.relative_to(item) if old != item else target) for item, target in pairs + same for old in essays_in(item)]
    lists = {"pairs": pairs, "same": same, "docs": docs}
    job = {"from": str(source), "to": str(dest), "made": made, "olds": [str(item) for item in olds]}
    journal.write_text(json.dumps({**job, **{key: [[str(item), str(target)] for item, target in found] for key, found in lists.items()}}), encoding="utf-8")
    begun = []
    try:
        dest.mkdir(parents=True, exist_ok=True)
        for item, target in pairs:
            if target.exists():
                raise FileExistsError(errno.EEXIST, "Something arrived there during the move", str(target))
            begun.append(target)
            copied(item, target)
        if not all(matches(item, target) for item, target in pairs):
            raise OSError("The copy did not match")
        app.STORAGE.choose(dest)
    except OSError:
        for target in begun:
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            else:
                target.unlink(missing_ok=True)
        if made and dest.is_dir() and not any(dest.iterdir()):
            dest.rmdir()
        journal.unlink(missing_ok=True)
        raise
    attached(app, docs)
    moved = replaced(alias, source, pairs + same, dest)
    if state.path is not None:
        current = Path(state.path)
        for item, target in pairs + same:
            if current == item or item in current.parents:
                state.path = target / current.relative_to(item) if current != item else target
                break
    app.ESSAYS = dest
    app.shift_paths(moved)
    left = retire(olds)
    journal.unlink(missing_ok=True)
    return {"from": str(source), "to": str(dest), "documents": len(docs), "left": left, "map": moved}


def move_root(app, dest):
    state = app.STATE
    source = Path(app.ESSAYS).resolve()
    dest = Path(dest).resolve()
    if source == dest or storage.same(source, dest):
        raise Refused("Your documents are already there")
    with state.lock, state.save_lock, record.LOCK:
        items = contents(source, dest, app) if source.is_dir() else []
        if sum(len(files_of(item)) for item in items) > MOVE_CAP:
            raise Refused("That folder is too big to move here")
        made = not dest.exists()
        joining = not made and any(dest.iterdir())
        pairs, same, clash = joined(app, items, dest, dest)
        nest = free(dest, f"From {platform.node() or 'this computer'}") if clash else None
        if nest:
            pairs, same = [(item, nest / item.name) for item in items], []
        whole = source.is_dir() and source.name.lower().startswith(OWN) and source not in dest.parents
        try:
            whole = whole and {entry.resolve() for entry in source.iterdir()} == {item.resolve() for item in items}
        except OSError:
            whole = False
        done = shifted(app, dest, pairs, same, [source] if whole and items else items, made)
    return {**done, "back": {"from": str(source), "pairs": pairs, "same": same, "nest": nest} if joining else {"from": str(source)}}


def move_back(app, back):
    if "pairs" not in back:
        return move_root(app, Path(back["from"]))
    state = app.STATE
    with state.lock, state.save_lock, record.LOCK:
        own, twins = ([(target, item) for item, target in back[key] if target.exists() and not item.exists()] for key in ("pairs", "same"))
        done = shifted(app, Path(back["from"]), own + twins, [], [target for target, _ in own], not Path(back["from"]).exists())
    if back["nest"]:
        try:
            back["nest"].rmdir()
        except OSError:
            pass
    return done


def recover(app):
    journal = Path(app.DATA) / MOVING
    try:
        job = json.loads(journal.read_text(encoding="utf-8"))
        pairs, same, docs = ([(Path(item), Path(target)) for item, target in job[key]] for key in ("pairs", "same", "docs"))
        source, dest, olds = Path(job["from"]), Path(job["to"]), [Path(item) for item in job["olds"]]
    except FileNotFoundError:
        return
    except (OSError, ValueError, KeyError, TypeError):
        journal.unlink(missing_ok=True)
        return
    chosen = app.STORAGE.chosen()
    if chosen and storage.same(chosen, dest):
        attached(app, docs)
        app.shift_paths(replaced(source, source, pairs + same, dest))
        if all(matches(item, target) for item, target in pairs + same if item.exists()):
            retire(olds)
    else:
        half = [target for item, target in pairs if item.exists() and target.exists()]
        if job.get("made") and dest.is_dir() and {str(entry) for entry in dest.iterdir()} <= {str(target) for target in half}:
            half = [dest]
        retire(half)
    journal.unlink(missing_ok=True)


def settled(app, done, **more):
    return dict(app.STORAGE.describe(app.ESSAYS, app.STATE.path), moved=done["documents"], left=done["left"], paths=done["map"], **more)


def moved_to(app, dest, name=None):
    done = move_root(app, dest)
    token = secrets.token_hex(6)
    UNDO[token] = done["back"]
    return settled(app, done, undo=token, **({"name": name} if name else {}))


def cloud(app, raw):
    wanted = str(raw or "").strip()
    found = next((item for item in storage.clouds() if wanted and storage.same(item["root"], wanted)), None)
    if not found:
        raise Refused("That folder is not on this computer any more")
    here = storage.cloud_of(app.ESSAYS)
    if here and storage.same(here["root"], found["root"]):
        raise Refused(f"Your documents are already in {found['name']}")
    return moved_to(app, storage.landing(found["root"]), found["name"])


def cloud_undo(app, token):
    back = UNDO.pop(str(token or ""), None)
    if not back:
        raise Refused("That can't be undone now")
    try:
        return settled(app, move_back(app, back))
    except (OSError, Refused):
        UNDO[str(token)] = back
        raise


def choose_copy(app, path, copy, mode):
    base, other = guarded(app, path, "file"), guarded(app, copy, "file")
    done = conflicts.choose(app, base, other, mode)
    if mode == "both":
        relocate(app, other, Path(done["copy"]))
    else:
        hold(app, other)
    return done


def answer(app, handler, route, body):
    if not browse.local(handler):
        return {"error": "Not allowed"}, 403
    try:
        if route == "/api/files_places":
            return places(app), 200
        if route == "/api/files_list":
            if body.get("virtual") == "recent":
                return recent(app), 200
            if body.get("virtual") == "deleted":
                return deleted(app), 200
            return listing(app, body.get("path") or str(root(app)), bool(body.get("peek")), **browse.wanted(body)), 200
        if route == "/api/files_folder":
            return new_folder(app, body.get("parent"), body.get("name")), 200
        if route == "/api/files_take":
            return take(app, body.get("parent"), body.get("name"), body.get("data")), 200
        if route == "/api/files_rename":
            return rename(app, body.get("path"), body.get("name")), 200
        if route == "/api/files_move":
            return move(app, body.get("paths"), body.get("to")), 200
        if route == "/api/files_copy":
            return copy(app, body.get("paths"), body.get("to")), 200
        if route == "/api/files_copies":
            return conflicts.look(guarded(app, body.get("path"), "file")) or {}, 200
        if route == "/api/files_choose":
            return choose_copy(app, body.get("path"), body.get("copy"), body.get("mode")), 200
        if route == "/api/files_trash":
            return trash(app, body.get("paths")), 200
        if route == "/api/files_restore":
            return restore(app, body.get("tokens"), body.get("to")), 200
        if route == "/api/files_forget":
            return forget_held(app, body.get("tokens")), 200
        if route == "/api/files_empty":
            return empty_held(app), 200
    except Refused as error:
        return {"error": str(error), "refused": True}, 403
    except OSError as error:
        return {"error": plain(error)}, 200
    except ValueError as error:
        return {"error": str(error) or "Could not do that"}, 200
    return {"error": "Unknown"}, 404


def plain(error):
    if isinstance(error, FileNotFoundError):
        return "That is not there any more"
    if isinstance(error, FileExistsError):
        return "There is already something with that name here"
    if getattr(error, "winerror", None) in (32, 33):
        return "That is open in another program"
    if isinstance(error, PermissionError):
        return "No access to that"
    if getattr(error, "winerror", None) in (39, 112) or error.errno in (errno.ENOSPC, errno.EDQUOT):
        return "There is not enough space there"
    if getattr(error, "winerror", None) in CLOUD_ERRORS:
        return "Some of it is still only in the cloud, and the cloud program is not answering"
    return "Could not do that"
