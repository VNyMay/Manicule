import base64
import hashlib
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

os.environ["MANICULE_REVEAL"] = "off"
CLOUD_KEYS = ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
SHOTS = Path(os.environ.get("CLOUD_SHOTS") or r"C:\Users\radwa\Documents\IB Diploma\Tools\Manicule iPad\app\shots\413-cap")

import fileops
import storage


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def snapshot(folder):
    folder = Path(folder)
    return {file.relative_to(folder).as_posix(): digest(file) for file in sorted(folder.rglob("*")) if file.is_file()}


class Home:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="manicule-cloud-")).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.bin = self.root / "Recycle Bin"
        self.saved = {key: os.environ.get(key) for key in (*CLOUD_KEYS, "MANICULE_HOME", "MANICULE_TRASH")}

    def __enter__(self):
        for key in CLOUD_KEYS:
            os.environ.pop(key, None)
        os.environ["MANICULE_HOME"] = str(self.home)
        os.environ["MANICULE_TRASH"] = str(self.bin)
        return self

    def __exit__(self, *args):
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self.root, ignore_errors=True)

    def services(self):
        onedrive = self.home / "OneDrive"
        school = self.home / "OneDrive - Northfield School"
        gdrive = self.home / "Google Drive" / "My Drive"
        dropbox = self.home / "Dropbox (Personal)"
        icloud = self.home / "iCloudDrive"
        for folder in (onedrive, school, gdrive, dropbox, icloud):
            folder.mkdir(parents=True)
        os.environ["OneDrive"] = str(onedrive)
        os.environ["OneDriveCommercial"] = str(school)
        info = self.home / "AppData" / "Local" / "Dropbox" / "info.json"
        info.parent.mkdir(parents=True)
        info.write_text(json.dumps({"personal": {"path": str(dropbox), "host": 1}}), encoding="utf-8")
        return {"onedrive": onedrive, "school": school, "gdrive": gdrive, "dropbox": dropbox, "icloud": icloud}


def versions_folder(backups, path):
    path = Path(path)
    key = hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:8]
    return backups / f"{re.sub(r'[^A-Za-z0-9 _-]+', '', path.stem)[:40]}-{key}"


def fake_app(home, essays):
    data = home.root / "data"
    backups = data / "backups"
    thumbs = data / "thumbs"
    for folder in (backups, thumbs):
        folder.mkdir(parents=True, exist_ok=True)
    app = SimpleNamespace()
    app.ESSAYS = essays
    app.DATA = data
    app.BACKUPS = backups
    app.THUMBS = thumbs
    app.STORAGE = storage.Storage(data, essays)
    app.STATE = SimpleNamespace(lock=threading.Lock(), save_lock=threading.RLock(), path=None)
    app.versions_folder = lambda path: versions_folder(backups, path)
    app.thumb_name = lambda path: f"{hashlib.sha1(str(path).lower().encode('utf-8')).hexdigest()[:12]}.png"
    app.shifted = []
    app.shift_paths = lambda moved: app.shifted.append(dict(moved))
    return app


def fill(app):
    essays = Path(app.ESSAYS)
    (essays / "Lab").mkdir(parents=True)
    files = {
        "History.txt": "title: History\n---\n\nWords about the past.\n",
        "History.record.jsonl": '{"t": 1, "kind": "type"}\n{"t": 2, "kind": "type"}\n',
        "History.board.json": '{"cards": []}',
        "History.evidence/quote-1.json": '{"quote": "kept"}',
        "Lab/Report.txt": "title: Report\n---\n\nMethod.\n",
        "Lab/Report.record.jsonl": '{"t": 3}\n',
        "Lab/graph.png": "png bytes",
        ".hidden-note": "hidden but mine",
    }
    for name, text in files.items():
        target = essays / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    for name in ("History.txt", "Lab/Report.txt"):
        doc = (essays / name).resolve()
        folder = app.versions_folder(doc)
        folder.mkdir(parents=True)
        (folder / "2026-12-14 10-00-00.txt").write_text("older words", encoding="utf-8")
        (folder / "history.json").write_text("{}", encoding="utf-8")
        (app.THUMBS / app.thumb_name(doc)).write_bytes(b"thumb")
    return snapshot(essays)


def test_finds_every_service():
    with Home() as home:
        made = home.services()
        found = {item["name"]: item for item in storage.clouds()}
        kinds = {item["kind"] for item in found.values()}
        check(kinds == {"onedrive", "gdrive", "dropbox", "icloud"}, f"all four services should be found: {sorted(found)}")
        check(found["OneDrive"]["root"] == str(made["onedrive"]), "OneDrive should come from its environment variable")
        check("OneDrive - Northfield School" in found, f"a school or work OneDrive should keep its own name: {sorted(found)}")
        check(found["Google Drive"]["root"] == str(made["gdrive"]), "Google Drive should be its My Drive folder")
        check(found["Dropbox"]["root"] == str(made["dropbox"]), "Dropbox should come from its info.json")
        check(found["iCloud Drive"]["root"] == str(made["icloud"]), "iCloud Drive should be found in the home folder")
        check(storage.documents() == home.home / "Documents", "a test home must never reach the real Documents folder")


def test_finds_services_without_settings():
    with Home() as home:
        for name in ("OneDrive", "Dropbox", "My Drive", "iCloudDrive"):
            (home.home / name).mkdir()
        mac = home.home / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
        mac.mkdir(parents=True)
        found = storage.clouds()
        check({item["kind"] for item in found} == {"onedrive", "gdrive", "dropbox", "icloud"}, f"plain folders in the home should be found: {found}")
        check(
            not any(item["root"].startswith(str(Path.home())) and not item["root"].startswith(str(home.home)) for item in found),
            "the real home must not leak into a test home",
        )


def test_describe_marks_the_service_in_use():
    with Home() as home:
        made = home.services()
        essays = made["gdrive"] / "Manicule"
        essays.mkdir()
        (essays / "One.txt").write_text("x", encoding="utf-8")
        info = storage.Storage(home.root / "data", essays).describe(essays)
        check(info["service"] == "Google Drive" and info["cloud"] == "gdrive", f"the service in use should be named: {info['service']}")
        used = [item for item in info["services"] if item["used"]]
        check([item["name"] for item in used] == ["Google Drive"], f"only Google Drive should be in use: {used}")
        check(info["count"] == 1, "the document count should be reported")
        free = next(item for item in info["services"] if item["name"] == "Dropbox")
        check(free["target"] == str(made["dropbox"] / "Manicule"), f"the move target should be a Manicule folder: {free['target']}")


def test_move_keeps_everything_together():
    with Home() as home:
        made = home.services()
        app = fake_app(home, home.home / "Documents" / "Manicule")
        before = fill(app)
        old_doc = (Path(app.ESSAYS) / "History.txt").resolve()
        app.STATE.path = old_doc
        answer = fileops.cloud(app, str(made["onedrive"]))
        dest = made["onedrive"] / "Manicule"
        check(answer["moved"] == 2, f"two documents should be moved: {answer['moved']}")
        check(answer["service"] == "OneDrive" and answer["undo"], "the answer should name the service and offer undo")
        check(snapshot(dest) == before, "every file, record, board, evidence and hidden file should arrive byte for byte")
        check(not (home.home / "Documents" / "Manicule").exists(), "the old folder should leave its place after a verified copy")
        check(snapshot(home.bin / "Manicule") == before, "the old folder should be in the Recycle Bin, whole and unchanged")
        check(Path(app.ESSAYS) == dest.resolve(), "the documents folder should switch to the new place")
        check(app.STORAGE.chosen() == dest.resolve(), "the new place should be remembered for next time")
        check(Path(app.STATE.path) == dest.resolve() / "History.txt", f"the open document should follow: {app.STATE.path}")
        for name in ("History.txt", "Lab/Report.txt"):
            new_doc = dest.resolve() / name
            check(app.versions_folder(new_doc).is_dir(), f"versions for {name} should follow the document")
            check((app.versions_folder(new_doc) / "2026-12-14 10-00-00.txt").read_text(encoding="utf-8") == "older words", "saved versions should be intact")
            check((app.THUMBS / app.thumb_name(new_doc)).is_file(), f"the thumbnail for {name} should follow")
        check(not app.versions_folder(old_doc).exists(), "the old versions folder should not be left behind")
        shifted = {key: value for moved in app.shifted for key, value in moved.items()}
        check(shifted.get(str(old_doc.parent / "History.txt")) == str(dest.resolve() / "History.txt"), f"recent lists should follow: {shifted}")


def test_never_overwrites_an_existing_folder():
    with Home() as home:
        made = home.services()
        taken = made["dropbox"] / "Manicule"
        taken.mkdir()
        (taken / "Theirs.txt").write_text("from another computer", encoding="utf-8")
        check(storage.landing(made["dropbox"]) == made["dropbox"] / "Manicule 2", "a folder with documents in it should never be reused")
        (made["dropbox"] / "Manicule 2").mkdir()
        check(storage.landing(made["dropbox"]) == made["dropbox"] / "Manicule 2", "an empty folder can be used")
        (made["dropbox"] / "Manicule 2" / "x.txt").write_text("x", encoding="utf-8")
        check(storage.landing(made["dropbox"]) == made["dropbox"] / "Manicule 3", "names should keep counting up")
        app = fake_app(home, home.home / "Documents" / "Manicule")
        before = fill(app)
        fileops.cloud(app, str(made["dropbox"]))
        check(Path(app.ESSAYS).name == "Manicule 3", f"the move should land in a free folder: {app.ESSAYS}")
        check((taken / "Theirs.txt").read_text(encoding="utf-8") == "from another computer", "an existing folder must stay untouched")
        check(snapshot(app.ESSAYS) == before, "the documents should arrive intact")


def test_undo_moves_everything_back():
    with Home() as home:
        made = home.services()
        start = (home.home / "Documents" / "Manicule").resolve()
        app = fake_app(home, start)
        before = fill(app)
        app.STATE.path = start / "Lab" / "Report.txt"
        answer = fileops.cloud(app, str(made["icloud"]))
        (Path(app.ESSAYS) / "History.txt").write_text("title: History\n---\n\nEdited in iCloud.\n", encoding="utf-8")
        back = fileops.cloud_undo(app, answer["undo"])
        check(Path(app.ESSAYS) == start, f"undo should return to the first folder: {app.ESSAYS}")
        check(back["service"] is None, "after undo the documents are on this computer again")
        after = snapshot(start)
        check(set(after) == set(before), "every file should come back")
        check("Edited in iCloud" in (start / "History.txt").read_text(encoding="utf-8"), "changes made after the move should come back too")
        check(not (made["icloud"] / "Manicule").exists(), "the cloud copy should leave the cloud folder after undo")
        check(
            "Edited in iCloud" in (home.bin / "Manicule 2" / "History.txt").read_text(encoding="utf-8"),
            "the cloud copy should be in the Recycle Bin after undo",
        )
        check(app.versions_folder(start / "History.txt").is_dir(), "versions should come back with the document")
        check(Path(app.STATE.path) == start / "Lab" / "Report.txt", "the open document should follow back")
        try:
            fileops.cloud_undo(app, answer["undo"])
        except fileops.Refused:
            pass
        else:
            raise AssertionError("an undo should only work once")


class Watch:
    def __enter__(self):
        self.calls = []
        self.saved = {
            "rmtree": shutil.rmtree,
            "remove": os.remove,
            "unlink": os.unlink,
            "rmdir": os.rmdir,
            "path_unlink": Path.unlink,
            "path_rmdir": Path.rmdir,
        }

        def spy(name, real):
            def run(target, *args, **kwargs):
                if Path(target).name != ".manicule-check":
                    self.calls.append((name, str(target)))
                return real(target, *args, **kwargs)

            return run

        shutil.rmtree = spy("rmtree", self.saved["rmtree"])
        os.remove = spy("remove", self.saved["remove"])
        os.unlink = spy("unlink", self.saved["unlink"])
        os.rmdir = spy("rmdir", self.saved["rmdir"])
        Path.unlink = spy("unlink", self.saved["path_unlink"])
        Path.rmdir = spy("rmdir", self.saved["path_rmdir"])
        return self

    def __exit__(self, *args):
        shutil.rmtree = self.saved["rmtree"]
        os.remove = self.saved["remove"]
        os.unlink = self.saved["unlink"]
        os.rmdir = self.saved["rmdir"]
        Path.unlink = self.saved["path_unlink"]
        Path.rmdir = self.saved["path_rmdir"]


def test_nothing_is_ever_deleted_for_good():
    with Home() as home:
        made = home.services()
        start = (home.home / "Documents" / "Manicule").resolve()
        app = fake_app(home, start)
        before = fill(app)
        with Watch() as watch:
            answer = fileops.cloud(app, str(made["dropbox"]))
            after_move = snapshot(app.ESSAYS)
            fileops.cloud_undo(app, answer["undo"])
        check(not watch.calls, f"a move and its undo must never delete anything for good: {watch.calls}")
        binned = sorted(item.name for item in home.bin.iterdir())
        check(binned == ["Manicule", "Manicule 2"], f"both old copies should be in the Recycle Bin: {binned}")
        check(snapshot(home.bin / "Manicule") == before, "the first old copy is whole in the Recycle Bin")
        check(snapshot(home.bin / "Manicule 2") == after_move, "the cloud copy is whole in the Recycle Bin after undo")
        check(snapshot(start) == before, "undo brings every file back")


def test_without_a_recycle_bin_the_old_folder_is_renamed():
    with Home() as home:
        made = home.services()
        start = (home.home / "Documents" / "Manicule").resolve()
        app = fake_app(home, start)
        before = fill(app)
        real = fileops.recycle
        fileops.recycle = lambda paths: None
        try:
            with Watch() as watch:
                answer = fileops.cloud(app, str(made["onedrive"]))
            stamp = time.strftime("%Y-%m-%d")
            kept = start.parent / f"Manicule (moved {stamp})"
            check(not watch.calls, f"nothing should be deleted for good: {watch.calls}")
            check(
                not start.exists() and snapshot(kept) == before,
                f"the old folder should be renamed in place, whole: {sorted(p.name for p in start.parent.iterdir())}",
            )
            back = fileops.cloud_undo(app, answer["undo"])
            check(Path(app.ESSAYS) == start and snapshot(start) == before, f"undo should still bring everything back: {back}")
            check(snapshot(kept) == before, "the renamed copy stays untouched by undo")
            check((made["onedrive"] / f"Manicule (moved {stamp})").is_dir(), "the cloud copy is renamed in place after undo")
        finally:
            fileops.recycle = real


def test_a_bin_that_deletes_at_once_is_never_used():
    if sys.platform != "win32":
        return
    with Home() as home:
        os.environ.pop("MANICULE_TRASH", None)
        made = home.services()
        start = (home.home / "Documents" / "Manicule").resolve()
        app = fake_app(home, start)
        before = fill(app)
        sent = []
        real = fileops.windows_keeps, fileops.shell_delete
        fileops.shell_delete = lambda paths: sent.append(list(paths))
        fileops.windows_keeps = lambda path, size: False
        try:
            with Watch() as watch:
                fileops.cloud(app, str(made["onedrive"]))
            check(not sent and not watch.calls, f"a Recycle Bin set to delete at once must never be used: {sent} {watch.calls}")
            kept = start.parent / f"Manicule (moved {time.strftime('%Y-%m-%d')})"
            check(snapshot(kept) == before, "the old folder is renamed in place instead")
            fileops.windows_keeps = lambda path, size: size > 0
            fileops.cloud(app, str(made["dropbox"]))
            check(sent == [[made["onedrive"].resolve() / "Manicule"]], f"a real Recycle Bin gets the old folder: {sent}")
        finally:
            fileops.windows_keeps, fileops.shell_delete = real


def test_target_inside_the_current_folder():
    with Home() as home:
        documents = home.home / "Documents"
        app = fake_app(home, documents)
        before = fill(app)
        inner = documents / "OneDrive"
        inner.mkdir()
        (inner / "Photos").mkdir()
        (inner / "Photos" / "cat.jpg").write_bytes(b"cat")
        os.environ["OneDrive"] = str(inner)
        fileops.cloud(app, str(inner))
        dest = inner / "Manicule"
        check(Path(app.ESSAYS) == dest.resolve(), "documents should land in the OneDrive folder inside the old one")
        check(snapshot(dest) == before, "only the documents should move, never the cloud folder into itself")
        check((inner / "Photos" / "cat.jpg").read_bytes() == b"cat", "other things in the cloud folder must stay put")
        check(documents.is_dir(), "the outer folder must not be removed")
        binned = {item.name for item in home.bin.iterdir()}
        check({"History.txt", "History.record.jsonl", "Lab"} <= binned, f"each old document goes to the Recycle Bin on its own: {binned}")
        check(
            snapshot(home.bin / "Lab") == {key[4:]: value for key, value in before.items() if key.startswith("Lab/")},
            "an old folder is whole in the Recycle Bin",
        )


def test_failed_copy_changes_nothing():
    with Home() as home:
        made = home.services()
        start = home.home / "Documents" / "Manicule"
        app = fake_app(home, start)
        before = fill(app)
        real = fileops.matches
        fileops.matches = lambda item, copy: False
        try:
            fileops.cloud(app, str(made["gdrive"]))
        except OSError:
            pass
        else:
            raise AssertionError("a copy that does not match must stop the move")
        finally:
            fileops.matches = real
        check(snapshot(start) == before, "the original documents must be untouched")
        check(not (made["gdrive"] / "Manicule").exists(), "the half copy should be cleaned up")
        check(Path(app.ESSAYS) == start and app.STORAGE.chosen() is None, "the documents folder must not switch")


def test_refuses_the_service_already_in_use():
    with Home() as home:
        made = home.services()
        app = fake_app(home, made["onedrive"] / "Manicule")
        fill(app)
        try:
            fileops.cloud(app, str(made["onedrive"]))
        except fileops.Refused as error:
            check("already" in str(error), f"the refusal should be plain: {error}")
        else:
            raise AssertionError("moving into the service already in use should be refused")
        try:
            fileops.cloud(app, str(home.root / "nowhere"))
        except fileops.Refused:
            pass
        else:
            raise AssertionError("only detected services can be chosen")


def test_nothing_goes_over_the_network():
    calls = []

    def blocked(*args, **kwargs):
        calls.append(args[:1])
        raise OSError("network used")

    saved = (socket.socket.connect, socket.create_connection, urllib.request.urlopen, socket.getaddrinfo)
    socket.socket.connect = lambda self, *args: blocked(*args)
    socket.create_connection = blocked
    urllib.request.urlopen = blocked
    socket.getaddrinfo = blocked
    try:
        with Home() as home:
            made = home.services()
            app = fake_app(home, home.home / "Documents" / "Manicule")
            fill(app)
            answer = fileops.cloud(app, str(made["school"]))
            fileops.cloud_undo(app, answer["undo"])
            app.STORAGE.describe(app.ESSAYS)
    finally:
        socket.socket.connect, socket.create_connection, urllib.request.urlopen, socket.getaddrinfo = saved
    check(not calls, f"moving to a cloud folder must never use the network: {calls}")
    text = (HERE.parent / "fileops.py").read_text(encoding="utf-8") + (HERE.parent / "storage.py").read_text(encoding="utf-8")
    check(not re.search(r"\b(urllib|requests|http\.client|socket)\b", text), "the move code must not import anything that talks to the network")


def live_home():
    home = Path(tempfile.mkdtemp(prefix="manicule-cloud-live-")).resolve()
    onedrive = home / "OneDrive"
    gdrive = home / "Google Drive" / "My Drive"
    dropbox = home / "Dropbox"
    icloud = home / "iCloudDrive"
    for folder in (onedrive, gdrive, dropbox, icloud):
        folder.mkdir(parents=True)
    return home, onedrive


def centre(app, selector):
    box = app.js(
        f"(() => {{ const el = document.querySelector({json.dumps(selector)}); if (!el) return null; el.scrollIntoView({{ block: 'nearest' }}); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.width, r.height]; }})()"
    )
    check(box and box[2] > 0 and box[3] > 0, f"{selector} should be on screen")
    return box[0], box[1]


def press(app, selector):
    x, y = centre(app, selector)
    app.browser.click(x, y)


def shoot(app, name):
    SHOTS.mkdir(parents=True, exist_ok=True)
    (SHOTS / name).write_bytes(base64.b64decode(app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]))


def journey(app, size, tag):
    width, height, scale = size
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
    time.sleep(1.2)
    press(app, "#designBtn")
    app.wait("[...document.querySelectorAll('.fmenu button, .fmenu .frow')].some((row) => row.textContent.trim() === 'Settings')", 10, "the Design menu")
    time.sleep(0.5)
    x, y = app.js(
        "(() => { const row = [...document.querySelectorAll('.fmenu button, .fmenu .frow')].find((item) => item.textContent.trim() === 'Settings'); const r = row.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"
    )
    app.browser.click(x, y)
    app.wait("!!document.querySelector('#panel .set-tab[data-section=\"file\"]')", 10, "the settings")
    press(app, '#panel .set-tab[data-section="file"]')
    app.wait(
        "!!document.querySelector('#set-page-file:not([hidden]) .cloud-where b') && document.querySelectorAll('#set-page-file .cloud-option').length === 4",
        15,
        "the storage page with four services",
    )
    check(app.js("document.querySelector('#set-page-file .cloud-where b').textContent") == "This computer", "the documents should start on this computer")
    names = app.js("[...document.querySelectorAll('#set-page-file .cloud-option b')].map((b) => b.textContent)")
    check(sorted(names) == ["Dropbox", "Google Drive", "OneDrive", "iCloud Drive"], f"all four services should be offered: {names}")
    time.sleep(0.5)
    shoot(app, f"cloud-{tag}-1-storage.png")
    press(app, '#set-page-file .cloud-option[data-kind="onedrive"]')
    app.wait("!!document.querySelector('#cloudSheet:not(.leaving) .cloud-confirm')", 10, "the move sheet")
    time.sleep(0.5)
    facts = app.js("[...document.querySelectorAll('#cloudSheet .cloud-fact')].map((row) => row.textContent)")
    check(
        any(item.startswith("Documents") for item in facts) and any("Manicule" in item for item in facts if item.startswith("To")),
        f"the sheet should show plain facts: {facts}",
    )
    check(app.js("document.querySelector('#cloudSheet .keys-head span').textContent") == "Move to OneDrive", "the sheet title should name the service")
    shoot(app, f"cloud-{tag}-2-confirm.png")
    press(app, "#cloudSheet .cloud-confirm")
    app.wait(
        "!document.querySelector('#cloudSheet') && document.querySelector('#set-page-file .cloud-where b') && document.querySelector('#set-page-file .cloud-where b').textContent === 'OneDrive'",
        30,
        "the move to finish",
    )
    app.wait("[...document.querySelectorAll('#toast .toast-act')].some((b) => b.textContent === 'Undo')", 10, "the undo toast")
    moved = app.home_onedrive / "Manicule"
    check(any(moved.rglob("*.txt")), "the documents should be in the OneDrive folder")
    check(not app.essays.exists(), "the old folder should leave its place")
    check(any((app.home_onedrive.parent / "Recycle Bin").rglob("*.txt")), "the old folder should be in the Recycle Bin")
    app.wait(f"(S.path || '').startsWith({json.dumps(str(moved))})", 15, "the open document to follow the move")
    app.wait(
        "S.settingsOpen && !!document.querySelector('#set-page-file:not([hidden]) .cloud-where b') && document.querySelector('#set-page-file .cloud-where b').textContent === 'OneDrive'",
        15,
        "the storage settings to stay open",
    )
    check(
        sorted(app.js("[...document.querySelectorAll('#set-page-file .cloud-option b')].map((b) => b.textContent)"))
        == ["Dropbox", "Google Drive", "iCloud Drive"],
        "OneDrive should no longer be offered",
    )
    marker = f"Saved in the cloud {tag}."
    app.js(f"api('/api/save', {{ source: S.source.replace('Newcomen', {json.dumps(marker)} + ' Newcomen'), path: S.path }})")
    app.wait(f"fetch('/api/state').then((r) => r.json()).then((s) => s.source.includes({json.dumps(marker)}))", 10, "a save after the move")
    check(any(marker in file.read_text(encoding="utf-8") for file in moved.rglob("*.txt")), "a save after the move should land in the new folder")
    time.sleep(0.6)
    shoot(app, f"cloud-{tag}-3-moved.png")
    x, y = app.js(
        "(() => { const b = [...document.querySelectorAll('#toast .toast-act')].find((item) => item.textContent === 'Undo'); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"
    )
    app.browser.click(x, y)
    app.wait("document.querySelector('#set-page-file .cloud-where b').textContent === 'This computer'", 30, "the undo to finish")
    check(any(app.essays.rglob("*.txt")) and not moved.exists(), "undo should bring every document back")
    app.wait(f"(S.path || '').startsWith({json.dumps(str(app.essays))})", 15, "the open document to follow back")
    check(any(marker in file.read_text(encoding="utf-8") for file in app.essays.rglob("*.txt")), "the change made in the cloud should come back with undo")
    app.wait("S.settingsOpen && !!document.querySelector('#set-page-file:not([hidden]) .cloud-option')", 15, "the storage settings after undo")
    time.sleep(0.6)
    shoot(app, f"cloud-{tag}-4-undone.png")
    app.browser.key("Escape")
    app.wait("!S.settingsOpen", 10, "the settings to close")
    app.settled(60)
    app.js(
        "(() => { let at = null; FLOW.editor.state.doc.descendants((node, pos) => { if (at === null && node.isTextblock && node.textContent.includes('Newcomen')) at = pos + 1; }); FLOW.editor.chain().focus().setTextSelection(at).scrollIntoView().run(); })()"
    )
    time.sleep(0.3)
    app.browser.type("Zq")
    app.wait("S.source.includes('Zq') && savedSource === S.source && !S.dirty", 30, "typing after undo to be saved")
    time.sleep(1.5)
    check(any("Zq" in file.read_text(encoding="utf-8") for file in app.essays.rglob("*.txt")), "typing after undo should save to the document on this computer")


def nudge(app):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
    app.js("goHome()")
    app.wait("!!document.querySelector('#storageLine .storage-link')", 15, "the storage line on the home page")
    time.sleep(0.8)
    check(app.js("document.querySelector('#storageLine .storage-link').textContent").startswith("Back up with "), "home should offer a backup service")
    press(app, "#storageLine .storage-link")
    app.wait("!!document.querySelector('#cloudSheet:not(.leaving) .cloud-confirm')", 10, "the move sheet from home")
    time.sleep(0.5)
    shoot(app, "cloud-1700-5-home.png")
    press(app, "#cloudSheet .pill.ghost")
    app.wait("!document.querySelector('#cloudSheet')", 10, "cancel to close the sheet")
    check(any(app.essays.rglob("*.txt")), "cancel must not move anything")
    from e2e import files_open

    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.settled(60)
    files_open(app, "click")
    app.js("fvSide({ ...FV.places, drives: [], link: true }, false); 0")
    time.sleep(0.4)
    label = app.js(
        "(() => { const b = document.querySelector('.fv-link'); return b ? [b.querySelector('.fp-place-name').textContent, b.querySelector('.fv-link-sub').textContent] : null; })()"
    )
    check(label == ["Add a folder", "Synced or local"], f"the web folder button should say synced folders work: {label}")
    shoot(app, "cloud-1700-6-web-add-folder.png")


def test_live_move_and_undo():
    from e2e import App

    home, onedrive = live_home()
    saved = {key: os.environ.get(key) for key in (*CLOUD_KEYS, "MANICULE_HOME", "MANICULE_TRASH")}
    for key in CLOUD_KEYS:
        os.environ.pop(key, None)
    os.environ["MANICULE_HOME"] = str(home)
    os.environ["MANICULE_TRASH"] = str(home / "Recycle Bin")
    app = None
    try:
        app = App()
        app.home_onedrive = onedrive
        for size, tag in (((1700, 1000, 1.5), "1700"), ((1280, 720, 1), "1280")):
            try:
                journey(app, size, tag)
            except Exception:
                shoot(app, f"cloud-{tag}-failed.png")
                raise
        try:
            nudge(app)
        except Exception:
            shoot(app, "cloud-home-failed.png")
            raise
    finally:
        if app:
            app.close()
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(home, ignore_errors=True)


UNIT = [
    test_finds_every_service,
    test_finds_services_without_settings,
    test_describe_marks_the_service_in_use,
    test_move_keeps_everything_together,
    test_never_overwrites_an_existing_folder,
    test_undo_moves_everything_back,
    test_nothing_is_ever_deleted_for_good,
    test_without_a_recycle_bin_the_old_folder_is_renamed,
    test_a_bin_that_deletes_at_once_is_never_used,
    test_target_inside_the_current_folder,
    test_failed_copy_changes_nothing,
    test_refuses_the_service_already_in_use,
    test_nothing_goes_over_the_network,
]
LIVE = [test_live_move_and_undo]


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
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
