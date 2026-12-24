import base64
import errno
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "engine"))

os.environ["MANICULE_REVEAL"] = "off"
CLOUD_KEYS = ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
SHOTS = Path(os.environ.get("BACKUP_SHOTS") or Path(tempfile.gettempdir()) / "manicule-backup-shots")
WINDOWS = sys.platform == "win32"

import backup  # noqa: E402
import browse  # noqa: E402
import fileops  # noqa: E402
import restore  # noqa: E402
import storage  # noqa: E402

backup.computer = lambda: "TEST-LAPTOP"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def snapshot(folder):
    folder = Path(backup.far(folder))
    return {file.relative_to(folder).as_posix(): digest(file) for file in sorted(folder.rglob("*")) if file.is_file()}


def names(folder):
    return sorted(snapshot(folder)) if Path(folder).is_dir() else []


class Laptop:
    def __init__(self, root, name="laptop", essays=None):
        self.root = Path(root) / name
        self.home = Path(root) / "home"
        data = self.root / "data"
        essays = Path(essays) if essays else self.root / "Documents" / "Manicule"
        for folder in (data / "backups", data / "thumbs", essays):
            folder.mkdir(parents=True, exist_ok=True)
        app = self.app = SimpleNamespace()
        app.ESSAYS = essays.resolve()
        app.DATA = data.resolve()
        app.BACKUPS = app.DATA / "backups"
        app.THUMBS = app.DATA / "thumbs"
        app.PREFS = app.DATA / "prefs.json"
        app.CHECKS = app.DATA / "checks.json"
        app.OWN_TEMPLATES = app.DATA / "templates"
        app.PREFS_LOCK = threading.Lock()
        app.recent = []
        app.STATE = SimpleNamespace(stored=lambda: list(app.recent), path=None)
        app.versions_folder = self.versions
        app.shifted = self.shifted
        app.BACKUP = self.backup = backup.Backup(app)
        self.backup.start = lambda wait=None: None

    def versions(self, path):
        path = Path(path)
        mark = hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:8]
        return self.app.BACKUPS / f"{re.sub(r'[^A-Za-z0-9 _-]+', '', path.stem)[:40]}-{mark}"

    def shifted(self, data, moved, nested=True):
        text = json.dumps(data)
        for old, new in moved.items():
            for depth in range(2):
                old, new = json.dumps(old)[1:-1], json.dumps(new)[1:-1]
                text = text.replace(old, new)
        return json.loads(text)

    def write(self, name, text, when=None):
        path = Path(name) if Path(name).is_absolute() else self.app.ESSAYS / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        if when:
            os.utime(path, (when, when))
        return path

    def past(self, name, stamp="2026-12-14 10-00-00", text="older words"):
        folder = self.versions(self.app.ESSAYS / name)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{stamp}.txt").write_text(text, encoding="utf-8")
        (folder / "history.json").write_text(json.dumps({"names": {f"{stamp}.txt": "First draft"}}), encoding="utf-8")
        return folder

    def fill(self):
        self.write("History.txt", "title: History\n---\n\nWords about the past.\n" * 20)
        self.write("History.record.jsonl", '{"t": 1}\n{"t": 2}\n')
        self.write("History.board.json", '{"cards": [1]}')
        self.write("History.evidence/e1.json", '{"quote": "kept"}')
        self.write("Lab/Report.txt", "title: Report\r\n---\r\n\r\nMethod.\r\n")
        self.write("Lab/Report.record.jsonl", '{"t": 3}\n')
        self.write("Lab/assets/graph.png", b"\x89PNG" + bytes(range(256)) * 40)
        self.write("Lab/data/numbers.csv", "a,b\n1,2\n")
        self.past("History.txt")
        self.past("Lab/Report.txt", "2026-12-15 09-30-00", "older report")
        self.app.PREFS.write_text(
            json.dumps(
                {
                    "studio.theme": "ink",
                    "studio.pick.image": "C:/Pictures",
                    "studio.where": json.dumps({str(self.app.ESSAYS / "History.txt"): {"pos": 7, "paper": {"url": "/thumb/old.webp?t=1"}}}),
                }
            ),
            encoding="utf-8",
        )
        self.app.CHECKS.write_text(json.dumps({str(self.app.ESSAYS / "History.txt"): {"task": "essay"}}), encoding="utf-8")
        self.app.OWN_TEMPLATES.mkdir(exist_ok=True)
        (self.app.OWN_TEMPLATES / "Mine.txt").write_text(f"title:\ncover-logo: {self.app.ESSAYS / 'Lab' / 'assets' / 'graph.png'}\n---\n", encoding="utf-8")
        (self.app.OWN_TEMPLATES / "Mine.webp").write_bytes(b"picture")
        (self.app.THUMBS / "x.webp").write_bytes(b"thumb")
        (self.app.DATA / "studio.log").write_text("log", encoding="utf-8")
        return self

    def place(self, path):
        Path(path).mkdir(parents=True, exist_ok=True)
        self.backup.choose(str(path))
        return self.run()

    def run(self):
        self.backup.run()
        return self.backup.info()

    @property
    def part(self):
        return self.backup.part()


class World:
    def __enter__(self):
        self.root = Path(tempfile.mkdtemp(prefix="manicule-backup-")).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.saved = {name: os.environ.get(name) for name in (*CLOUD_KEYS, "MANICULE_HOME", "MANICULE_TRASH")}
        for name in CLOUD_KEYS:
            os.environ.pop(name, None)
        os.environ["MANICULE_HOME"] = str(self.home)
        os.environ["MANICULE_TRASH"] = str(self.root / "Recycle Bin")
        self.stick = self.root / "stick"
        self.stick.mkdir()
        return self

    def __exit__(self, *args):
        for name, value in self.saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        shutil.rmtree(backup.far(self.root), ignore_errors=True)

    def cloud(self, name="OneDrive"):
        folder = self.home / name
        folder.mkdir(exist_ok=True)
        return folder


class Patch:
    def __init__(self, owner, name, value):
        self.owner, self.name, self.value = owner, name, value

    def __enter__(self):
        self.kept = getattr(self.owner, self.name)
        setattr(self.owner, self.name, self.value)

    def __exit__(self, *args):
        setattr(self.owner, self.name, self.kept)


def refused(work, *args):
    try:
        work(*args)
    except fileops.Refused as error:
        return str(error)
    return ""


def day_ago(days):
    return time.time() - days * 86400


def test_a_new_laptop_gets_everything_back():
    with World() as world:
        old = Laptop(world.root, "old").fill()
        info = old.place(world.stick)
        check(info["state"] == "ok" and info["ready"] and info["last"] and info["folder"] == "stick", f"the backup should be complete: {info}")
        check((old.part / "Documents" / "History.txt").read_bytes() == (old.app.ESSAYS / "History.txt").read_bytes(), "texts should be readable in the backup")
        kept = " ".join(names(old.part))
        check(
            "thumb" not in kept and "log" not in kept and "studio.pick" not in (old.part / "Settings" / "prefs.json").read_text(encoding="utf-8"),
            f"caches and logs stay out: {kept}",
        )
        new = Laptop(world.root, "new")
        answer = new.backup.restore(str(world.stick))
        check(answer["documents"] == 2 and not answer["copies"] and not answer["failed"] and answer["settings"], f"two documents should come back: {answer}")
        check(snapshot(new.app.ESSAYS) == snapshot(old.app.ESSAYS), "every document and companion should be the same, byte for byte")
        for name in ("History.txt", "Lab/Report.txt"):
            check(snapshot(new.versions(new.app.ESSAYS / name)) == snapshot(old.versions(old.app.ESSAYS / name)), f"the history of {name} should follow to the new place")
        prefs = json.loads(new.app.PREFS.read_text(encoding="utf-8"))
        check(prefs["studio.theme"] == "ink" and str(new.app.ESSAYS / "History.txt") in json.loads(prefs["studio.where"]), f"settings should point at the new place: {prefs}")
        check(json.loads(prefs["studio.where"])[str(new.app.ESSAYS / "History.txt")] == {"pos": 7}, "the reading place comes back without the old laptop's cover picture")
        check(str(new.app.ESSAYS / "History.txt") in json.loads(new.app.CHECKS.read_text(encoding="utf-8")), "ticked checks should follow")
        check(
            str(new.app.ESSAYS / "Lab" / "assets" / "graph.png") in (new.app.OWN_TEMPLATES / "Mine.txt").read_text(encoding="utf-8"),
            "a template should find its picture on the new laptop",
        )
        check((new.app.OWN_TEMPLATES / "Mine.webp").read_bytes() == b"picture", "the template picture should come back")
        again = new.backup.restore(str(world.stick))
        check(not again["added"] and not again["copies"] and not again["failed"], f"a second restore should add nothing: {again}")


def test_only_changes_are_copied():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        copied = []
        real = backup.Backup.draft
        with Patch(backup.Backup, "draft", lambda self, part, rel, item: copied.append(rel) or real(self, part, rel, item)):
            lap.backup.sign = None
            lap.run()
            check(not copied, f"nothing changed, nothing should be copied: {copied}")
            lap.write("Lab/Report.txt", "title: Report\n---\n\nMethod and results, now longer.\n")
            check(lap.run()["state"] == "ok", "the change should be backed up")
        check(copied == ["Documents/Lab/Report.txt"], f"only the changed document should be copied: {copied}")


def test_deleted_and_emptied_documents_stay():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        whole = (lap.app.ESSAYS / "History.txt").read_bytes()
        lap.write("History.txt", "title: History\n---\n")
        shutil.rmtree(lap.app.ESSAYS / "Lab")
        shutil.rmtree(lap.versions(lap.app.ESSAYS / "Lab/Report.txt"))
        check(lap.run()["state"] == "ok", "the backup should go on")
        today = backup.day()
        check((lap.part / "Earlier copies" / today / "History.txt").read_bytes() == whole, "an emptied document should keep its full text")
        gone = lap.part / "Deleted" / today
        check((gone / "Lab" / "Report.txt").is_file() and (gone / "Lab" / "assets" / "graph.png").is_file(), f"a deleted folder should stay in the backup: {names(gone)}")
        check((gone / "Version history" / "Lab" / "Report" / "2026-12-15 09-30-00.txt").is_file(), "its history should stay too")
        check(not (lap.part / "Documents" / "Lab").exists(), "the live part should match the documents")
        answer = lap.backup.restore(str(lap.part))
        check(answer["deleted"] == 1 and not (lap.app.ESSAYS / "Lab").exists(), f"a restore should say what else is there: {answer}")
        answer = lap.backup.restore(str(lap.part), deleted=True)
        check(
            answer["documents"] == 1 and (lap.app.ESSAYS / "Lab" / "Report.txt").is_file() and (lap.app.ESSAYS / "Lab" / "Report.record.jsonl").is_file(),
            f"deleted documents should come back when asked: {answer}",
        )
        check((lap.versions(lap.app.ESSAYS / "Lab/Report.txt") / "2026-12-15 09-30-00.txt").is_file(), "with their history")
        old = lap.part / "Deleted" / "2020-01-01"
        old.mkdir()
        (old / "Ancient.txt").write_text("x", encoding="utf-8")
        week = time.strftime("%Y-%m-%d", time.localtime(day_ago(20)))
        (lap.part / "Deleted" / week).mkdir()
        lap.backup.sign = None
        lap.run()
        check(not old.exists() and (lap.part / "Deleted" / week).is_dir(), "only what is older than 30 days should leave")


def test_a_changed_document_keeps_one_copy_a_day():
    with World() as world:
        lap = Laptop(world.root)
        lap.write("Essay.txt", "title: Essay\n---\n\nMonday words.\n", day_ago(2))
        lap.write("Essay.record.jsonl", '{"t": 1}\n', day_ago(2))
        lap.place(world.stick)
        for number in range(3):
            lap.write("Essay.txt", f"title: Essay\n---\n\nMonday words and more, take {number}.\n")
            lap.write("Essay.record.jsonl", '{"t": 1}\n' * (number + 2))
            lap.run()
        kept = names(lap.part / "Earlier copies")
        check(kept == [f"{backup.day()}/Essay.txt"], f"one copy for the day and no copies of the growing record: {kept}")
        check("Monday words.\n" in (lap.part / "Earlier copies" / kept[0]).read_text(encoding="utf-8"), "it should be the text from before today")


def test_a_rename_is_not_a_deletion():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        os.rename(lap.app.ESSAYS / "Lab", lap.app.ESSAYS / "Physics")
        os.rename(lap.versions(lap.app.ESSAYS / "Lab/Report.txt"), lap.versions(lap.app.ESSAYS / "Physics/Report.txt"))
        check(lap.run()["state"] == "ok", "a renamed folder should be backed up")
        check((lap.part / "Documents" / "Physics" / "assets" / "graph.png").is_file() and not (lap.part / "Documents" / "Lab").exists(), "the backup should follow the new name")
        check((lap.part / "Version history" / "Physics" / "Report" / "2026-12-15 09-30-00.txt").is_file(), "so should the history")
        check(not (lap.part / "Deleted").exists(), f"nothing was deleted: {names(lap.part / 'Deleted')}")
        if WINDOWS:
            os.rename(lap.app.ESSAYS / "History.txt", lap.app.ESSAYS / "HISTORY.txt")
            lap.run()
            check("HISTORY.txt" in os.listdir(lap.part / "Documents"), f"a change of case should follow too: {os.listdir(lap.part / 'Documents')}")


def test_moving_the_documents_folder_deletes_nothing():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        before = snapshot(lap.part / "Documents")
        fresh = world.root / "elsewhere"
        fresh.mkdir()
        lap.app.ESSAYS = fresh
        lap.write("New.txt", "title: New\n---\n\nWords.\n")
        lap.run()
        after = snapshot(lap.part / "Documents")
        check(after.pop("New.txt", None) and after == before, "documents still on this laptop must stay in the backup")
        check(not (lap.part / "Deleted").exists(), "and must not count as deleted")


def test_a_missing_documents_folder_is_not_a_deletion():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        before = snapshot(lap.part / "Documents")
        last = lap.backup.info()["last"]
        os.rename(lap.app.ESSAYS, world.root / "unplugged")
        info = lap.run()
        check(info["state"] == "waiting" and not info["ready"] and "documents folder" in info["why"] and info["last"] == last, f"the backup should say why it waits: {info}")
        check(snapshot(lap.part / "Documents") == before, "nothing should leave the backup")
        os.rename(world.root / "unplugged", lap.app.ESSAYS)
        check(lap.run()["ready"], "it should go on when the folder is back")


def test_an_unplugged_stick_pauses_and_comes_back():
    with World() as world:
        lap = Laptop(world.root).fill()
        last = lap.place(world.stick)["last"]
        os.rename(world.stick, world.root / "pocket")
        lap.write("History.txt", "title: History\n---\n\nWritten without the stick.\n")
        info = lap.run()
        check(info["state"] == "paused" and not info["ready"] and info["last"] == last, f"an unplugged stick should pause the backup: {info}")
        check(not world.stick.exists(), "the missing place must not be made up")
        os.rename(world.root / "pocket", world.stick)
        info = lap.run()
        check(info["ready"] and info["last"] > last, f"it should resume by itself: {info}")
        check(b"without the stick" in (lap.part / "Documents" / "History.txt").read_bytes(), "with the words written meanwhile")


def test_a_stick_with_a_new_letter_is_found():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        state = lap.backup.load()
        moved = world.root / "F"
        os.rename(world.stick, moved)
        real = backup.Path

        class Drive:
            def __new__(cls, first, *rest):
                return real(moved) if first == "F:\\" else real(first, *rest)

        with Patch(backup, "drives", lambda: ["F:\\"]), Patch(backup, "Path", Drive):
            lap.backup.run()
        check(lap.backup.load()["place"] == str(moved) and lap.backup.info()["ready"], f"the same stick under another letter should be used: {lap.backup.load()} {state}")


def test_the_loop_retries_by_itself():
    with World() as world, Patch(backup, "QUIET", 0.3), Patch(backup, "LONGEST", 1.2), Patch(backup, "AWAY_WAIT", 0.4), Patch(backup, "AGAIN_WAIT", 0.4):
        lap = Laptop(world.root).fill()
        del lap.backup.start
        lap.backup.choose(str(world.stick))
        until(lambda: lap.backup.info()["ready"], "the first backup")
        os.rename(world.stick, world.root / "pocket")
        lap.write("History.txt", "title: History\n---\n\nLater.\n")
        lap.backup.nudge("/api/save")
        until(lambda: lap.backup.info()["state"] == "paused", "the pause")
        os.rename(world.root / "pocket", world.stick)
        until(lambda: lap.backup.info()["ready"], "the resume")
        check(b"Later." in (lap.part / "Documents" / "History.txt").read_bytes(), "the change should be there without a press")
        lap.write("History.txt", "title: History\n---\n\nLast words before closing.\n")
        lap.backup.nudge("/api/save")
        began = time.monotonic()
        lap.backup.finish()
        check(time.monotonic() - began < 5, "closing should be quick")
        check(b"before closing" in (lap.part / "Documents" / "History.txt").read_bytes(), "closing should back up the last words")


def until(test, what, wait=10):
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if test():
            return
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for {what}")


def test_closing_never_waits_long():
    with World() as world, Patch(backup, "QUIET", 0.2):
        lap = Laptop(world.root).fill()
        for number in range(40):
            lap.write(f"Many/{number}.txt", "title: x\n---\n\n" + "word " * 200)
        del lap.backup.start
        real = backup.Backup.draft
        with Patch(backup.Backup, "draft", lambda self, *args: time.sleep(0.2) or real(self, *args)):
            lap.backup.choose(str(world.stick))
            until(lambda: lap.backup.done > 1, "the backup to be on its way")
            began = time.monotonic()
            lap.backup.finish(1)
            check(time.monotonic() - began < 2.5, f"closing should stop a long backup: {time.monotonic() - began:.1f}s")
        info = lap.backup.info()
        check(not info["ready"], f"an unfinished backup must not say it is done: {info}")
        again = Laptop(world.root)
        check(again.run()["ready"], "the next start should finish it")
        check(len(names(again.part / "Documents" / "Many")) == 40, "with every document")


def test_a_locked_file_waits_and_the_rest_goes_on():
    if not WINDOWS:
        return
    import ctypes

    with World() as world:
        lap = Laptop(world.root).fill()
        opened = ctypes.windll.kernel32.CreateFileW
        opened.restype = ctypes.c_void_p
        opened.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        handle = opened(str(lap.app.ESSAYS / "Lab" / "data" / "numbers.csv"), 0x80000000, 0, None, 3, 0, None)
        try:
            info = lap.place(world.stick)
            check(info["state"] == "waiting" and info["why"] == "numbers.csv is open in another program" and not info["last"], f"a locked file should be named: {info}")
            check((lap.part / "Documents" / "Lab" / "Report.txt").is_file() and (lap.part / "Templates" / "Mine.txt").is_file(), "everything else should be copied")
        finally:
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
        check(lap.run()["ready"] and (lap.part / "Documents" / "Lab" / "data" / "numbers.csv").is_file(), "it should be copied once it is free")


def test_a_full_disk_says_so_and_keeps_the_texts():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.write("Lab/assets/film.mp4", b"x" * 3_000_000)
        real = shutil.disk_usage
        with Patch(shutil, "disk_usage", lambda path: SimpleNamespace(total=10_000_000_000, free=6_000_000 if "saving" not in str(path) else 0, used=0)):
            info = lap.place(world.stick)
        check(info["state"] == "full" and not info["ready"] and not info["last"], f"a full disk should be told: {info}")
        check((lap.part / "Documents" / "Lab" / "Report.txt").is_file() and not (lap.part / "Documents" / "Lab" / "assets" / "film.mp4").exists(), "texts go first")
        check(not (lap.part / backup.DRAFT).exists(), "no half file should stay behind")

        def broken(*args):
            raise OSError(errno.ENOSPC, "No space left on device")

        with Patch(os, "fsync", broken):
            check(lap.run()["state"] == "full", "running out half way should be told too")
        check(shutil.disk_usage is real and lap.run()["ready"], "it should go on when there is room")


def test_two_laptops_never_mix():
    with World() as world:
        one = Laptop(world.root, "one").fill()
        two = Laptop(world.root, "two")
        two.write("History.txt", "title: Another history\n---\n\nTheirs.\n")
        one.place(world.stick)
        two.place(world.stick)
        check(one.part != two.part and one.part.parent == two.part.parent, f"each laptop needs its own part: {one.part} {two.part}")
        one.backup.sign = two.backup.sign = None
        one.run()
        two.run()
        check(snapshot(one.part / "Documents") == snapshot(one.app.ESSAYS) and snapshot(two.part / "Documents") == snapshot(two.app.ESSAYS), "and keep only its own documents")
        found = {item["path"]: item["own"] for item in one.backup.info()["found"]}
        check(found == {str(one.part): True, str(two.part): False}, f"both should be offered for a restore: {found}")
        one.backup.choose(str(world.stick / "Manicule backup"))
        check(one.backup.load()["place"] == str(world.stick) and one.run()["ready"], "choosing the backup folder itself should carry on with it")
        if WINDOWS:
            with Patch(backup, "computer", lambda: "NEW-LAPTOP"):
                three = Laptop(world.root, "three")
                shutil.copytree(one.app.DATA, three.app.DATA, dirs_exist_ok=True)
                three.write("Only here.txt", "title: Here\n---\n")
                three.run()
                check(three.part.name == "NEW-LAPTOP", f"a cloned laptop should start its own part: {three.part}")
            check(snapshot(one.part / "Documents") == snapshot(one.app.ESSAYS), "and leave the first one alone")


def test_silly_places_are_refused():
    with World() as world:
        lap = Laptop(world.root).fill()
        inner = lap.app.ESSAYS / "Backups"
        inner.mkdir()
        for place in (lap.app.ESSAYS, inner):
            check("outside your documents" in refused(lap.backup.choose, str(place)), f"{place} is inside the documents")
        check("Your documents are in that folder" in refused(lap.backup.choose, str(lap.app.ESSAYS.parent)), "a folder around the documents should be refused")
        check("can't save there" in refused(lap.backup.choose, str(lap.app.DATA)), "the app's own data folder should be refused")
        if WINDOWS:
            check("can't save there" in refused(lap.backup.choose, os.environ["SystemRoot"]), "system folders should be refused")
        for place in ("", "nowhere", str(world.root / "missing"), "\\\\server\\share"):
            check(refused(lap.backup.choose, place), f"{place!r} is not a place")
        check(not lap.backup.on and lap.backup.info()["state"] == "off", "nothing should be turned on")


def test_offers_name_the_clouds():
    with World() as world:
        world.cloud()
        world.cloud("Dropbox")
        lap = Laptop(world.root).fill()
        info = lap.backup.info()
        check([item["name"] for item in info["places"]] == ["OneDrive", "Dropbox"] and info["count"] == 2 and info["state"] == "off", f"clouds should be offered by name: {info}")
        info = lap.place(world.home / "OneDrive")
        check(info["folder"] == "OneDrive" and info["path"].startswith(str(world.home / "OneDrive")), f"the place should carry the cloud's name: {info}")
        inside = Laptop(world.root, "inside", world.home / "Dropbox" / "Manicule")
        inside.write("One.txt", "x")
        check([item["name"] for item in inside.backup.info()["places"]] == ["OneDrive"], "the cloud the documents live in should not be offered")


def test_restore_never_overwrites():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        kept = world.root / "kept"
        shutil.copytree(world.stick, kept)
        newer = lap.write("History.txt", "title: History\n---\n\nNewer words that must stay.\n").read_bytes()
        lap.write("Lab/assets/graph.png", b"\x89PNG another")
        lap.write("Lab/Report.record.jsonl", '{"t": 3}\n{"t": 4}\n')
        (lap.app.ESSAYS / "Lab" / "data" / "numbers.csv").unlink()
        answer = lap.backup.restore(str(kept))
        check((lap.app.ESSAYS / "History.txt").read_bytes() == newer, "newer words must stay")
        check(b"Words about the past" in (lap.app.ESSAYS / "History (backup).txt").read_bytes(), f"the other text should come back beside it: {names(lap.app.ESSAYS)}")
        check((lap.app.ESSAYS / "History (backup).board.json").is_file() and (lap.app.ESSAYS / "History (backup).evidence" / "e1.json").is_file(), "with its companions")
        check(any(lap.versions(lap.app.ESSAYS / "History (backup).txt").glob("*.txt")), "and its history")
        check(
            (lap.app.ESSAYS / "Lab" / "assets" / "graph (backup).png").is_file() and (lap.app.ESSAYS / "Lab" / "assets" / "graph.png").read_bytes() == b"\x89PNG another",
            "a changed picture stays, the old one comes beside it",
        )
        check(not (lap.app.ESSAYS / "Lab" / "Report (backup).txt").exists(), "a record that only grew is not a difference")
        check((lap.app.ESSAYS / "Lab" / "data" / "numbers.csv").is_file(), "what is missing comes back")
        check(answer["copies"] == 1 and answer["documents"] == 1, f"the answer should count it: {answer}")
        again = lap.backup.restore(str(kept))
        check(not again["added"], f"doing it again should not pile up copies: {again} {names(lap.app.ESSAYS)}")


def test_a_text_in_the_history_is_not_copied_again():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        old = (lap.app.ESSAYS / "History.txt").read_text(encoding="utf-8")
        lap.past("History.txt", "2026-12-20 12-00-00", old)
        kept = world.root / "kept"
        shutil.copytree(world.stick, kept)
        lap.write("History.txt", "title: History\n---\n\nGrown.\n")
        answer = lap.backup.restore(str(kept))
        check(not answer["added"] and not answer["copies"], f"a text already in the version history is not lost: {answer} {names(lap.app.ESSAYS)}")


def test_web_backups_restore():
    with World() as world:
        made = io.BytesIO()
        with zipfile.ZipFile(made, "w") as bundle:
            bundle.writestr("Manicule/What is truth?.txt", "title: Truth\n---\n\nWords.\n")
            bundle.writestr("Manicule/What is truth?.board.json", "{}")
            bundle.writestr("Manicule/Trip/assets/sea.png", b"\x89PNG sea")
            bundle.writestr("Manicule/../../escape.txt", "no")
            bundle.writestr("Manicule/CON.txt", "title: Con\n---\n")
        lap = Laptop(world.root)
        answer = lap.backup.restore(data=base64.b64encode(made.getvalue()).decode("ascii"))
        check(answer["documents"] == 2 and not answer["failed"], f"a web backup should restore: {answer} {names(lap.app.ESSAYS)}")
        check(
            names(lap.app.ESSAYS) == ["Trip/assets/sea.png", "What is truth_.board.json", "What is truth_.txt", "_CON.txt"],
            f"with names this laptop allows: {names(lap.app.ESSAYS)}",
        )
        check(not list(world.root.rglob("escape*")), "nothing may land outside the documents")
        folder = world.root / "web folder"
        shutil.copytree(lap.app.ESSAYS, folder)
        other = Laptop(world.root, "other")
        check(other.backup.restore(str(folder))["documents"] == 2, "a folder the web app backed up to should restore too")
        (world.root / "plain").mkdir()
        (world.root / "plain" / "notes.txt").write_text("shopping", encoding="utf-8")
        fake = world.root / "fake.zip"
        fake.write_bytes(b"not a zip")
        for wrong in (world.root / "plain", fake, lap.app.ESSAYS):
            check(refused(lap.backup.restore, str(wrong)), f"{wrong.name} is not a backup")


def test_a_backup_file_goes_both_ways():
    with World() as world:
        lap = Laptop(world.root).fill()
        target = world.root / "saved"
        made = lap.backup.zip(str(target))
        check(made["name"] == "saved.zip" and made["count"] == 2 and lap.backup.info()["last"], f"the file should be named and counted: {made}")
        with zipfile.ZipFile(world.root / "saved.zip") as bundle:
            web = {name[len("Manicule/") :]: hashlib.sha256(bundle.read(name)).hexdigest() for name in bundle.namelist() if name.startswith("Manicule/")}
        check(web == snapshot(lap.app.ESSAYS), "the web app reads documents under Manicule/")
        new = Laptop(world.root, "new")
        answer = new.backup.restore(str(world.root / "saved.zip"))
        check(answer["documents"] == 2 and snapshot(new.app.ESSAYS) == snapshot(lap.app.ESSAYS), f"a backup file should restore whole: {answer}")
        check(any(new.versions(new.app.ESSAYS / "History.txt").glob("*.txt")) and (new.app.OWN_TEMPLATES / "Mine.txt").is_file(), "with history and templates")
        inline = lap.backup.zip()
        check(
            base64.b64decode(inline["data"])[:2] == b"PK" and inline["size"] and inline["name"].startswith("Manicule backup 20"),
            "without a path the file comes in the answer, like on the web",
        )
        whole = (world.root / "saved.zip").read_bytes()
        broken = world.root / "broken.zip"
        spot = whole.index(b"Manicule/History.txt") + 60
        broken.write_bytes(whole[:spot] + bytes(8) + whole[spot + 8 :])
        third = Laptop(world.root, "third")
        answer = third.backup.restore(str(broken))
        check(
            answer["failed"] == 1 and (third.app.ESSAYS / "Lab" / "Report.txt").is_file() and not (third.app.ESSAYS / "History.txt").exists(),
            f"a damaged file should give back what it can and say so: {answer}",
        )


def test_documents_elsewhere_are_backed_up():
    with World() as world:
        lap = Laptop(world.root).fill()
        desk = world.root / "Desktop"
        lap.write(desk / "Speech.txt", "title: Speech\n---\n\n::: figure\nsrc: assets/me.png\n:::\n")
        lap.write(desk / "Speech.board.json", "{}")
        lap.write(desk / "assets" / "me.png", b"\x89PNG me")
        lap.write(desk / "unrelated.pdf", b"%PDF")
        lap.app.recent = [str(desk / "Speech.txt")]
        lap.past(desk / "Speech.txt", text="older speech")
        lap.place(world.stick)
        kept = names(lap.part / "Other places")
        check(
            kept == ["Desktop/Speech.board.json", "Desktop/Speech.txt", "Desktop/assets/me.png"], f"a document outside the folder should be copied with its own files only: {kept}"
        )
        lap.app.recent = []
        lap.write(desk / "Speech.txt", "title: Speech\n---\n\nLonger speech, still backed up later.\n")
        lap.run()
        check(b"still backed up" in (lap.part / "Other places" / "Desktop" / "Speech.txt").read_bytes(), "also after it leaves the recent list")
        answer = lap.backup.restore(str(world.stick))
        check(not answer["added"], f"it is still at home, so nothing comes back: {answer}")
        new = Laptop(world.root, "new")
        shutil.move(desk, world.root / "gone")
        answer = new.backup.restore(str(world.stick))
        check(
            (new.app.ESSAYS / "Desktop" / "Speech.txt").is_file() and any(new.versions(new.app.ESSAYS / "Desktop" / "Speech.txt").glob("*.txt")),
            f"on a new laptop it lands in the documents: {answer} {names(new.app.ESSAYS)}",
        )


def test_file_work_goes_before_the_backup():
    with World() as world:
        lap = Laptop(world.root).fill()
        big = lap.write("Lab/assets/big.bin", b"b" * (24 * backup.CHUNK))
        real = backup.Backup.chunks

        def slow(self, rel, item, polite=True):
            for chunk in real(self, rel, item, polite):
                time.sleep(0.03)
                yield chunk

        with Patch(backup.Backup, "chunks", slow):
            lap.backup.choose(str(world.stick))
            worker = threading.Thread(target=lap.backup.run)
            worker.start()
            until(lambda: lap.backup.done >= lap.backup.total - 1 > 0, "the big file")
            time.sleep(0.2)
            with lap.backup.aside():
                os.rename(big.parents[1], lap.app.ESSAYS / "Moved")
            worker.join(20)
        check(not worker.is_alive(), "the backup should finish")
        check(
            lap.run()["ready"] and (lap.part / "Documents" / "Moved" / "assets" / "big.bin").stat().st_size == 24 * backup.CHUNK,
            "a folder can be renamed during a backup, and the backup follows",
        )


def test_online_only_files_are_asked_for_and_waited_on():
    with World() as world:
        lap = Laptop(world.root).fill()
        real = backup.Backup.collect

        def collect(self, state):
            wanted, blind = real(self, state)
            item = wanted["Documents/Lab/data/numbers.csv"]
            item.online = True
            item.path += ".offline"
            os.path.exists(item.path) or Path(item.path).mkdir()
            return wanted, blind

        with Patch(backup.Backup, "collect", collect):
            info = lap.place(world.stick)
        check(info["state"] == "waiting" and info["why"] == "numbers.csv is only online", f"a file that cannot be fetched should be named: {info}")


def test_long_paths_work():
    with World() as world:
        lap = Laptop(world.root)
        deep = "/".join(["a folder with a long name number %02d" % number for number in range(8)])
        path = Path(backup.far(lap.app.ESSAYS / deep / "Essay.txt"))
        path.parent.mkdir(parents=True)
        path.write_text("title: Deep\n---\n\nWords.\n", encoding="utf-8")
        check(len(str(path)) > 300, "the path should be past the old limit")
        check(lap.place(world.stick)["ready"], f"a long path should be backed up: {lap.backup.info()}")
        new = Laptop(world.root, "new")
        check(new.backup.restore(str(world.stick))["documents"] == 1 and snapshot(new.app.ESSAYS) == snapshot(lap.app.ESSAYS), "and restored")


KILLED = """
import os, sys, time
sys.path[:0] = [{studio!r}, {tests!r}, {engine!r}]
import test_backup, backup
from pathlib import Path
real = backup.Backup.put
def put(self, *args):
    print("put", flush=True)
    time.sleep(0.05)
    return real(self, *args)
backup.Backup.put = put
lap = test_backup.Laptop(Path({root!r}))
lap.backup.choose({place!r})
lap.backup.run()
"""


def test_killed_half_way():
    with World() as world:
        lap = Laptop(world.root).fill()
        for number in range(30):
            lap.write(f"Many/{number:02}.txt", f"title: {number}\n---\n\n" + "word " * 3000)
        code = KILLED.format(studio=str(HERE.parent), tests=str(HERE), engine=str(HERE.parents[1] / "engine"), root=str(world.root), place=str(world.stick))
        child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
        for _ in range(12):
            child.stdout.readline()
        child.kill()
        child.wait()
        again = Laptop(world.root)
        info = again.backup.info()
        check(not info["ready"] and not info["last"], f"a killed backup must not say it is done: {info}")
        half = snapshot(again.part / "Documents")
        mine = snapshot(again.app.ESSAYS)
        check(
            0 < len(half) < len(mine) and all(mine[name] == value for name, value in half.items()), f"only whole files should carry a document's name: {len(half)} of {len(mine)}"
        )
        check(again.run()["ready"] and snapshot(again.part / "Documents") == mine, "the next run should finish it")
        check(not (again.part / backup.DRAFT).exists(), "and clean up")


def test_what_was_written_is_checked():
    with World() as world:
        lap = Laptop(world.root).fill()
        real = backup.digest
        with Patch(backup, "digest", lambda path: "wrong" if str(path).endswith(backup.DRAFT) else real(path)):
            info = lap.place(world.stick)
        check(not info["ready"] and not info["last"] and not names(lap.part / "Documents"), f"a copy that does not match must not count: {info}")
        check(lap.run()["ready"], "and is made again")


def test_stop_and_choose_again():
    with World() as world:
        lap = Laptop(world.root).fill()
        lap.place(world.stick)
        kept = snapshot(world.stick)
        info = lap.backup.stop()
        check(info["state"] == "off" and not info["folder"] and snapshot(world.stick) == kept, "stopping leaves the copies where they are")
        lap.write("Later.txt", "title: Later\n---\n")
        lap.run()
        check(snapshot(world.stick) == kept, "and copies nothing more")
        part = lap.place(world.stick)
        check(part["ready"] and Path(part["path"]).name == "TEST-LAPTOP", f"choosing the same place again should carry on: {part}")


def test_backup_never_uses_the_network():
    for name in ("backup.py", "restore.py"):
        text = (HERE.parent / name).read_text(encoding="utf-8")
        check(not re.search(r"\b(urllib|requests|http\.client|socket)\b", text), f"{name} must not import anything that talks to the network")


def test_test_windows_stay_in_the_test_home():
    with World() as world:
        saved = {name: os.environ.get(name) for name in ("MANICULE_HOME", *CLOUD_KEYS)}
        home = world.root / "home"
        (home / "Documents").mkdir(parents=True, exist_ok=True)
        try:
            for name in CLOUD_KEYS:
                os.environ.pop(name, None)
            os.environ["MANICULE_HOME"] = str(home)
            listed = [Path(item["path"]) for item in browse.places(home / "Documents")["places"]]
        finally:
            for name, value in saved.items():
                os.environ.pop(name, None) if value is None else os.environ.__setitem__(name, value)
        check(listed and all(path.is_relative_to(home.resolve()) for path in listed), f"file windows must stay in the test home: {listed}")


LIVE_KEYS = (*CLOUD_KEYS, "MANICULE_HOME", "MANICULE_TRASH", "MANICULE_BACKUP_WAIT")


class Live:
    def __init__(self, clouds=("OneDrive",)):
        self.root = Path(tempfile.mkdtemp(prefix="manicule-backup-live-")).resolve()
        self.home = self.root / "home"
        for name in clouds:
            (self.home / name).mkdir(parents=True)
        self.saved = {name: os.environ.get(name) for name in LIVE_KEYS}
        self.apps = []

    def __enter__(self):
        for name in CLOUD_KEYS:
            os.environ.pop(name, None)
        (self.home / "Documents").mkdir(exist_ok=True)
        os.environ.update(MANICULE_HOME=str(self.home), MANICULE_TRASH=str(self.home / "Recycle Bin"), MANICULE_BACKUP_WAIT="0.6")
        return self

    def open(self, documents=None):
        from e2e import App

        class Shelf(App):
            def reset_essay(self):
                self.essays.mkdir(parents=True, exist_ok=True)
                if documents is None:
                    super().reset_essay()
                else:
                    self.essay = ""
                for name, text in (documents or {}).items():
                    (self.essays / name).write_text(text, encoding="utf-8")

        app = Shelf()
        self.apps.append(app)
        app.fresh() if documents is None else app.js(f"location.href = {json.dumps(app.url)}")
        return app

    def __exit__(self, *args):
        for app in self.apps:
            app.close()
        for name, value in self.saved.items():
            os.environ.pop(name, None) if value is None else os.environ.__setitem__(name, value)
        shutil.rmtree(backup.far(self.root), ignore_errors=True)


def shoot(app, name):
    SHOTS.mkdir(parents=True, exist_ok=True)
    (SHOTS / f"{name}.png").write_bytes(base64.b64decode(app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]))


def line(app):
    return app.js("(document.querySelector('#storageLine .storage-text') || {}).textContent || ''")


def says(app, words, timeout=15):
    app.wait(
        f"((document.querySelector('#storageLine .storage-text') || {{}}).textContent || '').includes({json.dumps(words)})",
        timeout,
        f"the line on Home to say {words!r}, it says {line(app)!r}",
    )


def pill(words, inside="#storageLine"):
    return f"[...document.querySelectorAll({json.dumps(inside + ' button')})].find((item) => item.textContent.trim() === {json.dumps(words)})"


def row(words, inside):
    return f"[...document.querySelectorAll({json.dumps(inside)})].find((item) => item.textContent.includes({json.dumps(words)}))"


def note(app, words, timeout=15):
    app.js("(() => { if (window.__said) return; const box = document.getElementById('toast'); window.__said = [box.textContent]; new MutationObserver(() => { if (box.textContent !== window.__said.at(-1)) window.__said.push(box.textContent); }).observe(box, { childList: true, subtree: true, characterData: true }); document.addEventListener('pointerdown', (event) => { const spot = box.getBoundingClientRect(); window.__hit = [Math.round(event.clientX), Math.round(event.clientY), event.target.outerHTML.slice(0, 90), [spot.left, spot.top, spot.width, spot.height].map(Math.round).join()]; }, true); })()")
    end = time.time() + timeout
    while time.time() < end:
        if app.js(f"Boolean(window.__said && window.__said.some((text) => text.includes({json.dumps(words)}))) || (!document.getElementById('toast').hidden && document.getElementById('toast').textContent.includes({json.dumps(words)}))"):
            return
        time.sleep(0.1)
    raise AssertionError(f"timed out waiting for a note saying {words!r}: {app.js('({ said: window.__said, hit: window.__hit, came: sessionStorage.getItem(`manicule.came`), home: document.documentElement.className, line: (document.getElementById(`storageLine`) || {}).textContent })')}")


def test_live_choose_write_and_unplug():
    from e2e import home_open
    from hands import click, menu_item, window, write

    with Live() as live:
        app = live.open()
        (app.essays / "Field notes.txt").write_text("title: Field notes\n---\n\nRain all day.\n", encoding="utf-8")
        (app.essays / "Letter.txt").write_text("title: Letter\n---\n\nDear all.\n", encoding="utf-8")
        window(app, 1707, 1000, 1.5)
        home_open(app)
        says(app, "Saved only on this computer")
        shoot(app, "1-off")
        click(app, pill("Back up to OneDrive"))
        note(app, "Backing up to OneDrive")
        says(app, "Backed up to OneDrive")
        shoot(app, "2-on")
        part = next((live.home / "OneDrive" / "Manicule backup").iterdir())
        kept = part / "Documents" / app.essay.relative_to(app.essays)
        check(digest(kept) == digest(app.essay) and (part / "Documents" / "Letter.txt").is_file(), "the documents should be in the backup")
        app.js("openPath(" + json.dumps(str(app.essays / "Letter.txt")) + ")")
        app.settled(60)
        click(app, "document.querySelector('.flow-doc p, .ProseMirror p')")
        write(app, "Penguins ")
        until(lambda: "Penguins" in (part / "Documents" / "Letter.txt").read_text(encoding="utf-8"), "typing to reach the backup by itself", 20)
        home_open(app)
        says(app, "Backed up to OneDrive")
        away = live.home / "OneDrive away"
        until(lambda: moved(live.home / "OneDrive", away), "the folder to let go", 10)
        (app.essays / "Field notes.txt").write_text("title: Field notes\n---\n\nSun at last.\n", encoding="utf-8")
        click(app, pill("Change"))
        time.sleep(0.7)
        shoot(app, "3-menu")
        check(not app.js("!!document.querySelector('.menu:not(.leaving) .sc-mask')"), "a menu that fits must not fade its last row")
        click(app, menu_item("Back up now"))
        says(app, "Backup paused")
        time.sleep(0.6)
        shoot(app, "4-paused")
        until(lambda: moved(away, live.home / "OneDrive"), "the folder to come back", 10)
        says(app, "Backed up to OneDrive", 25)
        check("Sun at last" in (part / "Documents" / "Field notes.txt").read_text(encoding="utf-8"), "what was written while it was away should be copied when it is back")
        click(app, pill("Change"))
        time.sleep(0.4)
        click(app, menu_item("Save a backup file"))
        app.wait("!!FP.here && !!document.querySelector('.fp-back:not(.leaving)')", 10, "the save window")
        time.sleep(0.6)
        check(Path(app.js("FP.here")).resolve().is_relative_to(live.root), "the save window must stay in the test home")
        click(app, pill("Save", ".fp-back:not(.leaving)"))
        note(app, "Saved Manicule backup")
        check(len(list((live.home / "Documents").glob("*.zip"))) == 1, "the backup file should be where it was saved")
        time.sleep(0.4)
        click(app, pill("Change"))
        time.sleep(0.4)
        click(app, menu_item("Stop backing up"))
        says(app, "Saved on this computer")
        check(kept.is_file(), "stopping keeps the copies")


def moved(old, new):
    try:
        old.rename(new)
    except OSError:
        return False
    return True


def test_live_new_laptop():
    from e2e import home_open
    from hands import click, menu_item, window

    with Live() as live:
        old = live.open()
        (old.essays / "Letter.txt").write_text("title: Letter\n---\n\nDear all.\n", encoding="utf-8")
        window(old, 1280, 720, 1)
        home_open(old)
        click(old, pill("More"))
        time.sleep(0.4)
        click(old, menu_item("Back up to OneDrive"))
        says(old, "Backed up to OneDrive")
        old.js("UI.theme = 'ink'; applyAppearance(); 0")
        (old.essays / "Letter.txt").unlink()
        time.sleep(0.5)
        click(old, pill("Change"))
        time.sleep(0.4)
        click(old, menu_item("Back up now"))
        note(old, "Backed up to OneDrive")
        want = snapshot(old.essays)
        new = live.open({})
        window(new, 1707, 1000, 1.5)
        new.wait("!!document.getElementById('storageLine')", 20, "Home on the new laptop")
        says(new, "Backup from ")
        new.wait("!!document.querySelector('#welcomeSheet .welcome-skip')", 10, "the welcome")
        time.sleep(1)
        click(new, "document.querySelector('#welcomeSheet .welcome-skip')")
        for _ in range(20):
            time.sleep(0.5)
            if new.js("!!document.querySelector('.keys-back:not(.leaving)')"):
                new.browser.key("Escape")
            elif new.js("!document.getElementById('toast').hidden"):
                break
        note(new, "Backup from ")
        time.sleep(0.6)
        shoot(new, "5-new-laptop")
        click(new, pill("Restore", "#toast"))
        note(new, "came back", 30)
        time.sleep(0.6)
        shoot(new, "6-restored")
        check(new.js("UI.theme") == "ink", "the settings should come back too")
        broken = new.js("[...document.querySelectorAll('#start img')].filter((image) => image.complete && !image.naturalWidth).map((image) => image.src)")
        check(not broken, f"no cover should be a broken picture: {broken}")
        got = snapshot(new.essays)
        check(all(got.get(name) == value for name, value in want.items()), f"every document should come back the same: {set(want) - set(got)}")
        click(new, "[...document.querySelectorAll('#toast button')].find((item) => item.textContent.includes('deleted'))")
        until(lambda: (new.essays / "Letter.txt").is_file(), "the deleted document to come back", 15)
        note(new, "1 document came back")
        new.wait("document.querySelectorAll('#start .stack-card, #start .recent-card, #start [data-path]').length > 0", 15, "the documents on Home")


LIVE = [test_live_choose_write_and_unplug, test_live_new_laptop]
UNIT = [value for name, value in list(globals().items()) if name.startswith("test_") and callable(value) and value not in LIVE]


def main():
    words = sys.argv[1:]
    chosen = [test for test in UNIT + LIVE if not words or any(word in test.__name__ for word in words)]
    failed = 0
    for test in chosen:
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
        except Exception as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {type(error).__name__}: {error}", flush=True)
            if os.environ.get("BACKUP_TRACE"):
                import traceback

                traceback.print_exc()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
