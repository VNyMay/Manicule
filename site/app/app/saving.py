import errno
import hashlib
import json
import locale
import os
import re
import stat
import threading
import time
import zlib
from pathlib import Path

TRIES = 20
MARKS = (b"\xff\xfe", b"\xfe\xff")
PAUSE = 0.05
LONGEST_NAME = 240
LONGEST_PATH = 240
WRITING = {}


def wide(path):
    text = str(path)
    if os.name != "nt" or len(text) < LONGEST_PATH or text.startswith("\\\\?\\"):
        return Path(text)
    text = os.path.abspath(text)
    return Path("\\\\?\\UNC\\" + text[2:] if text.startswith("\\\\") else "\\\\?\\" + text)


def beside(path):
    path = Path(path)
    name = f".{path.name}.saving"
    if len(name.encode("utf-8", "replace")) > LONGEST_NAME:
        name = f".{zlib.crc32(name.encode('utf-8', 'replace')):08x}.saving"
    return wide(path.with_name(name))


def sound(text):
    return text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def fill(path, data, mode):
    with open(path, mode) as out:
        out.write(data)
        out.truncate()
        out.flush()
        os.fsync(out.fileno())


def swap(temp, path):
    for attempt in range(TRIES):
        try:
            os.replace(temp, path)
            return True
        except PermissionError:
            time.sleep(PAUSE)
    return False


def write(path, data):
    if isinstance(data, str):
        data = sound(data).encode("utf-8")
    with WRITING.setdefault(key(path), threading.Lock()):
        put(wide(path), beside(path), data)


def put(path, temp, data):
    there = path.exists()
    if there and os.name == "nt" and not os.access(path, os.W_OK):
        raise PermissionError(errno.EACCES, "Read-only", str(path))
    try:
        try:
            fill(temp, data, "wb")
            done = swap(temp, path)
        except PermissionError:
            if not there:
                raise
            done = False
        if not done:
            fill(path, data, "r+b")
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass


def native(text):
    return text.replace("\r\n", "\n").replace("\n", os.linesep)


def take(path):
    path = wide(path)
    for attempt in range(TRIES):
        try:
            return path.read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            return None
        except PermissionError:
            if attempt + 1 == TRIES:
                raise
            time.sleep(PAUSE)


def paired(data):
    count = lambda part: sum(part.count(sign) for sign in (0, 3, 4, 5, 6))
    return count(data[1::2]) > len(data) * 0.4 and count(data[::2]) < len(data) * 0.05


def script(data):
    local = locale.getencoding().lower()
    if local not in {"cp1252", "utf-8", "utf8", "cp65001"}:
        return local
    letters = b"".join(re.findall(rb"[\x80-\xff]{3,}", data))
    if len(letters) * 2 <= sum(byte >= 0x80 for byte in data):
        return "cp1252"
    share = lambda signs: sum(letters.count(sign) for sign in signs) / len(letters)
    if share(b"\xc7") > 0.05 and share(b"\xe1") > 0.05:
        return "cp1256"
    if share(b"\xee\xe5\xe0\xe8\xed\xf2") > 0.3 and share(b"\xfb\xfc\xff") > 0.02:
        return "cp1251"
    return "cp1255" if share(range(0xE0, 0xFB)) == 1 and share(b"\xe5\xe9") > 0.1 else ""


def sure(data):
    return data.startswith(MARKS) or paired(data) or bool(worn(data)) or bool(script(data))


def noise(data, text):
    return not modern(data) and len(re.findall(r"[\x01-\x08\x0e-\x1f]", text)) > len(text) / 50


def modern(data):
    if paired(data):
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def worn(data):
    text = data.decode("utf-8-sig", "replace")
    lost = text.count("\ufffd")
    return text if sum(sign > "\x7f" for sign in text) - lost > lost * 3 else None


def spelled(data):
    if data.startswith(MARKS):
        return data.decode("utf-16", "replace")
    if paired(data):
        return data.decode("utf-16-le", "replace")
    if modern(data):
        return data.decode("utf-8-sig")
    text = worn(data)
    if text:
        return text
    try:
        return data.decode(script(data) or "cp1252")
    except (UnicodeDecodeError, LookupError):
        return data.decode("latin-1")


def decode(data):
    return spelled(data).replace("\r\n", "\n").replace("\r", "\n")


def read(path):
    data = take(path)
    return None if data is None else decode(data)


def same(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").rstrip()


def rev(text):
    return hashlib.sha1(same(text).encode("utf-8", "replace")).hexdigest()[:16]


def blank(text):
    return not text.strip("\0 \t\r\n\ufeff")


def patched(text, patch):
    units = text.encode("utf-16-le", "surrogatepass")
    pos, cut = int(patch["pos"]) * 2, int(patch["del"]) * 2
    if len(units) != int(patch["size"]) * 2 or pos < 0 or cut < 0 or pos + cut > len(units):
        return None
    return (units[:pos] + str(patch["ins"]).encode("utf-16-le", "surrogatepass") + units[pos + cut :]).decode("utf-16-le", "replace")


def reason(error, path):
    if error.errno in {errno.ENOSPC, errno.EDQUOT} or getattr(error, "winerror", None) in {39, 112}:
        return "The disk is full"
    if isinstance(error, (FileNotFoundError, NotADirectoryError)):
        return "The folder is not there any more"
    if isinstance(error, PermissionError):
        try:
            locked = not wide(path).stat().st_mode & stat.S_IWRITE
        except OSError:
            locked = False
        return "The file is read-only" if locked else "The file is in use or protected"
    return "The disk did not answer"


def key(path):
    return os.path.normcase(os.path.abspath(str(path)))


class Unsaved:
    def __init__(self, folder):
        self.folder = Path(folder)

    def file(self, path):
        return self.folder / f"{hashlib.sha1(key(path).encode('utf-8', 'replace')).hexdigest()[:16]}.json"

    def load(self, file):
        try:
            item = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return item if isinstance(item, dict) and isinstance(item.get("path"), str) else None

    def get(self, path):
        item = self.load(self.file(path))
        return item if item and isinstance(item.get("text"), str) else None

    def put(self, path, text, at=None, **more):
        item = {"path": str(path), "text": text, "at": int(at or time.time() * 1000), **more}
        self.folder.mkdir(parents=True, exist_ok=True)
        write(self.file(path), json.dumps(item))

    def suggest(self, path, text, at):
        held = self.load(self.file(path))
        if held and (held.get("answered") == rev(text) or (isinstance(held.get("text"), str) and held.get("at", 0) >= at)):
            return
        self.put(path, text, at)

    def drop(self, path, answered=None):
        file = self.file(path)
        try:
            if answered is None:
                file.unlink(missing_ok=True)
            else:
                write(file, json.dumps({"path": str(path), "answered": rev(answered)}))
        except OSError:
            pass

    def move(self, old, new):
        item = self.get(old)
        if item:
            self.put(new, item["text"], item["at"])
            self.drop(old)

    def all(self):
        found = [self.load(file) for file in self.folder.glob("*.json")] if self.folder.is_dir() else []
        return sorted((item for item in found if item and isinstance(item.get("text"), str)), key=lambda item: -item["at"])
