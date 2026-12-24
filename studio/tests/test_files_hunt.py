import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]

os.environ["MANICULE_REVEAL"] = "off"
SAFE = Path(tempfile.mkdtemp(prefix="manicule-files-hunt-"))
for name in ("MANICULE_HOME", "MANICULE_TRASH"):
    (SAFE / name.lower()).mkdir()
    os.environ[name] = str(SAFE / name.lower())
(SAFE / "Two words").mkdir()
os.environ["MANICULE_SPOT"] = str(SAFE)

import browse  # noqa: E402
from e2e import App, check  # noqa: E402
from hands import CTRL, SHIFT, click, key, menu_item, write  # noqa: E402
from test_files_manage import bench, card, doc, picked  # noqa: E402
from test_row_contrast import MARKS, MEASURE  # noqa: E402

ALT = 1
PRETEND = """((places, drives, home) => {
  const real = window.__realFetch || window.fetch;
  window.__realFetch = real;
  Object.assign(window, { __slow: 0, __fail: '', __asked: [] });
  const say = (data) => new Response(JSON.stringify(data), { status: 200, headers: { 'Content-Type': 'application/json' } });
  window.fetch = async (url, opts) => {
    const path = String(url);
    const body = opts && opts.body ? String(opts.body) : '';
    window.__asked.push(path);
    if (path.includes('/api/browse_places')) return say({ places, drives: window.__drives || drives, home, recent: [] });
    if (path.endsWith('/api/browse') || path.endsWith('/api/files_list')) {
      if (window.__slow) await new Promise((done) => setTimeout(done, window.__slow));
      if (window.__fail && body.includes(window.__fail)) return say({ error: window.__why || 'That place is not there any more' });
    }
    const answer = await real(url, opts);
    if (!path.includes('/api/files_places')) return answer;
    const data = await answer.json();
    return say({ ...data, home, places: [...data.places.slice(0, 2), ...places.slice(0, 3)] });
  };
  return 0;
})"""


def pretend_pc(app):
    base = app.temp / "pc"
    names = ["Desktop", "Documents", "Downloads", "Pictures"]
    for name in names:
        (base / name / "Inner").mkdir(parents=True, exist_ok=True)
        for number in range(3):
            doc(base / name, f"{name} {number}")
    places = [{"id": name.lower(), "name": name, "path": str(base / name), "icon": name.lower()} for name in names]
    drives = [{"id": "drive-c", "name": "Windows (C:)", "path": str(base), "icon": "drive"}]
    app.js(f"{PRETEND}({json.dumps(places)}, {json.dumps(drives)}, {json.dumps(str(base))})")
    return base


def picker_open(app, options="{ accept: '.txt' }"):
    app.js(f"window.__pick = null; chooseFiles({options}).then((out) => {{ window.__pick = out ? out.map((item) => item.path) : 'none'; }}); 0")
    app.wait("FP.node && FP.listing && !!document.querySelector('.fp-back .fp-place')", 15, "the picker")
    time.sleep(0.8)


def picker_close(app):
    app.js("FP.node && fpDone(null, true); 0")
    app.wait("!FP.node && !document.querySelector('.fp-back:not(.fv-back)')", 5, "the picker to close")


def window_open(app, start=""):
    app.js(f"FV.node || openFiles({{ start: {json.dumps(str(start))} }}); 0")
    app.wait("FV.node && FV.listing && !!document.querySelector('.fv-back .fp-place.on')", 15, "the file window")
    time.sleep(0.8)


def window_close(app):
    app.js("FV.node && filesClose(true); 0")
    app.wait("!FV.node && !document.querySelector('.fv-back')", 5, "the file window to close")


def place(root, name):
    return f"[...document.querySelectorAll('{root} .fp-place')].find((item) => item.textContent.includes({json.dumps(name)}))"


def side(app, root):
    return app.js(
        f"""(() => {{
          const rows = [...document.querySelectorAll('{root} .fp-place.on')];
          const glow = document.querySelector('{root} .fp-place-glow');
          const aim = glow.style.transform.match(/translateY\\(([-\\d.]+)px\\)/);
          return {{ on: rows.map((row) => row.querySelector('.fp-place-name').textContent), own: rows.map((row) => getComputedStyle(row).backgroundColor), shown: glow.classList.contains('shown'), off: rows[0] && aim ? Math.abs(rows[0].offsetTop - Number(aim[1])) : -1, marks: document.querySelectorAll('{root} .fp-place-glow').length }};
        }})()"""
    )


def test_one_bar_glides_through_the_places(app):
    app.fresh()
    pretend_pc(app)
    windows = (
        (".fp-back:not(.fv-back)", picker_open, picker_close, ["Desktop", "Pictures", "Windows", "Documents"], "Pictures"),
        (".fv-back", window_open, window_close, ["Recent", "Downloads", "Recently deleted", "Windows", "Manicule"], "Downloads"),
    )
    for root, start, stop, tour, broken in windows:
        start(app)
        app.js("window.__slow = 900; 0")
        for name in tour:
            click(app, place(root, name))
            time.sleep(0.25)
            now = side(app, root)
            check(len(now["on"]) == 1 and name in now["on"][0], f"{root}: {name} should be the one lit place at once, not after the folder has loaded: {now}")
            check(now["shown"] and now["marks"] == 1 and now["off"] < 1, f"{root}: the bar should head for {name}: {now}")
            check(now["own"][0].endswith(", 0)"), f"{root}: {name} under the mouse should not paint a second bar over the gliding one: {now}")
            time.sleep(1)
        settled = side(app, root)["on"][0]
        app.js(f"window.__slow = 300; window.__fail = {json.dumps(broken)}; 0")
        click(app, place(root, broken))
        time.sleep(0.15)
        check(broken in side(app, root)["on"][0], f"{root}: the bar should try {broken}")
        time.sleep(0.6)
        check(side(app, root)["on"] == [settled], f"{root}: when a folder can't open the bar should go back to {settled}: {side(app, root)}")
        app.js("window.__fail = ''; 0")
        spots = [app.js(f"(() => {{ const r = {place(root, name)}.getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]; }})()") for name in tour[:3]]
        for x, y in spots:
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
            app.browser.click(x, y)
        time.sleep(1.4)
        now = side(app, root)
        check(tour[2] in now["on"][0] and now["off"] < 1, f"{root}: after three quick presses the bar should rest on the last one: {now}")
        app.js("window.__slow = 0; 0")
        stop(app)


def test_a_chosen_option_stays_readable_under_the_mouse(app):
    app.fresh()
    pretend_pc(app)
    rows = ".segments button, .fp-place"
    marks = f"{MARKS}, .seg-thumb"
    surfaces = (
        ("files", lambda: window_open(app), ".fv-back", lambda: window_close(app)),
        ("picker", lambda: picker_open(app, "{}"), ".fp-back:not(.fv-back)", lambda: picker_close(app)),
        ("settings", lambda: (app.js("openSettings('appearance'); 0"), time.sleep(1)), ".set-wrap", lambda: (app.js("closeSettings(); 0"), time.sleep(0.5))),
    )
    bad = []
    seen = 0
    for theme in ("periwinkle", "dark", "contrast"):
        app.js(f"UI.theme = '{theme}'; applyAppearance(); 0")
        time.sleep(0.3)
        for name, start, root, stop in surfaces:
            start()
            spots = app.js(
                f"[...document.querySelectorAll('{root} :is(.segments button, .fp-place).on')].filter((el) => el.checkVisibility()).map((el) => {{ const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }}).filter(([x, y]) => x > 0 && y > 0 && x < innerWidth && y < innerHeight).slice(0, 8)"
            )
            for x, y in spots:
                app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
                app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + 2, "y": y})
                time.sleep(0.25)
                found = app.js(MEASURE + f"({json.dumps(rows)}, ':hover', {json.dumps(marks)})")
                seen += found["rows"]
                bad += [f"{theme} {name}: {line}" for line in found["bad"]]
            stop()
    app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")
    check(seen > 12, f"expected many chosen options, found {seen}")
    check(not bad, "a chosen option should stay readable with the mouse on it:\n      " + "\n      ".join(bad[:12]))


WINDOWS = {
    "picker": ("FP", ".fp-back:not(.fv-back)", lambda app, start: picker_open(app, f"{{ start: {json.dumps(str(start))} }}"), lambda app: picker_close(app)),
    "files": ("FV", ".fv-back", lambda app, start: window_open(app, start), lambda app: window_close(app)),
}


def names(app, state):
    return app.js(f"{state}.shown.map((item) => item.name)")


def ends(path, tail):
    return str(path).replace("/", "\\").rstrip("\\").lower().endswith(tail.lower())


def note(app, state):
    return app.js(f"{state}.ui.note.classList.contains('shown') ? {state}.ui.note.textContent : ''")


def type_path(app, state, root, text):
    app.js(f"document.querySelector('{root} .fp-grid').focus(); 0")
    key(app, "l", CTRL)
    app.wait(f"document.activeElement === {state}.ui.path", 3, "the path box")
    app.browser.send("Input.insertText", {"text": text})
    key(app, "Enter")


def test_the_path_box_takes_what_people_paste(app):
    app.fresh()
    base = pretend_pc(app)
    (base / "Documents" / "Two words").mkdir(exist_ok=True)
    spaced = str(base / "Documents" / "Two words")
    slashes = spaced.replace("\\", "/")
    forms = {
        "quotes": f'"{spaced}"',
        "single quotes and spaces after": f"  '{spaced}'   ",
        "forward slashes": f"{slashes}/",
        "a file link": f"file:///{slashes.lstrip('/').replace(' ', '%20')}",
        "a hidden mark in front": f"\u202a{spaced}",
    }
    if sys.platform == "win32":
        forms["a variable"] = "%MANICULE_SPOT%\\Two words"
        forms["a long path mark"] = f"\\\\?\\{spaced}"
    for state, root, start, stop in WINDOWS.values():
        start(app, base / "Desktop")
        for name, text in forms.items():
            app.js(f"(async () => {{ await {'fpGo' if state == 'FP' else 'fvGo'}({json.dumps(str(base / 'Desktop'))}); }})()")
            app.wait(f"{state}.listing && {state}.listing.name === 'Desktop'", 5, "the Desktop folder")
            type_path(app, state, root, text)
            app.wait(f"{state}.listing.name === 'Two words' && !{state}.typing", 5, f"{state} to open a path with {name}: {text}")
        if sys.platform == "win32":
            type_path(app, state, root, "\\\\server\\share")
            app.wait(f"{state}.ui.note.classList.contains('shown')", 4, "an answer to a network path")
            check(note(app, state) == "Network folders need a drive letter", f"{state}: a network path should get a true answer: {note(app, state)!r}")
            key(app, "Escape")
        app.js("window.__fail = 'Pictures'; window.__why = 'No access to this folder'; 0")
        type_path(app, state, root, str(base / "Pictures"))
        app.wait(f"{state}.ui.note.textContent === 'No access to this folder'", 4, "a locked folder to say so")
        app.js("window.__fail = ''; window.__why = ''; 0")
        key(app, "Escape")
        stop(app)


def test_the_windows_follow_the_folder(app):
    app.fresh()
    pretend_pc(app)
    folder = bench(app, "Follow", ["Alpha", "Beta", "Gamma"])
    for state, root, start, stop in WINDOWS.values():
        start(app, folder)
        click(app, f"{state}.cards.find((card) => card.item.name === 'Beta.txt')")
        marked = app.js(f"{state}.cards.forEach((card) => {{ card.__kept = true; }}); {state}.cards.length")
        doc(folder, "Delta")
        (folder / "Alpha.txt").unlink()
        app.js("window.dispatchEvent(new Event('focus')); 0")
        app.wait(f"{state}.shown.length === {marked} && {state}.shown.some((item) => item.name === 'Delta.txt') && !{state}.shown.some((item) => item.name === 'Alpha.txt')", 5, f"{state} to follow the folder when the person comes back")
        chosen = app.js(f"{state}.cards.filter((card) => card.classList.contains('on')).map((card) => card.item.name)")
        check(chosen == ["Beta.txt"], f"{state}: the chosen file should stay chosen: {chosen}")
        check(app.js(f"{state}.cards.filter((card) => card.__kept).length") == marked - 1, f"{state}: files that did not change should not be drawn again")
        (folder / "Delta.txt").unlink()
        doc(folder, "Alpha")
        app.js("window.__kept = 0; window.addEventListener('keydown', (event) => setTimeout(() => { window.__kept = event.defaultPrevented; }, 0), { once: true, capture: true }); 0")
        key(app, "F5")
        app.wait(f"{state}.shown.some((item) => item.name === 'Alpha.txt') && !{state}.shown.some((item) => item.name === 'Delta.txt')", 5, f"{state} to refresh with F5")
        check(app.js("window.__kept") is True, f"{state}: F5 should refresh the list, not the whole page")
        app.js(f"window.__drives = [{{ id: 'drive-e', name: 'Stick (E:)', path: {json.dumps(str(app.temp / 'pc' / 'Pictures'))}, icon: 'usb' }}]; window.dispatchEvent(new Event('focus')); 0")
        app.wait(f"!!{place(root, 'Stick')} && !{place(root, 'Windows')}", 5, f"{state} to show the stick that was put in")
        app.js("window.__drives = null; 0")
        stop(app)


def test_side_mouse_buttons_go_back_and_forward(app):
    app.fresh()
    base = pretend_pc(app)
    for state, root, start, stop in WINDOWS.values():
        start(app, base / "Desktop")
        click(app, place(root, "Downloads"))
        app.wait(f"{state}.listing.name === 'Downloads'", 5, "Downloads")
        x, y = app.js(f"(() => {{ const r = {state}.ui.pane.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height - 20]; }})()")
        for button, held, name in (("back", 8, "Desktop"), ("forward", 16, "Downloads")):
            for kind in ("mousePressed", "mouseReleased"):
                app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": button, "buttons": held if kind == "mousePressed" else 0, "clickCount": 1})
            app.wait(f"{state}.listing && {state}.listing.name === {json.dumps(name)}", 5, f"{state}: the {button} mouse button to show {name}")
        stop(app)


def test_a_folder_with_thousands_of_files(app):
    app.fresh()
    pretend_pc(app)
    folder = bench(app, "Thousands")
    for number in range(3300):
        (folder / f"photo {number}.bin").write_bytes(b"1")
    last = folder / "photo 3299.bin"
    os.utime(last, (time.time() + 90, time.time() + 90))
    for state, root, start, stop in WINDOWS.values():
        app.js(f"{state}.sort = 'name'; {state}.rev = false; 0")
        start(app, folder)
        app.wait(f"{state}.shown.length === 3000", 20, "the first files")
        click(app, f"{state}.ui.search")
        write(app, "3299", 0.03)
        app.wait(f"{state}.shown.length === 1 && {state}.shown[0].name === 'photo 3299.bin'", 8, f"{state} to find a file past the first 3000")
        app.js(f"{state}.ui.search.select(); 0")
        key(app, "Backspace")
        app.wait(f"{state}.shown.length === 3000", 8, "all files again")
        app.js(f"fpSortBy({state}, '{'pick' if state == 'FP' else 'files'}', () => {'fpApply' if state == 'FP' else 'fvApply'}({'true' if state == 'FP' else '{ flip: true }'}), 'modified', false); 0")
        app.wait(f"{state}.shown[0].name === 'photo 3299.bin'", 8, f"{state} to put the newest file first even when the folder is long")
        app.js(f"fpSortBy({state}, '{'pick' if state == 'FP' else 'files'}', () => {'fpApply' if state == 'FP' else 'fvApply'}({'true' if state == 'FP' else '{ flip: true }'}), 'name', false); 0")
        stop(app)
    window_open(app, folder)
    doc(folder, "zz last")
    app.js("FV.reload(); 0")
    time.sleep(0.6)
    check(app.js("FV.shown.some((item) => item.name === 'zz last.txt')") is False, "the test needs a document past the first 3000")
    app.js("[...FV.ui.filter.querySelectorAll('button')].find((button) => button.textContent.includes('Documents')) ? [...FV.ui.filter.querySelectorAll('button')].find((button) => button.textContent.includes('Documents')).click() : 0; 0")
    app.wait("FV.shown.length === 1 && FV.shown[0].name === 'zz last.txt'", 8, "the Documents filter to look at the whole folder")
    window_close(app)


def test_a_search_never_shows_the_side_files(app):
    app.fresh()
    pretend_pc(app)
    folder = bench(app, "Quiet")
    doc(folder, "Essay")
    (folder / "Essay.board.json").write_text("{}", encoding="utf-8")
    (folder / "My board.json").write_text("{}", encoding="utf-8")
    window_open(app, folder)
    click(app, "FV.ui.search")
    write(app, "board", 0.03)
    app.wait("FV.shown.length === 1", 6, "the search")
    app.js("FV.reload(); 0")
    time.sleep(1)
    check(app.js("FV.shown.map((item) => item.name)") == ["My board.json"], f"a refresh during a search should keep side files away: {app.js('FV.shown.map((item) => item.name)')}")
    window_close(app)


def test_new_folder_while_choosing_a_place(app):
    app.fresh()
    pretend_pc(app)
    folder = bench(app, "Places", dirs=["New folder"])
    for name, options in (("Chosen", "folder: true"), ("Saved", "save: true, name: 'Work', ext: 'pdf'")):
        picker_open(app, f"{{ {options}, start: {json.dumps(str(folder))} }}")
        click(app, "document.querySelector('.fp-back [aria-label=\"New folder\"]')")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 4, "the name of the new folder")
        check(app.js("document.activeElement.value") == "New folder 2", "a new folder should get a free name")
        write(app, name, 0.02)
        key(app, "Enter")
        app.wait(f"FP.listing.name === {json.dumps(name)}", 6, "the new folder to open")
        check((folder / name).is_dir(), f"{name} should be on the disk")
        key(app, "Backspace") if name == "Chosen" else app.js("fpUp(); 0")
        app.wait("FP.listing.name === 'Places'", 5, "the folder above")
        app.js("FP.ui.grid.focus(); 0")
        key(app, "n", CTRL | SHIFT)
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 4, "Ctrl+Shift+N")
        key(app, "Escape")
        time.sleep(0.3)
        check(app.js("Boolean(FP.node) && !FP.items.some((item) => item.pending)"), "Escape should only drop the new folder, not close the window")
        picker_close(app)
    check(sorted(item.name for item in folder.iterdir()) == ["Chosen", "New folder", "Saved"], f"only the named folders should be made: {list(folder.iterdir())}")
    picker_open(app, f"{{ start: {json.dumps(str(folder))} }}")
    check(app.js("!document.querySelector('.fp-back [aria-label=\"New folder\"]')"), "opening a file needs no new folder")
    picker_close(app)


def right_click(app, finder):
    click(app, finder, "right")
    app.wait("!!document.querySelector('.menu.ctx-menu')", 4, "the right-click menu")
    return app.js("[...document.querySelectorAll('.menu.ctx-menu button')].map((item) => item.textContent.trim())")


def test_copy_path_and_the_picker_menu(app):
    app.fresh()
    pretend_pc(app)
    app.js("window.__copied = []; Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (text) => { window.__copied.push(text); } } }); 0")
    folder = bench(app, "Paths", ["One", "Two"], ["Inner"])
    window_open(app, folder)
    right_click(app, card("One"))
    click(app, menu_item("Copy path"))
    app.wait("window.__copied.length === 1", 4, "the path")
    app.js("FV.ui.grid.focus(); 0")
    key(app, "a", CTRL)
    key(app, "c", CTRL | SHIFT)
    app.wait("window.__copied.length === 2", 4, "the paths")
    copied = app.js("window.__copied")
    check(copied[0] == str(folder / "One.txt"), f"Copy path should give the whole path: {copied[0]}")
    check(len(copied[1].split("\n")) == 3, f"Ctrl+Shift+C should give one path on each line: {copied[1]}")
    window_close(app)
    picker_open(app, f"{{ start: {json.dumps(str(folder))} }}")
    shown = right_click(app, "FP.cards.find((card) => card.item.name === 'Two.txt')")
    check(shown == ["Choose", "Show in folder", "Copy path"], f"the picker should answer a right click on a file: {shown}")
    click(app, menu_item("Copy path"))
    app.wait("window.__copied.length === 3", 4, "the path from the picker")
    shown = right_click(app, "FP.cards.find((card) => card.item.name === 'Inner')")
    click(app, menu_item("Open"))
    app.wait("FP.listing.name === 'Inner'", 4, "the folder from the menu")
    picker_close(app)


PASTE = """((names) => {
  const data = new DataTransfer();
  names.forEach((name) => data.items.add(new File([`words of ${name}`], name, { type: 'text/plain' })));
  FV.ui.grid.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }));
  return 0;
})"""


def test_files_copied_in_explorer_paste_here(app):
    app.fresh()
    pretend_pc(app)
    app.js("window.__native = []; window.nativeApi = () => ({ minimize() {}, copy_files: async (paths) => { window.__native.push(paths); return true; } }); 0")
    folder = bench(app, "Paste", ["Mine"], ["Inner"])
    window_open(app, folder)
    app.js(f"{PASTE}(['sheet.csv', 'photo.png']); 0")
    app.wait("FV.shown.length === 4 && FV.picked.size === 2", 6, "the files copied in Explorer")
    check((folder / "sheet.csv").read_text() == "words of sheet.csv", "the pasted file should be the same file")
    key(app, "z", CTRL)
    app.wait("FV.shown.length === 2", 6, "Ctrl+Z to take the pasted files away")
    click(app, card("Mine"))
    key(app, "c", CTRL)
    app.wait("window.__native.length === 1", 3, "the copied file to be ready for Explorer too")
    check(app.js("window.__native[0]") == [str(folder / "Mine.txt")], "the copied file should be the chosen one")
    app.js("window.dispatchEvent(new Event('blur')); 0")
    app.js(f"{PASTE}(['Mine.txt']); 0")
    app.wait("FV.shown.length === 3", 6, "the copy")
    copies = {file.name: file.read_text(encoding="utf-8") for file in folder.glob("*.txt")}
    check(len(copies) == 2 and len(set(copies.values())) == 1, "a document copied here should be pasted as itself, with everything that belongs to it")
    app.js(f"{PASTE}(['later.csv']); 0")
    app.wait("FV.shown.some((item) => item.name === 'later.csv')", 6, "the file that was copied last")
    window_close(app)
    app.js("delete window.nativeApi; 0")


def test_a_mapped_network_drive_opens(app):
    if sys.platform != "win32":
        return
    folder = Path(tempfile.mkdtemp(prefix="manicule-mapped-"))
    doc(folder, "On the network")
    real = Path.resolve

    def far(self, strict=False):
        found = real(self, strict)
        return Path("\\\\school\\home") / found.relative_to(real(folder)) if real(folder) in (found, *found.parents) else found

    Path.resolve = far
    try:
        answer = browse.listing(str(folder))
        check([item["name"] for item in answer["items"]] == ["On the network.txt"], f"a drive letter for a network folder should open: {answer['items']}")
        check(answer["path"] == str(folder), f"the drive letter should stay in the path: {answer['path']}")
        try:
            browse.clean("\\\\school\\home")
        except ValueError:
            return
        raise AssertionError("a bare network path should stay refused")
    finally:
        Path.resolve = real


NATIVE = """
import ctypes, sys, threading
from ctypes import wintypes
user = ctypes.windll.user32
user.CreateWindowStationW.restype = wintypes.HANDLE
user.CreateWindowStationW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
user.SetProcessWindowStation.argtypes = [wintypes.HANDLE]
user.CreateDesktopW.restype = wintypes.HANDLE
user.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
user.SetThreadDesktop.argtypes = [wintypes.HANDLE]
station = user.CreateWindowStationW(None, 0, 0x10000000, None)
if not station or not user.SetProcessWindowStation(station):
    sys.exit("no station")
desk = user.CreateDesktopW("quiet", None, None, 0, 0x10000000, None)
if not desk or user.GetClipboardSequenceNumber() != 0:
    sys.exit("not alone")
sys.path.insert(0, sys.argv[1])
import clr
clr.AddReference("System.Windows.Forms")
import native
from System.Threading import ApartmentState, Thread, ThreadStart
from System.Windows.Forms import Clipboard
def run():
    user.SetThreadDesktop(desk)
    native.hold_files(sys.argv[2:])
    print("\\n".join(Clipboard.GetFileDropList()), flush=True)
thread = Thread(ThreadStart(run))
thread.SetApartmentState(ApartmentState.STA)
thread.Start()
thread.Join()
"""


def test_copied_files_reach_the_windows_clipboard(app):
    if sys.platform != "win32":
        return
    file = doc(Path(tempfile.mkdtemp(prefix="manicule-clip-")), "Out")
    done = subprocess.run([sys.executable, "-c", NATIVE, str(Path(__file__).resolve().parent.parent), str(file)], capture_output=True, text=True, timeout=60)
    if done.stderr.strip() in ("no station", "not alone"):
        print("        (skipped: no private clipboard here)", flush=True)
        return
    check(done.stdout.split() == [str(file)], f"the file should be on the clipboard: {done.stdout!r} {done.stderr[-600:]!r}")


HOME_CARDS = "[...document.querySelectorAll('#start #recent [data-path]')].filter((card) => card.getClientRects().length)"
TOAST = "(() => { const toast = document.getElementById('toast'); return toast && !toast.hidden && !toast.classList.contains('leaving') ? toast.querySelector('.toast-text').textContent : ''; })()"


def home_card(name):
    return f"{HOME_CARDS}.find((card) => card.dataset.path.endsWith({json.dumps(os.sep + name + '.txt')}))"


def home_with(app, *names):
    app.fresh()
    for name in names:
        path = doc(app.essays, name)
        app.js(f"openPath({json.dumps(str(path))}); 0")
        app.wait(f"(S.path || '').endsWith({json.dumps(path.name)}) && !document.documentElement.classList.contains('home')", 15, name)
        time.sleep(0.5)
    app.js("goHome(); 0")
    app.wait(f"document.documentElement.classList.contains('home') && !!{home_card(names[0])}", 15, "Home")
    time.sleep(1)


def test_a_document_that_is_gone_says_so(app):
    home_with(app, "Gone today", "Still here", "On top")
    (app.essays / "Gone today.txt").unlink()
    click(app, home_card("Gone today"))
    app.wait(f"{TOAST} === 'That is not there any more'", 6, "the reason")
    app.wait(f"!{home_card('Gone today')} && !!{home_card('Still here')}", 6, "only the missing document to leave the list")
    check(not app.js("document.getElementById('start').classList.contains('home-first')"), "one missing document must not empty Home")
    app.js(f"openPath({json.dumps(str(app.essays / 'Still here.txt'))}); 0")
    app.wait("(S.path || '').endsWith('Still here.txt') && !document.documentElement.classList.contains('home')", 15, "the document")
    app.js(f"cmdOpenDoc({json.dumps(str(app.essays / 'Gone today.txt'))}); 0")
    app.wait(f"{TOAST} === 'That is not there any more'", 6, "the reason from Search")
    check(app.js("!document.documentElement.classList.contains('home') && S.path.endsWith('Still here.txt')"), "a missing document must not throw you out of the open one")


def test_home_follows_the_folder(app):
    home_with(app, "Follow one", "Follow two", "Follow three")
    (app.essays / "Follow one.txt").unlink()
    doc(app.essays, "Follow new")
    app.js("window.dispatchEvent(new Event('focus')); 0")
    app.wait(f"!{home_card('Follow one')} && !!{home_card('Follow two')}", 6, "Home to follow the folder")
    app.js("document.querySelector('#homeAll').click(); 0")
    app.wait(f"document.getElementById('start').classList.contains('home-all') && !!{home_card('Follow new')}", 6, "the full list")
    time.sleep(0.6)
    (app.essays / "Follow new.txt").unlink()
    app.js("window.dispatchEvent(new Event('focus')); 0")
    app.wait(f"!{home_card('Follow new')} && !!{home_card('Follow two')}", 6, "the full list to follow the folder")
    key(app, "Escape")


def test_home_cards_answer_the_keys(app):
    home_with(app, "Keys one", "Keys two", "Keys three")
    app.js(f"{home_card('Keys one')}.focus(); 0")
    key(app, "F2")
    app.wait("document.activeElement.classList.contains('sheet-rename')", 4, "the name field")
    write(app, "Keys renamed")
    key(app, "Enter")
    app.wait(f"!!{home_card('Keys renamed')}", 6, "the new name")
    check((app.essays / "Keys renamed.txt").is_file(), "the file should have the new name")
    app.wait(f"document.activeElement === {home_card('Keys renamed')}", 4, "the card to keep the focus after its new name")
    time.sleep(0.6)
    key(app, "F2")
    app.wait("document.activeElement.classList.contains('sheet-rename')", 4, "the name field")
    key(app, "Escape")
    app.wait(f"document.activeElement === {home_card('Keys renamed')}", 4, "the card to keep the focus after Escape")
    time.sleep(0.6)
    key(app, "Delete")
    app.wait(f"!{home_card('Keys renamed')}", 6, "the document to go")
    check(app.js("document.activeElement.matches('#recent button[data-path]')"), "the next card should take the focus")
    app.js("document.activeElement.blur(); 0")
    key(app, "z", CTRL)
    app.wait("S.startState.recent[0].endsWith('Keys renamed.txt') && document.querySelector('#homeHero').dataset.path === S.startState.recent[0]", 6, "Ctrl+Z to bring it back")
    check((app.essays / "Keys renamed.txt").is_file(), "the file should be back")
    time.sleep(0.6)
    key(app, "f", CTRL)
    app.wait("document.activeElement.id === 'recentSearch'", 5, "the search")
    write(app, "keys t")
    app.wait(f"{HOME_CARDS}.length === 2", 5, "two matches")
    key(app, "ArrowDown")
    check(app.js("document.activeElement.matches('#recent button[data-path]')"), "the down arrow should go from the search to the first match")
    app.js("document.getElementById('recentSearch').focus(); 0")
    write(app, "w")
    app.wait(f"{HOME_CARDS}.length === 1", 5, "one match")
    key(app, "Enter")
    app.wait("(S.path || '').endsWith('Keys two.txt') && !document.documentElement.classList.contains('home')", 15, "Enter to open the match")


def test_the_newest_document_has_the_same_menu(app):
    home_with(app, "Menu below", "Menu on top")
    hero = "document.querySelector('#homeHero[data-path]')"
    check(app.js(f"{hero}.dataset.path.endsWith('Menu on top.txt')"), "the newest document should be the large one")
    click(app, "document.querySelector('#homeHero .home-title')", "right")
    app.wait(f"!!{menu_item('Rename')}", 4, "the menu")
    click(app, menu_item("Rename"))
    app.wait("document.activeElement.classList.contains('sheet-rename')", 4, "the name field")
    write(app, "Menu renamed")
    key(app, "Enter")
    app.wait(f"{hero}.dataset.path.endsWith('Menu renamed.txt') && !document.querySelector('.sheet-rename')", 6, "the new name")
    time.sleep(0.6)
    click(app, "document.querySelector('#homeHero .home-title')", "right")
    app.wait(f"!!{menu_item('Delete')}", 4, "the menu")
    click(app, menu_item("Delete"))
    app.wait(f"!{hero}.dataset.path.endsWith('Menu renamed.txt')", 6, "the document to go")
    time.sleep(0.5)
    check(app.js(f"!{hero}.classList.contains('gone') && getComputedStyle({hero}).opacity === '1'"), "the next document should stand in its place")
    check(not (app.essays / "Menu renamed.txt").exists(), "the file should be deleted")


TESTS = [
    test_one_bar_glides_through_the_places,
    test_a_chosen_option_stays_readable_under_the_mouse,
    test_the_path_box_takes_what_people_paste,
    test_the_windows_follow_the_folder,
    test_side_mouse_buttons_go_back_and_forward,
    test_a_folder_with_thousands_of_files,
    test_a_search_never_shows_the_side_files,
    test_new_folder_while_choosing_a_place,
    test_copy_path_and_the_picker_menu,
    test_files_copied_in_explorer_paste_here,
    test_a_mapped_network_drive_opens,
    test_copied_files_reach_the_windows_clipboard,
    test_a_document_that_is_gone_says_so,
    test_home_follows_the_folder,
    test_home_cards_answer_the_keys,
    test_the_newest_document_has_the_same_menu,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    failed = 0
    app = App()
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {type(error).__name__}: {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
