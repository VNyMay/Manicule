import base64
import contextlib
import errno
import hashlib
import io
import json
import os
import platform
import re
import secrets
import shutil
import stat
import sys
import threading
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path

import browse
import ebfile
import fileops
import storage

FOLDER = "Manicule backup"
MARK = "manicule-backup.json"
DRAFT = "saving.tmp"
WEB = "Manicule"
DOCS, VERSIONS, TEMPLATES, SETTINGS, OTHER = TOPS = ("Documents", "Version history", "Templates", "Settings", "Other places")
DELETED, EARLIER = "Deleted", "Earlier copies"
KEEP_DAYS = 30
OLD_CAP = 5 * 1024 * 1024
ZIP_CAP = 300 * 1024 * 1024
CHUNK = 1 << 20
HOUR = 3600
QUIET = float(os.environ.get("MANICULE_BACKUP_WAIT") or 15)
LONGEST = QUIET * 12
AWAY_WAIT = min(20, QUIET * 2)
AGAIN_WAIT = min(60, QUIET * 4)
CLOSE_WAIT = 15
LOGS = (".record.jsonl", ".maps.jsonl")
COMPANION = re.compile(r"(?i)^(.+?)(\.board\.json|\.record\.jsonl|\.maps\.jsonl|\.received\.json|\.(?:evidence|linked)/.+)$")
JUNK = (".tmp", ".saving", ".part", ".ds_store", "manicule-check")
PRIVATE = ("studio.pick.", "studio.files.here", "studio.tier", "studio.seen-version", "studio.prefs-changed")
FULL_CODES = {39, 112}
OPEN_CODES = {32, 33}
CALM = {
    "/api/bye",
    "/api/render",
    "/api/sharpen",
    "/api/disk",
    "/api/words",
    "/api/storage",
    "/api/library",
    "/api/peek",
    "/api/peek_page",
    "/api/first_page",
    "/api/files_list",
    "/api/files_places",
    "/api/browse",
    "/api/browse_places",
    "/api/backup_info",
    "/api/backup_now",
    "/api/backup_folder",
    "/api/backup_stop",
    "/api/backup_zip",
    "/api/backup_done",
}


class Away(Exception):
    pass


class Full(Exception):
    pass


class Shut(Exception):
    pass


class Twice(Exception):
    pass


class Late(Exception):
    pass


class Moved(Exception):
    pass


class Held(Exception):
    def __init__(self, name, why):
        super().__init__(name)
        self.name = name
        self.why = why


class Item:
    __slots__ = ("size", "time", "path", "data", "online")

    def __init__(self, size, when, path=None, data=None, online=False):
        self.size = size
        self.time = when
        self.path = path
        self.data = data
        self.online = online


def far(path):
    text = os.path.abspath(path)
    return text if sys.platform != "win32" or text.startswith("\\\\") else f"\\\\?\\{text}"


def at(root, rel):
    return os.path.join(root, *rel.split("/")) if rel else root


def key(rel):
    return os.path.normcase(rel)


def day(when=None):
    return time.strftime("%Y-%m-%d", time.localtime(when))


def junk(name, folder):
    lower = name.lower()
    if lower in browse.SKIP or lower.startswith(("~$", "._")) or lower.endswith(JUNK):
        return True
    return folder and lower.startswith(".")


def holds(folder):
    try:
        with os.scandir(folder) as entries:
            return [entry.path for entry in entries if entry.is_dir() and os.path.isfile(os.path.join(entry.path, MARK))]
    except OSError:
        return []


def walk(root, skip=()):
    found, blind, stack = {}, [], [""]
    while stack:
        rel = stack.pop()
        try:
            with os.scandir(at(root, rel)) as entries:
                listed = list(entries)
        except OSError:
            blind.append(rel)
            continue
        for entry in listed:
            name = f"{rel}/{entry.name}" if rel else entry.name
            try:
                info = entry.stat(follow_symlinks=False)
                if browse.linked(entry):
                    continue
            except OSError:
                blind.append(name)
                continue
            folder = stat.S_ISDIR(info.st_mode)
            if junk(entry.name, folder):
                continue
            if folder:
                if key(entry.path) not in skip and not (entry.name == FOLDER and holds(entry.path)):
                    stack.append(name)
            elif stat.S_ISREG(info.st_mode):
                found[name] = Item(info.st_size, info.st_mtime_ns, entry.path, online=browse.cloud(info))
    return found, blind


def near(kept, wanted):
    gap = abs(kept - wanted)
    return gap <= 10_000_000 or (kept % 2_000_000_000 == 0 and gap <= 2_000_000_000)


def digest(path):
    return fileops.digest(path)


def load_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_json(path, data):
    temp = f"{path}.saving"
    with open(temp, "w", encoding="utf-8") as out:
        out.write(json.dumps(data, indent=1, ensure_ascii=False))
        out.flush()
        os.fsync(out.fileno())
    ebfile.replace(temp, path)


def computer():
    name = re.sub(r"\s+", " ", ebfile.leaf(platform.node().split(".")[0])).strip()[:40]
    return name if name and name != "file" else "This computer"


def inside(path, folder):
    return path == folder or folder in path.parents


def volume(path):
    try:
        return os.stat(path).st_dev
    except OSError:
        return 0


def drives():
    if os.environ.get("MANICULE_HOME") or sys.platform != "win32":
        return []
    return [name for name in os.listdrives() if os.path.isdir(name)]


def sticks():
    if os.environ.get("MANICULE_HOME") or sys.platform != "win32":
        return []
    return [{"kind": "usb", "name": item["name"], "path": item["path"]} for item in browse.drives() if item["icon"] == "usb"]


def spent(error):
    return getattr(error, "winerror", None) in FULL_CODES or getattr(error, "errno", None) in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC))


def called(place):
    place = Path(place)
    cloud = storage.cloud_of(place)
    if cloud and storage.same(cloud["root"], place):
        return cloud["name"]
    if place == Path(place.anchor):
        listed = [] if os.environ.get("MANICULE_HOME") else browse.drives()
        return next((item["name"] for item in listed if storage.same(item["path"], place)), str(place))
    return f"{place.name} in {cloud['name']}" if cloud else place.name


class Backup:
    def __init__(self, app):
        self.app = app
        self.file = Path(app.DATA) / "backup.json"
        self.turn = threading.RLock()
        self.hands = threading.RLock()
        self.bell = threading.Condition()
        self.thread = None
        self.guests = []
        self.cut = 0
        self.over = False
        self.deadline = None
        self.first = None
        self.next = 0
        self.busy = False
        self.laps = 0
        self.done = self.total = 0
        self.count = None
        self.sign = None
        self.felt = {}
        self.deep = 0
        self.on = bool(self.load().get("place"))

    def load(self):
        state = load_json(self.file)
        for name in ("roots", "outside"):
            state[name] = [item for item in state.get(name) or [] if isinstance(item, str)] if isinstance(state.get(name), list) else []
        state["places"] = state["places"] if isinstance(state.get("places"), dict) else {}
        return state

    def save(self, state):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.file, state)

    def note(self, **changes):
        state = {**self.load(), **changes}
        self.save(state)
        return state

    def feel(self, **changes):
        self.felt = changes
        with contextlib.suppress(OSError):
            self.note(**changes)

    def part(self, state=None):
        state = state or self.load()
        return Path(state["place"]) / FOLDER / state["part"] if state.get("place") and state.get("part") else None

    def walls(self):
        part = self.part() if self.on else None
        return {part.parent} if part else set()

    def start(self, wait=None):
        if not self.on or self.over:
            return
        with self.bell:
            self.first = self.first or time.monotonic()
            self.next = time.monotonic() + (QUIET / 2 if wait is None else wait)
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self.loop, daemon=True)
                self.thread.start()
            self.bell.notify_all()

    def nudge(self, route=""):
        if not self.on or route in CALM:
            return
        with self.bell:
            now = time.monotonic()
            fresh = self.first is None
            self.first = now if fresh else self.first
            soon = min(now + QUIET, self.first + LONGEST)
            before = self.next
            if not fresh or soon < before:
                self.next = soon
            if self.next < before:
                self.bell.notify_all()

    def loop(self):
        while True:
            with self.bell:
                while not self.over and time.monotonic() < self.next:
                    self.bell.wait(self.next - time.monotonic())
                if self.over and (self.first is None or self.late()):
                    return
                self.first = None
                self.next = time.monotonic() + HOUR
            wait = self.run()
            with self.bell:
                self.next = min(self.next, time.monotonic() + wait)

    def finish(self, wait=CLOSE_WAIT):
        if self.thread is None or not self.thread.is_alive():
            return
        self.deadline = time.monotonic() + wait
        with self.bell:
            self.over = True
            self.bell.notify_all()
        self.thread.join(wait + 2)

    @contextlib.contextmanager
    def aside(self, route=""):
        if route in CALM:
            yield
            return
        self.guests.append(1)
        mine = self.hands.acquire(timeout=3)
        try:
            yield
        finally:
            if mine:
                self.hands.release()
            self.guests.pop()

    @contextlib.contextmanager
    def halted(self):
        self.cut += 1
        self.turn.acquire()
        self.cut -= 1
        try:
            yield
        finally:
            self.turn.release()

    @contextlib.contextmanager
    def alone(self):
        handle = open(self.file.with_name("backup.lock"), "a+b")
        try:
            handle.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            raise Twice()
        try:
            yield
        finally:
            handle.close()

    def run(self):
        with self.turn:
            state = self.load()
            if not state.get("place"):
                return HOUR
            self.busy = True
            self.done = self.total = 0
            sign, self.sign = self.sign, None
            try:
                with self.alone():
                    self.sign = self.sync(state, sign)
            except (Twice, Late):
                return AGAIN_WAIT
            except Moved:
                return QUIET
            except Away:
                self.feel(mood="paused", why="gone" if self.gone(self.load()) else "")
                return AWAY_WAIT
            except Full:
                self.feel(mood="full", why="")
                return AGAIN_WAIT
            except Shut:
                self.feel(mood="shut", why="")
                return AGAIN_WAIT
            except Held as held:
                self.feel(mood="waiting", why=held.why)
                return AGAIN_WAIT
            except Exception as error:
                print(f"Backup stopped: {type(error).__name__}: {error}", flush=True)
                self.feel(mood="waiting", why="this computer has no room left" if spent(error) else "something went wrong")
                return AGAIN_WAIT
            else:
                self.feel(mood="ok", why="", last=int(time.time() * 1000))
                return HOUR
            finally:
                self.busy = False
                self.laps += 1

    def late(self):
        return bool(self.cut) or (self.deadline is not None and time.monotonic() > self.deadline)

    def mark(self, part):
        return load_json(os.path.join(far(part), MARK))

    def reach(self, state):
        place, part = Path(state["place"]), self.part(state)
        if sys.platform == "win32" and state.get("computer") != computer():
            if not place.is_dir():
                raise Away()
            state["id"] = secrets.token_hex(8)
            state["part"] = self.settle(place, state)
            self.note(id=state["id"], computer=computer(), part=state["part"], last=0)
            return far(self.part(state))
        ours = state["id"]
        if self.mark(part).get("id") == ours:
            return far(part)
        for drive in drives():
            there = Path(drive, *place.parts[1:])
            if there != place and self.mark(there / FOLDER / state["part"]).get("id") == ours:
                state["place"] = str(there)
                self.note(place=str(there), volume=volume(there), name=called(there))
                return far(self.part(state))
        if not place.is_dir() or (state.get("volume") and volume(place) != state["volume"]):
            raise Away()
        if not self.mark(part) and os.path.isfile(os.path.join(far(part), MARK)):
            return far(part)
        state["part"] = self.settle(place, state)
        self.note(part=state["part"])
        return far(self.part(state))

    def gone(self, state):
        place = Path(state["place"])
        return not place.is_dir() and place.parent.is_dir() and volume(place.parent) == state.get("volume")

    def settle(self, place, state):
        try:
            return self.claim(place, state["id"])
        except OSError as error:
            raise self.blame(error, state) from error

    def claim(self, place, ident):
        number = 1
        while True:
            name = computer() if number == 1 else f"{computer()} {number}"
            part = Path(far(place / FOLDER / name))
            owner = self.mark(part).get("id")
            if owner == ident:
                return name
            if owner is None and (not part.exists() or not any(part.iterdir())):
                part.mkdir(parents=True, exist_ok=True)
                self.stamp(str(part), {"id": ident, "updated": 0, "count": 0})
                return name
            number += 1

    def stamp(self, part, facts):
        write_json(os.path.join(part, MARK), {"app": "Manicule", "kind": "backup", "format": 1, "computer": computer(), **facts})

    def blame(self, error, state):
        if spent(error):
            return Full()
        if not os.path.isfile(os.path.join(far(self.part(state)), MARK)) and not (Path(state["place"]).is_dir() and isinstance(error, PermissionError)):
            return Away()
        return Shut()

    def vet(self, raw):
        app = self.app
        try:
            place = browse.clean(raw, "dir")
        except ValueError as error:
            raise fileops.Refused(str(error))
        for step in (place, *place.parents):
            if step.name == FOLDER and (holds(step) or step == place):
                place = step.parent
                break
        docs = Path(app.ESSAYS).resolve()
        if inside(place, docs):
            raise fileops.Refused("Choose a folder outside your documents")
        if inside(docs, place):
            raise fileops.Refused("Your documents are in that folder. Choose another one")
        if any(inside(place, wall) for wall in fileops.kept_out(app)) or fileops.walled(app, place):
            raise fileops.Refused("Manicule can't save there. Choose another folder")
        return place

    def choose(self, raw):
        place = self.vet(raw)
        with self.halted():
            state = self.load()
            ident = state.get("id")
            if not ident or state.get("computer") != computer():
                ident = secrets.token_hex(8)
            try:
                part = self.claim(place, ident)
            except OSError as error:
                raise fileops.Refused("There is no room left there" if spent(error) else "Manicule can't save there. Choose another folder")
            moved = state.get("place") != str(place) or state.get("part") != part
            docs = Path(self.app.ESSAYS)
            state.update(id=ident, computer=computer(), place=str(place), part=part, name=called(place), volume=volume(place))
            state["same"] = bool(docs.is_dir() and volume(docs) == volume(place) and not storage.cloud_of(place))
            if moved:
                state.update(last=0, mood="", why="")
            self.save(state)
            self.felt = {}
            self.sign = None
            self.on = True
        self.start(0)
        return self.info()

    def stop(self):
        self.on = False
        with self.halted():
            state = self.load()
            kept = {name: state[name] for name in ("id", "computer", "filed", "roots", "outside", "places") if name in state}
            self.save(kept)
            self.felt = {}
            self.sign = None
        with self.bell:
            self.first = None
            self.bell.notify_all()
        return self.info()

    def now(self, wait=8):
        if not self.on:
            return {**self.info(), "ok": False, "error": "Choose where to back up first"}
        goal = self.laps + (2 if self.busy else 1)
        self.sign = None
        self.start(0)
        end = time.monotonic() + wait
        while time.monotonic() < end and self.laps < goal:
            time.sleep(0.05)
        info = self.info()
        return {**info, "ok": info["state"] in ("ok", "busy")}

    def settings(self):
        app = self.app
        try:
            when = app.PREFS.stat().st_mtime_ns
        except OSError:
            return None
        prefs = {name: value for name, value in load_json(app.PREFS).items() if isinstance(name, str) and not name.startswith(PRIVATE)}
        data = json.dumps(prefs, indent=1, ensure_ascii=False).encode("utf-8")
        return Item(len(data), when, data=data) if prefs else None

    def outside(self, state, base):
        walls = {Path(self.app.DATA).resolve(), base}
        for raw in [*state["outside"], *self.app.STATE.stored()]:
            path = Path(raw)
            try:
                path = path.resolve()
            except OSError:
                continue
            if path.suffix.lower() != ".txt" or any(inside(path, wall) for wall in walls) or any(step.name == FOLDER and holds(step) for step in path.parents):
                continue
            yield path

    def label(self, state, folder):
        places = state["places"]
        known = next((name for name, value in places.items() if key(value) == key(str(folder))), None)
        if known:
            return known
        stem = ebfile.leaf(folder.name or folder.drive or "Folder")
        name, number = stem, 2
        while name in places:
            name, number = f"{stem} {number}", number + 1
        places[name] = str(folder)
        return name

    def companions(self, path):
        yield path.name, path
        for item in ebfile.sidecars(path).values():
            if item.is_dir() and not fileops.link(item):
                for rel in walk(far(item))[0]:
                    yield f"{item.name}/{rel}", item / rel
            elif item.is_file():
                yield item.name, item
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            return
        yield from ebfile.assets(path, text)

    def collect(self, state):
        app = self.app
        base = Path(app.ESSAYS).resolve()
        wanted, blind, docs = {}, [], []
        if base.is_dir():
            skip = {key(far(folder)) for folder in fileops.kept_out(app)}
            found, lost = walk(far(base), skip)
            wanted.update({f"{DOCS}/{rel}": item for rel, item in found.items()})
            blind += [f"{DOCS}/{rel}".rstrip("/") for rel in lost]
            docs += [(rel, str(base.joinpath(*rel.split("/")))) for rel in found if rel.lower().endswith(".txt") and not self.owned(rel, found)]
            if str(base) not in state["roots"]:
                state["roots"] = [str(base), *state["roots"]][:8]
        elif state["roots"]:
            blind += [DOCS, VERSIONS]
        self.count = len(docs)
        kept = []
        for path in dict.fromkeys(self.outside(state, base)):
            name = self.label(state, path.parent)
            if not path.is_file():
                if not os.path.isdir(path.anchor):
                    kept.append(str(path))
                    blind += [f"{OTHER}/{name}", f"{VERSIONS}/{OTHER}/{name}"]
                continue
            kept.append(str(path))
            for rel, item in self.companions(path):
                try:
                    info = os.stat(far(item))
                except OSError:
                    blind.append(f"{OTHER}/{name}/{rel}")
                    continue
                wanted[f"{OTHER}/{name}/{rel}"] = Item(info.st_size, info.st_mtime_ns, far(item), online=browse.cloud(info))
            docs.append((f"{OTHER}/{name}/{path.name}", str(path)))
        state["outside"] = kept
        try:
            names = {name.lower(): name for name in os.listdir(app.BACKUPS)}
        except OSError:
            names = {}
        for rel, path in docs:
            name = names.get(app.versions_folder(path).name.lower())
            if name:
                found, lost = walk(far(Path(app.BACKUPS) / name))
                wanted.update({f"{VERSIONS}/{rel[:-4]}/{file}": item for file, item in found.items()})
                blind += [f"{VERSIONS}/{rel[:-4]}"] if lost else []
        if Path(app.OWN_TEMPLATES).is_dir():
            found, lost = walk(far(app.OWN_TEMPLATES))
            wanted.update({f"{TEMPLATES}/{rel}": item for rel, item in found.items()})
            blind += [TEMPLATES] if lost else []
        prefs = self.settings()
        if prefs:
            wanted[f"{SETTINGS}/prefs.json"] = prefs
        try:
            info = os.stat(app.CHECKS)
            wanted[f"{SETTINGS}/checks.json"] = Item(info.st_size, info.st_mtime_ns, str(app.CHECKS))
        except OSError:
            pass
        return wanted, blind

    def owned(self, rel, found):
        match = COMPANION.match(rel)
        return bool(match and f"{match[1]}.txt" in found)

    def still(self, state, rel):
        top, _, rest = rel.partition("/")
        if top == DOCS:
            paths = [at(far(root), rest) for root in state["roots"]]
        elif top == OTHER:
            name, _, rest = rest.partition("/")
            paths = [at(far(state["places"][name]), rest)] if state["places"].get(name) else []
        elif top == VERSIONS:
            head = rest.rpartition("/")[0]
            return self.still(state, f"{head if head.startswith(OTHER) else f'{DOCS}/{head}'}.txt")
        else:
            return False
        return any(os.path.lexists(path) or not os.path.isdir(Path(path).anchor) for path in paths)

    def sync(self, state, before):
        part = self.reach(state)
        wanted, blind = self.collect(state)
        sign = hash(tuple(sorted((rel, item.size, item.time) for rel, item in wanted.items())))
        if sign == before and time.monotonic() - self.deep < HOUR:
            return sign
        have, unread = {}, []
        for top in TOPS:
            if os.path.isdir(os.path.join(part, top)):
                found, lost = walk(os.path.join(part, top))
                have.update({key(f"{top}/{rel}"): (f"{top}/{rel}", item) for rel, item in found.items()})
                unread += lost
        if unread:
            raise self.blame(OSError(errno.EACCES, "unreadable"), state)
        loose = bool(state.get("loose"))

        def settled(rel, item):
            kept = have.get(key(rel))
            if not kept or kept[1].size != item.size or kept[0] != rel:
                return False
            return near(kept[1].time, item.time) or (loose and kept[1].time > item.time)

        todo = [rel for rel, item in wanted.items() if not settled(rel, item)]
        names = {key(rel) for rel in wanted}
        folders = {rel.rpartition("/")[0] for rel in wanted if rel.startswith(f"{VERSIONS}/")}
        gone = [rel for name, (rel, _) in have.items() if name not in names and not any(rel == item or rel.startswith(f"{item}/") for item in blind)]
        self.total = len(todo)
        held = []
        self.follow(part, wanted, have, todo, gone)
        for rel in gone:
            if self.late():
                raise Late()
            head = rel.rpartition("/")[0]
            try:
                if rel.startswith(f"{VERSIONS}/") and head in folders:
                    os.unlink(at(part, rel))
                elif not self.still(state, rel):
                    self.shelve(part, DELETED, rel)
            except OSError as error:
                self.refuse(error, state, rel, held)
        self.prune(part, gone)
        moved = False
        order = sorted(todo, key=lambda rel: (not rel.lower().endswith(".txt") or rel.startswith(VERSIONS), wanted[rel].size))
        try:
            for rel in order:
                if self.late():
                    raise Late()
                try:
                    self.put(part, state, rel, wanted[rel], have.get(key(rel)))
                except Moved:
                    moved = True
                except Held as error:
                    held.append(error)
                self.done += 1
        finally:
            with contextlib.suppress(OSError):
                os.unlink(os.path.join(part, DRAFT))
        self.expire(part)
        marked = self.mark(part)
        facts = {"id": state["id"], "documents": str(Path(self.app.ESSAYS)), "places": state["places"], "count": self.count or 0}
        if todo or gone or day(marked.get("updated", 0) / 1000) != day() or any(marked.get(name) != value for name, value in facts.items()):
            try:
                self.stamp(part, {**facts, "updated": int(time.time() * 1000)})
            except OSError as error:
                raise self.blame(error, state) from error
        self.note(roots=state["roots"], outside=state["outside"], places=state["places"], loose=bool(state.get("loose")))
        if held:
            raise Held(held[0].name, held[0].why if len(held) == 1 else f"{len(held)} files could not be copied yet")
        if any(item == DOCS for item in blind):
            raise Held("", "your documents folder is not there")
        if blind:
            raise Held("", f"{blind[0].rpartition('/')[2]} could not be read")
        if moved:
            raise Moved()
        self.deep = time.monotonic()
        return sign

    def refuse(self, error, state, rel, held):
        blamed = self.blame(error, state)
        if isinstance(blamed, Shut):
            held.append(Held(rel, f"{rel.rpartition('/')[2]} is open in another program"))
            return
        raise blamed from error

    def follow(self, part, wanted, have, todo, gone):
        lost = {}
        for rel in gone:
            item = have[key(rel)][1]
            lost.setdefault((rel.partition("/")[0], os.path.splitext(rel)[1].lower(), item.size), []).append((rel, item))
        for rel in list(todo):
            item = wanted[rel]
            kept = have.get(key(rel))
            if kept and kept[0] != rel:
                with contextlib.suppress(OSError):
                    os.replace(at(part, kept[0]), at(part, rel))
                    have[key(rel)] = (rel, kept[1])
                    if kept[1].size == item.size and near(kept[1].time, item.time):
                        todo.remove(rel)
                continue
            if kept or not item.path or not item.size or item.online:
                continue
            for old, twin in lost.get((rel.partition("/")[0], os.path.splitext(rel)[1].lower(), item.size), []):
                if old not in gone or twin.online or abs(twin.time - item.time) > 10_000_000:
                    continue
                with contextlib.suppress(OSError):
                    if digest(twin.path) != digest(item.path):
                        continue
                    os.makedirs(os.path.dirname(at(part, rel)), exist_ok=True)
                    os.replace(at(part, old), at(part, rel))
                    todo.remove(rel)
                    gone.remove(old)
                    self.prune(part, [old])
                    break

    def prune(self, part, rels):
        for rel in rels:
            head = rel.rpartition("/")[0]
            while "/" in head:
                try:
                    os.rmdir(at(part, head))
                except OSError:
                    break
                head = head.rpartition("/")[0]

    def shelve(self, part, kind, rel):
        rest = rel.partition("/")[2] if rel.startswith(f"{DOCS}/") else rel
        target = Path(at(part, f"{kind}/{day()}/{rest}"))
        os.makedirs(target.parent, exist_ok=True)
        if target.exists():
            stem = f"{target.stem} ({time.strftime('%H.%M')})"
            fresh, number = target.with_name(f"{stem}{target.suffix}"), 2
            while fresh.exists():
                fresh, number = target.with_name(f"{stem} {number}{target.suffix}"), number + 1
            target = fresh
        ebfile.replace(at(part, rel), target)

    def worth(self, rel, old, item):
        if rel.startswith((f"{SETTINGS}/", f"{VERSIONS}/")) or not old.size:
            return False
        lower = rel.lower()
        if lower.endswith(LOGS):
            return item.size < old.size
        if not lower.endswith(".txt") and old.size > OLD_CAP:
            return False
        return day(old.time / 1e9) != day() or (old.size > 200 and item.size < old.size / 2)

    def chunks(self, rel, item, polite=True):
        name = rel.rpartition("/")[2]
        if item.data is not None:
            yield item.data
            return
        try:
            info = os.stat(item.path)
            item.size, item.time = info.st_size, info.st_mtime_ns
            with open(item.path, "rb") as source:
                while chunk := source.read(CHUNK):
                    if polite and self.guests:
                        raise Twice()
                    if polite and self.late():
                        raise Late()
                    yield chunk
            info = os.stat(item.path)
        except FileNotFoundError:
            raise Moved()
        except OSError as error:
            if item.online:
                raise Held(name, f"{name} is only online")
            busy = isinstance(error, PermissionError) or getattr(error, "winerror", None) in OPEN_CODES
            raise Held(name, f"{name} is open in another program" if busy else f"{name} could not be read")
        if info.st_size != item.size or info.st_mtime_ns != item.time:
            raise Moved()

    def draft(self, part, rel, item):
        temp = os.path.join(part, DRAFT)
        hashed = hashlib.sha256()
        room = shutil.disk_usage(part)
        if room.free - item.size < (5 * CHUNK if item.size < CHUNK else min(200 * CHUNK, room.total // 100)):
            raise Full()
        with open(temp, "wb") as out:
            with self.hands:
                for chunk in self.chunks(rel, item):
                    hashed.update(chunk)
                    out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        if digest(temp) != hashed.hexdigest():
            raise OSError(errno.EIO, "The copy did not match")
        os.utime(temp, ns=(item.time, item.time))
        return temp, hashed.hexdigest()

    def put(self, part, state, rel, item, kept):
        while True:
            while self.guests:
                time.sleep(0.02)
            try:
                temp, hashed = self.draft(part, rel, item)
                break
            except Twice:
                continue
            except OSError as error:
                raise self.blame(error, state) from error
        target = at(part, rel)
        try:
            if kept and kept[1].size == item.size and not kept[1].online and digest(target) == hashed:
                os.utime(target, ns=(item.time, item.time))
                return
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if kept and self.worth(rel, kept[1], item):
                self.shelve(part, EARLIER, rel)
            ebfile.replace(temp, target)
            if not state.get("loose") and not near(os.stat(target).st_mtime_ns, item.time):
                state["loose"] = True
        except OSError as error:
            held = []
            self.refuse(error, state, rel, held)
            raise held[0] from error

    def expire(self, part):
        oldest = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
        for kind in (DELETED, EARLIER):
            folder = Path(part) / kind
            for item in sorted(folder.iterdir()) if folder.is_dir() else []:
                if re.fullmatch(r"\d{4}-\d\d-\d\d", item.name) and item.name < oldest and item.is_dir() and not fileops.link(item):
                    shutil.rmtree(item, ignore_errors=True)

    def documents(self):
        base = Path(self.app.ESSAYS)
        return sum(1 for _ in base.rglob("*.txt")) if base.is_dir() else 0

    def offers(self):
        out = []
        for item in [*({"kind": found["kind"], "name": found["name"], "path": found["root"]} for found in storage.clouds()), *sticks()]:
            try:
                self.vet(item["path"])
            except fileops.Refused:
                continue
            out.append(item)
        return out

    def found(self, state):
        out = []
        places = [{"name": item["name"], "path": item["root"]} for item in storage.clouds()] + sticks()
        if state.get("place"):
            places.append({"name": state.get("name") or "", "path": state["place"]})
        seen = set()
        for place in places:
            for part in holds(os.path.join(place["path"], FOLDER)):
                marked = self.mark(part)
                if key(part) in seen or not marked.get("updated"):
                    continue
                seen.add(key(part))
                own = marked.get("id") == state.get("id")
                out.append(
                    {
                        "name": str(marked.get("computer") or Path(part).name),
                        "place": place["name"],
                        "path": part,
                        "last": marked["updated"],
                        "count": marked.get("count") or 0,
                        "own": own,
                    }
                )
        return sorted(out, key=lambda item: -item["last"])

    def info(self):
        state = {**self.load(), **self.felt}
        on = bool(state.get("place"))
        answer = {
            "paths": True,
            "canFolder": True,
            "last": state.get("last" if on else "filed") or 0,
            "folder": state.get("name") or "" if on else "",
            "state": "off",
            "ready": False,
            "count": self.count if on and self.count is not None else self.documents(),
        }
        if on:
            mood = state.get("mood") or "busy"
            if self.busy and (mood != "ok" or not state.get("last")):
                mood = "busy"
            answer.update(state=mood, ready=mood == "ok", why=state.get("why") or "", path=str(self.part(state)), same=bool(state.get("same")), done=self.done, total=self.total)
        if not self.busy:
            answer.update(places=self.offers(), found=self.found(state))
        return answer

    def archive(self, out):
        state = self.load()
        wanted, blind = self.collect(state)
        if blind:
            raise fileops.Refused("Some of your documents can't be read right now")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as bundle:
            for rel, item in sorted(wanted.items()):
                name = f"{WEB}/{rel.partition('/')[2]}" if rel.startswith(f"{DOCS}/") else rel
                entry = zipfile.ZipInfo(name, time.localtime(max(item.time / 1e9, 315619200))[:6])
                entry.compress_type = zipfile.ZIP_DEFLATED
                try:
                    with bundle.open(entry, "w", force_zip64=True) as into:
                        for chunk in self.chunks(rel, item, False):
                            into.write(chunk)
                except Held as held:
                    raise fileops.Refused(held.why[:1].upper() + held.why[1:])
                except Moved:
                    raise fileops.Refused("Something changed while saving. Try again")
            facts = {
                "app": "Manicule",
                "kind": "backup",
                "format": 1,
                "computer": computer(),
                "id": state.get("id") or "",
                "documents": str(Path(self.app.ESSAYS)),
                "places": state["places"],
                "updated": int(time.time() * 1000),
                "count": self.count or 0,
            }
            bundle.writestr(MARK, json.dumps(facts, indent=1, ensure_ascii=False))
        return self.count or 0, sum(item.size for item in wanted.values())

    def zip(self, raw=None):
        name = f"Manicule backup {day()}.zip"
        with self.halted():
            if not raw:
                if sum(item.size for item in self.collect(self.load())[0].values()) > ZIP_CAP:
                    raise fileops.Refused("That is too much for one file. Back up to a folder instead")
                out = io.BytesIO()
                count, _ = self.archive(out)
                data = out.getvalue()
                return {"name": name, "data": base64.b64encode(data).decode("ascii"), "count": count, "size": len(data)}
            target = Path(str(raw))
            if not target.is_absolute() or not target.parent.is_dir():
                raise fileops.Refused("Choose a folder that exists")
            if target.suffix.lower() != ".zip":
                target = target.with_name(f"{target.name}.zip")
            temp = target.with_name(f"{target.name}.saving")
            try:
                with open(temp, "wb") as out:
                    count, _ = self.archive(out)
                    out.flush()
                    os.fsync(out.fileno())
                with zipfile.ZipFile(temp) as bundle:
                    if bundle.testzip():
                        raise OSError(errno.EIO, "The copy did not match")
                size = temp.stat().st_size
                ebfile.replace(temp, target)
            finally:
                temp.unlink(missing_ok=True)
            self.filed()
            return {"name": target.name, "path": str(target), "count": count, "size": size}

    def filed(self):
        self.note(filed=int(time.time() * 1000))
        return self.info()

    def restore(self, raw=None, data=None, deleted=False):
        import restore

        with self.halted():
            answer = restore.run(self.app, raw, data, deleted)
            self.sign = None
        self.nudge()
        return answer


def answer(app, handler, route, body):
    if not browse.local(handler):
        return {"error": "Not allowed"}, 403
    backup = app.BACKUP
    try:
        if route == "/api/backup_info":
            return backup.info(), 200
        if route == "/api/backup_folder":
            return backup.choose(body.get("path")), 200
        if route == "/api/backup_now":
            return backup.now(), 200
        if route == "/api/backup_stop":
            return backup.stop(), 200
        if route == "/api/backup_zip":
            return backup.zip(body.get("path")), 200
        if route == "/api/backup_done":
            return backup.filed(), 200
        if route == "/api/backup_restore":
            return backup.restore(body.get("path"), body.get("data"), bool(body.get("deleted"))), 200
    except fileops.Refused as error:
        return {"error": str(error)}, 200
    except OSError as error:
        return {"error": "There is no room left on that disk" if spent(error) else fileops.plain(error)}, 200
    return {"error": "Unknown"}, 404
