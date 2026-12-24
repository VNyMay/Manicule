import json
import os
import stat
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

NAMES = {
    "onedrive": "OneDrive",
    "gdrive": "Google Drive",
    "dropbox": "Dropbox",
    "icloud": "iCloud Drive",
    "box": "Box",
    "proton": "Proton Drive",
    "nextcloud": "Nextcloud",
    "mega": "MEGA",
    "pcloud": "pCloud",
    "synology": "Synology Drive",
}
IDS = (
    ("onedrive", "onedrive"),
    ("dropbox", "dropbox"),
    ("iclouddrive", "icloud"),
    ("box", "box"),
    ("protondrive", "proton"),
    ("nextcloud", "nextcloud"),
    ("mega", "mega"),
    ("synology", "synology"),
)
PROGRAMS = {
    "onedrive": ("onedrive.exe", "onedrive"),
    "gdrive": ("googledrivefs.exe", "google drive"),
    "dropbox": ("dropbox.exe", "dropbox"),
    "box": ("box.exe", "box"),
    "proton": ("protondrive.exe", "proton drive"),
    "nextcloud": ("nextcloud.exe", "nextcloud"),
    "mega": ("megasync.exe", "megasync"),
    "pcloud": ("pcloud.exe", "pcloud drive"),
}
GET = (
    ("onedrive", "https://www.microsoft.com/microsoft-365/onedrive/download"),
    ("gdrive", "https://www.google.com/drive/download/"),
    ("dropbox", "https://www.dropbox.com/install"),
)
MANAGER = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\SyncRootManager"
SPACES = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace"
COMPANIONS = (".board.json", ".record.jsonl", ".maps.jsonl", ".received.json", ".evidence", ".linked")
IN_SYNC = 0x8
PARTLY_HERE = 0x20
OFFLINE = 0x40
BROKEN = 0x80000000
RECALL = 0x1000 | 0x40000 | 0x400000
DATALESS = 0x40000000
SURVEY_CAP = 6000
STUCK = 15 * 60
FRESH = 20
GETTING = []


def registry(hive, path, name=""):
    import winreg

    try:
        with winreg.OpenKey(getattr(winreg, hive), path) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def subkeys(hive, path):
    import winreg

    found = []
    try:
        with winreg.OpenKey(getattr(winreg, hive), path) as key:
            for index in range(winreg.QueryInfoKey(key)[0]):
                found.append(winreg.EnumKey(key, index))
    except OSError:
        return None
    return found


def sid():
    import ctypes
    from ctypes import wintypes

    security, kernel = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    security.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    security.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    security.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    token, size = wintypes.HANDLE(), wintypes.DWORD()
    if not security.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)):
        return ""
    try:
        buffer = ctypes.create_string_buffer(512)
        if not security.GetTokenInformation(token, 1, buffer, 512, ctypes.byref(size)):
            return ""
        text = ctypes.c_void_p()
        if not security.ConvertSidToStringSidW(ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.byref(text)):
            return ""
        try:
            return ctypes.wstring_at(text.value)
        finally:
            kernel.LocalFree(text)
    finally:
        kernel.CloseHandle(token)


def windows_registered(_):
    me = sid()
    found = []
    for ident in subkeys("HKEY_LOCAL_MACHINE", MANAGER) or []:
        parts = ident.split("!")
        if len(parts) > 1 and parts[1] and parts[1] != me:
            continue
        folder = registry("HKEY_LOCAL_MACHINE", rf"{MANAGER}\{ident}\UserSyncRoots", me)
        if folder:
            found.append([parts[0], str(folder)])
    for ident in subkeys("HKEY_CURRENT_USER", SPACES) or []:
        name = registry("HKEY_CURRENT_USER", rf"{SPACES}\{ident}")
        folder = registry("HKEY_CLASSES_ROOT", rf"CLSID\{ident}\Instance\InitPropertyBag", "TargetFolderPath") if name else None
        if folder:
            found.append([str(name), os.path.expandvars(str(folder))])
    return found


def windows_accounts(_):
    base = r"Software\Microsoft\OneDrive\Accounts"
    names = subkeys("HKEY_CURRENT_USER", base)
    found = []
    for name in names or []:
        folder = registry("HKEY_CURRENT_USER", rf"{base}\{name}", "UserFolder")
        if folder:
            found.append([name, str(folder)])
    return found


def windows_mounts(_):
    found = []
    try:
        saved = json.loads(registry("HKEY_CURRENT_USER", r"Software\Google\DriveFS", "PerAccountPreferences") or "{}")
        found += [
            item["value"]["mount_point_path"]
            for group in saved.values()
            if isinstance(group, list)
            for item in group
            if isinstance(item, dict) and isinstance(item.get("value"), dict) and item["value"].get("mount_point_path")
        ]
    except (ValueError, AttributeError):
        pass
    found.append(registry("HKEY_CURRENT_USER", r"Software\Google\DriveFS\Share", "MountPoint"))
    mount = [["gdrive", str(item)] for item in found if item]
    drive = registry("HKEY_CURRENT_USER", r"Software\pCloud", "SyncDrive")
    return mount + ([["pcloud", str(drive)]] if drive else [])


def windows_volumes(_):
    import ctypes

    kernel = ctypes.WinDLL("kernel32")
    mask, found = kernel.GetLogicalDrives(), []
    for index in range(26):
        root = f"{chr(65 + index)}:\\"
        if not mask & (1 << index) or kernel.GetDriveTypeW(root) != 3:
            continue
        label = ctypes.create_unicode_buffer(261)
        if kernel.GetVolumeInformationW(root, label, 261, None, None, None, None, 0):
            found.append([root, label.value])
    return found


def windows_programs(_):
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD),
            ("usage", wintypes.DWORD),
            ("pid", wintypes.DWORD),
            ("heap", ctypes.c_void_p),
            ("module", wintypes.DWORD),
            ("threads", wintypes.DWORD),
            ("parent", wintypes.DWORD),
            ("priority", wintypes.LONG),
            ("flags", wintypes.DWORD),
            ("name", wintypes.WCHAR * 260),
        ]

    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    for call in (kernel.Process32FirstW, kernel.Process32NextW):
        call.argtypes = [ctypes.c_void_p, ctypes.POINTER(Entry)]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    shot = kernel.CreateToolhelp32Snapshot(2, 0)
    if shot in (None, ctypes.c_void_p(-1).value):
        return None
    entry, found = Entry(size=ctypes.sizeof(Entry)), set()
    try:
        more = kernel.Process32FirstW(shot, ctypes.byref(entry))
        while more:
            found.add(entry.name.lower())
            more = kernel.Process32NextW(shot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(shot)
    return sorted(found) or None


def windows_root(path):
    import ctypes
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("status", ctypes.c_uint32), ("name", wintypes.WCHAR * 256), ("version", wintypes.WCHAR * 256)]

    info, size = Info(), wintypes.DWORD()
    ask = ctypes.WinDLL("cldapi").CfGetSyncRootInfoByPath
    ask.argtypes = [wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    return None if ask(str(path), 2, ctypes.byref(info), ctypes.sizeof(info), ctypes.byref(size)) else info.status


@lru_cache(1)
def placeholder():
    import ctypes

    ask = ctypes.WinDLL("cldapi").CfGetPlaceholderStateFromAttributeTag
    ask.argtypes, ask.restype = [ctypes.c_uint32, ctypes.c_uint32], ctypes.c_uint32
    return ask


def windows_mark(entry):
    return placeholder()(entry[1].st_file_attributes, entry[1].st_reparse_tag)


def posix_programs(_):
    done = subprocess.run(["ps", "-axco", "comm"], capture_output=True, text=True, timeout=3)
    return sorted({line.strip().lower() for line in done.stdout.splitlines()[1:] if line.strip()}) or None


WINDOWS = {
    "registered": windows_registered,
    "accounts": windows_accounts,
    "mounts": windows_mounts,
    "volumes": windows_volumes,
    "programs": windows_programs,
    "root": windows_root,
    "mark": windows_mark,
}


def pretend(folder, what, about):
    try:
        said = json.loads((Path(folder) / ".cloud-state.json").read_text(encoding="utf-8")).get(what)
    except (OSError, ValueError, AttributeError):
        return None
    if what in ("root", "mark") and isinstance(said, dict):
        path = os.path.normcase(str(about[0] if what == "mark" else about))
        return next((value for name, value in said.items() if name == "*" or os.path.normcase(name) == path), None)
    return said


def look(what, about=None):
    given = os.environ.get("MANICULE_HOME")
    try:
        said = pretend(given, what, about) if given else None
        if given and (said is not None or what not in ("root", "mark")):
            return said
        if sys.platform == "win32":
            return WINDOWS[what](about)
        return posix_programs(about) if what == "programs" else None
    except Exception:
        return None


def kind_of(ident):
    name = str(ident).lower().replace(" ", "")
    return next((kind for start, kind in IDS if name.startswith(start)), None)


def online(info):
    return bool((getattr(info, "st_file_attributes", 0) or 0) & RECALL or (getattr(info, "st_flags", 0) or 0) & DATALESS)


def away(path):
    try:
        return online(os.stat(path))
    except OSError:
        return False


def mark(path, info):
    if online(info):
        return "online"
    said = look("mark", (path, info))
    if said is None:
        return None
    return "online" if said & PARTLY_HERE else "synced" if said & IN_SYNC else "waiting"


def skipped(name):
    lower = name.lower()
    return lower.startswith((".", "~$", "$")) or lower.endswith((".tmp", ".lnk", ".url")) or lower in {"desktop.ini", "thumbs.db"}


def entries(folder, deep=True):
    left, seen = [str(folder)], 0
    while left:
        try:
            with os.scandir(left.pop()) as found:
                for entry in found:
                    if skipped(entry.name) or entry.is_symlink():
                        continue
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        if deep and not entry.is_junction():
                            left.append(entry.path)
                        continue
                    seen += 1
                    if seen > SURVEY_CAP:
                        return
                    yield entry.path, info
        except OSError:
            continue


def belongs(path):
    parts = Path(path).parts
    for index, part in enumerate(parts):
        lower = part.lower()
        for ending in COMPANIONS:
            if lower.endswith(ending):
                return os.path.normcase(os.path.join(*parts[:index], part[: -len(ending)]))
    return os.path.normcase(os.path.splitext(path)[0] if path.lower().endswith(".txt") else path)


def since(info):
    return max(info.st_mtime, info.st_ctime)


def survey(folder):
    waiting, oldest = {}, None
    for path, info in entries(folder):
        if mark(path, info) == "waiting":
            began = since(info)
            waiting[belongs(path)] = True
            oldest = began if oldest is None else min(oldest, began)
    return len(waiting), oldest


def running(kind):
    names = PROGRAMS.get(kind)
    found = look("programs") if names else None
    return None if not found else any(name in found for name in names)


def state(item, folder, open_path=None):
    answer = {"state": "unknown", "waiting": 0, "note": "", "open": None}
    if not item:
        return answer
    name = item["name"]
    root = look("root", item["root"])
    alive = running(item["kind"])
    if root is not None:
        answer["waiting"], oldest = survey(folder)
        if open_path:
            try:
                answer["open"] = mark(str(open_path), os.lstat(open_path))
            except OSError:
                pass
    if item.get("signed") is False:
        return {**answer, "state": "paused", "note": f"{name} is not syncing" if item.get("shared") else f"{name} is not signed in"}
    if alive is False:
        return {**answer, "state": "paused", "note": f"{name} is not running"}
    if root is None:
        return answer
    if not root or root & BROKEN:
        return {**answer, "state": "paused", "note": f"{name} is not syncing"}
    if root & OFFLINE:
        return {**answer, "state": "paused", "note": f"{name} is offline"}
    if not answer["waiting"]:
        return {**answer, "state": "synced"}
    if time.time() - oldest > STUCK:
        return {**answer, "state": "paused", "note": f"Waiting for {name}"}
    return {**answer, "state": "syncing"}


def waiting(folder):
    if look("root", folder) is None:
        return set()
    now = time.time()
    return {os.path.basename(path) for path, info in entries(folder, False) if now - since(info) > FRESH and mark(path, info) == "waiting"}


def program(kind):
    if sys.platform != "win32" or os.environ.get("MANICULE_HOME"):
        said = look("installed")
        return said.get(kind) if isinstance(said, dict) else None
    local, files, old = (Path(os.environ.get(name) or "C:/") for name in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"))
    places = {
        "onedrive": [
            local / "Microsoft" / "OneDrive" / "OneDrive.exe",
            files / "Microsoft OneDrive" / "OneDrive.exe",
            old / "Microsoft OneDrive" / "OneDrive.exe",
        ],
        "gdrive": sorted((files / "Google" / "Drive File Stream").glob("*/GoogleDriveFS.exe"), reverse=True),
        "dropbox": [old / "Dropbox" / "Client" / "Dropbox.exe", files / "Dropbox" / "Client" / "Dropbox.exe", local / "Dropbox" / "Client" / "Dropbox.exe"],
        "box": [files / "Box" / "Box" / "Box.exe"],
    }
    return next((str(item) for item in places.get(kind, ()) if item.is_file()), None)


def offers(found):
    have = {item["kind"] for item in found if item.get("signed") is not False}
    return [{"kind": kind, "name": NAMES[kind], "url": "" if program(kind) else url} for kind, url in GET if kind not in have]


def start(kind, quiet=False):
    path = program(kind)
    if not path:
        return None
    if not quiet:
        subprocess.Popen([path], close_fds=True)
    return path


def fetch(path, name=""):
    if not away(path):
        return
    name = name or "the cloud"
    GETTING.append(name)
    try:
        with open(path, "rb") as stream:
            while stream.read(1 << 20):
                pass
    except OSError as error:
        raise ValueError(f"Could not get this document from {name}. Check that it is running and online") from error
    finally:
        GETTING.remove(name)


def gather(paths):
    for path in paths:
        try:
            for file, _ in entries(path) if os.path.isdir(path) else [(path, None)]:
                fetch(file)
        except ValueError:
            pass
