import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import conflicts
import record
from e2e import ROOT, files_open, free_port, home_open
from hands import click, key, write
from test_cloud_folders import Home, check, snapshot
from test_cloud_sync import Desk, essay_text, facts, folder, written

COPIES = {
    "OneDrive": ("Essay-LAPTOP-7Q2.txt", "Essay-DESKTOP-ABC1234.txt", "Essay-SCHOOLPC.txt", "Essay-LAPTOP-7Q2-2.txt", "Essay-Sami's MacBook Pro.txt"),
    "Dropbox": ("Essay (Sami's conflicted copy 2026-12-23).txt", "Essay (LAPTOP's conflicted copy 2026-12-23) (1).txt", "Essay (Case Conflict).txt"),
    "Nextcloud": ("Essay (conflicted copy sami 2026-12-23 093612).txt", "Essay_conflict-20261223-093612.txt"),
    "Proton Drive": ("Essay (# Edit conflict 2026-12-23 ab1C #).txt",),
    "Synology Drive": ("Essay_LAPTOP_Dec-23-0901-2026_Conflict.txt",),
    "Box": ("Essay (sami@example.com).txt",),
    "Google Drive": ("Essay (1).txt",),
    "Manicule": ("Essay (this computer).txt", "Essay (this computer 2).txt"),
}
MINE = (
    "Essay-final.txt",
    "Essay-FINAL.txt",
    "Essay-DRAFT 2.txt",
    "Essay 2.txt",
    "Essay copy.txt",
    "Essay (other version).txt",
    "Essay (3 Dec 2026 14.22).txt",
    "Essay-part-2.txt",
    "Essay (final).txt",
    "Essays.txt",
    "Essay on rivers.txt",
)

HERE_TEXT = essay_text("Rivers", "The river floods every winter.\n\nThe mill stands above it.\n\nWritten on this computer.")
THERE_TEXT = essay_text("Rivers", "The river floods every winter.\n\nThe mill stands above it.\n\nWritten on the laptop, with more words.")


class Server:
    def __enter__(self):
        self.home = Home()
        self.home.__enter__()
        self.root = folder(self.home.home / "OneDrive")
        self.essays = folder(self.root / "Manicule")
        self.data = folder(self.home.root / "data")
        facts(self.home, accounts=[["Personal", str(self.root)]], programs=["onedrive.exe"])
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        written(self.essays / "Other.txt", essay_text("Other", "Something else."))
        env = dict(os.environ, ESSAY_BUILDER_DATA=str(self.data), ESSAY_BUILDER_ESSAYS=str(self.essays), MANICULE_STAMPS="off")
        self.process = subprocess.Popen(
            [sys.executable, str(ROOT / "studio" / "serve.py"), str(self.essays / "Other.txt"), "--port", str(self.port), "--no-window", "--keep-running"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(120):
            try:
                urllib.request.urlopen(self.url, timeout=1).close()
                return self
            except OSError:
                time.sleep(0.25)
        self.__exit__()
        raise RuntimeError("the test server did not start")

    def __exit__(self, *args):
        self.process.terminate()
        self.process.wait(20)
        self.home.__exit__()

    def post(self, route, body=None):
        request = urllib.request.Request(self.url + route, json.dumps(body or {}).encode("utf-8"), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.loads(reply.read())

    def write(self, name, text):
        path = self.essays / name
        written(path, text)
        self.post("/api/open", {"path": str(path)})
        self.post("/api/record_event", {"kind": "open", "detail": {"text": text}, "path": str(path)})
        return path

    def two(self):
        base = self.write("Rivers.txt", THERE_TEXT)
        copy = self.write("Rivers-LAPTOP-7Q2.txt", HERE_TEXT)
        self.post("/api/open", {"path": str(self.essays / "Other.txt")})
        written(base.with_name("Rivers.board.json"), '{"cards": ["there"]}')
        os.rename(record.path_for(copy), base.with_name("Rivers.record-LAPTOP-7Q2.jsonl"))
        written(base.with_name("Rivers.board-LAPTOP-7Q2.json"), '{"cards": ["here"]}')
        for number, path in enumerate((base, copy)):
            os.utime(path, (time.time() - 600 + number * 300,) * 2)
        return base, copy

    def versions(self, path):
        self.post("/api/open", {"path": str(path)})
        listed = self.post("/api/versions")["versions"]
        return {item.get("label") or item["name"]: self.post("/api/version", {"name": item["name"]})["source"] for item in listed}


def lines(path):
    return path.read_bytes()


def test_names_that_sync_programs_give():
    for program, made in COPIES.items():
        for name in made:
            check(conflicts.told(Path(name).stem[len("Essay") :], True)[0], f"{program} made {name}, it should be seen as a second version")
    for name in MINE:
        found = name.startswith("Essay") and conflicts.told(Path(name).stem[len("Essay") :], True)
        check(not found or not found[0], f"{name} is a name a writer gives, it is not a second version")
    for name in (
        "Essay.record-LAPTOP-7Q2.jsonl",
        "Essay.board (Sami's conflicted copy 2026-12-23).json",
        "Essay.maps (1).jsonl",
        "Essay.record_conflict-20261223-093612.jsonl",
    ):
        check(conflicts.owner(name) == "Essay", f"{name} belongs to Essay")
    for name in ("Essay.record.jsonl", "Essay.board.json", "Essay-LAPTOP-7Q2.record.jsonl", "notes.json"):
        check(conflicts.owner(name) == "", f"{name} is not a leftover")


def test_only_real_second_versions_are_offered():
    with Home() as home:
        root = folder(home.home / "OneDrive")
        facts(home, accounts=[["Personal", str(root)]])
        cloud = folder(root / "Manicule")
        plain = folder(home.home / "Documents")
        for place, expected in ((cloud, True), (plain, False)):
            written(place / "Essay.txt", THERE_TEXT)
            written(place / "Essay (1).txt", HERE_TEXT)
            check(bool(conflicts.look(place / "Essay.txt")) is expected, f"a numbered copy counts only inside a cloud folder: {place}")
            (place / "Essay (1).txt").write_text(essay_text("Essay", "A new text about bread and ovens.\n\nNothing the same."), encoding="utf-8")
            check(conflicts.look(place / "Essay.txt") is None, "a different document that shares the name is left alone")
            (place / "Essay (1).txt").write_text(THERE_TEXT, encoding="utf-8")
            check(conflicts.look(place / "Essay.txt") is None, "there is nothing to choose between equal texts")
        written(plain / "Essay (Sami's conflicted copy 2026-12-23).txt", HERE_TEXT)
        found = conflicts.look(plain / "Essay.txt")
        check(found and found["who"] == "Sami", f"a name only a sync program gives counts anywhere: {found}")
        check(conflicts.look(plain / "Essay (Sami's conflicted copy 2026-12-23).txt")["path"] == str(plain / "Essay.txt"), "and it is seen from the copy too")


def test_whichever_is_kept_nothing_is_lost():
    for mode in ("this", "other", "both"):
        with Server() as server:
            base, copy = server.two()
            here_record, there_record = lines(base.with_name("Rivers.record-LAPTOP-7Q2.jsonl")), lines(record.path_for(base))
            shown = {item["name"] for item in server.post("/api/files_list", {"path": str(server.essays)})["items"]}
            check(shown == {"Other.txt", "Rivers.txt", "Rivers-LAPTOP-7Q2.txt"}, f"leftovers of records and boards are not documents: {sorted(shown)}")
            server.post("/api/open", {"path": str(base)})
            found = server.post("/api/files_copies", {"path": str(base)})
            check(found["who"] == "LAPTOP-7Q2" and found["path"] == str(base) and found["copy"] == str(copy), f"the second version should be seen: {found}")
            check([item["open"] for item in found["versions"]] == [True, False], f"it should know which one is open: {found}")
            answer = server.post("/api/files_choose", {"path": str(base), "copy": str(copy), "mode": mode})
            check(not answer.get("error"), f"{mode}: {answer}")
            if mode == "both":
                other = Path(answer["copy"])
                check(other.name == "Rivers (other version).txt" and not copy.exists(), f"both stay, with a calm name: {answer}")
                check(base.read_text(encoding="utf-8") == THERE_TEXT and other.read_text(encoding="utf-8") == HERE_TEXT, "both texts stay as they were")
                check(
                    lines(record.path_for(base)) == there_record and lines(record.path_for(other)) == here_record,
                    "each document keeps its own record, byte for byte",
                )
                check("here" in other.with_name("Rivers (other version).board.json").read_text(encoding="utf-8"), "and its own board")
                check(server.post("/api/files_copies", {"path": str(base)}) == {}, "and it does not ask again")
            else:
                kept, left = (THERE_TEXT, HERE_TEXT) if mode == "this" else (HERE_TEXT, THERE_TEXT)
                kept_record, left_record = (there_record, here_record) if mode == "this" else (here_record, there_record)
                check(base.read_text(encoding="utf-8") == kept and not copy.exists(), f"{mode}: the chosen text is the document")
                check(lines(record.path_for(base)) == kept_record, f"{mode}: the record that belongs to the chosen text is used, unchanged")
                board = base.with_name("Rivers.board.json").read_text(encoding="utf-8")
                check(("there" if mode == "this" else "here") in board, f"{mode}: the board that belongs to it too: {board}")
                aside = snapshot(server.data / "deleted")
                names = sorted(name.split("/", 1)[1] for name in aside)
                check(
                    "Rivers-LAPTOP-7Q2.txt" in names and any(name.endswith("record.jsonl") for name in names),
                    f"{mode}: the other is in Recently deleted, whole: {names}",
                )
                held = next((server.data / "deleted").rglob("*.record.jsonl"))
                check(lines(held) == left_record, f"{mode}: with its record unchanged")
                said = server.versions(base)
                check(left in said.values(), f"{mode}: the version that was not chosen is in Version history: {list(said)}")
                label = "Other version from LAPTOP-7Q2" if mode == "this" else "Version not kept"
                check(said.get(label) == left, f"{mode}: with a clear name: {list(said)}")
            left_over = [item.name for item in server.essays.iterdir() if conflicts.owner(item.name)]
            check(left_over == [], f"{mode}: no loose files stay behind: {left_over}")


def test_the_record_that_belongs_is_used():
    with Server() as server:
        base = server.write("Rivers.txt", THERE_TEXT)
        spare = server.write("Spare.txt", HERE_TEXT)
        server.post("/api/open", {"path": str(server.essays / "Other.txt")})
        stray = base.with_name("Rivers.record-LAPTOP-7Q2.jsonl")
        os.rename(record.path_for(spare), stray)
        mine, other = lines(record.path_for(base)), lines(stray)
        base.write_text(HERE_TEXT, encoding="utf-8")
        server.post("/api/open", {"path": str(base)})
        check(
            lines(record.path_for(base)) == other and lines(stray) == mine,
            "the record whose last words are the document should be used, the other stays beside it",
        )
        moved = server.post("/api/files_rename", {"path": str(base), "name": "Water"})
        check(
            not moved.get("error") and base.with_name("Water.record-LAPTOP-7Q2.jsonl").read_bytes() == mine,
            f"it follows when the document gets a new name: {moved}",
        )
        check(not stray.exists(), "and leaves nothing behind")


def test_opened_from_the_copy_with_more_than_one():
    with Server() as server:
        base, copy = server.two()
        mine = base.with_name("Rivers (this computer).txt")
        third = essay_text("Rivers", "The river floods every winter.\n\nThe mill stands above it.\n\nWritten while leaving.")
        written(mine, third)
        server.post("/api/open", {"path": str(copy)})
        found = server.post("/api/files_copies", {"path": str(copy)})
        check(found["path"] == str(base) and [item["open"] for item in found["versions"]] == [False, True], f"the copy knows its document: {found}")
        server.post("/api/files_choose", {"path": found["path"], "copy": found["copy"], "mode": "other"})
        state = json.loads(urllib.request.urlopen(server.url + "/api/state", timeout=20).read())
        check(
            state["path"] == str(base) and state["source"].strip() == HERE_TEXT.strip(),
            f"the open text becomes the document, with the document's name: {state['path']}",
        )
        saved = server.post("/api/save", {"source": HERE_TEXT + "\nMore.\n", "path": str(base)})
        check(not saved.get("conflict") and "More." in base.read_text(encoding="utf-8"), f"writing goes on without a new question: {list(saved)}")
        found = server.post("/api/files_copies", {"path": str(base)})
        check(found.get("who") == "this computer", f"then the next one is offered, also the one Manicule saved itself: {found}")
        server.post("/api/files_choose", {"path": str(base), "copy": found["copy"], "mode": "this"})
        check(server.post("/api/files_copies", {"path": str(base)}) == {}, "until there is one document")
        kept = {text.strip() for text in server.versions(base).values()}
        check({THERE_TEXT.strip(), third.strip()} <= kept, f"with every text in Version history: {len(kept)}")


def sheet(app):
    return app.js(
        "[...document.querySelectorAll('#copiesSheet:not(.leaving) .storage-option')].map((row) => [row.querySelector('b').textContent, row.querySelector('.storage-option-main span').textContent, row.querySelector('.storage-option-tag').textContent, row.classList.contains('on')])"
    )


def option(name):
    return (
        f"[...document.querySelectorAll('#copiesSheet:not(.leaving) .storage-option')].find((row) => row.querySelector('b').textContent === {json.dumps(name)})"
    )


def button(text):
    return f"[...document.querySelectorAll('#copiesSheet:not(.leaving) .storage-foot button')].find((item) => item.textContent === {json.dumps(text)})"


def shown(text):
    return f"FLOW.editor && FLOW.editor.state.doc.textContent.includes({json.dumps(text)})"


GONE = "!document.querySelector('#copiesSheet')"
ASKED = "!!document.querySelector('#copiesSheet:not(.leaving)')"


def test_choosing_when_a_document_is_opened():
    documents = {
        "Rivers.txt": HERE_TEXT,
        "Letter.txt": essay_text("Letter to the council", "The path by the river floods every winter."),
        "Bridges.txt": essay_text("Bridges of the north", "Stone lasts longer than wood."),
    }
    with Desk(documents) as desk:
        app, essays = desk.app, desk.essays
        laptop = essays / "Rivers-LAPTOP-7Q2.txt"
        written(laptop, THERE_TEXT)
        os.utime(essays / "Rivers.txt", (time.time() - 7200,) * 2)
        home_open(app)
        card = "[...document.querySelectorAll('#recent [data-path]')].find((node) => node.dataset.path.endsWith('Rivers.txt'))"
        app.wait(f"!!({card})", 10, "the document on the home page")
        click(app, card)
        app.wait(ASKED, 15, "the question")
        time.sleep(0.6)
        desk.shoot("copies-1-asked")
        rows = sheet(app)
        check([row[0] for row in rows] == ["This version", "From LAPTOP-7Q2", "Both"], f"three plain choices: {rows}")
        check(
            rows[0][1].startswith("2 h ago") and "words" in rows[0][1] and rows[1][2] == "Newest" and rows[1][3],
            f"with time and length, the newest picked: {rows}",
        )
        key(app, "Escape")
        app.wait(GONE, 5, "the question to go away")
        check(laptop.is_file() and app.js(shown("Written on this computer")), "Later changes nothing")
        app.js("window.dispatchEvent(new Event('focus'))")
        time.sleep(1.5)
        check(app.js(GONE), "and it does not ask again at once")
        app.fresh()
        home_open(app)
        click(app, card)
        app.wait(ASKED, 15, "the question on another day")
        click(app, option("This version"))
        click(app, option("From LAPTOP-7Q2"))
        click(app, button("Keep"))
        app.wait(f"{GONE} && {shown('Written on the laptop')}", 15, "the other version on the page")
        app.wait(
            "document.getElementById('toast').textContent.includes('The other version is kept') && !document.getElementById('toast').hidden",
            5,
            "word of where the first one is",
        )
        time.sleep(0.5)
        desk.shoot("copies-2-kept")
        check(app.js("S.path.endsWith('Rivers.txt')") and not laptop.exists(), "it stays one document with its own name")
        click(app, "[...document.querySelectorAll('#toast button')].find((item) => item.textContent === 'Version history')")
        app.wait("document.body.textContent.includes('Version not kept')", 10, "the version that was left")
        time.sleep(1.2)
        desk.shoot("copies-3-history")
        key(app, "Escape")
        time.sleep(1)
        phone = essays / "Rivers (Sami's conflicted copy 2026-12-23).txt"
        written(phone, HERE_TEXT)
        app.js("window.dispatchEvent(new Event('focus'))")
        app.wait(ASKED, 10, "the question while the document is open")
        check([row[0] for row in sheet(app)] == ["This version", "From Sami", "Both"], f"named after who made it: {sheet(app)}")
        click(app, option("Both"))
        click(app, button("Keep"))
        app.wait(GONE, 10, "the question to go away")
        check((essays / "Rivers (other version).txt").read_text(encoding="utf-8") == HERE_TEXT and not phone.exists(), "both are kept as two documents")
        app.wait("document.getElementById('toast').textContent.includes('Kept both')", 5, "a short word")
        files_open(app, "click")
        time.sleep(1)
        desk.shoot("copies-4-files")


LONG = "\n\n".join(
    f"Paragraph {number} tells how the river moved past the old mill in the year {1700 + number} and what the town did about it." for number in range(1, 61)
)
WATCH = """(() => {
window.WATCHED = [];
window.WATCHING = true;
const line = () => [...document.querySelectorAll('.ProseMirror p')].find((node) => node.textContent.startsWith('Paragraph 40 '));
const step = () => {
  if (!window.WATCHING) return;
  const node = line();
  window.WATCHED.push(node && node.getClientRects().length ? Math.round(node.getBoundingClientRect().top) : null);
  requestAnimationFrame(step);
};
step();
return true;
})()"""
CARET = "(() => { const { $from } = FLOW.editor.state.selection; return [$from.parent.textContent.slice(0, 13), $from.parentOffset, FLOW.editor.view.hasFocus()]; })()"


def test_a_change_from_the_other_computer_arrives_quietly():
    with Desk({"Town.txt": essay_text("The town", LONG), "Letter.txt": essay_text("Letter", "Short.")}) as desk:
        app, path = desk.app, desk.essays / "Town.txt"
        home_open(app)
        card = "[...document.querySelectorAll('#recent [data-path]')].find((node) => node.dataset.path.endsWith('Town.txt'))"
        app.wait(f"!!({card})", 10, "the document on the home page")
        click(app, card)
        app.wait(shown("Paragraph 60"), 20, "the document")
        app.settled()
        app.caret_to_paragraph("Paragraph 40 ")
        write(app, " Mine")
        app.settled()
        time.sleep(3.2)
        before = app.js(CARET)
        check(before[0].startswith("Paragraph 40") and before[2], f"the caret should be in the text: {before}")
        text = path.read_text(encoding="utf-8")
        check("Mine" in text, "my own words should be saved first")
        changed = text.replace(
            "Paragraph 3 tells", "A new first line from the laptop.\n\nAnd a second one, both above the caret.\n\nParagraph 3 tells"
        ).replace("Paragraph 50 tells", "Paragraph 50 now tells")
        path.write_text(changed, encoding="utf-8")
        app.js(WATCH)
        app.js("window.dispatchEvent(new Event('focus'))")
        app.wait(shown("both above the caret"), 15, "the change to arrive")
        time.sleep(3.5)
        seen = app.js("(() => { window.WATCHING = false; return window.WATCHED; })()")
        desk.shoot("copies-5-arrived")
        after = app.js(CARET)
        check(after == before, f"the caret should stay in the same word: {before} became {after}")
        gone = sum(1 for top in seen if top is None)
        spread = max(top for top in seen if top is not None) - min(top for top in seen if top is not None)
        check(gone == 0 and spread <= 4, f"the line being read should not jump or blink: moved {spread} px, missing in {gone} of {len(seen)} frames")
        write(app, " more")
        app.settled()
        saved = path.read_text(encoding="utf-8")
        check("Mine more" in saved and "both above the caret" in saved and "Paragraph 50 now tells" in saved, "writing goes on with both changes")
        for _ in range(12):
            key(app, "z", 2)
            time.sleep(0.05)
        app.settled()
        check(app.js(shown("both above the caret")), "Ctrl+Z takes back only what was typed here")
        app.js("(async () => { await proofFlush(); return true; })()")
        items = record.events(record.read(record.path_for(path)))
        check(
            bytes(record.final(items)).decode("utf-16-le").strip() == path.read_text(encoding="utf-8").strip(),
            "the writing record still ends with the text of the document",
        )
        check(
            any((item.get("detail") or {}).get("outside") for item in items if isinstance(item.get("detail"), dict)),
            "and says that some of it came from outside",
        )


UNIT = [
    test_names_that_sync_programs_give,
    test_only_real_second_versions_are_offered,
    test_whichever_is_kept_nothing_is_lost,
    test_the_record_that_belongs_is_used,
    test_opened_from_the_copy_with_more_than_one,
]
LIVE = [test_choosing_when_a_document_is_opened, test_a_change_from_the_other_computer_arrives_quietly]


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
