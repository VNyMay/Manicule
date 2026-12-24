import json
import os
import sqlite3
import sys
import time
import urllib.request
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import fileops
import storage
from e2e import files_close, files_open, home_open
from hands import click, menu_item, spot, window
from test_cloud_folders import Home, check, fake_app, fill, shoot, snapshot


def facts(home, **said):
    (home.home / ".cloud-state.json").write_text(json.dumps(said), encoding="utf-8")


def names(found=None):
    return {item["name"]: item["root"] for item in (storage.clouds() if found is None else found)}


def folder(path, *files):
    Path(path).mkdir(parents=True, exist_ok=True)
    for name in files:
        target = Path(path) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("title: Mine\n---\n\nWords.\n", encoding="utf-8")
    return Path(path)


def test_onedrive_accounts_in_any_folder():
    with Home() as home:
        personal = folder(home.root / "Disk D" / "My cloud things")
        work = folder(home.root / "Disk D" / "OneDrive - Northfield School")
        second = folder(home.root / "Disk D" / "OneDrive - Chess Club")
        library = folder(home.root / "Disk D" / "Northfield School" / "Projects - Documents")
        old = folder(home.home / "OneDrive")
        os.environ["OneDrive"] = os.environ["OneDriveConsumer"] = str(old)
        accounts = [["Business2", str(second)], ["Business1", str(work)], ["Personal", str(personal)]]
        facts(
            home,
            accounts=accounts,
            registered=[["OneDrive", folder] for _, folder in accounts] + [["OneDrive", str(library)], ["CrossDevice!!S-1!Phone", str(home.root)]],
        )
        found = {item["name"]: item for item in storage.clouds() if not item.get("shared")}
        check(found["OneDrive"]["root"] == str(personal), f"a OneDrive moved to another disk should be found where its account says: {found}")
        check("OneDrive - Chess Club" in found and "OneDrive - Northfield School" in found, f"every account should be found: {sorted(found)}")
        store = storage.Storage(home.root / "data", None)
        check(
            str(old) not in [item["root"] for item in store.describe(home.home / "Documents" / "Manicule")["services"]],
            "an old folder that OneDrive left behind must not be offered",
        )
        said = store.describe(folder(old / "Manicule", "One.txt"))
        check(
            said["sync"]["note"] == "OneDrive is not syncing" and said["service"] == "OneDrive",
            f"documents still in the old folder are not backed up: {said['sync']}",
        )
        essays = folder(library / "Manicule", "One.txt")
        here = storage.cloud_of(essays)
        check(here and here["root"] == str(library), f"documents in a shared library are in the cloud: {here}")
        info = store.describe(home.home / "Documents" / "Manicule")
        check(
            "Projects - Documents" not in [item["name"] for item in info["services"]],
            "a shared library is recognised but never offered as a place for everything",
        )


def test_a_onedrive_nobody_signed_in_to_is_not_a_backup():
    with Home() as home:
        root = folder(home.home / "OneDrive")
        os.environ["OneDrive"] = str(root)
        facts(home, accounts=[], registered=[], programs=["explorer.exe"])
        essays = folder(root / "Manicule", "One.txt")
        info = storage.Storage(home.root / "data", essays).describe(essays)
        check(info["services"][0]["signed"] is False, f"the empty folder Windows makes is not a connected OneDrive: {info['services']}")
        check(info["sync"]["state"] == "paused" and info["sync"]["note"] == "OneDrive is not signed in", f"it should say so: {info['sync']}")


def test_google_drive_in_every_shape():
    shapes = {}
    with Home() as home:
        drive = folder(home.root / "G")
        folder(drive / "Meine Ablage"), folder(drive / "Geteilte Ablagen"), folder(drive / ".shortcut-targets-by-id")
        facts(home, volumes=[[str(home.root), "Data"], [str(drive), "Google Drive"]])
        shapes["a German streaming drive"] = names(), drive / "Meine Ablage"
    with Home() as home:
        drive = folder(home.root / "Q")
        folder(drive / "Mitt nye navn")
        facts(home, mounts=[["gdrive", str(drive)]])
        shapes["a language nobody listed, on another letter"] = names(), drive / "Mitt nye navn"
    with Home() as home:
        mirror = folder(home.root / "Disk D" / "Drive files")
        backed = folder(home.root / "Disk D" / "Photos")
        base = folder(home.home / "AppData" / "Local" / "Google" / "DriveFS") / "root_preference_sqlite.db"
        with closing(sqlite3.connect(base)) as made:
            made.execute("CREATE TABLE roots (last_seen_absolute_path TEXT, title TEXT, is_my_drive INTEGER)")
            made.executemany("INSERT INTO roots VALUES (?, ?, ?)", [("\\\\?\\" + str(backed), "Photos", 0), ("\\\\?\\" + str(mirror), "My Drive", 1)])
            made.commit()
        shapes["a mirrored drive in its own folder"] = names([item for item in storage.clouds() if not item.get("shared")]), mirror
    for what, (found, wanted) in shapes.items():
        check(found == {"Google Drive": str(wanted)}, f"{what} should be found: {found}")


def test_an_unknown_google_folder_is_never_guessed():
    with Home() as home:
        drive = folder(home.root / "G")
        folder(drive / "Eins"), folder(drive / "Zwei")
        facts(home, volumes=[[str(drive), "Google Drive"]])
        check(names() == {}, f"two unknown folders should not be guessed between: {names()}")


def test_other_programs_say_where_their_folder_is():
    with Home() as home:
        places = {
            name: folder(home.root / "Disk D" / name)
            for name in ("Team box", "Next", "Mega", "Proton", "Cloud apple", "Photos apple", "Drop", "Drop work", "Syno", "P")
        }
        folder(home.home / "Dropbox")
        local, roaming = home.home / "AppData" / "Local", home.home / "AppData" / "Roaming"
        info = folder(local / "Packages" / "DropboxInc.Dropbox_abc" / "LocalCache" / "Local" / "Dropbox") / "info.json"
        info.write_text(json.dumps({"personal": {"path": str(places["Drop"])}, "business": {"path": str(places["Drop work"])}}), encoding="utf-8")
        (folder(local / "Box" / "Box" / "data" / "shell") / "sync_root_folder.txt").write_text(str(places["Team box"]), encoding="utf-8")
        (folder(roaming / "Nextcloud") / "nextcloud.cfg").write_text(
            f"[Accounts]\n0\\Folders\\1\\localPath={places['Next'].as_posix()}/\n0\\Folders\\1\\paused=false\n", encoding="utf-8"
        )
        with closing(sqlite3.connect(folder(local / "SynologyDrive" / "data" / "db") / "sys.sqlite")) as made:
            made.execute("CREATE TABLE connection_table (id INTEGER, conn_type INTEGER)")
            made.execute("CREATE TABLE session_table (conn_id INTEGER, sync_folder TEXT)")
            made.execute("INSERT INTO connection_table VALUES (4, 1)")
            made.execute("INSERT INTO session_table VALUES (4, ?)", (str(places["Syno"]),))
            made.commit()
        facts(
            home,
            registered=[
                ["MEGA", str(places["Mega"])],
                ["ProtonDrive", str(places["Proton"])],
                ["iCloudPhotos", str(places["Photos apple"])],
                ["iCloudDrive", str(places["Cloud apple"])],
            ],
            mounts=[["pcloud", str(places["P"])]],
        )
        wanted = {
            "Dropbox": "Drop",
            "Dropbox (work)": "Drop work",
            "Box": "Team box",
            "Nextcloud": "Next",
            "Synology Drive": "Syno",
            "MEGA": "Mega",
            "Proton Drive": "Proton",
            "iCloud Drive": "Cloud apple",
            "pCloud": "P",
        }
        check(names() == {name: str(places[place]) for name, place in wanted.items()}, f"each program should be found where it says: {names()}")


def test_mac_folders():
    with Home() as home:
        base = home.home / "Library" / "CloudStorage"
        for name in ("OneDrive-Personal", "OneDrive-Northfield", "GoogleDrive-someone", "Dropbox", "Box-Box", "ProtonDrive-someone"):
            folder(base / name)
        folder(base / "GoogleDrive-someone" / "Mi unidad")
        check(
            sorted(names()) == ["Box", "Dropbox", "Google Drive", "OneDrive", "OneDrive - Northfield", "Proton Drive"]
            and names()["Google Drive"].endswith("Mi unidad"),
            f"the Mac folders should be found: {names()}",
        )


def test_the_state_is_told_honestly():
    with Home() as home:
        root = folder(home.home / "OneDrive")
        essays = folder(root / "Manicule", "One.txt", "Two.txt", "Lab/Three.txt")
        (essays / "Two.record.jsonl").write_text("{}\n", encoding="utf-8")
        store = storage.Storage(home.root / "data", essays)
        base = {"accounts": [["Personal", str(root)]], "programs": ["onedrive.exe", "explorer.exe"]}

        def told(**said):
            facts(home, **{**base, **said})
            return store.describe(essays, essays / "One.txt")["sync"]

        said = told(root={"*": 1}, mark={"*": 9})
        check(said == {"state": "synced", "waiting": 0, "note": "", "open": "synced"}, f"everything uploaded: {said}")
        fresh = {str(essays / "Two.txt"): 0, str(essays / "Two.record.jsonl"): 0, "*": 9}
        said = told(root={"*": 0x21}, mark=fresh)
        check(said["state"] == "syncing" and said["waiting"] == 1 and said["open"] == "synced", f"a document and its record are one thing waiting: {said}")
        said = told(root={"*": 1}, mark={str(essays / "One.txt"): 0, "*": 9})
        check(said["open"] == "waiting", f"the open document's own state should be known: {said}")
        said = told(root={"*": 0x40}, mark=fresh)
        check(said["state"] == "paused" and said["note"] == "OneDrive is offline" and said["waiting"] == 1, f"offline should be said: {said}")
        said = told(root={"*": 0}, mark=fresh)
        check(said["note"] == "OneDrive is not syncing", f"a disconnected folder should be said: {said}")
        said = told(root={"*": 0}, mark=fresh, programs=["explorer.exe"])
        check(said["state"] == "paused" and said["note"] == "OneDrive is not running", f"a stopped program should be said: {said}")
        said = told()
        check(said["state"] == "unknown" and said["note"] == "" and said["open"] is None, f"nothing reliable, nothing said: {said}")
        old = time.time() - 3600
        os.utime(essays / "Two.txt", (old, old))
        real = storage.cloudsync.since
        storage.cloudsync.since = lambda info: info.st_mtime
        try:
            (essays / "Two.record.jsonl").unlink()
            said = told(root={"*": 1}, mark={str(essays / "Two.txt"): 0, "*": 9})
        finally:
            storage.cloudsync.since = real
        check(said["state"] == "paused" and said["note"] == "Waiting for OneDrive", f"stuck for an hour is not syncing: {said}")
        said = store.describe(home.home / "Documents" / "Manicule")["sync"]
        check(said["state"] == "unknown" and said["waiting"] == 0, f"documents on this computer have no sync state: {said}")


def test_what_can_be_connected():
    with Home() as home:
        store = storage.Storage(home.root / "data", None)
        here = home.home / "Documents" / "Manicule"
        facts(home, accounts=[], installed={"onedrive": "OneDrive.exe"})
        offers = {item["kind"]: item["url"] for item in store.describe(here)["offers"]}
        check(
            offers["onedrive"] == "" and offers["gdrive"].startswith("https://www.google.com/") and offers["dropbox"].startswith("https://www.dropbox.com/"),
            f"an installed OneDrive is opened, the others have their own page: {offers}",
        )
        root = folder(home.home / "OneDrive")
        facts(home, accounts=[["Personal", str(root)]])
        check("onedrive" not in [item["kind"] for item in store.describe(here)["offers"]], "a connected program is not offered again")


def written(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_a_second_computer_joins_the_documents_already_there():
    with Home() as home:
        made = home.services()
        shared = made["onedrive"] / "Manicule"
        theirs = {
            "History.txt": "title: History\n---\n\nWritten on the other computer.\n",
            "History.record.jsonl": '{"t": 90}\n',
            "Same.txt": "title: Same\n---\n\nEqual words.\n",
            "Physics.txt": "title: Physics\n---\n\nWaves.\n",
            "Lab/Notes.txt": "title: Notes\n---\n\nTheirs.\n",
        }
        for name, text in theirs.items():
            written(shared / name, text)
        before_there = snapshot(shared)
        start = (home.home / "Documents" / "Manicule").resolve()
        app = fake_app(home, start)
        written(start / "Same.txt", theirs["Same.txt"])
        before_here = fill(app)
        app.STATE.path = start / "History.txt"
        offered = next(item for item in app.STORAGE.describe(start)["services"] if item["name"] == "OneDrive")
        check(offered["target"] == str(shared) and offered["there"] == 4, f"the move sheet should know four documents are there: {offered}")
        answer = fileops.cloud(app, str(made["onedrive"]))
        after = snapshot(shared)
        check(Path(app.ESSAYS) == shared.resolve(), f"both computers should use one folder: {app.ESSAYS}")
        check({name: after[name] for name in before_there} == before_there, "nothing that was there may change")
        check(after["History 2.txt"] == before_here["History.txt"], f"a different document with the same name is kept beside it: {sorted(after)}")
        for ending in (".record.jsonl", ".board.json", ".evidence/quote-1.json"):
            check(after[f"History 2{ending}"] == before_here[f"History{ending}"], f"{ending} should keep the name of its document: {sorted(after)}")
        check("Same 2.txt" not in after, "an equal document is not doubled")
        check(
            after["Lab/Report.txt"] == before_here["Lab/Report.txt"] and after["Lab/graph.png"] == before_here["Lab/graph.png"],
            f"folders with one name become one folder: {sorted(after)}",
        )
        check(Path(app.STATE.path) == shared.resolve() / "History 2.txt", f"the open document should be followed to its new name: {app.STATE.path}")
        check((app.versions_folder(shared.resolve() / "History 2.txt") / "2026-12-14 10-00-00.txt").is_file(), "version history follows the new name")
        check(app.stamps.get(str(start / "History.txt")) == str(shared.resolve() / "History 2.txt"), "a waiting time stamp should follow too")
        check(snapshot(home.bin / "Manicule") == before_here, "the old folder is whole in the Recycle Bin")
        written(shared / "History 2.txt", "title: History\n---\n\nEdited after joining.\n")
        fileops.cloud_undo(app, answer["undo"])
        back = snapshot(start)
        check(set(back) == set(before_here), f"undo brings back what was brought, with its own names: {sorted(set(back) ^ set(before_here))}")
        check("Edited after joining" in (start / "History.txt").read_text(encoding="utf-8"), "with the changes made in between")
        check(snapshot(shared) == before_there, f"and leaves the other computer's documents as they were: {sorted(snapshot(shared))}")
        check(
            Path(app.STATE.path) == start / "History.txt" and app.versions_folder(start / "History.txt").is_dir(), "the open document and its history come back"
        )


def test_pictures_with_one_name_never_swap():
    with Home() as home:
        made = home.services()
        shared = made["dropbox"] / "Manicule"
        written(shared / "Essay.txt", "title: Essay\n---\n\n![](assets/figure.png)\n")
        written(shared / "assets" / "figure.png", "their picture")
        start = (home.home / "Documents" / "Manicule").resolve()
        app = fake_app(home, start)
        fill(app)
        written(start / "Mine.txt", "title: Mine\n---\n\n![](assets/figure.png)\n")
        written(start / "assets" / "figure.png", "my picture")
        before = snapshot(start)
        answer = fileops.cloud(app, str(made["dropbox"]))
        inner = [item for item in shared.iterdir() if item.name.startswith("From ")]
        check(
            len(inner) == 1 and snapshot(inner[0]) == before,
            f"everything should stay together in its own folder: {sorted(item.name for item in shared.iterdir())}",
        )
        check((shared / "assets" / "figure.png").read_text(encoding="utf-8") == "their picture", "their picture must stay theirs")
        fileops.cloud_undo(app, answer["undo"])
        check(snapshot(start) == before and not inner[0].exists(), "undo leaves nothing behind")


def test_history_is_added_to_history():
    with Home() as home:
        made = home.services()
        app = fake_app(home, home.home / "Documents" / "Manicule")
        fill(app)
        there = app.versions_folder((made["onedrive"] / "Manicule" / "History.txt").resolve())
        there.mkdir(parents=True)
        written(there / "2026-12-14 10-00-00.txt", "from an earlier stay")
        written(there / "history.json", json.dumps({"names": {"2026-12-14 10-00-00.txt": "First stay"}}))
        fileops.cloud(app, str(made["onedrive"]))
        texts = {file.read_text(encoding="utf-8") for file in there.glob("*.txt")}
        check(texts == {"from an earlier stay", "older words"}, f"both histories should be kept: {texts}")
        check(fileops.history.load(there)["names"].get("2026-12-14 10-00-00.txt") == "First stay", "a named version keeps its name")


class Stopped(BaseException):
    pass


def halted(app, where, run):
    real = getattr(fileops, where)

    def stop(*args, **kwargs):
        raise Stopped(where)

    setattr(fileops, where, stop)
    try:
        run()
    except Stopped:
        return
    finally:
        setattr(fileops, where, real)
    raise AssertionError(f"the move should have been stopped at {where}")


def again(app):
    fresh = storage.Storage(app.DATA, None)
    app.STORAGE = fresh
    app.ESSAYS = fresh.chosen() or app.ESSAYS
    app.STATE.path = None
    fileops.recover(app)


def test_a_move_cut_off_half_way():
    for where, whole in (("matches", False), ("attached", True), ("retire", True)):
        with Home() as home:
            made = home.services()
            start = (home.home / "Documents" / "Manicule").resolve()
            app = fake_app(home, start)
            before = fill(app)
            halted(app, where, lambda: fileops.cloud(app, str(made["onedrive"])))
            again(app)
            cloud = made["onedrive"] / "Manicule"
            home_now, gone = (cloud, start) if whole else (start, cloud)
            check(snapshot(home_now) == before and not gone.exists(), f"stopped at {where}: every document should be in one place: {home_now}")
            check(Path(app.ESSAYS) == home_now, f"stopped at {where}: and Manicule should use that place: {app.ESSAYS}")
            doc = home_now.resolve() / "History.txt"
            check((app.versions_folder(doc) / "2026-12-14 10-00-00.txt").is_file(), f"stopped at {where}: version history should be with its document")
            check(not (app.DATA / fileops.MOVING).exists(), "the note about the move should be gone")
            fileops.recover(app)
            answer = fileops.cloud(app, str(made["dropbox"]))
            check(
                Path(answer["current"]) == made["dropbox"] / "Manicule" and snapshot(answer["current"]) == before,
                "the next move should work as if nothing happened",
            )


def test_a_failed_move_leaves_what_arrived_meanwhile():
    for name in ("Bus.txt", "History.txt"):
        with Home() as home:
            made = home.services()
            start = (home.home / "Documents" / "Manicule").resolve()
            app = fake_app(home, start)
            before = fill(app)
            there = made["onedrive"] / "Manicule"
            real = fileops.copied

            def arriving(item, target):
                written(there / name, "from the other computer")
                if name == "History.txt":
                    fileops.copied = real
                    return real(item, target)
                raise OSError(28, "No space left on device")

            fileops.copied = arriving
            try:
                fileops.cloud(app, str(made["onedrive"]))
                failed = False
            except OSError:
                failed = True
            finally:
                fileops.copied = real
            check(failed, "the move should fail")
            check((there / name).read_text(encoding="utf-8") == "from the other computer", f"{name}: what the cloud brought stays as it came")
            check([item.name for item in there.iterdir()] == [name], f"{name}: and nothing of ours is left there: {list(there.iterdir())}")
            check(snapshot(start) == before and Path(app.ESSAYS).resolve() == start, f"{name}: every document is still at home")


def test_a_full_disk_or_a_sleeping_cloud_is_said_plainly():
    full = OSError(28, "No space left on device")
    check(fileops.plain(full) == "There is not enough space there", fileops.plain(full))
    if sys.platform == "win32":
        asleep = OSError(22, "The cloud file provider is not running", "x", 362)
        check("cloud" in fileops.plain(asleep), fileops.plain(asleep))


def essay_text(title, words):
    return f"title: {title}\nauthor: Sami\n---\n\n# {title}\n\n{words}\n"


class Desk:
    def __init__(self, documents, ready=True):
        self.documents, self.ready = documents, ready

    def __enter__(self):
        from cloudroot import CloudRoot
        from e2e import App

        self.home = Home()
        self.home.__enter__()
        self.app = self.cloud = None
        try:
            self.root = self.home.home / "OneDrive"
            if self.ready:
                self.essays = folder(self.root / "Manicule")
                facts(self.home, accounts=[["Personal", str(self.root)]], programs=["onedrive.exe"])
                self.cloud = CloudRoot(self.root)
                self.cloud.__enter__()
            else:
                facts(self.home, accounts=[], installed={"onedrive": "OneDrive.exe"})
            self.app = App()
            if not self.ready:
                self.essays = self.app.essays
            for name, text in self.documents.items():
                written(self.essays / name, text)
            self.post("/api/storage_set", {"path": str(self.essays), "move": False})
            self.app.fresh()
            window(self.app, 1707, 1000, 1.5)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *args):
        if self.app:
            self.app.close()
        if self.cloud:
            self.cloud.__exit__()
        self.home.__exit__()

    def post(self, route, body=None):
        request = urllib.request.Request(self.app.url.rstrip("/") + route, json.dumps(body or {}).encode("utf-8"), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.loads(reply.read())

    def shoot(self, name):
        shoot(self.app, f"{name}.png")


LETTERS = {
    "Letter.txt": essay_text("Letter to the council", "The path by the river floods every winter."),
    "Rivers.txt": essay_text("Rivers in winter", "Ice moves slowly past the old mill."),
    "Bridges.txt": essay_text("Bridges of the north", "Stone lasts longer than wood."),
    "Garden notes.txt": essay_text("Garden notes", "Beans before the rain."),
}


def twice(app, finder):
    x, y = spot(app, finder)
    for count in (1, 2):
        for kind in ("mousePressed", "mouseReleased"):
            app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": count})


def file_card(name):
    return f"FV.cards.find((card) => card.dataset.path.endsWith({json.dumps(name)}))"


def test_online_only_documents():
    if sys.platform != "win32":
        return
    with Desk(LETTERS) as desk:
        app, cloud, essays = desk.app, desk.cloud, desk.essays
        cloud.upload(essays / "Letter.txt")
        for name in ("Rivers.txt", "Bridges.txt"):
            cloud.leave_online(essays / name)
        home_open(app)
        time.sleep(max(4, storage.cloudsync.FRESH + 1 - time.time() + (essays / "Garden notes.txt").stat().st_mtime))
        desk.post("/api/library")
        desk.post("/api/peek", {"path": str(essays / "Rivers.txt")})
        desk.shoot("sync-1-home")
        check(app.js("document.querySelectorAll('#recent .essay-card, #recent [data-path]').length") >= 3, "the documents should be on the home page")
        files_open(app, "click")
        time.sleep(2)
        desk.shoot("sync-2-files")
        check(cloud.fetched == [], f"looking at lists must not download anything: {cloud.fetched}")
        said = {name: app.js(f"{file_card(name)}.querySelector('.fp-meta').textContent") for name in ("Letter.txt", "Rivers.txt", "Garden notes.txt")}
        check(
            said["Rivers.txt"] == "Online only"
            and said["Garden notes.txt"] == "Not uploaded yet"
            and said["Letter.txt"] not in ("Online only", "Not uploaded yet"),
            f"each document should say where it is: {said}",
        )
        cloud.delay = 2.5
        twice(app, file_card("Rivers.txt"))
        app.wait(
            "document.getElementById('toast').textContent === 'Getting it from OneDrive' && document.getElementById('toast').getClientRects().length > 0",
            5,
            "word that it is being fetched",
        )
        time.sleep(0.4)
        desk.shoot("sync-3-getting")
        app.wait(
            "(S.path || '').endsWith('Rivers.txt') && !FV.node && FLOW.editor && FLOW.editor.state.doc.textContent.includes('Ice moves slowly')",
            15,
            "the document to open",
        )
        app.wait("document.getElementById('toast').hidden || document.getElementById('toast').classList.contains('leaving')", 3, "the word to go away")
        check(cloud.fetched == ["Manicule/Rivers.txt"], f"only the opened document should be downloaded: {cloud.fetched}")
        cloud.disconnect()
        home_open(app)
        files_open(app, "click")
        twice(app, file_card("Bridges.txt"))
        wanted = "Could not get this document from OneDrive. Check that it is running and online"
        app.wait(f"!!FV.node && FV.node.textContent.includes({json.dumps(wanted)})", 8, "a kind word in Files")
        desk.shoot("sync-4-offline-files")
        files_close(app)
        app.wait("document.documentElement.classList.contains('home')", 5, "home")
        card = "[...document.querySelectorAll('#recent [data-path]')].find((node) => node.dataset.path.endsWith('Bridges.txt'))"
        click(app, card)
        app.wait(f"document.getElementById('toast').textContent.includes({json.dumps(wanted)})", 8, "a kind word at home")
        time.sleep(0.5)
        desk.shoot("sync-5-offline-home")
        check(app.js("document.querySelectorAll('#recent [data-path]').length") >= 3, "the home page should stay as it was")
        check(desk.post("/api/disk").get("changed") is not True, "the document that was open stays open")


def rows(app, sheet):
    return app.js(f"[...document.querySelectorAll('{sheet} .storage-option')].map((row) => [row.querySelector('b').textContent, row.querySelector('.storage-option-tag').textContent])")


def sheet_title(app):
    return app.js("(document.querySelector('#cloudSheet:not(.leaving) .keys-head span') || {}).textContent || ''")


def pressed(app, text, inside="#cloudSheet"):
    click(app, f"[...document.querySelectorAll('{inside}:not(.leaving) button')].find((button) => button.textContent === {json.dumps(text)})")


def test_connecting_starts_from_nothing():
    with Desk({"Letter.txt": LETTERS["Letter.txt"], "Lab/Bridges.txt": LETTERS["Bridges.txt"]}, ready=False) as desk:
        app, home = desk.app, desk.home
        app.js("window.__links = []; window.__api = api; api = (path, body) => (path === '/api/link' ? (window.__links.push(body.url), Promise.resolve({ ok: true })) : window.__api(path, body)); 0")
        home_open(app)
        app.wait("!!document.querySelector('#storageLine .storage-link')", 10, "the storage line")
        click(app, "document.querySelector('#storageLine .storage-link')")
        click(app, menu_item("Where documents are saved"))
        app.wait("!!document.querySelector('#storageSheet .storage-option')", 5, "the place chooser")
        time.sleep(0.6)
        desk.shoot("connect-1-nothing")
        seen = rows(app, "#storageSheet")
        check([row for row in seen if row[0] in ("OneDrive", "Google Drive", "Dropbox")] == [["OneDrive", "Sign in"], ["Google Drive", "Get"], ["Dropbox", "Get"]], f"what can be connected should be offered: {seen}")
        click(app, "document.querySelector('#storageSheet .storage-option[data-kind=\"gdrive\"]')")
        app.wait("!!document.querySelector('#cloudSheet:not(.leaving) .cloud-confirm')", 5, "the connect window")
        time.sleep(0.6)
        desk.shoot("connect-2-get")
        pressed(app, "Get Google Drive")
        app.wait("window.__links.length > 0", 5, "the download page to be asked for")
        check(app.js("window.__links") == ["https://www.google.com/drive/download/"], f"the provider's own page should open: {app.js('window.__links')}")
        app.browser.key("Escape")
        app.wait("!document.querySelector('#cloudSheet:not(.leaving)')", 5, "the window to close")
        files_open(app, "click")
        app.wait("!!document.querySelector('.fv-connect')", 5, "the entry in Files")
        desk.shoot("connect-3-files")
        click(app, "document.querySelector('.fv-connect')")
        app.wait("!!document.querySelector('#storageSheet .storage-option')", 5, "the place chooser over Files")
        click(app, "document.querySelector('#storageSheet .storage-option[data-kind=\"onedrive\"]')")
        app.wait("!!document.querySelector('#cloudSheet:not(.leaving) .cloud-confirm')", 5, "the connect window over Files")
        time.sleep(0.6)
        desk.shoot("connect-4-sign-in")
        check(sheet_title(app) == "Connect OneDrive", f"one window for every way in: {sheet_title(app)}")
        pressed(app, "Open OneDrive")
        time.sleep(0.5)
        folder(desk.root)
        facts(home, accounts=[["Personal", str(desk.root)]], programs=["onedrive.exe"])
        app.wait("(document.querySelector('#cloudSheet:not(.leaving) .keys-head span') || {}).textContent === 'Move to OneDrive'", 10, "the window to notice the sign-in by itself")
        time.sleep(0.4)
        desk.shoot("connect-5-ready")
        app.browser.key("Escape")
        app.wait("!document.querySelector('#cloudSheet:not(.leaving)')", 5, "Escape to close the window")
        check(app.js("!!FV.node"), "Escape should close only the window on top")
        click(app, "document.querySelector('.fv-connect')")
        app.wait("(document.querySelector('#cloudSheet:not(.leaving) .keys-head span') || {}).textContent === 'Move to OneDrive'", 5, "the same window straight away")
        pressed(app, "Move")
        target = desk.root / "Manicule"
        app.wait(f"!!FV.node && fpSame(FV.loc, {json.dumps(str(target))}) && FV.cards.length >= 2", 20, "Files to show the new place")
        app.wait("document.querySelectorAll('.fv-late-row').length === 3", 8, "the newest documents of every folder")
        desk.shoot("connect-6-moved")
        check((target / "Lab" / "Bridges.txt").is_file() and not (desk.essays / "Letter.txt").exists(), "the documents should be in OneDrive")
        check(app.js("!document.querySelector('.fv-connect')"), "nothing is left to connect")
        app.wait("[...document.querySelectorAll('#toast .toast-act')].some((b) => b.textContent === 'Undo')", 5, "Undo")
        pressed(app, "Undo", "#toast")
        app.wait(f"!!FV.node && fpSame(FV.loc, {json.dumps(str(desk.essays))})", 20, "Files to follow back")
        check((desk.essays / "Letter.txt").is_file() and not target.exists(), "undo should bring everything back")


def test_the_place_chooser_moves_like_the_connect_window():
    with Desk({"Letter.txt": LETTERS["Letter.txt"]}, ready=False) as desk:
        app, home = desk.app, desk.home
        folder(desk.root)
        facts(home, accounts=[["Personal", str(desk.root)]])
        app.js("api('/api/storage').then((info) => { STORE.info = info; storageSheet(); }); 0")
        app.wait("!!document.querySelector('#storageSheet .storage-option[data-kind=\"onedrive\"]')", 5, "the chooser")
        click(app, "document.querySelector('#storageSheet .storage-option[data-kind=\"onedrive\"]')")
        pressed(app, "Use this folder", "#storageSheet")
        app.wait("[...document.querySelectorAll('#toast .toast-act')].some((b) => b.textContent === 'Undo')", 20, "Undo after a move from the chooser")
        app.wait(f"(S.path || '').startsWith({json.dumps(str(desk.root))})", 5, "the open document to follow")
        app.settled(60)
        click(app, "FLOW.editor.view.dom.querySelector('p')")
        app.browser.type("Zq")
        app.wait("S.source.includes('Zq') && savedSource === S.source", 20, "typing to be saved")
        check(any("Zq" in file.read_text(encoding="utf-8") for file in desk.root.rglob("*.txt")), "typing after the move should land in the new place")
        check(not any(desk.essays.rglob("*.txt")) if desk.essays.exists() else True, "nothing should be written to the old place")


UNIT = [
    test_onedrive_accounts_in_any_folder,
    test_a_onedrive_nobody_signed_in_to_is_not_a_backup,
    test_google_drive_in_every_shape,
    test_an_unknown_google_folder_is_never_guessed,
    test_other_programs_say_where_their_folder_is,
    test_mac_folders,
    test_the_state_is_told_honestly,
    test_what_can_be_connected,
    test_a_second_computer_joins_the_documents_already_there,
    test_pictures_with_one_name_never_swap,
    test_history_is_added_to_history,
    test_a_move_cut_off_half_way,
    test_a_failed_move_leaves_what_arrived_meanwhile,
    test_a_full_disk_or_a_sleeping_cloud_is_said_plainly,
]
LIVE = [test_online_only_documents, test_connecting_starts_from_nothing, test_the_place_chooser_moves_like_the_connect_window]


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
