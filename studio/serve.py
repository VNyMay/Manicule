import argparse
import base64
import contextlib
import errno
import functools
import io
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
import webbrowser
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

sys.modules.setdefault("pymupdf.layout", None)
sys.modules.setdefault("pymupdf4llm", None)
STUDIO = Path(__file__).resolve().parent
ROOT = STUDIO.parent
ENGINE = ROOT / "engine"
DATA = Path(os.environ.get("MANICULE_DATA") or os.environ.get("ESSAY_BUILDER_DATA") or STUDIO)
RECENT = DATA / "recent.json"
HIDDEN = DATA / "hidden.json"
REVEAL_OFF = os.environ.get("MANICULE_REVEAL") == "off"
BACKUPS = DATA / "backups"
TRYOUT = DATA / "tryout"
PREFS = DATA / "prefs.json"
THUMBS = DATA / "thumbs"
LINKS = DATA / "exports.json"
CHECKS = DATA / "checks.json"
PICKS = DATA / "picks.json"
PICK_THUMBS = DATA / "pickthumbs"
PREFS_LOCK = threading.Lock()
STARTER = "title: Untitled document\nsubject:\ncover: no\ncontents: no\nsection-breaks: no\n---\n\n"
STARTER_DIR = STUDIO / "starters"
OWN_TEMPLATES = DATA / "templates"
STARTERS = (
    ("extended-essay", "Extended Essay", "Core", ""),
    ("tok-essay", "TOK Essay", "Core", ""),
    ("tok-exhibition", "TOK Exhibition", "Core", ""),
    ("cas-reflection", "CAS Reflection", "Core", "One experience"),
    ("cas-project", "CAS Project", "Core", "Five stages"),
    ("science-ia", "Science IA", "Subjects", ""),
    ("maths-ia", "Maths IA", "Subjects", "12 to 20 pages"),
    ("cs-ia", "Computer Science IA", "Subjects", ""),
    ("business-ia", "Business Management IA", "Subjects", ""),
    ("digital-society-ia", "Digital Society IA", "Subjects", ""),
    ("history-ia", "History IA", "Subjects", ""),
    ("english-essay", "English Essay", "Languages", ""),
    ("english-io", "English Individual Oral", "Languages", "10-point outline"),
    ("french-writing", "French Writing Task", "Languages", ""),
    ("arabic-writing", "Arabic Writing Task", "Languages", ""),
    ("essay", "Essay", "General", ""),
    ("report", "Report", "General", ""),
    ("lab-report", "Lab Report", "General", ""),
    ("research-paper", "Research Paper", "General", "Abstract and references"),
    ("letter", "Letter", "General", ""),
    ("worksheet", "Worksheet", "General", "Questions and answer key"),
)
WORD_FILES = {".docx", ".docm", ".dotx", ".dotm"}
OTHER_FILES = {".doc", ".dot", ".rtf", ".odt", ".pages", ".wps", ".wpd", ".htm", ".html"}
PNG_DPI = 144
THUMB_WIDTH = 800
THUMB_QUALITY = 80
PEEK_METHOD = 1
TEMPLATE_BOX = (420, 594)
PICTURES = {".webp": "image/webp", ".png": "image/png"}
HELD_THUMBS = {f"thumb{at}{suffix}" for at in ("", "-at") for suffix in PICTURES}
THUMB_TURNS = {}
THUMB_LOCK = threading.Lock()
FIRST_PAGES = threading.Lock()
QUIET = 3
EXPORT_LIFE = 3600
OPENERS = {"/api/open", "/api/close", "/api/drawn", "/api/render", "/api/save", "/api/disk", "/api/unsaved"}
PINNED = {"/api/drawn", "/api/words", "/api/capture_clipboard", "/api/capture_pdf"}
EVIDENCE = {"/api/capture_clipboard", "/api/capture_url", "/api/capture_pdf", "/api/capture_snapshot", "/api/source_view", "/api/source_quote", "/api/evidence", "/api/evidence_match", "/api/capture_web_snapshot", "/api/evidence_marks", "/api/annotate_load", "/api/annotate_save"}
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SMOOTH = [
    "--enable-gpu-rasterization",
    "--enable-zero-copy",
    "--ignore-gpu-blocklist",
    "--enable-smooth-scrolling",
]

sys.path.insert(0, str(ENGINE))

import anchor  # noqa: E402
import annotate  # noqa: E402
import browse  # noqa: E402
import build  # noqa: E402
import cloudsync  # noqa: E402
import conflicts  # noqa: E402
import drawings  # noqa: E402
import drawn  # noqa: E402
import capture  # noqa: E402
import ebfile  # noqa: E402
import backup  # noqa: E402
import fileops  # noqa: E402
import history  # noqa: E402
import maphistory  # noqa: E402
import opening  # noqa: E402
import process  # noqa: E402
import record  # noqa: E402
import saving  # noqa: E402
import update  # noqa: E402
import storage  # noqa: E402
from storage import Storage  # noqa: E402
from lib import cdp, diagrams, fonts, setup, temps, util  # noqa: E402

diagrams.SHELF["folder"] = DATA / "drawings"
STORAGE = Storage(
    DATA, os.environ.get("MANICULE_ESSAYS") or os.environ.get("ESSAY_BUILDER_ESSAYS") or (None if (ROOT / "installed.flag").is_file() else ROOT / "Essays")
)
ESSAYS = STORAGE.initial()
UPDATER = update.Updater(DATA / "updates", (ROOT / "installed.flag").is_file())
UNSAVED = saving.Unsaved(DATA / "unsaved")
DRAWN = drawn.Drawn(DATA / "drawn")


def file_line(path):
    facts = os.stat(path)
    return f"{path}|{facts.st_size}|{facts.st_mtime_ns}\n"


@functools.cache
def renderer_mark():
    from importlib.metadata import version

    listed = [f"{update.current()} {version('pymupdf')}\n", *(file_line(path) for path in (ENGINE / "node_modules" / ".package-lock.json", ENGINE / "package-lock.json") if path.is_file())]
    for root in (ENGINE, STUDIO / "typefaces"):
        for place, folders, files in os.walk(root):
            folders[:] = sorted(name for name in folders if name not in {"node_modules", "fonts", "__pycache__"})
            listed += [file_line(os.path.join(place, name)) for name in sorted(files)]
    return drawn.mark_of("".join(listed))


@functools.cache
def printers():
    return [setup.browser(), shutil.which("node")]


def made_with():
    try:
        return [renderer_mark(), time.strftime("%Y-%m-%d"), fonts.installed_stamp(), *map(file_line, printers())]
    except (OSError, RuntimeError, TypeError, ImportError):
        return None


def essay_files(folder):
    for file in folder.rglob("*.*"):
        ending = file.suffix.lower()
        if ending == ".txt" or ending in ebfile.EXTENSIONS and ebfile.waiting(file, folder):
            yield file


def same_file(a, b):
    try:
        return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))
    except OSError:
        return str(a) == str(b)


def page_label(page):
    try:
        return page.get_label() or ""
    except Exception:
        return ""


def numeric(value, default=0):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    return value if math.isfinite(value) else default


ERROR_TYPE = re.compile(r"^[A-Z]\w*(?:Error|Exception)\s*:\s*")
ERROR_TECHNICAL = re.compile(r"^(?:\[(?:Errno|WinError) -?\d+\]|Traceback\b)|NoneType|object has no attribute|codec can't|line \d+ column \d+|(?<!\w)__[a-z]\w*__(?!\w)")


def said(text):
    text = str(text).strip()
    while ERROR_TYPE.match(text):
        text = ERROR_TYPE.sub("", text, count=1).strip()
    return "Could not do that" if not text or ERROR_TECHNICAL.search(text) else text


def plain_error(error):
    text = str(error)
    if isinstance(error, (ValueError, OSError)) and getattr(error, "errno", None) is None and re.fullmatch(r"[A-Z][^\\/:\n]*", text):
        return text
    if isinstance(error, OSError):
        return fileops.plain(error)
    return "Could not do that"


def scan_as_png(raw):
    try:
        return util.as_png(raw)
    except (OSError, SyntaxError) as error:
        raise ValueError("This picture could not be read") from error


def write_log(path, text):
    log = os.environ.get("MANICULE_WRITELOG") or os.environ.get("ESSAY_BUILDER_WRITELOG")
    if not log:
        return
    import traceback

    where = " < ".join(frame.name for frame in traceback.extract_stack()[-6:-1])
    with open(log, "a", encoding="utf-8") as out:
        out.write(f"{time.time():.3f} {Path(path).name} | {text[:40]!r} | {where}\n")


def write_essay(path, text):
    write_log(path, text)
    saving.write(path, saving.native(text))


def keep_original(path, data):
    folder = DATA / "originals"
    folder.mkdir(parents=True, exist_ok=True)
    if any(item.stat().st_size == len(data) and item.read_bytes() == data for item in folder.glob("*.txt")):
        return
    saving.write(folder / f"{path.stem[:80]} {time.strftime('%Y-%m-%d %H.%M.%S')}.txt", data)


def write_json(path, data, indent=None):
    saving.write(path, json.dumps(data, indent=indent))


def warm_soon():
    def start():
        import lib.parse  # noqa: F401

        build.WORKER.warm()
        cdp.warm()

    timer = threading.Timer(1.5, start)
    timer.daemon = True
    timer.start()


class Book:
    def __init__(self):
        self.seen = {}
        self.texts = {}
        self.stamps = {}
        self.failed = None

    def knows(self, mark, page, base):
        if not page or (base is None and page not in self.seen):
            return not self.seen or any(mark in marks for marks in self.seen.values())
        return mark == base or mark in self.seen.get(page, [])

    def note(self, text, page=""):
        mark = saving.rev(text)
        self.seen[page] = (self.seen.get(page, []) + [mark])[-30:]
        self.texts = dict([(key, value) for key, value in self.texts.items() if key != mark][-3:] + [(mark, text)])
        return mark

    def wrote(self, text, page=""):
        self.seen = {key: marks if key == page else [] for key, marks in self.seen.items()}
        return self.note(text, page)


def quietly(work):
    @functools.wraps(work)
    def run(*args, **kwargs):
        with BACKUP.aside():
            return work(*args, **kwargs)

    return run


class State:
    def __init__(self):
        self.path = None
        self.folder = Path(tempfile.mkdtemp(prefix=f"essay-studio-{os.getpid()}-"))
        self.lock = threading.Lock()
        self.working = False
        self.render_at = 0
        self.wrote_at = 0
        self.openings = 0
        self.ahead = None
        self.history_lock = threading.Lock()
        self.save_lock = threading.RLock()
        self.books = {}
        self.moves = []
        self.last_ping = time.time()
        self.mark = ""
        self.seen = False
        self.shown = False
        self.clients = {}
        self.anonymous = 0
        self.touched = 0
        self.empty = None
        self.farewell = 0
        self.pool = ThreadPoolExecutor(6)
        self.drawings = drawings.Drawings(lambda: self.work)
        self.asides = {}
        self.opened_here = threading.local()

    @property
    def work(self):
        if not self.folder.is_dir():
            self.folder.mkdir(parents=True, exist_ok=True)
        return self.folder

    def mend(self):
        try:
            with cdp.SESSION.lock:
                cdp.SESSION.stop()
        except Exception:
            pass
        try:
            worker = build.WORKER
            with worker.lock:
                if worker.process is not None:
                    worker.process.kill()
                    worker.process = None
        except Exception:
            pass

    def stored(self):
        try:
            items = json.loads(RECENT.read_text(encoding="utf-8-sig")) if RECENT.exists() else []
        except (OSError, ValueError):
            items = []
        if isinstance(items, str):
            items = [items]
        return [item for item in items if isinstance(item, str)] if isinstance(items, list) else []

    def recent(self):
        return self.everything(enough=8)[:8]

    def everything(self, keep_hidden=False, enough=None):
        hidden = set() if keep_hidden else self.hidden()
        found = [item for item in self.stored() if Path(item).is_file() and item not in hidden]
        if ESSAYS.is_dir() and (enough is None or len(found) < enough):
            skip, home = {BACKUPS.resolve(), DATA.resolve(), *BACKUP.walls()}, ESSAYS.resolve()
            own = sorted((file for file in essay_files(ESSAYS) if not skip & set((home / file.relative_to(ESSAYS)).parents)), key=lambda file: file.stat().st_mtime, reverse=True)
            found += [str(file) for file in own if str(file) not in found and str(file) not in hidden]
        return found

    def library(self):
        out = []
        drawn = thumb_names()
        for item in self.everything(True)[:500]:
            path = Path(item)
            try:
                modified = path.stat().st_mtime
            except OSError:
                continue
            title = essay_title(item)
            out.append({"path": item, "name": title or path.stem, "file": path.stem, "folder": path.parent.name, "modified": modified, "thumb": thumb_url(item, drawn), "title": title})
        return out

    def hidden(self):
        try:
            items = json.loads(HIDDEN.read_text(encoding="utf-8-sig")) if HIDDEN.exists() else []
        except (OSError, ValueError):
            items = []
        return set(item for item in items if isinstance(item, str))

    def forget(self, path):
        hidden = self.hidden() | {str(path)}
        write_json(HIDDEN, sorted(hidden))
        write_json(RECENT, [item for item in self.stored() if item != str(path)])

    @quietly
    def trash(self, path):
        target = Path(path)
        if str(target) not in self.everything(True) or target.suffix.lower() != ".txt" or not target.is_file():
            raise ValueError("Only your own documents can be deleted")
        if self.path is not None and Path(self.path) == target:
            raise ValueError("Close this document before deleting it")
        token = f"{int(time.time() * 1000)}-{len(self.held())}"
        hold = DATA / "deleted" / token
        hold.mkdir(parents=True, exist_ok=True)
        (hold / "origin.json").write_text(json.dumps({"path": str(target)}), encoding="utf-8")
        with self.save_lock:
            try:
                fileops.carried(target, hold / target.name)
            except OSError:
                if not (hold / target.name).exists():
                    shutil.rmtree(hold, ignore_errors=True)
                raise
            self.unbook(target)
        versions = versions_folder(target)
        if versions.is_dir():
            fileops.brought(versions, hold / "versions")
        carry(target, hold / "sidecars" / target.name, move=True)
        self.forget(target)
        return token

    def held(self):
        folder = DATA / "deleted"
        return sorted(folder.iterdir()) if folder.is_dir() else []

    @quietly
    def untrash(self, token, into=None):
        hold = DATA / "deleted" / re.sub(r"[^\w-]", "", str(token))
        origin = json.loads((hold / "origin.json").read_text(encoding="utf-8"))
        target = Path(origin["path"])
        source = hold / target.name
        if not (source.exists() or source.is_symlink()):
            raise FileNotFoundError(str(source))
        if into is not None:
            target = Path(into) / target.name
        target = fileops.restored(target, source.is_dir())
        target.parent.mkdir(parents=True, exist_ok=True)
        fileops.carried(source, target)
        if (hold / "versions").is_dir() and not versions_folder(target).exists():
            fileops.brought(hold / "versions", versions_folder(target))
        carry(hold / "sidecars" / Path(origin["path"]).name, target, move=True)
        for at in ("", "-at"):
            for suffix in PICTURES:
                if (hold / f"thumb{at}{suffix}").is_file() and thumb_file(target, at) is None:
                    THUMBS.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(hold / f"thumb{at}{suffix}"), THUMBS / Path(thumb_name(target, at)).with_suffix(suffix))
        left = [item for item in hold.rglob("*") if item.is_file() and item.name not in HELD_THUMBS | {"origin.json"}]
        if left:
            (hold / "origin.json").rename(hold / "restored.json")
        else:
            try:
                fileops.wipe(hold)
            except OSError:
                pass
        if target.is_file() and target.suffix.lower() == ".txt":
            self.remember(target)
        return str(target)

    def purge_held(self):
        fileops.expire(DATA / "deleted")

    @quietly
    def rename_file(self, path, name):
        source = Path(path)
        if str(source) not in self.everything(True) or source.suffix.lower() != ".txt" or not source.is_file():
            raise ValueError("Only your own documents can be renamed")
        clean = re.sub(r'[\\/:*?"<>|]+', "", str(name or "")).strip().rstrip(".")[:80]
        if not clean:
            raise ValueError("Type a name first")
        target = source.with_name(f"{clean}.txt")
        if target == source:
            return str(source)
        if target.exists():
            raise ValueError(f"There is already a document called {clean}")
        with self.lock, self.save_lock:
            source.rename(target)
            self.follow({str(source): str(target)})
            if self.path is not None and Path(self.path) == source:
                self.path = target
            fileops.move_versions(sys.modules[__name__], source, target)
            carry(source, target, move=True)
            self.thumb_done()
            for old_thumb, new_thumb in thumb_moves(source, target):
                try:
                    old_thumb.replace(new_thumb)
                except OSError:
                    try:
                        shutil.copyfile(old_thumb, new_thumb)
                    except OSError:
                        pass
        stored = [str(target) if item == str(source) else item for item in self.stored()]
        write_json(RECENT, stored)
        hidden = self.hidden()
        if str(source) in hidden:
            write_json(HIDDEN, sorted((hidden - {str(source)}) | {str(target)}))
        return str(target)

    @quietly
    def retitle(self, path):
        source = Path(path) if path else None
        if source is None or source.suffix.lower() != ".txt" or not UNTITLED.match(source.stem) or not source.is_file():
            return None
        if ESSAYS.resolve() not in source.resolve().parents:
            return None
        try:
            with source.open(encoding="utf-8-sig", errors="replace") as handle:
                name = title_stem(handle.read(8192))
        except OSError:
            return None
        target = free_stem(source, name) if name else None
        if target is None:
            return None
        self.thumb_done()
        versions, thumbs = versions_folder(source), list(thumb_moves(source, target))
        made = ebfile.sidecars(target)
        moves = [(source, target)] + [(item, made[key]) for key, item in ebfile.sidecars(source).items() if item.exists() and not item.is_symlink()]
        moves += [(source.with_suffix(extension), target.with_suffix(extension)) for extension in ebfile.EXTENSIONS if source.with_suffix(extension).is_file()]
        done = []
        with self.save_lock, record.LOCK:
            try:
                for old, new in moves:
                    if new.exists() or new.is_symlink():
                        raise FileExistsError(str(new))
                    os.rename(old, new)
                    done.append((old, new))
            except OSError:
                for old, new in reversed(done):
                    try:
                        os.rename(new, old)
                    except OSError:
                        pass
                return None
            self.follow({str(source): str(target)})
            if self.path is not None and same_file(self.path, source):
                self.path = target
        if versions.is_dir() and not versions_folder(target).exists():
            fileops.brought(versions, versions_folder(target))
        for old_thumb, new_thumb in thumbs:
            try:
                old_thumb.replace(new_thumb)
            except OSError:
                pass
        shift_paths({str(source): str(target)})
        anchor.move(source, target)
        self.retitled = getattr(self, "retitled", []) + [[str(source), str(target)]]
        return target

    def follow(self, moved):
        for old, new in moved.items():
            spot = saving.key(old)
            self.moves = ([item for item in self.moves if item[0] != spot] + [(spot, str(old), str(new))])[-200:]
            for place in [place for place in self.books if self.under(place, saving.key(old))]:
                self.books[saving.key(new) + place[len(saving.key(old)) :]] = self.books.pop(place)
            DRAWN.forget(old)
        for item in UNSAVED.all():
            target = self.settled(item["path"])
            if str(target) != item["path"]:
                try:
                    UNSAVED.move(item["path"], target)
                except OSError:
                    pass

    def unbook(self, path):
        self.moves = [item for item in self.moves if not self.under(saving.key(item[2]), saving.key(path))]
        for place in [place for place in self.books if self.under(place, saving.key(path))]:
            self.books.pop(place)
        DRAWN.forget(path)

    def under(self, place, folder):
        return place == folder or place.startswith(folder + os.sep)

    def settled(self, raw):
        path = Path(str(raw))
        if path.exists():
            return path
        for place, old, new in self.moves:
            if self.under(saving.key(path), place):
                path = Path(new + str(path)[len(old) :])
        return path

    def owner(self, raw):
        if not raw:
            return self.path
        path = self.settled(raw)
        if self.path is not None and same_file(path, self.path):
            return self.path
        if saving.key(path.resolve()) in self.books or (path.suffix.lower() == ".txt" and path.is_file()):
            return path.resolve()
        return None

    def claim(self, raw):
        path = self.owner(raw)
        if path is not None and path.is_file() and (self.path is None or not same_file(path, self.path)):
            with self.save_lock:
                self.path = path

    def book(self, path):
        return self.books.setdefault(saving.key(path), Book())

    def backup_folder(self, path=None):
        folder = versions_folder(path or self.path)
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def backup(self, source, path=None, force=False):
        keep = getattr(self, "keep", history.FOREVER)
        path = path or self.path
        if path is None or not source.strip() or keep <= 0:
            return False
        try:
            with self.history_lock:
                history.snapshot(self.backup_folder(path), source, keep, force=force)
        except (OSError, ValueError):
            return False
        return True

    def keep_aside(self, path, text, page, error):
        book, held = self.book(path), UNSAVED.get(path)
        if held and book.failed is None:
            self.backup(held["text"], path, force=True)
        try:
            if not held or held["text"] != text:
                UNSAVED.put(path, text)
            book.failed = page
        except OSError:
            pass
        self.backup(text, path)
        raise ValueError(saving.reason(error, path)) from error

    def put(self, text, path, page=""):
        book = self.book(path)
        try:
            write_essay(path, text)
        except OSError as error:
            self.keep_aside(path, text, page, error)
        return book.wrote(text, page)

    def landed(self, path, page):
        book = self.book(path)
        if book.failed == page:
            UNSAVED.drop(path)
            book.failed = None

    def name_version(self, name, label, current):
        with self.history_lock:
            if name:
                history.rename(self.backup_folder(), name, label)
            else:
                history.name_current(self.backup_folder(), current, label, getattr(self, "keep", history.FOREVER))
        return self.versions()

    def restore_version(self, name, current, page=""):
        with self.history_lock:
            text = history.restore(self.backup_folder(), name, current, getattr(self, "keep", history.FOREVER))
        with self.save_lock:
            mark = self.put(text, self.path, page)
        return {"source": text, "rev": mark}

    def copy_version(self, name):
        text = self.read_version(name)
        when = time.localtime(Path(self.backup_folder(), Path(name).name).stat().st_mtime)
        stem = re.sub(r" \(\d+ \w+ \d{4} \d+\.\d+\)$", "", self.path.stem)
        label = f"{stem} ({time.strftime('%d %b %Y %H.%M', when).lstrip('0')})"
        target = self.path.with_name(f"{label}.txt")
        number = 2
        while target.exists():
            target = self.path.with_name(f"{label} {number}.txt")
            number += 1
        write_essay(target, text)
        fresh_versions(target)
        self.open(target)

    def copy_file(self, path):
        source = Path(path)
        if str(source) not in self.everything(True) or source.suffix.lower() != ".txt" or not source.is_file():
            raise ValueError("Only your own documents can be copied")
        number = 1
        stem = re.sub(r" copy( \d+)?$", "", source.stem)
        target = source.with_name(f"{stem} copy.txt")
        while target.exists():
            number += 1
            target = source.with_name(f"{stem} copy {number}.txt")
        shutil.copyfile(source, target)
        carry(source, target)
        fresh_versions(target)
        self.remember(target)
        return str(target)

    def copy(self):
        if self.path is None:
            return
        number = 1
        stem = re.sub(r" copy( \d+)?$", "", self.path.stem)
        target = self.path.with_name(f"{stem} copy.txt")
        while target.exists():
            number += 1
            target = self.path.with_name(f"{stem} copy {number}.txt")
        shutil.copyfile(self.path, target)
        carry(self.path, target)
        fresh_versions(target)
        self.open(target)

    def restore_copy(self, source, at):
        if self.path is None or not isinstance(source, str) or not source.strip():
            return None
        moment = time.strftime("%Y-%m-%d %H.%M", time.localtime(max(0, at) / 1000))
        stem = re.sub(r" restored \d{4}-\d\d-\d\d \d\d\.\d\d( \d+)?$", "", self.path.stem)
        target, number = self.path.with_name(f"{stem} restored {moment}.txt"), 2
        while target.exists():
            target, number = self.path.with_name(f"{stem} restored {moment} {number}.txt"), number + 1
        saving.write(target, source)
        fresh_versions(target)
        self.open(target)
        return target

    def look(self, owner, page="", base=None, claim=False):
        path = self.owner(owner)
        if path is None:
            return {"changed": False}
        if claim:
            self.claim(path)
        try:
            disk = saving.read(path)
        except OSError:
            disk = None
        moved = bool(owner) and disk is not None and not same_file(owner, path)
        return {"changed": moved or (disk is not None and not self.book(path).knows(saving.rev(disk), page, base))}

    def save(self, source, leaving=False, stamp=0, owner=None, page="", base=None, patch=None):
        with self.save_lock:
            path = self.owner(owner)
            if path is None:
                return {"ok": False, "stale": True}
            book, stamp = self.book(path), numeric(stamp)
            last = book.stamps.get(page, 0)
            if stamp and stamp < last and (page or stamp > last - 60000):
                return {"ok": True, "late": True}
            if patch is not None:
                source = saving.patched(book.texts.get(base, ""), patch) if base in book.texts else None
                if source is None:
                    raise ValueError("Could not save the last change")
            source = saving.sound(source)
            try:
                disk = saving.read(path)
            except OSError as error:
                self.keep_aside(path, source, page, error)
            same = disk is not None and saving.same(disk) == saving.same(source)
            if disk is not None and not same and not book.knows(saving.rev(disk), page, base):
                if not leaving:
                    return {"ok": False, "conflict": True}
                return {"ok": True, "copy": self.keep_copy(path, source, "this computer", page).stem}
            mark = book.note(source, page) if same else self.put(source, path, page)
            self.landed(path, page)
            if stamp:
                book.stamps[page] = stamp
        if not same:
            self.wrote_at = time.time()
        self.backup(source, path)
        return {"ok": True, "rev": mark}

    def keep_copy(self, path, text, label, page=""):
        number = 1
        while True:
            target = path.with_name(f"{path.stem} ({label}{f' {number}' if number > 1 else ''}).txt")
            try:
                there = saving.read(target)
                if there is not None and saving.same(there) == saving.same(text):
                    return target
                if there is None:
                    write_essay(target, text)
                    return target
            except OSError as error:
                self.keep_aside(path, text, page, error)
            number += 1

    def resolve(self, mode, source, owner=None, page=""):
        source = saving.sound(source)
        with self.save_lock:
            path = self.owner(owner)
            if path is None:
                raise ValueError("The folder is not there any more")
            try:
                disk = saving.read(path)
            except OSError as error:
                self.keep_aside(path, source, page, error)
            if disk is not None and mode == "theirs":
                if not self.backup(source, path, force=True):
                    self.keep_copy(path, source, "this computer", page)
                return {"ok": True, "source": disk, "rev": self.book(path).note(disk, page)}
            copy = None if disk is None else self.keep_copy(path, disk, "other version", page)
            mark = self.put(source, path, page)
            self.landed(path, page)
        self.backup(source, path)
        return {"ok": True, "rev": mark, **({"copy": copy.stem} if copy else {})}

    def fresh(self, stem, text, came=None):
        ESSAYS.mkdir(parents=True, exist_ok=True)
        gone = came is not None and not came.exists()
        path, number = ESSAYS / f"{stem}.txt", 2
        while path.exists():
            path, number = ESSAYS / f"{stem} {number}.txt", number + 1
        try:
            write_essay(path, text)
        except OSError as error:
            raise ValueError(saving.reason(error, path)) from error
        if not gone or saving.key(came) != saving.key(path):
            fresh_versions(path)
        if gone:
            fileops.move_versions(sys.modules[__name__], came, path)
        return path

    def save_copy(self, source, owner):
        path = self.settled(owner or self.path)
        made = self.fresh(f"{path.stem} copy", saving.sound(source))
        UNSAVED.drop(path)
        self.open(made)

    def arrive(self, path):
        try:
            data = saving.take(path)
        except OSError as error:
            raise ValueError(saving.reason(error, path)) from error
        if data is None:
            raise FileNotFoundError(f"File not found: {path}")
        text, spare = saving.decode(data), saving.beside(path)
        if saving.noise(data, text):
            raise ValueError("This file is not a document Manicule can open")
        try:
            if spare.is_file() and time.time() - spare.stat().st_mtime > 5:
                left = saving.decode(saving.take(spare) or b"")
                if not saving.blank(left) and "\0" not in left and not saving.same(text).startswith(saving.same(left)):
                    UNSAVED.suggest(path, left, spare.stat().st_mtime * 1000)
                spare.unlink()
            if saving.blank(text):
                last = history.latest(versions_folder(path))
                if last:
                    UNSAVED.suggest(path, *last)
            elif not saving.modern(data):
                keep_original(path, data)
                if saving.sure(data):
                    write_essay(path, text)
                else:
                    self.notice = "This file uses an old text format. The original is kept"
        except OSError:
            pass
        return text

    def offer(self, path, text):
        held = UNSAVED.get(path)
        if not held:
            return None
        if saving.same(held["text"]) == saving.same(text):
            UNSAVED.drop(path)
            return None
        newer = not saving.blank(text) and path.stat().st_mtime * 1000 > held["at"] + 1000
        return {"source": held["text"], "at": held["at"], "newer": newer}

    def offers(self):
        out = []
        for held in UNSAVED.all():
            path = Path(held["path"])
            try:
                text = saving.read(path)
                if text is not None and not self.offer(path, text):
                    continue
            except OSError:
                text = ""
            out.append({"path": held["path"], "name": essay_title(path) or path.stem, "at": held["at"], "gone": text is None})
        return out

    def answer(self, body):
        path = self.settled(body.get("path") or "")
        if path.suffix.lower() != ".txt":
            return {"ok": False}
        held = UNSAVED.get(path)
        if isinstance(body.get("source"), str):
            text = saving.sound(body["source"])
            try:
                disk = saving.read(path)
            except OSError:
                disk = None
            known = saving.blank(text) or (disk is not None and saving.same(disk) == saving.same(text)) or history.holds(versions_folder(path), text)
            if not known:
                if held and saving.same(held["text"]) != saving.same(text):
                    self.backup(held["text"], path, force=True)
                UNSAVED.suggest(path, text, numeric(body.get("at")) or time.time() * 1000)
            return {"ok": True}
        if body.get("restore"):
            if not held:
                return {"error": "Nothing to restore"}
            self.open(self.fresh(path.stem, held["text"], path))
            UNSAVED.drop(path)
            return self.snapshot()
        if held and path.is_file() and not history.holds(versions_folder(path), held["text"]):
            self.backup(held["text"], path, force=True)
            self.backup(saving.read(path) or "", path, force=True)
        UNSAVED.drop(path, held["text"] if held else None)
        return {"ok": True}

    def versions(self):
        if self.path is None:
            return []
        with self.history_lock:
            return history.listing(self.backup_folder())

    def read_version(self, name):
        return history.read(self.backup_folder(), name)

    def version_pages(self, name, dpi=PNG_DPI):
        import hashlib

        if self.path is None:
            return {"error": "No document is open"}
        path, source, wrong = self.path, self.read_version(name), {}

        def make(output):
            try:
                built = build.studio_build(path, source, output)
            except SystemExit as error:
                wrong["error"] = str(error)
                return None
            return {"regions": {str(k): v for k, v in built["regions"].items()}, "ranges": built["ranges"]} if "pdf" in built else None

        key = hashlib.sha1(f"{path}|{source}".encode("utf-8")).hexdigest()
        pages, result = self.beside(key, max(96, min(300, int(numeric(dpi) or PNG_DPI))), make)
        if not pages:
            return {"error": wrong.get("error", "This version could not be drawn")}
        return {**result, "pages": pages, "source": source}

    def remember(self, path):
        hidden = self.hidden()
        if str(path) in hidden:
            write_json(HIDDEN, sorted(hidden - {str(path)}))
        items = [str(path)] + [item for item in self.stored() if item != str(path) and Path(item).is_file()]
        write_json(RECENT, items[:8])

    def from_word(self, source):
        from lib.docx_import import import_docx

        ESSAYS.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r"[^\w -]+", "", source.stem).strip() or "Document"
        folder = ESSAYS / stem
        number = 2
        while folder.exists():
            folder = ESSAYS / f"{stem} {number}"
            number += 1
        try:
            target, warnings = import_docx(source, folder)
        except Exception as error:
            shutil.rmtree(folder, ignore_errors=True)
            locked = "EncryptedPackage".encode("utf-16-le") in Path(source).read_bytes()
            raise ValueError("This Word file has a password, so it could not be opened" if locked else "This Word file could not be read") from error
        fresh_versions(target)
        told = "; ".join(warnings)
        self.notice = f"Imported from Word. {told[:1].upper()}{told[1:]}" if told else "Imported from Word"
        return target

    def extract(self, pdf):
        import pymupdf

        try:
            return self.unpack_pdf(pdf)
        except (pymupdf.FileDataError, pymupdf.EmptyFileError, zipfile.BadZipFile) as error:
            raise ValueError("This PDF is damaged and could not be opened") from error

    def unpack_pdf(self, pdf):
        import io

        import pymupdf

        saved = load_links()
        for essay, linked in saved["links"].items():
            if linked and Path(linked).resolve() == pdf.resolve() and Path(essay).is_file():
                return Path(essay)

        with pymupdf.open("pdf", pdf.read_bytes()) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF has a password, so it could not be opened")
            if "essay-project.zip" not in doc.embfile_names():
                raise ValueError("Only PDFs made by Manicule can be opened")
            data = doc.embfile_get("essay-project.zip")
        ESSAYS.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r"[^\w -]+", "", pdf.stem).strip() or "Document"
        folder = ESSAYS / stem
        number = 2
        while folder.exists():
            folder = ESSAYS / f"{stem} {number}"
            number += 1
        folder.mkdir()
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as bundle:
                for member in bundle.namelist():
                    target = (folder / member).resolve()
                    if folder.resolve() not in target.parents:
                        raise ValueError("The project inside this PDF is not safe to open")
                bundle.extractall(folder)
            build.restore_shared(folder, pdf)
            texts = sorted(folder.glob("*.txt"))
            if not texts:
                raise ValueError("No document was found inside this PDF")
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        fresh_versions(texts[0].resolve())
        saved["links"][str(texts[0].resolve())] = str(pdf.resolve())
        save_links(saved)
        return texts[0]

    def open(self, path, keep=True):
        path = browse.settled(self.settled(path))
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")
        if path.suffix.lower() == ".pdf":
            path = self.extract(path)
        elif path.suffix.lower() in WORD_FILES:
            path = self.from_word(path)
        elif ebfile.is_bundle(path):
            path = open_bundle(path)[0]
        elif path.suffix.lower() in OTHER_FILES:
            raise ValueError("Save this as a Word document (.docx) first, then open it")
        if cloudsync.away(path):
            cloudsync.fetch(path, (storage.cloud_of(path) or {}).get("name"))
        aside = [str(item) for item in ebfile.sidecars(path).values() if cloudsync.away(item) or item.is_dir()]
        if aside:
            threading.Thread(target=cloudsync.gather, args=(aside,), daemon=True).start()
        try:
            conflicts.settle_record(path)
        except (OSError, ValueError):
            pass
        with self.save_lock:
            text = self.arrive(path)
            if self.path is not None and not same_file(self.path, path):
                self.retitle(self.path)
            path = self.retitle(path) or path
            self.path = path
            self.openings += 1
            self.book(path).seen[""] = []
            self.book(path).note(text)
            if keep:
                self.remember(path)
        self.opened_here.path = path
        self.backup(text, path, force=True)

    def import_file(self, name, data):
        ESSAYS.mkdir(parents=True, exist_ok=True)
        clean = re.sub(r"[^\w. -]+", "", Path(name).name).strip() or "Document.txt"
        if Path(clean).suffix.lower() not in {".txt", ".pdf", *WORD_FILES, *OTHER_FILES, *ebfile.EXTENSIONS}:
            raise ValueError("Choose a .txt, .manicule, .docx or Manicule PDF")
        if Path(clean).suffix.lower() in {*WORD_FILES, *OTHER_FILES} or ebfile.is_bundle(clean):
            with tempfile.TemporaryDirectory() as folder:
                source = Path(folder) / clean
                source.write_bytes(base64.b64decode(data))
                self.open(source)
            return
        target = ESSAYS / clean
        number = 2
        while target.exists():
            target = ESSAYS / f"{Path(clean).stem} {number}{Path(clean).suffix}"
            number += 1
        target.write_bytes(base64.b64decode(data))
        try:
            self.open(target)
        except BaseException:
            target.unlink(missing_ok=True)
            raise

    def create(self, template=None):
        names = {ident: name for ident, name, *_ in STARTERS}
        own = OWN_TEMPLATES / f"{template[5:]}.txt" if template and template.startswith("mine:") else None
        if template and template not in names and not (own and own.is_file()):
            raise ValueError(f"Unknown template: {template}")
        ESSAYS.mkdir(parents=True, exist_ok=True)
        stem = own.stem if own else names.get(template, "Untitled document")
        if own:
            text = own.read_text(encoding="utf-8")
        else:
            text = (STARTER_DIR / f"{template}.txt").read_text(encoding="utf-8") if template else STARTER
        path = ESSAYS / f"{stem}.txt"
        number = 2
        while path.exists():
            path = ESSAYS / f"{stem} {number}.txt"
            number += 1
        write_essay(path, text)
        fresh_versions(path)
        self.open(path)

    def snapshot(self):
        moved, self.retitled = getattr(self, "retitled", []), []
        path = getattr(self.opened_here, "path", None) or self.path
        try:
            source = None if path is None else saving.read(path)
        except OSError:
            source = None
        if source is None:
            recent, offers = self.recent(), self.offers()
            warm_soon()
            return {"open": False, "recent": recent, "details": details(recent), **({"retitled": moved} if moved else {}), **({"unsaved": offers} if offers else {})}
        notice, self.notice = getattr(self, "notice", None), None
        offer = self.offer(path, source)
        cdp.warm()
        return {
            **({"unsaved": offer} if offer else {}),
            "rev": saving.rev(source),
            **({"retitled": moved} if moved else {}),
            "open": True,
            "sample": TRYOUT.resolve() in path.resolve().parents,
            "notice": notice,
            "path": str(path),
            "name": path.name,
            "source": source,
            "recent": self.recent(),
            "pdf": load_links()["links"].get(str(path), ""),
        }

    def png(self, pixmap):
        try:
            from PIL import Image
        except ImportError:
            return pixmap.tobytes("png")
        made = io.BytesIO()
        Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples).save(made, "PNG", compress_level=1)
        return made.getvalue()

    def picture(self, name):
        try:
            return self.drawings.picture(Path(str(name)).name, self.png)
        except (OSError, RuntimeError, ValueError):
            traceback.print_exc()
            return None

    def sheets_of(self, output):
        import pymupdf

        with pymupdf.open(output) as doc:
            return [build.page_key(sheet) for sheet in doc], [(sheet.rect.width, sheet.rect.height, page_label(sheet)) for sheet in doc]

    def register(self, number, owner, output, dpi, page=None, before=0):
        keys, sheets = self.sheets_of(output)
        return keys, sheets, self.drawings.add(number, owner, keys, sheets, dpi, page, before)

    def sharpen(self, dpi, number):
        dpi = max(96, min(300, int(numeric(dpi) or PNG_DPI)))
        return {"pages": self.drawings.pages(int(numeric(number)), dpi), "dpi": dpi, "drawing": number}

    def beside(self, key, dpi, make):
        number, kept = self.asides.get(key, (0, None))
        pages = self.drawings.pages(number, dpi)
        if pages:
            return pages, kept
        number, output = self.drawings.place()
        try:
            kept = make(output)
            if not output.is_file():
                return [], kept
            pages = self.register(number, None, output, dpi)[2]
            self.asides = dict([*self.asides.items(), (key, (number, kept))][-12:])
            return pages, kept
        finally:
            self.drawings.drop(number)

    @contextlib.contextmanager
    def front(self):
        with self.lock:
            self.working = True
            try:
                yield
            finally:
                self.working = False

    def busy(self):
        return self.working or time.time() - max(self.render_at, self.wrote_at) < QUIET

    def newer(self, path, source, page, stamp, openings):
        book = self.book(path)
        edited = page and book.stamps.get(page, 0) > stamp and book.seen.get(page, [""])[-1] != saving.rev(source)
        return edited or (self.openings != openings and self.path is not None and not same_file(path, self.path))

    def render(self, source, have="", dpi=PNG_DPI, stamp=0, owner=None, page="", base=None, shown=0):
        self.render_at = time.time()
        source, stamp = saving.sound(source), numeric(stamp)
        with self.front():
            with self.save_lock:
                path, openings = self.path, self.openings
            if path is None or (owner and not same_file(self.settled(owner), path)):
                return {"stale": True}
            try:
                saved = self.save(source, stamp=stamp, owner=str(path), page=page, base=base)
            except ValueError as error:
                saved = {"unsaved": str(error)}

            def go_on():
                if stamp and self.newer(path, source, page, stamp, openings):
                    raise build.Dropped

            for attempt in range(2):
                try:
                    result = self.draw(path, source, have, dpi, page, int(numeric(shown)), go_on)
                    if not result.pop("moved", False):
                        break
                except build.Dropped:
                    result = {"dropped": True}
                    break
                except SystemExit as error:
                    result = {"fatal": str(error)}
                    break
                except Exception as error:
                    traceback.print_exc()
                    result = {"fatal": plain_error(error), "internal": True}
                    self.mend()
            return {**result, **{key: value for key, value in saved.items() if key in {"conflict", "unsaved", "rev"}}}

    def dress(self, result, pages, dpi):
        for page, note in zip(pages, result.pop("notes", None) or []):
            if note is not None:
                page["notes"] = round(note, 2)
        for number, serial, top, bottom in result.pop("footnotes", None) or []:
            if 0 <= number < len(pages):
                pages[number].setdefault("footnotes", []).append([serial, top, bottom])
        fonts = re.sub(
            r'url\("file:///([^"]+)"\)',
            lambda match: f'url("/fontfile/{quote(unquote(match.group(1)))}")',
            result.pop("fontCss", ""),
        )
        result.update(dpi=dpi, pages=pages, fontStamp=drawn.mark_of(fonts), regions={str(key): value for key, value in result["regions"].items()})
        result.pop("pdf")
        result.pop("sizes", None)
        return {**result, "fontCss": fonts}

    def draw(self, path, source, have, dpi, page="", shown=0, go_on=lambda: None):
        number, output = self.drawings.place()
        try:
            return self.drawn(number, output, path, source, have, dpi, page, shown, go_on)
        finally:
            self.drawings.drop(number)

    def drawn(self, number, output, path, source, have, dpi, page, shown, go_on):
        made = made_with()
        result = build.studio_build(path, source, output, go_on)
        uses = result.pop("uses", None)
        if result.get("title") is not None:
            result["title"] = display_title(source, str(result["title"]))
        if "pdf" in result:
            dpi = max(96, min(300, int(numeric(dpi) or PNG_DPI)))
            keys, sheets, pages = self.register(number, path, output, dpi, page, shown)
            self.make_thumb(output, path)
            result["drawing"] = number
            whole = self.dress(result, pages, dpi)
            moved = uses is not None and not build.unmoved(uses)
            if uses is not None and not moved and made is not None and made == made_with():
                DRAWN.later(path, source, whole, keys, sheets, dpi, output, made, uses)
            result = {**(result if whole["fontStamp"] == have else whole), "moved": moved}
        return result

    def catch_up(self, path, source, page):
        ahead = self.ahead
        if not ahead or ahead["source"] != source or not same_file(ahead["path"], path):
            return
        ahead["wanted"] = True
        seen = self.book(path).seen.get(page)
        while not ahead["done"].wait(0.1) and self.path is not None and same_file(self.path, path) and self.book(path).seen.get(page) == seen:
            pass
        ahead["wanted"] = False

    def redrawn(self, source, path=None, page=""):
        path, source = self.owner(path), saving.sound(source)
        if path:
            self.catch_up(path, source, page)
        found = DRAWN.find(path, source, made_with()) if path else None
        if not found:
            return {}
        result, same = found["result"], found["same"]
        number, output = self.drawings.place()
        try:
            with self.drawings.lock:
                drawn.lend(found["pdf"], output)
                for key in found["keys"]:
                    name = drawings.picture_name(key, found["dpi"])
                    if drawn.whole(found["home"] / name) and not (self.work / name).is_file():
                        drawn.lend(found["home"] / name, self.work / name)
                pages = self.drawings.add(number, path, found["keys"], found["sheets"], found["dpi"], page)
        except OSError:
            return {}
        finally:
            self.drawings.drop(number)
        for sheet, made in zip(result["pages"], pages):
            sheet["url"] = made["url"]
        result["drawing"] = number
        if not thumb_url(path):
            self.make_thumb(output, path)
        return {**result, "same": same}

    def peek_page(self, page, number=0):
        import pymupdf

        path = self.path
        mine = lambda owner: owner is not None and same_file(self.settled(owner), path)
        data = self.drawings.print_of(int(numeric(number)) or self.drawings.last_of(path), mine) if path else None
        if data is None:
            return {"url": ""}
        target = THUMBS / thumb_name(path, "-at")
        try:
            THUMBS.mkdir(parents=True, exist_ok=True)
            with pymupdf.open("pdf", data) as doc:
                if not 0 <= page < len(doc):
                    return {"url": ""}
                zoom = thumb_zoom(doc[page].rect)
                pixmap = doc[page].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
            target = save_thumb(pixmap, target, thumb_turn(target), PEEK_METHOD)
            if target is None:
                return {"url": ""}
        except Exception:
            return {"url": ""}
        return {"url": f"/thumb/{target.name}?t={int(target.stat().st_mtime * 1000)}"}

    def make_thumb(self, pdf, path=None):
        import pymupdf

        try:
            THUMBS.mkdir(parents=True, exist_ok=True)
            target = THUMBS / thumb_name(self.settled(path or self.path))
            with pymupdf.open(pdf) as doc:
                key = (str(target), build.page_key(doc[0]))
                if key == getattr(self, "thumb_key", None) and target.is_file():
                    return
                zoom = thumb_zoom(doc[0].rect)
                pixmap = doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
            self.thumb_key = key
            self.thumb_jobs = [job for job in getattr(self, "thumb_jobs", []) if not job.done()] + [self.pool.submit(save_thumb, pixmap, target, thumb_turn(target))]
        except Exception:
            pass

    def first_page(self, item):
        path = Path(item)
        if path.suffix.lower() != ".txt" or item not in self.everything(True) or not path.is_file():
            return {}
        if thumb_url(path):
            return {"thumb": thumb_url(path)}
        if cloudsync.away(path):
            return {}
        with FIRST_PAGES:
            if thumb_url(path):
                return {"thumb": thumb_url(path)}
            patience = time.time() + 15
            while self.busy():
                if time.time() > patience:
                    return {"later": True}
                time.sleep(0.2)
            text = saving.read(path)
            if text is None:
                return {}
            openings, source = self.openings, saving.sound(text)
            path = browse.settled(self.settled(path))
            kept = DRAWN.find(path, source, made_with())
            if kept and kept["same"]:
                return self.first_picture(path, kept["pdf"])
            ahead = self.ahead = {"path": path, "source": source, "wanted": False, "done": threading.Event()}

            def go_on():
                moved = self.openings != openings and self.path is not None and not same_file(self.path, path)
                if not ahead["wanted"] and (self.busy() or moved):
                    raise build.Dropped

            folder = Path(tempfile.mkdtemp(prefix="first-", dir=self.work))
            try:
                output = folder / "first.pdf"
                stamp, made = path.stat().st_mtime_ns, made_with()
                result = build.studio_build(path, source, output, go_on)
                if "pdf" not in result or not output.is_file() or not path.is_file() or path.stat().st_mtime_ns != stamp:
                    return {}
                shown = self.first_picture(path, output)
                self.shelve(path, source, result, output, made)
                return shown
            except build.Dropped:
                return {"later": True}
            except (Exception, SystemExit):
                return {}
            finally:
                self.ahead = None
                ahead["done"].set()
                shutil.rmtree(folder, ignore_errors=True)

    def first_picture(self, path, pdf):
        import pymupdf

        with pymupdf.open(pdf) as doc:
            pages = len(doc)
            zoom = thumb_zoom(doc[0].rect)
            pixmap = doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        THUMBS.mkdir(parents=True, exist_ok=True)
        target = THUMBS / thumb_name(path)
        save_thumb(pixmap, target, thumb_turn(target))
        return {"thumb": thumb_url(path), "pages": pages}

    def shelve(self, path, source, result, pdf, made):
        uses = result.pop("uses", None)
        if uses is None or not build.unmoved(uses) or made is None or made != made_with():
            return
        keys, sheets = self.sheets_of(pdf)
        if result.get("title") is not None:
            result["title"] = display_title(source, str(result["title"]))
        whole = self.dress(result, [{"url": "", "w": w, "h": h, "label": label} for w, h, label in sheets], PNG_DPI)
        DRAWN.now(path, source, whole, keys, sheets, PNG_DPI, pdf, made, uses, path.stat().st_mtime)

    def thumb_done(self):
        for job in getattr(self, "thumb_jobs", []):
            try:
                job.result(timeout=5)
            except Exception:
                pass

    def not_ready(self, error):
        found = re.search(r"(\d+) error", str(error))
        if not found:
            return {"error": str(error)}
        count = int(found.group(1))
        return {"error": f"Fix {'this problem' if count == 1 else f'these {count} problems'} first", "problems": count}

    def export_job(self, name):
        home = self.work / "export"
        home.mkdir(exist_ok=True)
        for old in home.iterdir():
            try:
                if time.time() - old.stat().st_mtime > EXPORT_LIFE:
                    shutil.rmtree(old, ignore_errors=True)
            except OSError:
                continue
        job = uuid.uuid4().hex
        (home / job).mkdir()
        return job, home / job / name

    def exported(self, job, name):
        return self.work / "export" / (re.sub(r"[^0-9a-f]", "", str(job or "")) or "none") / Path(str(name)).name

    def export(self, pages=None, owner=None):
        essay = self.owner(owner)
        if essay is None:
            return {"error": "The document is not there any more"}
        with self.front():
            job, target = self.export_job(f"{essay.stem}.pdf")
            try:
                build.build(essay, target)
            except SystemExit as error:
                return self.not_ready(error)
            except Exception as error:
                traceback.print_exc()
                return {"error": plain_error(error)}
            if target.is_file() and pages:
                picked = export_pages(target, pages)
                if isinstance(picked, str):
                    return {"error": picked}
        if not target.is_file():
            return {"error": "No PDF was made. Try again"}
        return {"name": target.name, "job": job, "essay": str(essay)}

    def export_docx(self, comments=True, owner=None):
        from lib import docx_export

        essay = self.owner(owner)
        if essay is None:
            return {"error": "The document is not there any more"}
        with self.front():
            job, target = self.export_job(f"{essay.stem}.docx")
            try:
                docx_export.export(essay, target, comments=comments)
            except (SystemExit, ValueError) as error:
                return self.not_ready(error)
            except Exception as error:
                traceback.print_exc()
                return {"error": plain_error(error)}
        if not target.is_file():
            return {"error": "No Word document was made. Try again"}
        return {"name": target.name, "job": job, "essay": str(essay)}

    def place_export(self, source, target):
        partial = target.with_name(f".{target.name}.saving")
        copied = False
        try:
            with self.lock:
                shutil.copyfile(source, partial)
            copied = True
            os.replace(partial, target)
        except OSError as error:
            if not source.is_file():
                return "Export it again first"
            if not target.parent.is_dir():
                return "Choose a folder that exists"
            if error.errno == errno.ENOSPC or getattr(error, "winerror", None) in (39, 112):
                return f"There is no room on this disk for {target.name}"
            if copied and target.is_file():
                return f"{target.name} is open in another app. Close it there, then try again"
            return "Nothing can be saved in this folder. Choose another one"
        finally:
            try:
                partial.unlink(missing_ok=True)
            except OSError:
                pass
        return ""

    def upload(self, name, data):
        folder = self.path.parent / "assets"
        folder.mkdir(exist_ok=True)
        stem = re.sub(r"[^\w.-]+", "-", Path(name).stem).strip("-") or "file"
        suffix, raw = Path(name).suffix.lower(), base64.b64decode(data)
        if suffix in {".tif", ".tiff"}:
            suffix, raw = ".png", scan_as_png(raw)
        target = folder / f"{stem}{suffix}"
        number = 2
        while target.exists():
            target = folder / f"{stem}-{number}{suffix}"
            number += 1
        target.write_bytes(raw)
        return target.relative_to(self.path.parent).as_posix()

    def upload_url(self, url):
        from urllib.request import Request, url2pathname, urlopen

        kinds = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp", "image/svg+xml": ".svg", "image/bmp": ".bmp", "image/tiff": ".tif"}
        parsed = urlparse(str(url or ""))
        name = Path(unquote(parsed.path)).name or "image"
        if parsed.scheme == "file":
            source = Path(url2pathname(unquote(parsed.path)))
            if source.suffix.lower() not in set(kinds.values()) | {".jpeg", ".tiff"} or not source.is_file() or source.stat().st_size > 30_000_000:
                raise ValueError("Not an image")
            return self.upload(source.name, base64.b64encode(source.read_bytes()).decode("ascii"))
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Not an image link")
        request = Request(url, headers={"User-Agent": "Mozilla/5.0 Manicule", "Accept": "image/*"})
        with urlopen(request, timeout=12) as response:
            kind = response.headers.get_content_type()
            data = response.read(30_000_001)
        if kind not in kinds or len(data) > 30_000_000:
            raise ValueError("Not an image")
        stem = Path(name).stem or "image"
        return self.upload(f"{stem}{kinds[kind]}", base64.b64encode(data).decode("ascii"))


STATE = State()
BACKUP = backup.Backup(sys.modules[__name__])
SPELL_LANGS = {"fr", "es", "de", "nl"}


def dictionary(lang, part):
    from urllib.request import Request, urlopen

    folder = DATA / "dictionaries"
    target = folder / f"{lang}.{part}"
    if target.is_file() and target.stat().st_size:
        return target.read_bytes()
    request = Request(f"https://cdn.jsdelivr.net/npm/dictionary-{lang}@latest/index.{part}", headers={"User-Agent": "Manicule"})
    with urlopen(request, timeout=20) as response:
        data = response.read(12_000_000)
    folder.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(f".{part}.part")
    partial.write_bytes(data)
    partial.replace(target)
    return data


SPELL_PACKING = {}
SPELL_PACK_LOCK = threading.Lock()


def spell_pack(lang):
    folder = DATA / "dictionaries"
    target = folder / f"{lang}.words"
    packer = STUDIO / "vendor" / "spell-pack.cjs"
    if target.is_file() and target.stat().st_size and target.stat().st_mtime >= packer.stat().st_mtime:
        return target.read_bytes()
    with SPELL_PACK_LOCK:
        lock = SPELL_PACKING.setdefault(lang, threading.Lock())
    with lock:
        if target.is_file() and target.stat().st_size and target.stat().st_mtime >= packer.stat().st_mtime:
            return target.read_bytes()
        dictionary(lang, "aff")
        dictionary(lang, "dic")
        node = shutil.which("node")
        if not node:
            raise OSError("Node.js is missing")
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        done = subprocess.run(
            [node, "--max-old-space-size=3000", str(packer), str(folder / f"{lang}.aff"), str(folder / f"{lang}.dic"), str(target)],
            capture_output=True,
            timeout=300,
            **flags,
        )
        if done.returncode or not target.is_file():
            raise OSError(done.stderr.decode("utf-8", "replace")[-400:] or "Could not prepare the dictionary")
        return target.read_bytes()


def engine_words(text):
    return build.words_of(STATE.path or (ESSAYS / "Essay.txt"), text)


def opening_words(text, path):
    path, source = STATE.owner(path), saving.sound(text)
    kept = DRAWN.find(path, source, made_with())
    return kept["result"]["words"] if kept and kept["same"] else build.words_of(path, source, True)


history.COUNTER = engine_words


REGIONS = [
    "africa", "europe", "asia", "middle east", "north america", "south america", "oceania", "north africa",
    "east africa", "west africa", "southeast asia", "south asia", "scandinavia",
]
SHORT = {
    "United States of America": "United States", "Dem. Rep. Congo": "DR Congo", "Bosnia and Herz.": "Bosnia and Herzegovina",
    "Central African Rep.": "Central African Republic", "Dominican Rep.": "Dominican Republic", "Eq. Guinea": "Equatorial Guinea",
    "S. Sudan": "South Sudan", "W. Sahara": "Western Sahara", "eSwatini": "Eswatini", "Solomon Is.": "Solomon Islands",
}


def places():
    data = json.loads((ENGINE / "data" / "countries.json").read_text(encoding="utf-8"))
    named = {item["a2"]: SHORT.get(item["name"], item["name"]) for item in data if item["a2"] and item["a2"] != "IL"}
    cities = []
    for name, _, code, lat, lon, people, _ in json.loads((ENGINE / "data" / "cities.json").read_text(encoding="utf-8")):
        if people < 60000 and code not in {"PS", "IL"}:
            continue
        if code == "IL":
            code = "SY" if lat > 32.65 and lon > 35.62 else "PS"
        cities.append(f"{name}, {named[code]}" if code in named else name)
    return {"countries": sorted(set(named.values())), "regions": REGIONS, "cities": cities}


FONT_LISTS = {}


def font_lists():
    if not FONT_LISTS:
        from lib import fonts

        try:
            system = fonts.system_families()
        except Exception:
            system = []
        try:
            google = sorted(
                ([meta["family"], meta.get("category") or ""] for meta in fonts.catalogue().values() if meta.get("category") not in fonts.SKIP_CATEGORIES),
                key=lambda item: item[0].lower(),
            )
        except Exception:
            google = []
        FONT_LISTS.update(system=system, google=google)
    return FONT_LISTS


CLIENT_EVENTS = {"open", "close", "type", "paste", "cite"}
UNTITLED = re.compile(r"(?i)^untitled document(?: \d+)?$")
RESERVED = re.compile(r"(?i)^(?:con|prn|aux|nul|com\d|lpt\d)$")


def title_stem(text):
    head = text.replace("\r\n", "\n").partition("\n---")[0]
    found = re.search(r"^title[ \t]*:[ \t]*(\S.*?)[ \t]*$", head, re.M)
    title = plain(found.group(1), math="text") if found else ""
    clean = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "", title)).strip().rstrip(". ")[:80].strip()
    if not clean or UNTITLED.match(clean) or RESERVED.match(clean) or PLACEHOLDER_TITLE.search(clean):
        return ""
    return clean


def free_stem(source, name):
    for number in range(1, 1000):
        target = source.with_name(f"{name}.txt" if number == 1 else f"{name} {number}.txt")
        if same_file(target, source):
            return None
        taken = [target, *ebfile.sidecars(target).values(), *(target.with_suffix(extension) for extension in ebfile.EXTENSIONS)]
        if not any(item.exists() or item.is_symlink() for item in taken) and not versions_folder(target).exists():
            return target
    return None


def versions_folder(path):
    import hashlib

    path = Path(path)
    key = hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:8]
    return BACKUPS / f"{re.sub(r'[^A-Za-z0-9 _-]+', '', path.stem)[:40]}-{key}"


def fresh_versions(path):
    folder = versions_folder(Path(path).resolve())
    if folder.is_dir():
        shutil.rmtree(folder, ignore_errors=True)


def carry(source, target, move=False):
    made = ebfile.sidecars(target)
    for name, item in ebfile.sidecars(source).items():
        if not item.exists() or item.is_symlink() or made[name].exists():
            continue
        try:
            made[name].parent.mkdir(parents=True, exist_ok=True)
            if move:
                shutil.move(str(item), made[name])
            elif item.is_dir():
                shutil.copytree(item, made[name])
            else:
                shutil.copyfile(item, made[name])
        except OSError:
            pass
    for item, target in conflicts.follow(source, target) if move else []:
        try:
            shutil.move(str(item), target)
        except OSError:
            pass


def evidence(route, body):
    if route == "/api/capture_url":
        return capture.page_meta(str(body.get("url") or ""))
    essay = Path(str(body.get("path") or STATE.path or ""))
    if essay.suffix.lower() != ".txt" or not essay.is_file():
        raise ValueError("Open a document first")
    if route == "/api/capture_clipboard":
        return capture.from_clipboard(essay)
    if route == "/api/capture_snapshot":
        return capture.page_copy(essay, str(body.get("url") or ""), str(body.get("ref") or ""))
    if route == "/api/source_view":
        return capture.source_view(essay, body.get("fields") or {}, bool(body.get("refresh")))
    if route == "/api/source_quote":
        return capture.source_quote(essay, body)
    if route == "/api/capture_pdf":
        pdf = Path(str(body.get("pdf") or ""))
        pdf = pdf if pdf.is_absolute() or not body.get("pdf") else essay.parent / pdf
        return capture.from_pdf(essay, pdf, body.get("page"), str(body.get("quote") or ""))
    if route == "/api/evidence":
        return {"items": capture.listing(essay)}
    if route == "/api/capture_web_snapshot":
        return capture.web_snapshot(essay, body.get("id"))
    if route == "/api/evidence_marks":
        return capture.evidence_marks(essay, body.get("id"), body.get("marks"))
    if route == "/api/annotate_load":
        return annotate.load(essay, body.get("src"))
    if route == "/api/annotate_save":
        return annotate.save(essay, body.get("src"), body.get("marks"), str(body.get("name") or ""))
    return capture.check(essay, body.get("id"), str(body.get("quote") or ""))


def open_bundle(path):
    checked = ebfile.verify(path)
    essay = ebfile.unpack(path, ESSAYS)
    ebfile.receive(path, essay, checked)
    fresh_versions(essay)
    return essay, checked


def pick_file():
    if sys.platform != "win32" and not os.environ.get("DISPLAY") and sys.platform != "darwin":
        return None
    script = (
        "import tkinter as tk\n"
        "from tkinter import filedialog\n"
        "root = tk.Tk()\n"
        "root.withdraw()\n"
        "root.attributes('-topmost', True)\n"
        "print(filedialog.askopenfilename(filetypes=[('Document, Word file or Manicule PDF', '*.txt *.manicule *.eb *.docx *.pdf'), ('All files', '*.*')]))\n"
    )
    done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    return done.stdout.strip()


@functools.lru_cache(512)
def folder_now(folder, minute):
    try:
        return str(Path(folder).resolve())
    except OSError:
        return folder


def thumb_name(path, at=""):
    import hashlib

    path = Path(path)
    try:
        path = path.resolve() if "~" in path.name or path.name in {"", ".."} or path.is_symlink() else Path(folder_now(str(path.parent), int(time.monotonic() // 60)), path.name)
    except OSError:
        pass
    return hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:16] + at + ".webp"


def thumb_file(path, at=""):
    name = THUMBS / thumb_name(path, at)
    for suffix in PICTURES:
        file = name.with_suffix(suffix)
        if file.is_file():
            return file
    return None


def thumb_files(path):
    for at in ("", "-at"):
        for suffix in PICTURES:
            file = THUMBS / Path(thumb_name(path, at)).with_suffix(suffix)
            if file.is_file():
                yield at, file


def thumb_moves(source, target):
    for at, old in thumb_files(source):
        yield old, THUMBS / Path(thumb_name(target, at)).with_suffix(old.suffix)


def thumb_names():
    try:
        return set(os.listdir(THUMBS))
    except OSError:
        return set()


def thumb_url(path, drawn=None):
    if drawn is not None and not any(Path(thumb_name(path)).with_suffix(suffix).name in drawn for suffix in PICTURES):
        return ""
    file = thumb_file(path)
    if file is None:
        return ""
    return f"/thumb/{file.name}?t={int(file.stat().st_mtime * 1000)}"


def thumb_zoom(rect):
    return min(4, max(THUMB_WIDTH / max(rect.width, 1), THUMB_WIDTH * 297 / 210 / max(rect.height, 1)))


def thumb_turn(target):
    with THUMB_LOCK:
        THUMB_TURNS[target] = THUMB_TURNS.get(target, 0) + 1
        return THUMB_TURNS[target]


def thumb_bytes(pixmap, method):
    try:
        from PIL import Image
    except ImportError:
        return pixmap.tobytes("png"), ".png"
    out = io.BytesIO()
    Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples).save(out, "WEBP", quality=THUMB_QUALITY, method=method)
    return out.getvalue(), ".webp"


def save_thumb(pixmap, target, turn, method=4):
    body, suffix = thumb_bytes(pixmap, method)
    part = target.with_name(f"{target.stem}-{os.getpid()}-{turn}.part")
    part.write_bytes(body)
    with THUMB_LOCK:
        try:
            if THUMB_TURNS.get(target) != turn:
                return None
            made = target.with_suffix(suffix)
            os.replace(part, made)
        finally:
            part.unlink(missing_ok=True)
        for other in PICTURES:
            if other != suffix:
                target.with_suffix(other).unlink(missing_ok=True)
    return made


def save_template(name, page=""):
    if STATE.path is None:
        return {"error": "Open a document first"}
    clean = re.sub(r'[\\/:*?"<>|]+', "", str(name or "")).strip()[:60]
    if not clean:
        return {"error": "Give the template a name"}
    OWN_TEMPLATES.mkdir(parents=True, exist_ok=True)
    base = STATE.path.parent
    lines = []
    for line in STATE.path.read_text(encoding="utf-8").split("\n"):
        found = re.match(r"^(\s*(?:src|cover-image|cover-logo|logo)\s*:\s*)(.+?)\s*$", line)
        if found and not re.match(r"^([a-zA-Z]:[\\/]|/|https?:)", found.group(2)):
            target = (base / found.group(2)).resolve()
            if target.exists():
                line = f"{found.group(1)}{target}"
        lines.append(line)
    (OWN_TEMPLATES / f"{clean}.txt").write_text("\n".join(lines), encoding="utf-8")
    picture = STATE.picture(str(page)) if page else None
    if picture:
        try:
            from PIL import Image

            with Image.open(io.BytesIO(picture)) as image:
                image.thumbnail(TEMPLATE_BOX)
                image.convert("RGB").save(OWN_TEMPLATES / f"{clean}.webp", "WEBP", quality=THUMB_QUALITY, method=6)
            (OWN_TEMPLATES / f"{clean}.png").unlink(missing_ok=True)
        except Exception:
            (OWN_TEMPLATES / f"{clean}.webp").unlink(missing_ok=True)
            (OWN_TEMPLATES / f"{clean}.png").write_bytes(picture)
    return {"ok": True, "id": f"mine:{clean}"}


def picture_of(file):
    return next((item for item in (file.with_suffix(suffix) for suffix in PICTURES) if item.is_file()), None)


def remove_template(ident):
    name = str(ident or "")
    if not name.startswith("mine:"):
        return {"error": "Only your own templates can be removed"}
    for suffix in (".txt", *PICTURES):
        file = OWN_TEMPLATES / f"{Path(name[5:]).name}{suffix}"
        if file.is_file():
            file.unlink()
    return {"ok": True}


def own_templates():
    out = []
    if not OWN_TEMPLATES.is_dir():
        return out
    for file in sorted(OWN_TEMPLATES.glob("*.txt"), key=lambda item: item.stat().st_mtime, reverse=True):
        head = file.read_text(encoding="utf-8").split("\n---", 1)[0]
        limit = re.search(r"^word-limit[ \t]*:[ \t]*(\d+)[ \t]*$", head, re.M)
        thumb = picture_of(file)
        out.append(
            {
                "id": f"mine:{file.stem}",
                "name": file.stem,
                "group": "Mine",
                "note": f"{int(limit.group(1)):,} words" if limit else "",
                "thumb": f"/mytemplates/{quote(thumb.name)}?t={int(thumb.stat().st_mtime * 1000)}" if thumb else "",
                "mine": True,
            }
        )
    return out


def starters():
    out = own_templates()
    for ident, name, group, note in STARTERS:
        file = STARTER_DIR / f"{ident}.txt"
        if not file.is_file():
            continue
        head = file.read_text(encoding="utf-8").split("\n---", 1)[0]
        limit = re.search(r"^word-limit[ \t]*:[ \t]*(\d+)[ \t]*$", head, re.M)
        thumb = picture_of(file)
        out.append(
            {
                "id": ident,
                "name": name,
                "group": group,
                "note": " · ".join(part for part in (note, f"{int(limit.group(1)):,} words" if limit else "") if part),
                "thumb": f"/starters/{thumb.name}?t={int(thumb.stat().st_mtime)}" if thumb else "",
            }
        )
    return out


def essay_title(path):
    path = Path(path)
    if cloudsync.away(path):
        return path.stem
    if ebfile.is_bundle(path):
        return ebfile.title(path)
    if path.suffix.lower() != ".txt":
        return ""
    try:
        seen = path.stat()
        return title_of(path, seen.st_mtime_ns, seen.st_size)
    except OSError:
        return ""


@functools.lru_cache(2000)
def title_of(path, changed, size):
    with path.open(encoding="utf-8-sig", errors="replace") as handle:
        title = display_title(handle.read(8192))
    if not title or title.lower() in GENERIC_TITLES or PLACEHOLDER_TITLE.search(title):
        return path.stem
    return title


PEEKS = {}


def essay_peek(path):
    path = Path(path)
    try:
        stat = path.stat()
        key = (str(path), stat.st_mtime_ns, stat.st_size)
        if key in PEEKS:
            return PEEKS[key]
        if cloudsync.online(stat):
            return {}
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return {}
    head, rule, body = text.replace("\r\n", "\n").partition("\n---\n")
    if not rule:
        body = text
    heading, paras, fence = "", [], False
    for line in body.split("\n"):
        bare = line.strip()
        if bare.startswith("```"):
            fence = not fence
            continue
        if bare.startswith(":::"):
            fence = bare != ":::"
            continue
        if fence or not bare or bare.startswith(("%%", "|", "!", "<", "[^", "---")):
            continue
        if bare.startswith("#"):
            if not heading and not paras:
                heading = plain(bare.lstrip("#").strip(), math="keep")[:120]
            continue
        words = plain(re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", bare), math="keep")
        words = re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\(,\s*", "(", re.sub(r"\s*\(\s*\)", "", words))).strip()
        if words:
            paras.append(words[:400])
        if len(paras) >= 4:
            break
    out = {"head": heading, "paras": paras}
    try:
        from lib.parse import compile_text

        compiler, front, content, title, report = compile_text(path, text, True)
        out["words"] = build.word_count(content)
    except Exception:
        pass
    if len(PEEKS) > 64:
        PEEKS.clear()
    PEEKS[key] = out
    return out


from lib.inline import plain  # noqa: E402
from lib.labels import GENERIC_TITLES, PLACEHOLDER_TITLE  # noqa: E402


def display_title(text, title=None):
    head, _, body = text.partition("\n---")
    found = re.search(r"^title[ \t]*:[ \t]*(\S.*?)[ \t]*$", head, re.M)
    if found and (title is None or plain(found.group(1)) == title):
        title = plain(found.group(1), math="keep")
    elif title is None:
        title = ""
    if title.lower() in GENERIC_TITLES:
        lead = body.split("\n# ", 1)[0]
        block = re.search(r"^:::text\s*\n(?:[\w-]+\s*:.*\n)*---\s*\n(.+?)\s*\n:::", lead, re.M)
        if block:
            line = plain(block.group(1), math="keep")
            if line and not PLACEHOLDER_TITLE.search(line):
                return line[:120]
    return title[:120]


def essay_facts(path):
    path = Path(path)
    if path.suffix.lower() != ".txt" or cloudsync.away(path):
        return {}
    try:
        with path.open(encoding="utf-8-sig", errors="replace") as handle:
            head = handle.read(8192).partition("\n---")[0]
    except OSError:
        return {}
    facts = {}
    found = re.search(r"^subject[ \t]*:[ \t]*(\S.*?)[ \t]*$", head, re.M | re.I)
    if found and not re.match(r"(?i)^(subject|course)\b", found.group(1)):
        facts["subject"] = plain(found.group(1))[:40]
    found = re.search(r"^word-limit[ \t]*:[ \t]*(\d[\d,]*)", head, re.M | re.I)
    if found:
        facts["limit"] = int(found.group(1).replace(",", ""))
    return facts


def details(paths):
    out = {}
    for item in paths:
        try:
            modified = Path(item).stat().st_mtime
        except OSError:
            modified = 0
        out[item] = {"thumb": thumb_url(item), "modified": modified, "title": essay_title(item), **essay_facts(item)}
    return out


BOARD_KINDS = ("thesis", "claim", "source", "quote", "data", "note", "counter", "image")
BOARD_SKIP = re.compile(r"(?i)^(introduction|conclusion|references|bibliography|works cited)\b")
BOARD_MARKUP = re.compile(r"\]\{[^{}]*\}|\]\([^()\s]+\)|\s\{[#.\w][^{}]*\}\s*$|\^\[")
BOARD_BARE = {"pagebreak", "blank", "numbering", "spacer", "wc-start", "wc-end", "list-of-figures", "list-of-tables", "contents"}
BOARD_CLAIM_W = 288
BOARD_GAP = 55
BOARD_THESIS_W = 466
BOARD_CLAIM_Y = 210
BOARD_CLAIM_H = 123
BOARD_RISE = 89
BOARD_COLUMNS = 3
BOARD_LAYOUT = 2


def page_list(text, total):
    picked = []
    for part in re.split(r"[,;\s]+", str(text or "").strip()):
        if not part:
            continue
        found = re.fullmatch(r"(\d+)?\s*[-\u2013]\s*(\d+)?|(\d+)", part)
        if not found:
            return None
        if found.group(3):
            first = last = int(found.group(3))
        else:
            first = int(found.group(1) or 1)
            last = int(found.group(2) or total)
        if first < 1 or last > total or first > last:
            return None
        picked.extend(number for number in range(first, last + 1) if number not in picked)
    return picked or None


def export_pages(target, text):
    import pymupdf

    from lib import pdfpages

    with pymupdf.open(target) as doc:
        total = len(doc)
        picked = page_list(text, total)
        if not picked:
            return f"Pages go from 1 to {total}"
        if picked == list(range(1, total + 1)):
            return True
        pdfpages.keep_pages(doc, [number - 1 for number in picked])
        doc.save(target.with_suffix(".part.pdf"), garbage=3, deflate=True)
    pdfpages.calm(target.with_suffix(".part.pdf"))
    target.with_suffix(".part.pdf").replace(target)
    return True


def board_file(essay):
    essay = Path(essay)
    return essay.with_name(f"{essay.stem}.board.json")


def essay_outline(text):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").split("\n")
    question, headings, refs = "", [], []
    first = next((line for line in lines if line.strip() and not line.lstrip().startswith("%%")), "")
    cut = next((i for i, line in enumerate(lines) if line.strip() == "---"), -1)
    if cut >= 0 and re.match(r"^[A-Za-z][\w-]*\s*:", first):
        for line in lines[:cut]:
            found = re.match(r"^question[ \t]*:[ \t]*(.*?)[ \t]*$", line, re.I)
            if found:
                question = plain(found.group(1), math="keep")
    else:
        cut = -1
    block, printed, ref = None, True, None
    for line in lines[cut + 1 :]:
        stripped = line.strip()
        tab = re.match(r"^%%\s*tab\s*:(.*)$", stripped, re.I)
        if tab:
            printed = not re.search(r"\bprint=(no|off|false|0)\b", tab.group(1), re.I)
            block = None
            continue
        if block is None:
            opened = re.match(r"^:::\s*([A-Za-z][\w-]*)", stripped)
            if opened:
                name = opened.group(1).lower()
                block = None if name in BOARD_BARE else name
                continue
            heading = re.match(r"^#\s+(.+?)\s*$", line)
            if heading and printed:
                title = plain(heading.group(1), math="keep")
                if title and not BOARD_SKIP.match(title):
                    headings.append(title)
            continue
        if stripped == ":::":
            block, ref = None, None
            continue
        if block in {"sources", "bibliography", "references"}:
            key = re.match(r"^@([\w:.-]+)\s*$", stripped)
            if key:
                ref = {"key": key.group(1), "title": "", "author": ""}
                refs.append(ref)
                continue
            field = re.match(r"^(title|author)\s*:\s*(.*?)\s*$", stripped, re.I)
            if field and ref is not None:
                ref[field.group(1).lower()] = plain(field.group(2), math="keep") if field.group(1).lower() == "title" else field.group(2)
    return question, headings, refs


def board_seed(text):
    question, headings, refs = essay_outline(text)
    pitch = BOARD_CLAIM_W + BOARD_GAP
    columns = max(1, min(BOARD_COLUMNS, len(headings)))
    width = max(BOARD_THESIS_W, columns * pitch - BOARD_GAP)
    nodes = [{"id": "thesis", "kind": "thesis", "text": question, "ref": "", "x": round((width - BOARD_THESIS_W) / 2), "y": 0, "parent": None}]
    for index, title in enumerate(headings):
        row, column = divmod(index, columns)
        count = min(columns, len(headings) - row * columns)
        left = (width - (count * pitch - BOARD_GAP)) / 2
        x = round(left + column * pitch)
        y = BOARD_CLAIM_Y + row * (BOARD_CLAIM_H + BOARD_RISE)
        nodes.append({"id": f"claim{index + 1}", "kind": "claim", "text": title, "ref": "", "x": x, "y": y, "parent": "thesis"})
    inbox = []
    for index, ref in enumerate(refs):
        ident = f"ref{index + 1}"
        nodes.append({"id": ident, "kind": "source", "text": ref["title"] or ref["author"] or ref["key"], "ref": f"@{ref['key']}", "x": 0, "y": 0, "parent": None})
        inbox.append(ident)
    return {"version": 1, "layout": 0, "nodes": nodes, "inbox": inbox}


def board_spot(value):
    try:
        spot = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return round(spot, 1) if math.isfinite(spot) else 0.0


def board_clean(board):
    if not isinstance(board, dict) or not isinstance(board.get("nodes"), list):
        raise ValueError("Not a board")
    nodes, seen = [], set()
    for item in board["nodes"]:
        if not isinstance(item, dict) or item.get("kind") not in BOARD_KINDS or not item.get("id") or str(item["id"]) in seen:
            continue
        seen.add(str(item["id"]))
        node = {
            "id": str(item["id"]),
            "kind": item["kind"],
            "text": str(item.get("text") or ""),
            "ref": str(item.get("ref") or ""),
            "x": board_spot(item.get("x")),
            "y": board_spot(item.get("y")),
            "parent": str(item["parent"]) if item.get("parent") else None,
        }
        if item["kind"] == "quote" and item.get("evidence"):
            node["evidence"] = str(item["evidence"])
        if item["kind"] == "data" and isinstance(item.get("rows"), list):
            rows = [
                [str(row[0]), str(row[1])]
                for row in item["rows"]
                if isinstance(row, list) and len(row) >= 2 and (str(row[0]).strip() or str(row[1]).strip())
            ]
            if rows:
                node["rows"] = rows
        if item["kind"] == "data" and str(item.get("unit") or "").strip():
            node["unit"] = str(item["unit"]).strip()
        if item["kind"] in {"quote", "image", "source"} and capture.IDENT.match(str(item.get("capture") or "")):
            node["capture"] = str(item["capture"])
        if item["kind"] == "source" and isinstance(item.get("fields"), dict):
            fields = {str(key)[:40]: str(value)[:2000] for key, value in list(item["fields"].items())[:24] if value}
            if fields:
                node["fields"] = fields
        nodes.append(node)
    for node in nodes:
        if node["parent"] not in seen:
            node["parent"] = None
    inbox = [str(ident) for ident in board.get("inbox") or [] if str(ident) in seen]
    try:
        layout = min(BOARD_LAYOUT, max(0, int(board.get("layout", 1))))
    except (TypeError, ValueError):
        layout = 1
    return {"version": 1, "layout": layout, "nodes": nodes, "inbox": list(dict.fromkeys(inbox))}


def board_math(board, essay):
    lost = [node for node in board["nodes"] if node["kind"] in {"thesis", "claim"} and "$" not in node["text"] and re.search(r"\\[A-Za-z]{2,}|[_^]\{", node["text"])]
    if not lost:
        return board
    try:
        question, headings, _ = essay_outline(Path(essay).read_text(encoding="utf-8-sig"))
    except OSError:
        return board
    kept = {plain(line): line for line in [question, *headings] if "$" in line}
    for node in lost:
        node["text"] = kept.get(node["text"], node["text"])
    return board


def load_board(essay):
    target = board_file(essay)
    data = saving.take(target)
    if data is not None:
        try:
            board = board_clean(json.loads(data.decode("utf-8-sig")))
        except (ValueError, TypeError):
            board = board_last(essay, target, data)
        if board:
            for node in board["nodes"]:
                if node["kind"] in {"thesis", "claim", "source"} and BOARD_MARKUP.search(node["text"]):
                    node["text"] = plain(node["text"], math="keep")
            return board_math(board, essay)
    return board_seed(saving.read(essay) or "")


def board_last(essay, target, data):
    if data.strip(b"\0 \r\n\t"):
        saving.write(target.with_name(f"{target.name}.old"), data)
    maphistory.settle(essay)
    for item in reversed(maphistory.versions(essay)):
        try:
            return board_clean(item["board"])
        except (ValueError, TypeError):
            continue
    return None


def save_board(essay, board):
    write_essay(board_file(essay), json.dumps(board_clean(board), indent=1, ensure_ascii=False) + "\n")


def map_export(body):
    kind = str(body.get("format") or "")
    if kind not in {"png", "svg", "pdf"}:
        return {"error": "Choose PNG, SVG or PDF"}
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "", str(body.get("name") or "Map")).strip(" .")[:120] or "Map"
    job, target = STATE.export_job(f"{name}.{kind}")
    try:
        if kind == "svg":
            target.write_text(str(body.get("svg") or ""), encoding="utf-8")
        elif kind == "png":
            data = str(body.get("png") or "")
            target.write_bytes(base64.b64decode(data.split(",", 1)[-1]))
        else:
            pages = [page for page in body.get("pages") or [] if isinstance(page, dict) and page.get("svg")]
            if not pages:
                return {"error": "Nothing to export"}
            width, height = (max(1, round(float(pages[0].get(key) or 1), 2)) for key in ("w", "h"))
            sheets = "".join(f'<div class="p">{page["svg"]}</div>' for page in pages)
            style = f"@page{{size:{width}px {height}px;margin:0}}html,body{{margin:0;padding:0}}.p{{width:{width}px;height:{height}px;overflow:hidden;break-after:page}}.p:last-child{{break-after:auto}}.p>svg{{display:block;width:100%;height:100%}}"
            page = target.with_suffix(".map.html")
            page.write_text(f'<!doctype html><html><head><meta charset="utf-8"><title>{name.replace("&", "&amp;").replace("<", "&lt;")}</title><style>{style}</style></head><body>{sheets}</body></html>', encoding="utf-8")
            try:
                build.print_pdf(page, target)
            finally:
                page.unlink(missing_ok=True)
    except (OSError, ValueError) as error:
        return {"error": f"Could not export the map: {error}"}
    return {"name": target.name, "job": job}


def load_links():
    try:
        saved = json.loads(LINKS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    saved.setdefault("links", {})
    saved.setdefault("folder", "")
    return saved


def save_links(saved):
    write_json(LINKS, saved, 1)


def prefs_stamp(prefs):
    try:
        return float(prefs.get("studio.prefs-changed") or 0)
    except ValueError:
        return 0


def load_prefs():
    try:
        saved = json.loads(PREFS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {key: value for key, value in saved.items() if isinstance(key, str) and key.startswith("studio.") and isinstance(value, str)}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    wbufsize = -1

    def log_message(self, *args):
        pass

    def send_bytes(self, status, body, kind, extra=None):
        lasting = {"Cache-Control": opening.FOREVER} if status == 200 and STATE.mark and urlparse(self.path).query == f"v={STATE.mark}" else {}
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        ending = {"Connection": "close"} if self.close_connection else {}
        for key, value in {"Cache-Control": "no-store", **(extra or {}), **lasting, **ending}.items():
            self.send_header(key, value)
        try:
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            self.close_connection = True

    def send_json(self, payload, status=200):
        if isinstance(payload, dict) and isinstance(payload.get("error"), str):
            payload = {**payload, "error": said(payload["error"])}
        self.send_bytes(status, json.dumps(payload).encode("utf-8"), "application/json")

    def send_picked(self, route):
        if not browse.local(self):
            return self.send_bytes(403, b"", "text/plain")
        path, box = browse.asked(self.path)
        try:
            if route == "/api/file_bytes":
                body, kind, _ = browse.read_file(path)
                return self.send_bytes(200, body, kind)
            body, kind = browse.thumb(path, box, PICK_THUMBS, thumb_file)
            return self.send_bytes(200, body, kind, {"Cache-Control": "private, max-age=600"})
        except Exception:
            return self.send_bytes(204, b"", "text/plain")

    def do_GET(self):
        STATE.touched = time.time()
        STATE.opened_here.path = None
        route = unquote(urlparse(self.path).path)
        if route == "/api/state":
            return self.send_json(STATE.snapshot())
        if route == "/api/places":
            return self.send_json(places())
        if route in {"/api/thumb_file", "/api/file_bytes"}:
            return self.send_picked(route)
        if route == "/api/update":
            info = update.status(DATA / "update.json")
            info["canInstall"] = UPDATER.can_install() and bool(info.get("installer"))
            info["progress"] = UPDATER.progress()
            return self.send_json(info)
        if route == "/api/ai_file" and browse.local(self):
            import aihub

            try:
                made = aihub.prompt(sys.modules[__name__], parse_qs(urlparse(self.path).query).get("id", ["general"])[0])
            except ValueError:
                return self.send_bytes(404, b"", "text/plain")
            return self.send_bytes(200, made["text"].encode("utf-8"), "text/plain; charset=utf-8", {"Content-Disposition": f"attachment; filename=\"{made['file']}\""})
        if route == "/api/ping":
            STATE.last_ping = time.time()
            STATE.seen = True
            client = parse_qs(urlparse(self.path).query).get("c", [""])[0][:40]
            if client:
                STATE.clients[client] = STATE.last_ping
            else:
                STATE.anonymous = STATE.last_ping
            STATE.shown = STATE.shown or "shown=1" in self.path
            return self.send_json({"ok": True})
        if route == "/api/dictionary":
            query = parse_qs(urlparse(self.path).query)
            lang = query.get("lang", [""])[0]
            part = query.get("part", [""])[0]
            if lang not in SPELL_LANGS or part not in {"aff", "dic", "words"}:
                return self.send_bytes(404, b"", "text/plain")
            try:
                if part == "words":
                    return self.send_bytes(200, spell_pack(lang), "application/octet-stream")
                return self.send_bytes(200, dictionary(lang, part), "text/plain; charset=utf-8")
            except (OSError, subprocess.SubprocessError):
                return self.send_bytes(404, b"", "text/plain")
        if route.startswith("/pages/"):
            picture = STATE.picture(route)
            if picture:
                return self.send_bytes(200, picture, "image/png")
            return self.send_bytes(404, b"", "text/plain")
        if route.startswith("/export/") and STATE.path:
            job, _, name = route[len("/export/") :].partition("/")
            file = STATE.exported(job, unquote(name))
            if file.is_file():
                disposition = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(file.name)}"}
                kind = DOCX_TYPE if file.suffix.lower() == ".docx" else {".png": "image/png", ".svg": "image/svg+xml"}.get(file.suffix.lower(), "application/pdf")
                return self.send_bytes(200, file.read_bytes(), kind, disposition)
        if route.startswith("/file/") and STATE.path:
            wanted = route[len("/file/"):]
            file = (util.linked(STATE.path).get(util.link_key(wanted)) or STATE.path.parent / wanted).resolve()
            if file.is_file() and STATE.path.parent in file.parents:
                kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
                return self.send_bytes(200, file.read_bytes(), kind)
        if route.startswith("/vendor/") and route.endswith(".js") and route.count("/") == 2:
            file = STUDIO / "vendor" / Path(route).name
            if file.is_file():
                return self.send_bytes(200, file.read_bytes(), "text/javascript; charset=utf-8", {"Cache-Control": "max-age=86400"})
        if route == "/vendor/asciimath.js":
            source = (ENGINE / "node_modules" / "asciimath2tex" / "dist" / "asciimath2tex.mjs").read_text(encoding="utf-8")
            source = source.replace("export{a as default};", ";window.AsciiMath=a;") + "\n" + (ENGINE / "ascii.js").read_text(encoding="utf-8")
            return self.send_bytes(200, source.encode("utf-8"), "text/javascript; charset=utf-8")
        if route.startswith("/vendor/mathlive/"):
            base = (ENGINE / "node_modules" / "mathlive").resolve()
            file = (base / route[len("/vendor/mathlive/"):]).resolve()
            if file.is_file() and base in file.parents and file.suffix in {".js", ".css", ".woff2", ".woff", ".ttf"}:
                kinds = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf"}
                return self.send_bytes(200, file.read_bytes(), kinds[file.suffix], {"Cache-Control": "max-age=86400"})
        if route.startswith("/vendor/hyphen/"):
            base = (ENGINE / "node_modules" / "hyphen").resolve()
            file = (base / route[len("/vendor/hyphen/"):]).resolve()
            if file.is_file() and base in file.parents and file.suffix == ".js":
                return self.send_bytes(200, file.read_bytes(), "text/javascript")
        if route.startswith("/vendor/katex/"):
            base = (ENGINE / "node_modules" / "katex" / "dist").resolve()
            file = (base / route[len("/vendor/katex/"):]).resolve()
            if file.is_file() and base in file.parents and file.suffix in {".js", ".css", ".woff2", ".woff", ".ttf"}:
                kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
                return self.send_bytes(200, file.read_bytes(), kind)
        if route.startswith("/fontfile/"):
            file = Path(unquote(route[len("/fontfile/"):])).resolve()
            if file.is_file() and ({(ENGINE / "fonts").resolve(), (STUDIO / "typefaces").resolve()} & set(file.parents)) and file.suffix in {".woff2", ".woff", ".ttf", ".otf"}:
                return self.send_bytes(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or "font/woff2", {"Cache-Control": "max-age=86400"})
        if route == "/kit-bundle.js":
            files = {file.name: file.read_text(encoding="utf-8") for file in sorted(STUDIO.glob("kit-*.js"))}
            bundle = (
                f"const KIT_FILES = {json.dumps(files)};\n"
                "Object.entries(KIT_FILES).forEach(([name, source]) => {\n"
                "  try {\n    (0, eval)(source);\n  } catch (error) {\n    console.error('kit file failed', name, error.message);\n  }\n});\n"
            )
            return self.send_bytes(200, bundle.encode("utf-8"), "text/javascript; charset=utf-8")
        if route.startswith("/typefaces/"):
            name = Path(route).name
            file = (STUDIO / "typefaces" / name).resolve()
            if not file.is_file() and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*-latin-[a-z0-9-]+\.woff2", name):
                file = ENGINE / "fonts" / "node_modules" / "@fontsource" / name.split("-latin")[0] / "files" / name
            if file.is_file() and file.suffix == ".woff2":
                return self.send_bytes(200, file.read_bytes(), "font/woff2", {"Cache-Control": "max-age=86400"})
        if route.startswith("/thumb/"):
            asked = THUMBS / Path(route).name
            if asked.suffix in PICTURES:
                for file in (asked, *(asked.with_suffix(suffix) for suffix in PICTURES)):
                    file = file.resolve()
                    if file.parent == THUMBS.resolve() and file.is_file():
                        return self.send_bytes(200, file.read_bytes(), PICTURES[file.suffix], {"Cache-Control": "max-age=31536000"})
            return self.send_bytes(404, b"not found", "text/plain")
        if route.startswith("/previews/"):
            folder = (STUDIO / "previews").resolve()
            if route.startswith("/previews/thumbs/"):
                folder = folder / "thumbs"
            file = (folder / Path(route).name).resolve()
            if file.parent == folder and file.is_file() and file.suffix == ".webp":
                return self.send_bytes(200, file.read_bytes(), "image/webp", {"Cache-Control": "max-age=86400"})
        if route.startswith("/mytemplates/"):
            file = (OWN_TEMPLATES / Path(unquote(route)).name).resolve()
            if file.parent == OWN_TEMPLATES.resolve() and file.suffix in PICTURES and file.is_file():
                return self.send_bytes(200, file.read_bytes(), PICTURES[file.suffix], {"Cache-Control": "max-age=86400"})
            return self.send_bytes(404, b"not found", "text/plain")
        if route.startswith("/starters/"):
            file = (STARTER_DIR / Path(route).name).resolve()
            if file.parent == STARTER_DIR.resolve() and file.suffix in PICTURES and file.is_file():
                return self.send_bytes(200, file.read_bytes(), PICTURES[file.suffix], {"Cache-Control": "max-age=86400"})
            return self.send_bytes(404, b"not found", "text/plain")
        if route.startswith("/mani/"):
            file = (STUDIO / "mani" / Path(route).name).resolve()
            if file.parent == (STUDIO / "mani").resolve() and file.suffix in {".js", ".svg"} and file.is_file():
                kind = "image/svg+xml" if file.suffix == ".svg" else "text/javascript; charset=utf-8"
                return self.send_bytes(200, file.read_bytes(), kind, {"Cache-Control": "max-age=86400"})
            return self.send_bytes(404, b"not found", "text/plain")
        name = "index.html" if route in {"/", ""} else route.lstrip("/")
        file = STUDIO / name
        if name == "index.html" and file.is_file():
            saved = json.dumps(load_prefs()).replace("</", "<\\/")
            STATE.mark = opening.mark()
            page = opening.stamped(file.read_text(encoding="utf-8"), STATE.mark).replace("<head>", f"<head>\n<script>window.SAVED_PREFS = {saved}; window.SAVED_RUN = {json.dumps(STATE.folder.name)};</script>", 1)
            return self.send_bytes(200, page.encode("utf-8"), "text/html; charset=utf-8")
        if file.is_file() and file.parent == STUDIO and file.suffix in {".html", ".css", ".js", ".svg", ".png", ".ico"}:
            kind = mimetypes.guess_type(file.name)[0] or "text/plain"
            return self.send_bytes(200, file.read_bytes(), f"{kind}; charset=utf-8" if kind.startswith("text") or kind.endswith("javascript") else kind)
        self.send_bytes(404, b"not found", "text/plain")

    def strange(self):
        origin = self.headers.get("Origin")
        if origin and urlparse(origin).netloc.lower() != (self.headers.get("Host") or "").lower():
            return True
        return (self.headers.get("Sec-Fetch-Site") or "same-origin") not in {"same-origin", "none"}

    def do_POST(self):
        STATE.touched = time.time()
        STATE.opened_here.path = None
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            body = None
            self.close_connection = True
        if not isinstance(body, dict):
            return self.send_json({"error": "Bad request"}, 400)
        route = urlparse(self.path).path
        if self.strange():
            return self.send_json({"error": "Not allowed"}, 403)
        try:
            if isinstance(body.get("of"), str) and body["of"] and route not in OPENERS:
                STATE.claim(body["of"])
            if route == "/api/bye":
                client = parse_qs(urlparse(self.path).query).get("c", [""])[0][:40]
                STATE.clients.pop(client, None)
                STATE.drawings.leave(client)
                STATE.farewell = time.time()
                return self.send_json({"ok": True})
            if route == "/api/prefs":
                clean = {str(key): str(value) for key, value in body.items() if str(key).startswith("studio.") and len(str(value)) <= 500_000}
                with PREFS_LOCK:
                    if prefs_stamp(clean) < prefs_stamp(load_prefs()):
                        return self.send_json({"ok": True, "stale": True})
                    write_json(PREFS, clean, 1)
                anchor.WANTED = clean.get("studio.stamps") != "off"
                return self.send_json({"ok": True})
            if route == "/api/link":
                url = str(body.get("url", ""))
                if re.match(r"^https?://[^\s]+$", url):
                    webbrowser.open(url)
                return self.send_json({"ok": True})
            if route in PINNED and body.get("path") and STATE.path is not None and not same_file(STATE.settled(body["path"]), STATE.path):
                return self.send_json({"ok": True, "stale": True})
            if route == "/api/render":
                return self.send_json(STATE.render(body["source"], body.get("have", ""), body.get("dpi") or PNG_DPI, body.get("stamp") or 0, body.get("path"), str(body.get("page") or ""), body.get("rev"), body.get("shown") or 0))
            if route == "/api/drawn":
                return self.send_json(STATE.redrawn(str(body.get("source") or ""), body.get("path"), str(body.get("page") or "")))
            if route == "/api/sharpen":
                return self.send_json(STATE.sharpen(body.get("dpi") or PNG_DPI, body.get("drawing")))
            if route == "/api/open":
                STATE.open(body["path"])
                return self.send_json(STATE.snapshot())
            if route == "/api/record_event":
                essay = STATE.owner(body.get("path"))
                if essay is None:
                    return self.send_json({"ok": False})
                items = body["list"] if isinstance(body.get("list"), list) else [body]
                if not all(isinstance(item, dict) and item.get("kind") in CLIENT_EVENTS for item in items):
                    return self.send_json({"ok": False, "error": "Not a writing event"})
                if ebfile.sidecars(essay)["received.json"].is_file():
                    return self.send_json({"ok": True, "received": True})
                for item in items:
                    record.append(essay, {key: item.get(key) for key in ("kind", "words", "delta", "detail")})
                    anchor.nudge(essay, item.get("kind"))
                return self.send_json({"ok": True})
            if route == "/api/words":
                if STATE.path is None or not isinstance(body.get("source"), str):
                    return self.send_json({"words": None})
                try:
                    return self.send_json({"words": opening_words(body["source"], body.get("path"))})
                except Exception:
                    return self.send_json({"words": None})
            if route == "/api/record":
                if not STATE.path:
                    return self.send_json({"ok": False})
                got = ebfile.received(STATE.path)
                stamps = {**got["verify"].get("stamps", anchor.blank("none")), "pending": False, "offline": False, "off": False} if got else anchor.report(STATE.path)
                return self.send_json({**record.summary(STATE.path), "stamps": stamps, "received": got, "thumb": thumb_url(STATE.path)})
            if route in {"/api/process_preview", "/api/process_export"}:
                if STATE.path is None:
                    raise ValueError("Open a document first")
                if route == "/api/process_preview":
                    return self.send_json(process.preview(STATE, body.get("parts"), numeric(body.get("dpi")) or PNG_DPI))
                return self.send_json(process.export(STATE, body.get("parts"), str(body.get("path") or "")))
            if route == "/api/process_doc":
                if STATE.path is None:
                    raise ValueError("Open a document first")
                target = process.make(STATE.path, body.get("parts"))
                STATE.open(target)
                return self.send_json(STATE.snapshot())
            if route == "/api/record_story":
                return self.send_json(record.story(STATE.path) if STATE.path else {"steps": [], "from": None})
            if route == "/api/eb_export":
                essay = Path(str(body.get("path") or STATE.path or ""))
                if essay.suffix.lower() != ".txt" or not essay.is_file():
                    raise ValueError("Open a document first")
                if ebfile.sidecars(essay)["received.json"].is_file():
                    raise ValueError("A file you received cannot be shared again")
                chosen = str(body.get("target") or "").strip()
                target = Path(chosen) if chosen else essay.with_suffix(ebfile.EXTENSION)
                if chosen and (not target.is_absolute() or not target.parent.is_dir()):
                    raise ValueError("Choose a folder that exists")
                if target.suffix.lower() != ebfile.EXTENSION:
                    target = target.with_name(f"{target.name}{ebfile.EXTENSION}")
                try:
                    seal = ebfile.pack(essay, target, body.get("anyway") is True)
                except ebfile.Missing as missing:
                    return self.send_json({"missing": str(missing), "files": [key for key, _ in missing.problems]})
                ebfile.retire(essay.with_suffix(".eb"), target)
                if chosen:
                    saved = load_links()
                    saved["links"][f"{essay}#manicule"] = str(target.resolve())
                    save_links(saved)
                return self.send_json({"path": str(target), "seal": seal})
            if route == "/api/eb_open":
                essay, checked = open_bundle(body["path"])
                STATE.open(essay)
                return self.send_json({**STATE.snapshot(), "verify": checked})
            if route in EVIDENCE:
                try:
                    return self.send_json(evidence(route, body))
                except ValueError as error:
                    return self.send_json({"error": str(error)})
            if route == "/api/copy_file":
                made = STATE.copy_file(str(body.get("path", "")))
                return self.send_json({**STATE.snapshot(), "made": made})
            if route == "/api/copy":
                STATE.copy()
                return self.send_json(STATE.snapshot())
            if route == "/api/save":
                if STATE.path is None and not body.get("path"):
                    return self.send_json({"ok": False, "conflict": False, "error": "No document is open"})
                if numeric(body.get("keep"), None) is not None:
                    STATE.keep = max(0, min(history.FOREVER, int(numeric(body["keep"]))))
                patch = body["patch"] if isinstance(body.get("patch"), dict) else None
                source = body.get("source") if patch is not None else body["source"]
                saved = STATE.save(source, bool(body.get("leaving")), body.get("stamp") or 0, body.get("path"), str(body.get("page") or ""), body.get("rev"), patch)
                return self.send_json({"conflict": False, **saved})
            if route == "/api/save_copy":
                STATE.save_copy(body["source"], body.get("path"))
                return self.send_json(STATE.snapshot())
            if route == "/api/unsaved":
                return self.send_json(STATE.answer(body))
            if route == "/api/disk":
                return self.send_json(STATE.look(body.get("path"), str(body.get("page") or ""), body.get("rev"), bool(body.get("claim"))))
            if route == "/api/resolve":
                return self.send_json(STATE.resolve(str(body.get("mode", "both")), body.get("source", ""), body.get("path"), str(body.get("page") or "")))
            if route == "/api/versions":
                return self.send_json({"versions": STATE.versions()})
            if route == "/api/version":
                return self.send_json({"source": STATE.read_version(body["name"])})
            if route == "/api/version_pages":
                return self.send_json(STATE.version_pages(body["name"], body.get("dpi") or PNG_DPI))
            if route == "/api/version_name":
                return self.send_json({"versions": STATE.name_version(body.get("name"), body.get("label", ""), body.get("current", ""))})
            if route == "/api/version_restore":
                restored = STATE.restore_version(body["name"], body.get("current", ""), str(body.get("page") or ""))
                return self.send_json({**restored, "versions": STATE.versions()})
            if route == "/api/restore_copy":
                made = STATE.restore_copy(body.get("source"), numeric(body.get("at"), 0))
                if made is None:
                    return self.send_json({"error": "Nothing to restore at this point"})
                return self.send_json({**STATE.snapshot(), "made": made.name})
            if route == "/api/version_copy":
                STATE.copy_version(body["name"])
                return self.send_json(STATE.snapshot())
            if route == "/api/peek_page":
                return self.send_json(STATE.peek_page(int(numeric(body.get("page"))), body.get("drawing")))
            if route == "/api/close":
                with STATE.save_lock:
                    STATE.retitle(STATE.path)
                    STATE.path = None
                return self.send_json(STATE.snapshot())
            if route == "/api/sample":
                source = STUDIO / "sample" / "The Carbon Cycle"
                target = TRYOUT / "The Carbon Cycle"
                shutil.rmtree(TRYOUT, ignore_errors=True)
                shutil.copytree(source, target)
                STATE.open(target / "The Carbon Cycle.txt", keep=False)
                return self.send_json(STATE.snapshot())
            if route == "/api/sample_keep":
                if STATE.path is None or TRYOUT.resolve() not in STATE.path.resolve().parents:
                    return self.send_json({"error": "Open the sample first"}, 400)
                source = STATE.path.parent
                target, number = ESSAYS / source.name, 2
                while target.exists():
                    target, number = ESSAYS / f"{source.name} {number}", number + 1
                ESSAYS.mkdir(parents=True, exist_ok=True)
                shutil.copytree(source, target)
                STATE.open(target / STATE.path.name)
                return self.send_json(STATE.snapshot())
            if route == "/api/new":
                STATE.create(body.get("template") or None)
                return self.send_json(STATE.snapshot())
            if route == "/api/starters":
                return self.send_json({"items": starters()})
            if route == "/api/save_template":
                return self.send_json(save_template(body.get("name"), body.get("page") or ""))
            if route == "/api/remove_template":
                return self.send_json(remove_template(body.get("id")))
            if route.startswith("/api/ai_"):
                import aihub

                return self.send_json(*aihub.answer(sys.modules[__name__], self, route, body))
            if route.startswith("/api/files_"):
                with BACKUP.aside(route):
                    return self.send_json(*fileops.answer(sys.modules[__name__], self, route, body))
            if route.startswith("/api/backup_"):
                return self.send_json(*backup.answer(sys.modules[__name__], self, route, body))
            if route in {"/api/browse", "/api/browse_places", "/api/pick_recent"}:
                if not browse.local(self):
                    return self.send_json({"error": "Not allowed"}, 403)
                if route == "/api/browse":
                    if body.get("taken"):
                        return self.send_json({"taken": Path(str(body.get("path") or "")).is_file()})
                    try:
                        return self.send_json(browse.listing(body.get("path"), **browse.wanted(body)))
                    except ValueError as error:
                        return self.send_json({"error": str(error)})
                    except OSError as error:
                        return self.send_json({"error": fileops.plain(error)})
                if route == "/api/browse_places":
                    return self.send_json({**browse.places(ESSAYS), "recent": browse.recent(PICKS)})
                return self.send_json({"recent": browse.remember(PICKS, body.get("paths"))})
            if route == "/api/pick":
                chosen = pick_file()
                if chosen is None:
                    return self.send_json({"headless": True})
                if chosen:
                    STATE.open(chosen)
                return self.send_json(STATE.snapshot())
            if route == "/api/report":
                return self.send_json(report_details())
            if route == "/api/client_error":
                return self.send_json({"ok": client_error(body)})
            if route == "/api/update_download":
                info = update.status(DATA / "update.json")
                return self.send_json(UPDATER.start(info.get("installer"), info.get("latest", "")))
            if route == "/api/update_progress":
                return self.send_json(UPDATER.progress())
            if route == "/api/update_install":
                return self.send_json(UPDATER.install())
            if route == "/api/storage":
                return self.send_json(STORAGE.describe(ESSAYS, STATE.path))
            if route == "/api/cloud_getting":
                return self.send_json({"name": next(iter(cloudsync.GETTING), "")})
            if route == "/api/cloud_start":
                return self.send_json({"ok": browse.local(self) and bool(cloudsync.start(str(body.get("kind") or ""), REVEAL_OFF))})
            if route == "/api/storage_set":
                return self.send_json(change_storage(str(body.get("path", "")), bool(body.get("move"))))
            if route in {"/api/storage_cloud", "/api/storage_undo"}:
                return self.send_json(cloud_storage(self, route, body))
            if route == "/api/library":
                return self.send_json({"items": STATE.library()})
            if route == "/api/peek":
                item = str(body.get("path") or "")
                if not item.lower().endswith(".txt") or item not in STATE.everything(True):
                    return self.send_json({})
                return self.send_json(essay_peek(item))
            if route == "/api/first_page":
                return self.send_json(STATE.first_page(str(body.get("path") or "")))
            if route == "/api/fonts":
                return self.send_json(font_lists())
            if route in {"/api/forget", "/api/trash"}:
                failed = []
                tokens = []
                for path in body.get("paths") or [body["path"]]:
                    try:
                        token = (STATE.forget if route == "/api/forget" else STATE.trash)(path)
                        if token:
                            tokens.append(token)
                    except Exception as error:
                        failed.append(plain_error(error))
                if failed and not body.get("paths"):
                    raise ValueError(failed[0])
                return self.send_json({**STATE.snapshot(), "failed": len(failed), "undo": tokens})
            if route == "/api/untrash":
                restored = []
                lost = 0
                for token in body.get("tokens") or []:
                    try:
                        restored.append(STATE.untrash(token))
                    except (OSError, ValueError, KeyError):
                        lost += 1
                if lost and not restored:
                    return self.send_json({"error": "That can no longer be brought back"})
                return self.send_json({**STATE.snapshot(), "restored": restored, "failed": lost})
            if route == "/api/rename_file":
                renamed = STATE.rename_file(str(body.get("path", "")), str(body.get("name", "")))
                return self.send_json({**STATE.snapshot(), "renamed": renamed})
            if route == "/api/import":
                STATE.import_file(body["name"], body["data"])
                return self.send_json(STATE.snapshot())
            if route == "/api/export":
                return self.send_json(STATE.export(str(body.get("pages") or "").strip() or None, body.get("path")))
            if route == "/api/export_docx":
                return self.send_json(STATE.export_docx(body.get("comments") is not False, body.get("path")))
            if route == "/api/copy_export":
                source = STATE.exported(body.get("job"), body["name"])
                target = Path(str(body["path"]))
                wrong = STATE.place_export(source, target) if target.is_absolute() else "Choose a folder that exists"
                if wrong:
                    return self.send_json({"error": wrong})
                saved = load_links()
                key = str(body.get("essay") or STATE.path) + ("#map" if body.get("kind") == "map" else "#docx" if source.suffix.lower() == ".docx" else "")
                saved["links"][key] = str(target.resolve())
                save_links(saved)
                return self.send_json({"ok": True})
            if route == "/api/export_target":
                saved = load_links()
                key = str(STATE.path) + (f"#{body.get('kind')}" if body.get("kind") in {"docx", "manicule", "map"} else "")
                last = saved["links"].get(key, "")
                return self.send_json({"path": last, "folder": saved.get("folder", ""), "exists": bool(last) and Path(last).is_file()})
            if route == "/api/pdf_folder":
                saved = load_links()
                saved["folder"] = str(body.get("folder") or "")
                save_links(saved)
                return self.send_json({"folder": saved["folder"]})
            if route == "/api/board":
                if STATE.path is None or not same_file(str(body.get("path") or ""), STATE.path):
                    return self.send_json({"stale": True})
                return self.send_json({"board": load_board(STATE.path)})
            if route == "/api/board_save":
                essay = STATE.owner(body.get("path")) if body.get("path") else None
                if essay is None:
                    return self.send_json({"stale": True})
                if body.get("board") is None:
                    if body.get("settle"):
                        maphistory.settle(essay)
                    return self.send_json({"ok": True})
                with STATE.save_lock:
                    maphistory.observe(essay, board_clean(body.get("board")), lambda: load_board(essay))
                    save_board(essay, body.get("board"))
                if body.get("settle"):
                    maphistory.settle(essay)
                return self.send_json({"ok": True})
            if route == "/api/map_versions":
                essay = Path(str(body.get("path") or "")).resolve()
                if essay.suffix.lower() != ".txt" or not essay.is_file():
                    return self.send_json({"stale": True})
                maphistory.settle(essay)
                return self.send_json({"versions": maphistory.versions(essay), "verify": maphistory.verify(essay)})
            if route == "/api/map_export":
                return self.send_json(map_export(body))
            if route == "/api/upload":
                return self.send_json({"path": STATE.upload(body["name"], body["data"])})
            if route == "/api/upload_url":
                try:
                    return self.send_json({"path": STATE.upload_url(body.get("url"))})
                except (OSError, ValueError) as error:
                    return self.send_json({"error": str(error) or "Not an image"})
            if re.fullmatch(r"/api/kit/[a-z]+/[a-z]+", route) and (STUDIO / f"kit_{route.split('/')[3]}.py").is_file():
                import importlib

                return self.send_json(importlib.import_module(f"kit_{route.split('/')[3]}").handle(route.split("/")[4], body, STATE.path))
            if route == "/api/check":
                from lib import checks

                if STATE.path is None:
                    return self.send_json({"findings": [], "tasks": checks.tasks(), "criteria": [], "ticks": []})
                source = body.get("source")
                if not isinstance(source, str):
                    source = STATE.path.read_text(encoding="utf-8-sig")
                pages = body.get("pages")
                pages = int(pages) if isinstance(pages, (int, float)) and pages > 0 else None
                extra = [item for item in body.get("issues") or [] if isinstance(item, dict)]
                return self.send_json(checks.essay_report(CHECKS, STATE.path, source, pages, extra, body.get("who") == "ib"))
            if route == "/api/check_save":
                from lib import checks

                if STATE.path is None:
                    return self.send_json({"ok": False})
                ticks = body.get("ticks") if isinstance(body.get("ticks"), dict) else None
                own = body.get("own") if isinstance(body.get("own"), list) else None
                checks.save(CHECKS, STATE.path, body.get("task"), ticks, own)
                return self.send_json({"ok": True})
            if route == "/api/lookup":
                from lib import lookup

                try:
                    return self.send_json({"source": lookup.find(str(body.get("query", ""))[:2000])})
                except lookup.NotFound as error:
                    return self.send_json({"error": str(error)})
            if route == "/api/source_paste":
                return self.send_json(capture.source_from_paste(str(body.get("text", ""))[:4000]))
            if route == "/api/reference":
                from lib import lookup

                return self.send_json(lookup.preview(body.get("fields") or {}, body.get("style") or "apa"))
            if route == "/api/open_path":
                if not browse.local(self):
                    return self.send_json({"error": "Not allowed"}, 403)
                try:
                    target = browse.clean(body.get("path") or "")
                except ValueError:
                    return self.send_json({"error": "File not found"})
                if not target.is_file() or target.suffix.lower() not in {".pdf", ".docx"}:
                    return self.send_json({"error": "File not found"})
                if REVEAL_OFF:
                    return self.send_json({"ok": True, "path": str(target)})
                if sys.platform == "win32":
                    os.startfile(str(target))
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(target)])
                else:
                    subprocess.Popen(["xdg-open", str(target)])
                return self.send_json({"ok": True})
            if route == "/api/reveal" and (STATE.path or body.get("path")):
                if not browse.local(self):
                    return self.send_json({"error": "Not allowed"}, 403)
                try:
                    target = browse.clean(body.get("path") or str(STATE.path))
                except ValueError as error:
                    return self.send_json({"error": str(error)})
                if REVEAL_OFF:
                    return self.send_json({"ok": True, "path": str(target)})
                if sys.platform == "win32":
                    subprocess.Popen(["explorer", "/select,", str(target)])
                else:
                    subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(target.parent)])
                return self.send_json({"ok": True})
        except KeyError as error:
            return self.send_json({"error": f"Missing {error}"}, 400)
        except Exception as error:
            traceback.print_exc()
            return self.send_json({"error": plain_error(error)}, 500)
        finally:
            BACKUP.nudge(route)
        self.send_bytes(404, b"not found", "text/plain")


WINDOWS = []
LONGEST_QUIET = 150
CLOSE_GRACE = 2


def watch(server):
    last = time.time()
    while True:
        time.sleep(0.5)
        now = time.time()
        if abs(now - last) > 5:
            woke(now)
        last = now
        if quiet():
            for process in lingering():
                process.terminate()
            STATE.save_lock.acquire(timeout=15)
            server.shutdown()
            return


def woke(now):
    for client in list(STATE.clients):
        STATE.clients[client] = now
    STATE.anonymous = now if STATE.anonymous else 0
    STATE.touched = now
    STATE.empty = None


def lingering():
    if sys.platform != "darwin" or not STATE.farewell or STATE.clients:
        return []
    return [process for process in WINDOWS if process.poll() is None]


def quiet(now=None):
    now = time.time() if now is None else now
    if any(process.poll() is None for process in WINDOWS) and not lingering():
        STATE.empty = None
        return False
    for client, seen in list(STATE.clients.items()):
        if now - seen > LONGEST_QUIET:
            STATE.clients.pop(client, None)
            STATE.drawings.leave(client)
    waiting = not STATE.seen and (not WINDOWS or now - STATE.last_ping <= LONGEST_QUIET)
    if waiting or STATE.clients or now - STATE.anonymous <= LONGEST_QUIET:
        STATE.empty = None
        return False
    STATE.empty = max(STATE.empty or now, STATE.touched)
    return now - STATE.empty >= CLOSE_GRACE


def launch_native(url, process=None):
    process = process or opening.native(url)
    if process is None:
        return False
    WINDOWS.append(process)
    end = time.time() + 3
    while time.time() < end and process.poll() is None and not STATE.seen:
        time.sleep(0.05)
    return process.poll() is None or process.returncode == 0


def shown(longest=20, blind=3):
    began = time.time()
    while not STATE.shown and time.time() - began < (longest if any(process.poll() is None for process in WINDOWS) else blind):
        time.sleep(0.05)


def forget_zoom(profile):
    prefs = Path(profile) / "Default" / "Preferences"
    if (Path(profile) / "lockfile").exists() or os.path.lexists(Path(profile) / "SingletonLock") or not prefs.is_file():
        return False
    try:
        data = json.loads(prefs.read_text(encoding="utf-8"))
        partition = data.get("partition")
        if not isinstance(partition, dict) or not any([partition.pop("per_host_zoom_levels", None), partition.pop("default_zoom_level", None)]):
            return False
        prefs.write_text(json.dumps(data), encoding="utf-8")
    except (OSError, ValueError, AttributeError):
        return False
    return True


def window_command(found, url, profile):
    flags = [f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check", "--disable-pinch"]
    smooth = list(SMOOTH)
    if sys.platform.startswith("linux"):
        smooth += ["--ozone-platform-hint=auto", "--class=manicule"]
    return [found, f"--app={url}", "--start-maximized", *flags, *smooth]


def launch_window(url):
    try:
        found = setup.browser()
    except RuntimeError:
        return False
    profile = setup.runtime.home().parent / "window"
    forget_zoom(profile)
    WINDOWS.append(
        subprocess.Popen(
            window_command(found, url, profile),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    )
    return True


def launch(url, process=None):
    if launch_native(url, process):
        return
    if launch_window(url):
        return
    for name in ("chrome", "msedge"):
        found = shutil.which(name)
        if found:
            subprocess.Popen([found, f"--app={url}", "--start-maximized", "--disable-pinch", *SMOOTH])
            return
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LocalAppData")):
        for relative in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            candidate = Path(base or "/nonexistent") / relative
            if candidate.is_file():
                subprocess.Popen([str(candidate), f"--app={url}", "--start-maximized", "--disable-pinch", *SMOOTH])
                return
    webbrowser.open(url)


CLIENT_ERRORS = {"count": 0}


def client_error(body):
    if not isinstance(body, dict) or CLIENT_ERRORS["count"] >= 60:
        return False
    CLIENT_ERRORS["count"] += 1
    message = " ".join(str(body.get("message", "")).split())[:300]
    where = " ".join(str(body.get("where", "")).split())[:160]
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} page error: {message}{f' ({where})' if where else ''}\n"
    stream = sys.stderr
    if stream is not None and str(getattr(stream, "name", "")).endswith("studio.log"):
        stream.write(line)
        stream.flush()
        return True
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "studio.log", "a", encoding="utf-8", errors="replace") as out:
            out.write(line)
    except OSError:
        return False
    return True


def report_details():
    import platform

    log = DATA / "studio.log"
    try:
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]
    except OSError:
        lines = []
    home = str(Path.home())
    clean = [line.replace(home, "~").replace(home.replace("\\", "/"), "~") for line in lines]
    return {
        "version": update.current(),
        "system": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": platform.python_version(),
        "installed": (ROOT / "installed.flag").is_file(),
        "log": clean,
    }


def shifted(data, moved, nested=True):
    def shift(item):
        for old, new in moved.items():
            if item == old or item.startswith(old + os.sep) or item.startswith(old + "#"):
                return new + item[len(old) :]
            if item.startswith(old + "/"):
                return new + item[len(old) :].replace("/", os.sep)
        return item

    def deep(value, nested=True):
        if isinstance(value, dict):
            return {shift(key): deep(item) for key, item in value.items()}
        if isinstance(value, list):
            return [deep(item) for item in value]
        if isinstance(value, str):
            if nested and value[:1] in "[{":
                try:
                    return json.dumps(deep(json.loads(value)), ensure_ascii=False, separators=(",", ":"))
                except ValueError:
                    return shift(value)
            return shift(value)
        return value

    return deep(data, nested) if moved else data


def shift_paths(moved):
    if not moved:
        return
    STATE.follow(moved)
    with PREFS_LOCK:
        for file in sorted(DATA.glob("*.json")):
            if file.name == "running.json":
                continue
            try:
                text = file.read_text(encoding="utf-8-sig")
                before = json.loads(text)
            except (OSError, ValueError):
                continue
            after = shifted(before, moved, file == PREFS)
            if after != before:
                if file == PREFS and isinstance(after, dict):
                    after["studio.prefs-changed"] = str(int(time.time() * 1000))
                try:
                    saving.write(file, json.dumps(after, ensure_ascii=False))
                except OSError as error:
                    print(f"Could not update {file.name}: {error}", flush=True)


shift_paths(STORAGE.moved)

try:
    fileops.recover(sys.modules[__name__])
except Exception as error:
    print(f"Could not finish the last move: {error}", flush=True)

try:
    STATE.purge_held()
except Exception as error:
    print(f"Could not clear old deleted items: {error}", flush=True)


def change_storage(path, move):
    global ESSAYS
    if not path.strip() or not Path(path).expanduser().is_absolute():
        return {"error": "Choose a folder first."}
    try:
        wanted = Path(path).expanduser()
        if move and not storage.same(ESSAYS, wanted):
            with BACKUP.aside():
                return fileops.moved_to(sys.modules[__name__], wanted)
        target = STORAGE.choose(wanted)
    except fileops.Refused as error:
        return {"error": str(error)}
    except OSError as error:
        return {"error": f"Manicule can't save in that folder ({error.strerror or error})."}
    ESSAYS = target
    return dict(STORAGE.describe(ESSAYS, STATE.path), moved=0)


def cloud_storage(handler, route, body):
    if not browse.local(handler):
        return {"error": "Not allowed"}
    try:
        with BACKUP.aside():
            if route == "/api/storage_cloud":
                return fileops.cloud(sys.modules[__name__], body.get("root"))
            return fileops.cloud_undo(sys.modules[__name__], body.get("token"))
    except fileops.Refused as error:
        return {"error": str(error)}
    except OSError as error:
        return {"error": f"Could not move your documents ({fileops.plain(error).lower()})."}


class Server(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, address, handler, door=None):
        super().__init__(address, handler, door is None)
        if door is not None:
            self.socket.close()
            self.socket = door
            self.server_address = door.getsockname()
            self.server_name, self.server_port = self.server_address

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def create(essay=None, port=0, host="127.0.0.1", watching=True, door=None):
    temps.tidy()
    anchor.ENABLED = os.environ.get("MANICULE_STAMPS") != "off"
    anchor.WANTED = load_prefs().get("studio.stamps") != "off"
    if essay:
        STATE.open(essay)
    server = Server((host, port), Handler, door)
    if watching:
        threading.Thread(target=watch, args=(server,), daemon=True).start()
    BACKUP.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("essay", nargs="?", metavar="document")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-window", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--keep-running", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    setup.ensure()
    DATA.mkdir(parents=True, exist_ok=True)
    door = opening.usual_door(DATA / "port.json") if not args.port and args.host == "127.0.0.1" else None
    server, url = create(args.essay, args.port, args.host, not args.keep_running, door)
    print(f"Manicule: {url}", flush=True)
    if not args.no_window:
        threading.Thread(target=launch, args=(url,), daemon=True).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()
        anchor.drain()
        DRAWN.keep()
        BACKUP.finish()
        shutil.rmtree(STATE.folder, ignore_errors=True)


if __name__ == "__main__":
    main()
