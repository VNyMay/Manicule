import hashlib
import json
import os
import shutil
import threading
from pathlib import Path

import saving
from drawings import picture_name, put
from lib.identity import digest_of, quick_same

SHAPE = 3
OWNER = "of.txt"
MOST = 24
ROOM = 200_000_000
QUIET = 3
FIRST, LAST = b"\x89PNG\r\n\x1a\n", b"IEND\xaeB`\x82"


def mark_of(text):
    return hashlib.sha1(str(text).encode("utf-8", "surrogatepass")).hexdigest()


def whole(file):
    try:
        with open(file, "rb") as data:
            start = data.read(len(FIRST))
            data.seek(-len(LAST), os.SEEK_END)
            return start == FIRST and data.read() == LAST
    except OSError:
        return False


def inside(path, folder):
    place = saving.key(path)
    return place == folder or place.startswith(folder + os.sep)


class Drawn:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.lock = threading.RLock()
        self.next = None
        self.timer = None

    def home(self, path):
        return self.folder / mark_of(os.path.normcase(str(path)))[:20]

    def later(self, path, source, result, keys, sheets, dpi, pdf, made=None, uses=()):
        with self.lock:
            self.next = (path, source, result, keys, sheets, dpi, pdf, made, uses)
            if self.timer is not None:
                self.timer.cancel()
            self.timer = threading.Timer(QUIET, self.keep)
            self.timer.daemon = True
            self.timer.start()

    def keep(self):
        with self.lock:
            job, self.next = self.next, None
            if self.timer is not None:
                self.timer.cancel()
                self.timer = None
            return job is not None and self.now(*job)

    def now(self, path, source, result, keys, sheets, dpi, pdf, made=None, uses=(), when=None):
        with self.lock:
            home = self.home(path)
            try:
                home.mkdir(parents=True, exist_ok=True)
                printed = f"{digest_of(pdf)}.pdf"
                if not sound(home / printed):
                    lend(pdf, home / printed)
                    if not sound(home / printed):
                        return False
                names = {picture_name(key, dpi) for key in keys}
                for name in names:
                    if whole(pdf.parent / name) and not whole(home / name):
                        lend(pdf.parent / name, home / name)
                saving.write(home / OWNER, str(path))
                kept = {"shape": SHAPE, "mark": mark_of(source), "made": made, "uses": uses, "pdf": printed, "dpi": dpi, "keys": keys, "sheets": sheets, "result": result}
                saving.write(home / "drawn.json", json.dumps(kept))
                for file in home.iterdir():
                    if file.name not in names | {"drawn.json", OWNER, printed}:
                        file.unlink(missing_ok=True)
                if when is not None:
                    os.utime(home, (when, when))
                self.sweep(home)
            except (OSError, ValueError, TypeError):
                return False
            return True

    def sweep(self, newest):
        homes = sorted((item for item in self.folder.iterdir() if item.is_dir()), key=lambda item: (item == newest, item.stat().st_mtime), reverse=True)
        size = 0
        for number, item in enumerate(homes):
            size += sum(file.stat().st_size for file in item.iterdir())
            if number and (number >= MOST or size > ROOM):
                shutil.rmtree(item, ignore_errors=True)

    def forget(self, path):
        gone = saving.key(path)
        with self.lock:
            if self.next is not None and inside(self.next[0], gone):
                self.next = None
            for owner in list(self.folder.glob(f"*/{OWNER}")):
                try:
                    if inside(owner.read_text(encoding="utf-8"), gone):
                        shutil.rmtree(owner.parent, ignore_errors=True)
                except (OSError, ValueError):
                    pass

    def find(self, path, source, made=None):
        if self.next is not None and self.next[0] == path:
            self.keep()
        home = self.home(path)
        with self.lock:
            try:
                held = json.loads((home / "drawn.json").read_text(encoding="utf-8"))
                result = held["result"]
                if held["shape"] != SHAPE or held["mark"] != mark_of(source) or not len(held["keys"]) == len(held["sheets"]) == len(result["pages"]):
                    return None
                if not sound(home / held["pdf"]) or not all(quick_same(file, known) for file, known in held["uses"]):
                    return None
                os.utime(home)
                same = made is not None and held["made"] == made and not (result.get("errors") or result.get("warnings"))
                return {"result": result, "keys": held["keys"], "sheets": held["sheets"], "dpi": held["dpi"], "home": home, "pdf": home / held["pdf"], "same": same}
            except (OSError, ValueError, KeyError, TypeError):
                return None


def sound(pdf):
    try:
        return pdf.is_file() and digest_of(pdf) == pdf.stem
    except OSError:
        return False


def lend(source, target):
    def write(partial):
        try:
            os.link(source, partial)
        except OSError:
            shutil.copyfile(source, partial)

    put(target, write)
