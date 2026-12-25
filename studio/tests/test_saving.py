import ctypes
import errno
import json
import os
import random
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
ROOT = STUDIO.parent
TEMP = Path(tempfile.mkdtemp(prefix="manicule-saving-")).resolve()
for key in [key for key in os.environ if key.startswith(("MANICULE_", "ESSAY_BUILDER_"))]:
    os.environ.pop(key)
os.environ["MANICULE_DATA"] = str(TEMP / "data")
os.environ["MANICULE_ESSAYS"] = str(TEMP / "essays")
os.environ["MANICULE_HOME"] = str(TEMP / "home")
os.environ["MANICULE_TRASH"] = str(TEMP / "trash")
os.environ["MANICULE_STAMPS"] = "off"
os.environ["MANICULE_REVEAL"] = "off"
for name in ("data", "essays", "home", "trash"):
    (TEMP / name).mkdir()
sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(ROOT / "engine"))

import pymupdf  # noqa: E402

import history  # noqa: E402
import serve  # noqa: E402

HEAD = "title: {}\ncover: no\ncontents: no\n---\n\n"
BASE = ""


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def call(base, route, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(base + route, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return json.loads(answer.read() or b"null")
    except urllib.error.HTTPError as error:
        return json.loads(error.read() or b"null")


def post(route, body):
    return call(BASE, route, body)


def document(name, text="One line.", folder=None):
    path = (folder or TEMP / "essays" / name) / f"{name}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEAD.format(name) + text + "\n", encoding="utf-8")
    return path


def words(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def opened(path):
    state = post("/api/open", {"path": str(path)})
    check(state.get("open"), f"{path.name} should open: {str(state)[:200]}")
    return state


def save(path, text, page="one", rev=None, **more):
    return post("/api/save", {"source": text, "path": str(path), "stamp": time.time() * 1000, "page": page, "rev": rev, **more})


def test_two_windows_each_save_their_own_document():
    first, second = document("Window one"), document("Window two")
    one = opened(first)
    opened(second)
    answer = save(first, one["source"] + "Written in the first window.\n", rev=one.get("rev"))
    check("first window" in words(first), f"a save from the other window must reach its own document: {answer}")
    check(answer.get("ok") and not answer.get("stale"), f"and it must say so: {answer}")
    check("first window" not in words(second), "the open document must stay as it is")


def test_a_save_after_going_home_still_lands():
    path = document("Late home")
    state = opened(path)
    post("/api/close", {})
    answer = save(path, state["source"] + "The last words.\n", rev=state.get("rev"))
    check(answer.get("ok") and "The last words." in words(path), f"a save that arrives after Home must reach the file: {answer}")


def test_a_late_save_follows_a_document_that_got_its_name():
    folder = TEMP / "essays"
    made = post("/api/new", {})
    path = Path(made["path"])
    check(path.stem.startswith("Untitled"), f"a new document should start untitled: {path}")
    named = made["source"].replace("title: Untitled document", "title: Rivers of Egypt")
    save(path, named, rev=made.get("rev"))
    opened(document("Something else"))
    target = path.with_name("Rivers of Egypt.txt")
    check(target.is_file(), "the document should take its title as its name")
    answer = save(path, named + "Typed as it was renamed.\n", rev=made.get("rev"))
    check("Typed as it was renamed." in words(target) and not path.exists(), f"a late save must follow the new name: {answer} {[item.name for item in folder.glob('*.txt')]}")


def test_an_older_window_never_overwrites_a_newer_one():
    path = document("Shared")
    state = opened(path)
    save(path, state["source"] + "From the first window.\n", page="one", rev=state.get("rev"))
    answer = save(path, state["source"] + "From the second window.\n", page="two", rev=state.get("rev"))
    check("From the first window." in words(path), "text from the first window must not vanish")
    check(answer.get("conflict"), f"the second window must be told: {answer}")
    answer = post("/api/disk", {"path": str(path), "page": "two", "rev": state.get("rev")})
    check(answer.get("changed"), f"the second window should see that the file moved on: {answer}")
    answer = post("/api/disk", {"path": str(path), "page": "one", "rev": state.get("rev")})
    check(not answer.get("changed"), f"the first window wrote it: {answer}")
    answer = post("/api/resolve", {"mode": "both", "source": state["source"] + "From the second window.\n", "path": str(path), "page": "two"})
    check(answer.get("ok") and answer.get("copy"), f"keeping both should work: {answer}")
    check("From the first window." in words(path.with_name(f"{answer['copy']}.txt")) and "From the second window." in words(path), "both texts must be on disk")
    answer = save(path, state["source"] + "From the second window.\nMore.\n", page="two", rev=answer.get("rev"))
    check(answer.get("ok"), f"the question must not come back: {answer}")


def test_going_back_to_an_older_text_never_hides_the_other_window():
    path = document("Going back")
    state = opened(path)
    base = state["source"]
    first = save(path, base + "One\n", page="one", rev=state.get("rev"))
    mine = save(path, base + "One two\n", page="one", rev=first["rev"])
    other = opened(path)
    check(save(path, base + "One\n", page="two", rev=other.get("rev")).get("ok"), "the second window should save its change")
    look = post("/api/disk", {"path": str(path), "page": "one", "rev": mine["rev"]})
    check(look.get("changed"), f"the first window should see the change, also when it wrote the same text before: {look}")
    answer = save(path, base + "One two!\n", page="one", rev=mine["rev"])
    check(answer.get("conflict"), f"the first window should be asked: {answer}")
    check(words(path).endswith("One\n"), "nothing may be written before it answers")
    left = save(path, base + "One two!\n", page="one", rev=mine["rev"], leaving=True)
    check(left.get("copy") and words(path).endswith("One\n") and "One two!" in words(path.with_name(f"{left['copy']}.txt")), f"closing the first window should keep both texts: {left}")
    kept = post("/api/resolve", {"mode": "both", "source": base + "One two!\n", "path": str(path), "page": "one"})
    check(kept.get("ok") and "One two!" in words(path) and words(path.with_name(f"{kept['copy']}.txt")).endswith("One\n"), f"keeping both should keep both: {kept}")
    check(save(path, base + "One two! Three\n", page="one", rev=kept["rev"]).get("ok"), "and the question should not come back")
    check(save(path, base + "Late.\n", page="two", rev=other.get("rev")).get("conflict"), "now the second window is the one that is asked")


def test_one_window_is_never_asked_about_its_own_writing():
    path = document("Alone")
    state = opened(path)
    base = state["source"]
    for number in range(40):
        answer = save(path, base + "word " * number + "\n", page="one", rev=state.get("rev"))
        check(answer.get("ok") and not answer.get("conflict"), f"answers that never came back are no reason to ask ({number}): {answer}")
    now = path.stat()
    os.utime(path, ns=(now.st_atime_ns, now.st_mtime_ns + 5_000_000_000))
    check(not post("/api/disk", {"path": str(path), "page": "one", "rev": state.get("rev")}).get("changed"), "a new date on the same text is no change")
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
    check(save(path, base + "After the sync.\n", page="one", rev=state.get("rev")).get("ok"), "and other line ends are none either")
    path.write_text(base + "word " * 20 + "\n", encoding="utf-8")
    check(save(path, base + "Still writing.\n", page="one", rev=state.get("rev")).get("ok"), "a sync that puts back an older text of this window is no other writer")
    saved = [save(path, base + f"{text}\n", page="one", rev=answer["rev"]) for text in ("Undone", "Done", "Undone", "Done again")]
    check(all(item.get("ok") for item in saved), f"undo and redo are the same writer: {saved}")
    drawn = post("/api/render", {"source": base + "Drawn.\n", "path": str(path), "page": "one", "rev": state.get("rev"), "stamp": time.time() * 1000})
    check(drawn.get("pages") and not drawn.get("conflict"), "a drawing saves for the same writer")
    opened(path)
    check(save(path, base + "After opening it once more.\n", page="one", rev=drawn.get("rev")).get("ok"), "a second window that only reads changes nothing")


def pages_of(data):
    with pymupdf.open("pdf", data) as doc:
        return [" ".join(page.get_text().split()) for page in doc]


def fetched(made):
    with urllib.request.urlopen(f"{BASE}/export/{made.get('job', '')}/{urllib.request.quote(made['name'])}", timeout=30) as answer:
        return answer.read()


def test_each_export_keeps_its_own_pages():
    path = document("Exported", "Alpha page.\n\n:::pagebreak\n\nBeta page.")
    twin = document("Exported", "Another essay with the same name.", TEMP / "essays" / "Elsewhere")
    opened(path)
    first = post("/api/export", {"pages": "1", "path": str(path)})
    second = post("/api/export", {"pages": "2", "path": str(path)})
    post("/api/open", {"path": str(twin)})
    third = post("/api/export", {"path": str(twin)})
    word = post("/api/export_docx", {"path": str(path)})
    check(first.get("name") == second.get("name") == third.get("name") == "Exported.pdf", f"the file should still be called after its document: {first} {second} {third}")
    shown = [pages_of(fetched(made)) for made in (first, second, third)]
    check(len(shown[0]) == 1 and "Alpha" in shown[0][0], f"the first window should get its own pages: {shown[0]}")
    check(len(shown[1]) == 1 and "Beta" in shown[1][0], f"and so should the second: {shown[1]}")
    check("Another essay" in shown[2][0], f"and the other essay: {shown[2]}")
    target = TEMP / "kept.pdf"
    copied = post("/api/copy_export", {**first, "path": str(target)})
    check(copied.get("ok") and "Alpha" in pages_of(target.read_bytes())[0], f"saving to a folder should save the pages of that export: {copied}")
    check(fetched(word)[:2] == b"PK" and Path(word["essay"]) == path, f"a Word file should come from the window that asked: {word['essay']}")
    lost = post("/api/copy_export", {"name": first["name"], "path": str(TEMP / "guess.pdf")})
    check(lost.get("error") and not (TEMP / "guess.pdf").exists(), f"without knowing which export, nothing may be handed out: {lost}")


def test_a_drawing_reads_the_files_beside_its_own_document():
    folders = [TEMP / "essays" / f"Beside {name}" for name in ("A", "B")]
    essays = [document("Same name", ":::include part.txt\n\nThe end.", folder) for folder in folders]
    for folder, text in zip(folders, ("Part of A.", "Part of B.")):
        (folder / "part.txt").write_text(f"{text}\n", encoding="utf-8")
    opened(essays[1])
    state = opened(essays[0])
    real = serve.STATE.backup

    def slow(*args, **kwargs):
        post("/api/disk", {"path": str(essays[1]), "page": "two", "claim": True})
        return real(*args, **kwargs)

    serve.STATE.backup = slow
    try:
        drawn = post("/api/render", {"source": state["source"] + "\nMore.\n", "path": str(essays[0]), "page": "one", "rev": state.get("rev"), "stamp": time.time() * 1000})
    finally:
        serve.STATE.backup = real
    shown = " ".join(pages_of(serve.STATE.drawings.print_of(drawn["drawing"])))
    check("Part of A." in shown and "More." in shown and "Part of B." not in shown, f"the pages should be made of the files of their own document: {shown}")
    check("More." in words(essays[0]) and "More." not in words(essays[1]), "and the words should be saved in it")
    check(serve.STATE.drawings.last_of(essays[1]) != drawn["drawing"], "and never count as pages of the other one")


def test_a_clock_set_back_never_drops_a_save():
    path = document("Clock")
    state = opened(path)
    now = time.time() * 1000
    post("/api/save", {"source": state["source"] + "Before.\n", "path": str(path), "stamp": now, "page": "before", "rev": state.get("rev")})
    again = post("/api/disk", {"path": str(path)}) and call(BASE, "/api/state")
    answer = post("/api/save", {"source": state["source"] + "Before.\nAfter.\n", "path": str(path), "stamp": now - 20000, "page": "after", "rev": again.get("rev")})
    check("After." in words(path), f"a save with an earlier clock must still be written: {answer}")


def test_an_older_save_of_the_same_page_never_wins():
    path = document("Order")
    state = opened(path)
    now = time.time() * 1000
    post("/api/save", {"source": state["source"] + "Newest.\n", "path": str(path), "stamp": now, "page": "one", "rev": state.get("rev")})
    for age in (5, 90000):
        post("/api/save", {"source": state["source"] + "Older.\n", "path": str(path), "stamp": now - age, "page": "one", "rev": state.get("rev")})
        check("Newest." in words(path) and "Older." not in words(path), f"a save that arrives late must not undo a newer one ({age} ms)")


def test_half_an_emoji_does_not_stop_saving():
    path = document("Emoji")
    state = opened(path)
    answer = save(path, state["source"] + "Half \ud83d and whole \U0001f600 end.\n", rev=state.get("rev"))
    check(answer.get("ok") and "and whole \U0001f600 end." in words(path), f"broken characters must not block a save: {answer}")
    answer = save(path, state["source"] + "Half \ud83d and whole \U0001f600 end. More.\n", rev=answer.get("rev"))
    check(answer.get("ok"), f"and the next save is not a clash: {answer}")


def test_the_text_is_flushed_before_it_replaces_the_file():
    path = document("Power")
    state = opened(path)
    steps, flush, swap = [], os.fsync, os.replace
    try:
        os.fsync = lambda handle: (steps.append("flush"), flush(handle))[1]
        os.replace = lambda old, new, **more: (steps.append(f"swap {Path(new).name}"), swap(old, new, **more))[1]
        save(path, state["source"] + "Safe.\n", rev=state.get("rev"))
    finally:
        os.fsync, os.replace = flush, swap
    check("swap Power.txt" in steps and "flush" in steps[: steps.index("swap Power.txt")], f"a power cut must never leave an empty file: {steps}")


def hold(path, share):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.CreateFileW(str(path), 0x80000000, share, None, 3, 0, None)
    check(handle not in (None, ctypes.c_void_p(-1).value), "the file should be held")
    return lambda: kernel.CloseHandle(handle)


def unsaved_on_open(path):
    return (opened(path).get("unsaved") or {}).get("source", "")


def test_a_file_held_by_another_program_loses_nothing():
    if os.name != "nt":
        return
    path = document("Held")
    state = opened(path)
    free = hold(path, 1 | 2)
    try:
        answer = save(path, state["source"] + "While shared.\n", rev=state.get("rev"))
    finally:
        free()
    check(answer.get("ok") and "While shared." in words(path), f"a file that may be written must be written: {answer}")
    free = hold(path, 0)
    try:
        began = time.time()
        answer = save(path, state["source"] + "While shared.\nWhile locked.\n", rev=answer.get("rev"))
        check(answer.get("error") and not answer.get("ok"), f"a locked file must be told as not saved: {answer}")
        check(time.time() - began < 6, "a locked file must not hang the app")
        check(any("While locked." in words(file) for file in (TEMP / "data").rglob("*") if file.suffix in {".txt", ".json"}), "the text must be kept somewhere else at once")
    finally:
        free()
    check("While locked." in unsaved_on_open(path), "the next open must offer the text back")
    answer = save(path, state["source"] + "While shared.\nWhile locked.\nFree again.\n", rev=call(BASE, "/api/state").get("rev"))
    check(answer.get("ok") and "Free again." in words(path), f"saving goes on once the file is free: {answer}")


def test_a_short_lock_is_waited_out():
    if os.name != "nt":
        return
    path = document("Short lock")
    state = opened(path)
    free = hold(path, 0)
    threading.Timer(0.5, free).start()
    answer = save(path, state["source"] + "After the lock.\n", rev=state.get("rev"))
    check(answer.get("ok") and "After the lock." in words(path), f"half a second of sync must not be an error: {answer}")
    free = hold(path, 0)
    threading.Timer(0.5, free).start()
    state = post("/api/open", {"path": str(path)})
    check(state.get("open") and "After the lock." in state["source"], f"nor must it stop a document from opening: {str(state)[:200]}")


def test_a_read_only_file_names_the_cause_and_keeps_the_text():
    path = document("Read only")
    state = opened(path)
    os.chmod(path, stat.S_IREAD)
    try:
        answer = save(path, state["source"] + "First try.\n", rev=state.get("rev"))
        check(answer.get("error") == "The file is read-only", f"the cause should be said plainly: {answer}")
        save(path, state["source"] + "First try.\nSecond try.\n", rev=state.get("rev"))
        check("Second try." in unsaved_on_open(path), "the newest unsaved text must be offered")
    finally:
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    state = opened(path)
    check("Second try." in (state.get("unsaved") or {}).get("source", ""), "and offered again until it is answered")
    check(state["unsaved"].get("newer") is False, f"the file is older than the unsaved text: {state['unsaved'].get('newer')}")
    post("/api/unsaved", {"path": str(path), "done": True})
    check(not opened(path).get("unsaved"), "an answer is for good")


def test_saving_again_clears_what_was_kept():
    path = document("Heals")
    state = opened(path)
    os.chmod(path, stat.S_IREAD)
    try:
        save(path, state["source"] + "Stuck.\n", rev=state.get("rev"))
    finally:
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    answer = save(path, state["source"] + "Stuck.\nMoving.\n", rev=state.get("rev"))
    check(answer.get("ok"), f"the retry should work: {answer}")
    check(not opened(path).get("unsaved"), "nothing is unsaved any more")


def test_an_unanswered_offer_survives_new_writing():
    path = document("Unanswered")
    state = opened(path)
    os.chmod(path, stat.S_IREAD)
    try:
        save(path, state["source"] + "Yesterday.\n", rev=state.get("rev"))
    finally:
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    serve.STATE.books = {}
    state = opened(path)
    check(state.get("unsaved"), "yesterday's text should be offered")
    save(path, state["source"] + "Today.\n", rev=state.get("rev"))
    state = opened(path)
    check("Yesterday." in (state.get("unsaved") or {}).get("source", ""), "writing on must not throw the offer away")
    check("Today." in state["source"], "and today's text is saved")
    os.utime(path, (time.time() + 60, time.time() + 60))
    check(opened(path)["unsaved"].get("newer") is True, "a file that is newer than the offer must be known, so it is never written over")
    post("/api/unsaved", {"path": str(path), "done": True})


def test_a_folder_that_vanished_is_offered_at_home():
    path = document("Vanished", folder=TEMP / "stick" / "Vanished")
    state = opened(path)
    shutil.rmtree(path.parent)
    answer = save(path, state["source"] + "Written with no folder.\n", rev=state.get("rev"))
    check(answer.get("error") == "The folder is not there any more", f"the cause should be said plainly: {answer}")
    home = post("/api/close", {})
    offers = home.get("unsaved") or []
    check([item["name"] for item in offers if item["gone"]] == ["Vanished"], f"Home should offer the text: {offers}")
    back = post("/api/unsaved", {"path": str(path), "restore": True})
    check(back.get("open") and "Written with no folder." in back["source"], f"the text should come back as a document: {str(back)[:200]}")
    check((TEMP / "essays") in Path(back["path"]).parents, "in the documents folder")
    check(not post("/api/close", {}).get("unsaved"), "and the offer is gone")


def test_save_a_copy_when_the_place_is_gone():
    path = document("Unplugged", folder=TEMP / "stick" / "Unplugged")
    state = opened(path)
    shutil.rmtree(path.parent)
    text = state["source"] + "Keep going.\n"
    save(path, text, rev=state.get("rev"))
    made = post("/api/save_copy", {"source": text, "path": str(path)})
    check(made.get("open") and "Keep going." in words(Path(made["path"])), f"a copy should be saved and opened: {str(made)[:200]}")
    check(not post("/api/close", {}).get("unsaved"), "a saved copy is not unsaved")


def test_a_leftover_temp_file_is_looked_at_once():
    path = document("Leftover")
    whole = words(path)
    spare = path.with_name(f".{path.name}.saving")
    old = time.time() - 60
    spare.write_text(whole + "The last sentence before the crash.\n", encoding="utf-8")
    os.utime(spare, (old, old))
    state = opened(path)
    check("before the crash." in (state.get("unsaved") or {}).get("source", ""), f"newer text in a leftover must be offered: {state.get('unsaved')}")
    check(not spare.exists(), "and the leftover is cleared")
    post("/api/unsaved", {"path": str(path), "done": True})
    for junk in (b"", b"\x00" * 200, whole.encode("utf-8")[:30], whole.encode("utf-8")):
        spare.write_bytes(junk)
        os.utime(spare, (old, old))
        state = opened(path)
        check(not state.get("unsaved") and not spare.exists(), f"a useless leftover must go quietly: {junk[:20]!r} {state.get('unsaved')}")


def test_an_emptied_file_offers_its_last_version():
    path = document("Emptied", "A page of real writing.")
    opened(path)
    post("/api/close", {})
    for damage in (b"", b"\x00" * 300):
        path.write_bytes(damage)
        state = opened(path)
        check("A page of real writing." in (state.get("unsaved") or {}).get("source", ""), f"an empty file should offer its last version: {str(state)[:200]}")
    post("/api/unsaved", {"path": str(path), "done": True})
    check(not opened(path).get("unsaved"), "once answered it stays quiet")
    fresh = TEMP / "essays" / "New text file.txt"
    fresh.write_bytes(b"")
    check(not opened(fresh).get("unsaved"), "a file that never had text has nothing to offer")


def test_notepad_encodings_open_and_save():
    for name, encoding in (("Plain ansi", "cp1252"), ("Wide", "utf-16")):
        path = TEMP / "essays" / f"{name}.txt"
        path.write_bytes((HEAD.format(name) + "Café and naïve.\n").encode(encoding))
        state = post("/api/open", {"path": str(path)})
        check(state.get("open") and "Café and naïve." in state.get("source", ""), f"{encoding}: the text should open as written: {str(state)[:200]}")
        answer = save(path, state["source"] + "Más.\n", rev=state.get("rev"))
        check(answer.get("ok") and "Café and naïve." in words(path) and "Más." in words(path), f"{encoding}: and save: {answer}")
        path.write_bytes((HEAD.format(name) + "Changed in Notepad: é.\n").encode(encoding))
        answer = save(path, state["source"] + "Mine.\n", rev=answer.get("rev"))
        check(answer.get("conflict"), f"{encoding}: a change made there is a change, not an error: {answer}")


def test_an_old_encoding_keeps_its_first_bytes():
    path = TEMP / "essays" / "First bytes.txt"
    data = (HEAD.format("First bytes") + "Café and naïve.\n").encode("cp1252")
    path.write_bytes(data)
    check("Café" in opened(path).get("source", ""), "the text should open as written")
    kept = [item for item in (TEMP / "data" / "originals").glob("First bytes *.txt") if item.read_bytes() == data]
    check(len(kept) == 1, f"the file as it was should be kept before it is converted: {kept}")


def test_one_damaged_letter_never_garbles_the_rest():
    path = TEMP / "essays" / "Damaged.txt"
    line = "هذه صفحة مكتوبة بالعربية."
    data = (HEAD.format("Damaged") + line + "\n").encode("utf-8") + b"Broken \xff here.\n"
    path.write_bytes(data)
    source = opened(path).get("source", "")
    check(line in source and "Broken" in source, f"the good letters should stay as they are: {source[-120:]!r}")
    check(line in words(path), "and stay so on the disk")
    kept = [item for item in (TEMP / "data" / "originals").glob("Damaged *.txt") if item.read_bytes() == data]
    check(len(kept) == 1, f"the damaged file should be kept too: {kept}")


def test_a_folder_with_an_open_file_is_never_half_deleted():
    folder = TEMP / "essays" / "Course"
    for name in ("One", "Two", "Three"):
        document(name, f"Only copy of {name}.", folder)
    (folder / "z notes.pdf").write_bytes(b"pdf" * 1000)
    before = sorted(item.name for item in folder.iterdir())
    if os.name == "nt":
        for route, body in (("/api/files_trash", {"paths": [str(folder)]}), ("/api/files_rename", {"path": str(folder), "name": "Moved course"})):
            with open(folder / "z notes.pdf", "rb"):
                answer = post(route, body)
            check(answer.get("error") == "That is open in another program", f"{route}: it should say why: {answer}")
            check(folder.is_dir() and sorted(item.name for item in folder.iterdir()) == before, f"{route}: every essay must stay where it was")
            check(not (TEMP / "essays" / "Moved course").exists(), "and no half copy may be left")
    answer = post("/api/files_trash", {"paths": [str(folder)]})
    check(answer.get("undo") and not folder.exists(), f"with the file closed the folder should go: {answer}")
    post("/api/files_restore", {"tokens": answer["undo"]})
    check(folder.is_dir() and sorted(item.name for item in folder.iterdir()) == before, "and come back whole")


def test_a_move_to_another_disk_never_loses_a_file():
    source, target = TEMP / "essays" / "Far", TEMP / "far away"
    document("Near", "Only copy.", source)
    (source / "z.pdf").write_bytes(b"pdf" * 1000)
    keep = serve.fileops.os.rename, serve.fileops.wipe
    kept = sorted(item.name for item in source.iterdir())

    def far(old, new):
        raise OSError(errno.EXDEV, "far", str(old))

    def stuck(path):
        if Path(path).name == source.name:
            (source / "Near.txt").unlink()
            raise PermissionError(errno.EACCES, "busy", str(path))
        keep[1](path)

    serve.fileops.os.rename, serve.fileops.wipe = far, stuck
    try:
        serve.fileops.carried(source, target)
        raise AssertionError("a file that cannot leave should be said")
    except PermissionError:
        pass
    finally:
        serve.fileops.os.rename, serve.fileops.wipe = keep
    check(sorted(item.name for item in source.iterdir()) == kept and not target.exists(), "a move that stops half way must put everything back")
    serve.fileops.os.rename = far
    try:
        serve.fileops.carried(source, target)
    finally:
        serve.fileops.os.rename = keep[0]
    check(sorted(item.name for item in target.iterdir()) == kept and not source.exists(), "and a good one takes everything")


def test_old_text_in_other_scripts_is_read_or_left_alone():
    arabic = "هذا نص عربي طويل للتجربة ولا شيء غيره هنا."
    russian = "Это длинный русский текст для проверки, и больше ничего здесь нет."
    hebrew = "זה טקסט ארוך בעברית לבדיקה ואין כאן שום דבר אחר"
    for name, line, encoding in (("Arabic", arabic, "cp1256"), ("Arabic wide", arabic, "utf-16-le"), ("Russian", russian, "cp1251"), ("Hebrew", hebrew, "cp1255")):
        if "cp" in encoding and serve.saving.locale.getencoding().lower() not in {"cp1252", "utf-8"}:
            continue
        path = TEMP / "essays" / f"{name}.txt"
        path.write_bytes((HEAD.format(name) + line + "\n").encode(encoding))
        check(line in opened(path).get("source", ""), f"{name}: the text should open as written: {opened(path).get('source', '')[-80:]!r}")
        check(line in words(path), f"{name}: and be kept so")
    path = TEMP / "essays" / "Unknown.txt"
    data = (HEAD.format("Unknown") + "これは長い日本語の文章です。ほかには何もありません。\n").encode("cp932")
    path.write_bytes(data)
    state = opened(path)
    check(path.read_bytes() == data, "text that cannot be read for sure must not be rewritten by opening it")
    check("original is kept" in str(state.get("notice")), f"and the reader is told: {state.get('notice')}")
    opened(path)
    kept = [item for item in (TEMP / "data" / "originals").iterdir() if item.read_bytes() == data]
    check(len(kept) == 1, f"one original is enough: {kept}")
    cut = (HEAD.format("Cut") + "It lost its last byte.\n").encode("utf-16")[:-1]
    path.write_bytes(cut)
    check("It lost its last byte." in opened(path).get("source", ""), "a file cut in the middle of a letter should still open")


def test_every_request_acts_on_its_own_document():
    first, second = document("Asks one", "Alpha text."), document("Asks two", "Beta text.")
    one = opened(first)
    save(first, one["source"] + "More of alpha.\n", rev=one.get("rev"))
    opened(second)
    listed = post("/api/versions", {"of": str(first)})["versions"]
    read = "".join(post("/api/version", {"name": item["name"], "of": str(first)}).get("source", "") for item in listed)
    check("Alpha text." in read and "Beta" not in read, f"the first window should see its own versions: {read[-200:]}")
    opened(second)
    made = post("/api/upload", {"name": "dot.png", "data": "iVBORw0KGgo=", "of": str(first)})
    check((first.parent / made["path"]).is_file(), f"and its pictures go beside its own document: {made}")
    opened(second)
    post("/api/record_event", {"path": str(first), "kind": "paste", "words": 3})
    notes = [item.name for item in first.parent.iterdir() if item.name.endswith(".record.jsonl")]
    check(notes, "and its writing record misses nothing")


def test_an_old_name_leads_to_its_newest_document():
    folder = TEMP / "essays"
    paths = []
    for title in ("Name of the first", "Name of the second"):
        made = post("/api/new", {})
        save(Path(made["path"]), made["source"].replace("title: Untitled document", f"title: {title}"), rev=made.get("rev"))
        opened(document("Something else"))
        paths.append(Path(made["path"]))
    check(paths[0] == paths[1], f"both should have begun with the same name: {paths}")
    answer = save(paths[1], "title: Name of the second\n---\n\nLast words of the second.\n", leaving=True)
    check("Last words of the second." in words(folder / "Name of the second.txt"), f"the last words must reach their own document: {answer}")
    check("second" not in words(folder / "Name of the first.txt") and not list(folder.glob("Name of the first (*")), "and never the other one")


def test_restoring_a_lost_document_keeps_its_history():
    path = document("Lost and found")
    state = opened(path)
    for number in range(3):
        state["source"] += f"A long new paragraph number {number}. " * 10
        state["rev"] = save(path, state["source"], rev=state["rev"])["rev"]
        post("/api/version_name", {"label": f"Draft {number}", "current": state["source"]})
    post("/api/close", {})
    path.unlink()
    post("/api/unsaved", {"path": str(path), "source": state["source"] + "Never reached the disk.", "at": 1})
    back = post("/api/unsaved", {"path": str(path), "restore": True})
    check("Never reached the disk." in back.get("source", ""), f"the text should come back: {str(back)[:200]}")
    names = [item["label"] for item in post("/api/versions", {})["versions"]]
    check(all(f"Draft {number}" in names for number in range(3)), f"and its version history with it: {names}")


def test_other_websites_cannot_write():
    path = document("Private")
    before = words(path)
    for more in ({"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}, {"Origin": "null"}):
        request = urllib.request.Request(BASE + "/api/save", data=json.dumps({"source": "Gone.", "path": str(path)}).encode(), headers={"Content-Type": "text/plain", **more})
        try:
            urllib.request.urlopen(request, timeout=30)
            raise AssertionError(f"a page from another site must be refused: {more}")
        except urllib.error.HTTPError as error:
            check(error.code == 403, f"refused, not broken: {error.code}")
    check(words(path) == before, "and the file stays as it was")


def test_an_open_version_file_never_hides_a_document():
    if os.name != "nt":
        return
    for route in ("/api/trash", "/api/rename_file"):
        path = document(f"Held {route[5:].partition('_')[0]}")
        state = opened(path)
        save(path, state["source"] + "A long new paragraph. " * 20, rev=state["rev"])
        post("/api/version_name", {"label": "Draft", "current": state["source"]})
        post("/api/close", {})
        folder = serve.versions_folder(path)
        with open(next(folder.glob("*.txt")), "rb"):
            answer = post(route, {"path": str(path), "name": "Held no more"})
        check(not answer.get("error"), f"{route} should work: {answer}")
        target = path.with_name("Held no more.txt")
        if route == "/api/trash":
            listed = post("/api/files_list", {"virtual": "deleted"})["items"]
            check(any(item["name"].startswith("Held trash") for item in listed), f"a deleted document is always listed: {listed}")
        else:
            check("Draft" in [item["label"] for item in post("/api/versions", {"of": str(opened(target)["path"])})["versions"]], "a new name keeps the history")


def test_leaving_with_a_clash_keeps_one_copy():
    path = document("Leaving")
    state = opened(path)
    path.write_text(words(path) + "Another computer.\n", encoding="utf-8")
    for _ in range(2):
        answer = save(path, state["source"] + "Mine at the end.\n", rev=state.get("rev"), leaving=True)
        check(answer.get("ok") and answer.get("copy"), f"leaving should keep both without a question: {answer}")
    copies = sorted(item.name for item in path.parent.glob("*(this computer*"))
    check(copies == ["Leaving (this computer).txt"], f"one text needs one copy: {copies}")


def test_a_small_change_to_a_long_document_can_be_sent_alone():
    path = document("Long", "A long line of words \U0001f600 here.\n" * 4000)
    state = opened(path)
    source = state["source"]
    at = source.index("words", 60000)
    units = len(source[:at].encode("utf-16-le")) // 2
    size = len(source.encode("utf-16-le")) // 2
    body = {"path": str(path), "stamp": time.time() * 1000, "page": "one", "rev": state.get("rev"), "leaving": True, "patch": {"pos": units, "del": 5, "ins": "sentences", "size": size}}
    answer = post("/api/save", body)
    check(answer.get("ok") and words(path) == source[:at] + "sentences" + source[at + 5 :], f"the change must land in its place: {answer}")
    answer = post("/api/save", {**body, "rev": "unknown", "stamp": time.time() * 1000})
    check(not answer.get("ok"), f"a change to unknown text must not be guessed: {answer}")


def test_a_save_follows_a_moved_document():
    path = document("Moved", "# One\n\nText")
    state = opened(path)
    target = TEMP / "essays" / "Other place"
    target.mkdir()
    moved = post("/api/files_move", {"paths": [str(path)], "to": str(target)})
    answer = save(path, state["source"] + "Late words.\n", rev=state.get("rev"))
    check(answer.get("ok") and "Late words." in words(target / path.name) and not path.exists(), f"a late save must reach the document where it is now: {answer} {str(moved)[:200]}")


def test_a_deleted_document_stays_deleted():
    path = document("Deleted", "# One\n\nText")
    state = opened(path)
    post("/api/close", {})
    check(post("/api/trash", {"path": str(path)}).get("undo"), "the document should go to deleted files")
    answer = save(path, state["source"] + "Late words.\n", rev=state.get("rev"))
    check(not path.exists() and answer.get("ok") is False and answer.get("stale"), f"a late save must not bring it back or claim it was saved: {answer}")


def test_a_board_that_cannot_be_read_is_never_replaced():
    path = document("Board", "# One\n\nText")
    opened(path)
    board = {"version": 1, "layout": 1, "nodes": [{"id": "a", "kind": "claim", "text": "My own idea", "x": 1, "y": 2}], "inbox": []}
    check(post("/api/board_save", {"path": str(path), "board": board}).get("ok"), "the board should save")
    target = path.with_name("Board.board.json")
    if os.name == "nt":
        free = hold(target, 0)
        try:
            answer = post("/api/board", {"path": str(path)})
        finally:
            free()
        check(not answer.get("board"), f"a locked board must not come back as a new one: {str(answer)[:200]}")
    target.write_text('{"version": 1, "nodes": [{"id"', encoding="utf-8")
    answer = post("/api/board", {"path": str(path)})
    check(answer.get("board"), f"a broken board should still open something: {answer}")
    check(any("board" in item.name and '"nodes": [{"id"' in item.read_text(encoding="utf-8") for item in path.parent.iterdir()), "and the broken file is kept")
    named = [node["text"] for node in answer["board"]["nodes"]]
    check("My own idea" in named, f"its last good version comes back: {named}")


def test_a_board_follows_its_document():
    path = document("Board name", "# One\n\nText")
    opened(path)
    renamed = post("/api/rename_file", {"path": str(path), "name": "Board new name"})
    check(renamed.get("renamed"), f"{str(renamed)[:200]}")
    board = {"version": 1, "layout": 1, "nodes": [{"id": "a", "kind": "claim", "text": "Late idea", "x": 1, "y": 2}], "inbox": []}
    answer = post("/api/board_save", {"path": str(path), "board": board})
    target = path.with_name("Board new name.board.json")
    check(answer.get("ok") and "Late idea" in words(target), f"a late board save must follow the new name: {answer}")


def test_the_page_can_still_be_drawn_when_saving_fails():
    path = document("Drawn", "# One\n\nText")
    state = opened(path)
    os.chmod(path, stat.S_IREAD)
    try:
        answer = post("/api/render", {"source": state["source"] + "More.\n", "path": str(path), "stamp": time.time() * 1000, "page": "one", "rev": state.get("rev"), "have": "", "dpi": 96})
    finally:
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    check(answer.get("pages") and answer.get("unsaved"), f"pages should still show, and the answer should say it is not saved: {str(answer)[:200]}")
    post("/api/unsaved", {"path": str(path), "done": True})


def test_versions_keep_a_big_deletion_apart():
    folder = TEMP / "versions one"
    long = "A sentence worth keeping, and another one after it. " * 4
    history.snapshot(folder, "Start\n" + long)
    history.snapshot(folder, "Start\n" + long + "More.\n")
    check(len(history.snapshots(folder)) == 1, "small steps share one version")
    history.snapshot(folder, "Start\n")
    kept = [file.read_text(encoding="utf-8") for file in history.snapshots(folder)]
    check(any("More." in text for text in kept) and "Start\n" in kept, f"text deleted within a minute must stay in the versions: {len(kept)}")


def test_versions_survive_a_clock_set_back():
    folder = TEMP / "versions two"
    folder.mkdir()
    later = history.fresh_name(folder, time.time() + 6 * 3600)
    later.write_text("Written before the flight home.\n", encoding="utf-8")
    history.store(folder, {"names": {}, "notes": {}, "stats": {}, "sealed": [later.name]})
    for number in range(12):
        history.snapshot(folder, f"Written before the flight home.\nStep {number}\n")
    names = [file.name for file in history.snapshots(folder)]
    check(len(names) == 2, f"twelve quick saves must share one version whatever the clock says: {names}")


def test_long_paths_and_odd_names_save():
    deep = TEMP / "essays"
    while len(str(deep)) < 225:
        deep = deep / "a fairly long folder name"
    odd = ["It's 100% #1 & (final) [v2]", "كتابة", "café 日本 😀", "dots...in.name", "n" * 200]
    for name in odd:
        path = document(name[: max(8, 250 - len(str(TEMP / "essays")) * 2)] if len(name) > 100 else name, folder=TEMP / "essays" / "Odd")
        state = opened(path)
        answer = save(path, state["source"] + "Saved.\n", rev=state.get("rev"))
        check(answer.get("ok") and "Saved." in words(path), f"{path.name[:40]}: {answer}")
    os.makedirs(deep, exist_ok=True)
    path = deep / f"{'x' * max(4, 254 - len(str(deep)))}.txt"
    path.write_text(HEAD.format("Deep") + "Text.\n", encoding="utf-8")
    state = opened(path)
    answer = save(path, state["source"] + "Deep down.\n", rev=state.get("rev"))
    check(answer.get("ok") and "Deep down." in words(path), f"a path of {len(str(path))} characters: {answer}")
    wide = TEMP / "essays" / f"{'w' * 245}.txt"
    wide.write_text(HEAD.format("Wide") + "Text.\n", encoding="utf-8")
    state = opened(wide)
    answer = save(wide, state["source"] + "Wide.\n", rev=state.get("rev"))
    check(answer.get("ok") and "Wide." in words(wide), f"a name of {len(wide.name)} characters: {answer}")


def test_a_full_disk_never_touches_the_file():
    path = document("Full disk")
    state = opened(path)
    flush, whole = os.fsync, words(path)

    def full(handle):
        raise OSError(errno.ENOSPC, "No space left on device")

    os.fsync = full
    try:
        answer = save(path, state["source"] + "No room.\n", rev=state.get("rev"))
    finally:
        os.fsync = flush
    check(answer.get("error") == "The disk is full", f"the cause should be said plainly: {answer}")
    check(words(path) == whole and not list(path.parent.glob(".*")), "the file must stay whole, with nothing left beside it")
    answer = save(path, state["source"] + "Room again.\n", rev=state.get("rev"))
    check(answer.get("ok") and "Room again." in words(path), f"{answer}")


def test_sleep_does_not_close_the_app():
    now = time.time()
    serve.WINDOWS[:] = []
    serve.STATE.clients = {"open": now}
    serve.STATE.seen, serve.STATE.anonymous, serve.STATE.touched, serve.STATE.empty = True, 0, now, None
    try:
        serve.woke(now + 3600)
        check(not serve.quiet(now + 3601) and not serve.quiet(now + 3610), "a page that slept an hour is still open")
        check(serve.quiet(now + 3600 + serve.LONGEST_QUIET + 1) or serve.quiet(now + 3600 + serve.LONGEST_QUIET + 1 + serve.CLOSE_GRACE), "a page that never comes back still lets go")
    finally:
        serve.STATE.clients, serve.STATE.seen, serve.STATE.empty = {}, False, None


def start(home, *more):
    env = dict(os.environ, MANICULE_DATA=str(home / "data"), MANICULE_ESSAYS=str(home / "essays"), ESSAY_BUILDER_SKIP_SETUP="1")
    process = subprocess.Popen([sys.executable, str(STUDIO / "serve.py"), *more, "--no-window", "--keep-running"], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return process, process.stdout.readline().split()[-1].rstrip("/")


def place(name):
    home = TEMP / name
    for part in ("data", "essays"):
        (home / part).mkdir(parents=True, exist_ok=True)
    return home


def test_a_killed_server_never_leaves_half_a_file():
    home = place("killed")
    path = home / "essays" / "Killed.txt"
    line = "A line that repeats itself many times over.\n"
    path.write_text(HEAD.format("Killed") + "Round 0\n" + line * 20000 + "End 0\n", encoding="utf-8")
    dice = random.Random(7)
    for round_ in range(6):
        process, base = start(home, str(path))
        stop = threading.Event()

        def write(base=base, stop=stop):
            number = 0
            while not stop.is_set():
                number += 1
                text = HEAD.format("Killed") + f"Round {number}\n" + line * (20000 + number) + f"End {number}\n"
                try:
                    call(base, "/api/save", {"source": text, "path": str(path), "stamp": time.time() * 1000, "page": "one"})
                except (OSError, ValueError):
                    return

        writer = threading.Thread(target=write)
        writer.start()
        time.sleep(0.6 + dice.random() * 0.5)
        process.kill()
        process.wait(10)
        stop.set()
        writer.join(20)
        text = path.read_text(encoding="utf-8")
        first, last = text.split("Round ", 1)[1].split("\n", 1)[0], text.rstrip().rsplit("End ", 1)[-1]
        check(first == last, f"round {round_}: the file must hold one whole save, not half of one: {first!r} {last!r}")


def test_the_same_address_comes_back_after_a_restart():
    home = place("address")
    first, one = start(home)
    first.kill()
    first.wait(10)
    again, two = start(home)
    second, three = start(home)
    try:
        check(two == one, f"text kept by the page lives at its address, so it must stay: {one} {two}")
        check(two != three, "two running apps need two addresses")
        call(three, "/api/ping")
    finally:
        for process in (again, second):
            process.kill()
            process.wait(10)


def test_two_apps_on_one_document_notice_each_other():
    path = document("Two apps")
    state = opened(path)
    home = place("two apps")
    process, other = start(home, str(path))
    try:
        theirs = call(other, "/api/state")
        save(path, state["source"] + "App one.\n", rev=state.get("rev"))
        answer = call(other, "/api/save", {"source": theirs["source"] + "App two.\n", "path": str(path), "stamp": time.time() * 1000, "page": "x", "rev": theirs.get("rev")})
        check(answer.get("conflict") and "App one." in words(path), f"the second app must ask, not overwrite: {answer}")
    finally:
        process.kill()
        process.wait(10)


def test_writing_kept_by_the_page_is_taken_in():
    path = document("Page kept")
    state = opened(path)
    post("/api/close", {})
    at = time.time() * 1000
    answer = post("/api/unsaved", {"path": str(path), "source": state["source"], "at": at})
    check(answer.get("ok") and not post("/api/close", {}).get("unsaved"), f"text that is on disk is not unsaved: {answer}")
    post("/api/unsaved", {"path": str(path), "source": state["source"] + "Only in the page.\n", "at": at})
    home = post("/api/close", {})
    check([item["name"] for item in home.get("unsaved") or []] == ["Page kept"], f"Home should offer it: {home.get('unsaved')}")
    check("Only in the page." in unsaved_on_open(path), "and so should the document")
    post("/api/unsaved", {"path": str(path), "source": state["source"] + "Older words.\n", "at": at - 5000})
    check("Only in the page." in unsaved_on_open(path), "older text must not push newer text away")
    post("/api/unsaved", {"path": str(path), "done": True})


TESTS = [value for name, value in list(globals().items()) if name.startswith("test_")]


def main():
    global BASE
    server, url = serve.create(watching=False)
    BASE = url.rstrip("/")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    wanted = sys.argv[1:]
    failed = 0
    for test in TESTS:
        if wanted and not any(word in test.__name__ for word in wanted):
            continue
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__.removeprefix('test_')}  ({time.time() - started:.1f}s)", flush=True)
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__.removeprefix('test_')}  {error}", flush=True)
        except Exception:
            failed += 1
            print(f"  FAIL  {test.__name__.removeprefix('test_')}\n{traceback.format_exc(limit=-3)}", flush=True)
    server.shutdown()
    shutil.rmtree(serve.STATE.folder, ignore_errors=True)
    shutil.rmtree(TEMP, ignore_errors=True)
    print("all passed" if not failed else f"{failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
