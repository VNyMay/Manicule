import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]

os.environ["MANICULE_REVEAL"] = "off"
SAFE = Path(tempfile.mkdtemp(prefix="manicule-keys-hunt-"))
for name in ("MANICULE_HOME", "MANICULE_TRASH"):
    (SAFE / name.lower()).mkdir()
    os.environ[name] = str(SAFE / name.lower())

from e2e import App, check  # noqa: E402
from hands import CTRL, SHIFT, click, key, write  # noqa: E402

ALT = 1
STUDIO = Path(__file__).resolve().parent.parent
HOME = "document.documentElement.classList.contains('home') && !!document.querySelector('#recent button')"
TOAST = "(() => { const toast = document.getElementById('toast'); return toast && !toast.hidden && !toast.classList.contains('leaving') ? toast.textContent : ''; })()"
FIELD = "(() => { const el = document.activeElement; return el && 'value' in el ? `${el.className} ${el.id}`.trim() : el.className || el.tagName; })()"


def go_home(app):
    app.js("goHome(); 0")
    app.wait(HOME, 15, "Home")
    time.sleep(0.6)


def mode(app, name):
    app.js(f"modeSet('{name}'); 0")
    app.wait(f"modeNow() === '{name}'", 15, name)
    time.sleep(0.8)


def said(app, name="s", mods=CTRL, seconds=5):
    app.js("(() => { const toast = document.getElementById('toast'); if (toast) toast.hidden = true; })(); 0")
    key(app, name, mods)
    deadline = time.time() + seconds
    while time.time() < deadline:
        words = app.js(TOAST)
        if words:
            return words
        time.sleep(0.05)
    return ""


def test_ctrl_s_saves_and_says_so_everywhere(app):
    app.fresh()
    app.js("FLOW.editor.commands.focus('end'); 0")
    write(app, "Kept by hand")
    words = said(app)
    check(words == "Saved", f"Ctrl+S while writing should say Saved: {words!r}")
    check("Kept by hand" in Path(app.js("S.path")).read_text(encoding="utf-8"), "the typed words should be in the file when it says Saved")
    app.js("document.getElementById('title').select(); 0")
    write(app, "Named by hand")
    words = said(app)
    check(words == "Saved", f"Ctrl+S in the title should say Saved: {words!r}")
    check("title: Named by hand" in Path(app.js("S.path")).read_text(encoding="utf-8"), "the typed title should be in the file when it says Saved")
    places = (
        ("a panel", lambda: app.js("openSettings('appearance'); 0"), lambda: app.js("closeSettings(); 0")),
        ("Files", lambda: app.js("openFiles(); 0"), lambda: app.js("filesClose(true); 0")),
        ("the picker", lambda: app.js("chooseFiles({ accept: '.txt' }); 0"), lambda: app.js("fpDone(null, true); 0")),
        ("Search", lambda: app.js("cmdOpen(); 0"), lambda: app.js("cmdClose(); 0")),
        ("Think", lambda: mode(app, "think"), lambda: mode(app, "write")),
        ("Proof", lambda: mode(app, "proof"), lambda: mode(app, "write")),
        ("Home", lambda: go_home(app), lambda: 0),
    )
    for name, start, stop in places:
        start()
        time.sleep(1)
        words = said(app)
        check(words == "Saved", f"Ctrl+S in {name} should say Saved: {words!r}")
        stop()
        time.sleep(0.5)


def test_ctrl_s_tells_the_truth_when_saving_fails(app):
    app.fresh()
    app.js("window.__real = window.fetch; window.fetch = (url, opts) => (String(url).includes('/api/save') ? Promise.reject(new TypeError('Failed to fetch')) : window.__real(url, opts)); 0")
    try:
        app.js("FLOW.editor.commands.focus('end'); 0")
        write(app, "Not yet")
        for _ in range(2):
            words = said(app)
            check("Not saved" in words, f"a failed save should never say Saved: {words!r}")
    finally:
        app.js("window.fetch = window.__real; 0")
    words = said(app)
    check(words == "Saved", f"after the connection is back it should save: {words!r}")
    check("Not yet" in Path(app.js("S.path")).read_text(encoding="utf-8"), "the waiting words should reach the file")


def test_find_answers_in_every_place(app):
    app.fresh()
    word = app.js("FLOW.editor.state.doc.textContent.match(/[a-z]{7,}/)[0]")
    bar = "FLOW.find && !FLOW.find.box.hidden && !FLOW.find.box.classList.contains('leaving') && document.activeElement === FLOW.find.input"
    app.js("window.__stopped = null; window.addEventListener('keydown', (event) => setTimeout(() => { window.__stopped = event.defaultPrevented; }), true); 0")
    for name, start in (
        ("Write, nothing in focus", lambda: app.js("document.activeElement.blur(); 0")),
        ("the print view", lambda: app.js("flowShow(false); 0")),
        ("Proof", lambda: mode(app, "proof")),
    ):
        start()
        time.sleep(1)
        key(app, "f", CTRL)
        app.wait(bar, 6, f"the find bar from {name}")
        time.sleep(0.4)
        check(app.js(bar), f"the find field should keep the focus from {name}: {app.js(FIELD)}")
        app.js("FLOW.find.input.value = ''; 0")
        write(app, word)
        app.wait("/^1 of/.test(FLOW.find.count.textContent)", 4, f"a match from {name}")
        key(app, "Escape")
        app.wait("FLOW.find.box.hidden", 4, "the find bar to close")
    mode(app, "think")
    app.js("thinkQuick('claim'); 0")
    time.sleep(0.6)
    write(app, "Lighthouse keepers")
    key(app, "Escape")
    time.sleep(0.4)
    key(app, "f", CTRL)
    app.wait("CMD.open && document.activeElement === CMD.input", 4, "Search from Think")
    write(app, "lightho")
    app.wait("[...document.querySelectorAll('.cmd-row')].some((row) => row.textContent.includes('Lighthouse keepers'))", 4, "the card in Search")
    app.js("thinkPick([]); 0")
    click(app, "[...document.querySelectorAll('.cmd-row')].find((row) => row.textContent.includes('Lighthouse keepers'))")
    app.wait("thinkPickedIds().length === 1 && thinkNode(thinkPickedIds()[0]).text === 'Lighthouse keepers' && thinkOn()", 4, "the card to be picked on the map")
    app.js("openGallery(); 0")
    time.sleep(0.9)
    key(app, "f", CTRL)
    time.sleep(0.2)
    check("g-search" in app.js(FIELD), f"Ctrl+F over the templates should go to their search: {app.js(FIELD)}")
    check(app.js("window.__stopped"), "the browser should not open its own find")
    app.js("closeGallery(); 0")
    time.sleep(0.5)
    go_home(app)
    key(app, "f", CTRL)
    app.wait("document.activeElement.id === 'recentSearch'", 5, "the search on Home")


def test_ctrl_p_never_prints_the_app(app):
    app.fresh()
    app.js("window.__stopped = null; window.addEventListener('keydown', (event) => setTimeout(() => { window.__stopped = event.defaultPrevented; }), true); 0")
    for name, start, stop in (
        ("Files", "openFiles()", "filesClose(true)"),
        ("Search", "cmdOpen()", "cmdClose()"),
        ("templates", "openGallery()", "closeGallery()"),
        ("Home", "goHome()", "0"),
    ):
        app.js(f"{start}; 0")
        time.sleep(1.2)
        app.js("window.__stopped = null; 0")
        key(app, "p", CTRL)
        time.sleep(0.2)
        check(app.js("window.__stopped") is True, f"Ctrl+P in {name} should not reach the browser")
        app.js(f"{stop}; 0")
        time.sleep(0.5)


def test_undo_never_reaches_the_page_from_somewhere_else(app):
    app.fresh()
    app.js("FLOW.editor.commands.focus('end'); 0")
    write(app, " Undo me")
    app.wait("S.source.includes('Undo me')", 5, "the words")
    time.sleep(1.2)
    places = (
        ("Search", "cmdOpen()", "document.activeElement === CMD.input", "cmdClose()"),
        ("Help", "helpOpen()", "document.activeElement.matches('.help-search')", "helpClose()"),
        ("the templates", "openGallery()", "!!document.querySelector('#gallery .g-search')", "closeGallery()"),
        ("the title", "document.getElementById('title').focus(), document.getElementById('title').setSelectionRange(999, 999)", "document.activeElement.id === 'title'", "document.getElementById('title').blur()"),
    )
    for name, start, ready, stop in places:
        app.js(f"{start}; 0")
        app.wait(ready, 5, name)
        time.sleep(0.6)
        if name == "the templates":
            app.js("document.querySelector('#gallery .g-search').focus(); 0")
        value = "document.activeElement.value"
        was = app.js(value)
        write(app, "lamp")
        time.sleep(0.8)
        write(app, "s")
        for wanted in (was + "lamp", was, was):
            key(app, "z", CTRL)
            time.sleep(0.25)
            check(app.js(value) == wanted, f"Ctrl+Z in {name} should take back what was typed there: {app.js(value)!r}, not {wanted!r}")
        key(app, "y", CTRL)
        time.sleep(0.25)
        check(app.js(value) == was + "lamp", f"Ctrl+Y in {name} should bring it back: {app.js(value)!r}")
        key(app, "z", CTRL)
        time.sleep(0.4)
        check(app.js("FLOW.editor.state.doc.textContent.includes('Undo me') && S.source.includes('Undo me')"), f"Ctrl+Z in {name} should not undo the page behind it")
        app.js(f"{stop}; 0")
        time.sleep(0.6)
    go_home(app)
    key(app, "z", CTRL)
    time.sleep(0.5)
    check(app.js("S.source === '' && !S.timer && !S.dirty"), "Ctrl+Z on Home should not bring the closed document back to life")


def test_escape_closes_the_top_thing_and_keeps_the_view(app):
    layers = (
        ("Help", "helpOpen()", "!!document.querySelector('#helpSheet:not(.leaving)')"),
        ("the shortcuts", "flowShortcuts()", "!!document.querySelector('#keysSheet:not(.leaving)')"),
        ("the word count", "flowStats()", "!!document.querySelector('#statsSheet:not(.leaving)')"),
        ("the templates", "openGallery()", "galleryOpen()"),
    )
    for view in ("proof", "think", "write"):
        app.fresh()
        mode(app, view)
        for name, start, shown in layers:
            app.js(f"{start}; 0")
            app.wait(shown, 5, name)
            time.sleep(0.5)
            key(app, "Escape")
            app.wait(f"!({shown})", 4, f"{name} to close in {view}")
            check(app.js("modeNow()") == view, f"Escape from {name} should stay in {view}, not go to {app.js('modeNow()')}")
            time.sleep(0.4)


def test_escape_in_the_print_view_closes_the_outline_first(app):
    app.fresh()
    outline = "!document.getElementById('outline').hidden && !document.getElementById('outline').classList.contains('leaving')"
    if app.js(outline):
        app.js("toggleOutline(); 0")
        time.sleep(0.5)
    app.js("flowShow(false); toggleOutline(); document.activeElement.blur(); 0")
    app.wait(outline, 5, "the outline")
    time.sleep(0.6)
    key(app, "Escape")
    app.wait(f"!({outline})", 4, "the outline to close")
    check(app.js("!FLOW.on"), "the first Escape should leave the print view alone")
    key(app, "Escape")
    app.wait("FLOW.on", 4, "the second Escape to go back to editing")


def test_ctrl_w_closes_the_document(app):
    app.fresh()
    app.js("FLOW.editor.commands.focus('end'); 0")
    write(app, " Shut kindly")
    path = Path(app.js("S.path"))
    key(app, "w", CTRL)
    app.wait(HOME, 10, "Home")
    check("Shut kindly" in path.read_text(encoding="utf-8"), "the last words should be kept")


def spread(combo):
    parts = [part.strip() for part in combo.split(" / ")]
    lead = parts[0].rsplit("+", 1)[0] if "+" in parts[0] else ""
    return {part if "+" in part or not lead or part.startswith("F") else f"{lead}+{part}" for part in parts}


def test_every_named_shortcut_is_in_the_sheet(app):
    app.fresh()
    rows = app.js("FLOW_SHORTCUTS.flatMap(([title, items]) => items.map(([keys, what]) => [title, keys, what]))")
    known = {combo for _, keys, _ in rows for combo in spread(keys)}
    known |= {"Ctrl+C", "Ctrl+X", "Ctrl+V"}
    named = {}
    for file in sorted(set(STUDIO.glob("*.js")) - {STUDIO / "sheet.js", STUDIO / "kit-tech.js"}):
        text = file.read_text(encoding="utf-8")
        found = re.findall(r"\(((?:Ctrl|Alt)\+[^()\s]+)\)'", text) + re.findall(r"hint: '((?:Ctrl|Alt)\+[^']+)'", text)
        for combo in found:
            named.setdefault(combo.replace("\\\\", "\\"), set()).add(file.name)
    named |= {combo: {"commands.js"} for combo in app.js("Object.values(CMD_KEYS)")}
    known |= {"Alt+Up", "Alt+Down", "Alt+Left", "Alt+Right"}
    missing = {combo: sorted(files) for combo, files in named.items() if combo not in known and combo not in ("F1", "Alt+↑", "Alt+↓")}
    check(not missing, f"a button names a shortcut the sheet does not show: {missing}")
    twice = [(title, keys) for title, keys, _ in rows if sum(1 for other, combo, _ in rows if other == title and combo == keys) > 1]
    check(not twice, f"a shortcut is listed twice: {twice}")
    app.js("document.activeElement.blur(); 0")
    key(app, "/", CTRL)
    app.wait("!!document.querySelector('#keysSheet .keys-row')", 4, "the shortcuts sheet")
    time.sleep(0.7)
    for width, height in ((1707, 1000), (900, 640), (390, 844)):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.6)
        spill = app.js("[...document.querySelectorAll('#keysSheet .keys-row')].filter((row) => row.scrollWidth > row.clientWidth + 1).map((row) => row.textContent)")
        check(not spill, f"rows should fit at {width}: {spill}")
        check(app.js("(() => { const card = document.querySelector('#keysSheet .keys-card'); return card.scrollWidth <= card.clientWidth; })()"), f"the sheet should not scroll sideways at {width}")
    app.browser.send("Emulation.clearDeviceMetricsOverride")
    key(app, "/", CTRL)
    app.wait("!document.querySelector('#keysSheet:not(.leaving)')", 4, "a second press to close the sheet")


TESTS = [
    test_ctrl_s_saves_and_says_so_everywhere,
    test_ctrl_s_tells_the_truth_when_saving_fails,
    test_find_answers_in_every_place,
    test_ctrl_p_never_prints_the_app,
    test_undo_never_reaches_the_page_from_somewhere_else,
    test_escape_closes_the_top_thing_and_keeps_the_view,
    test_escape_in_the_print_view_closes_the_outline_first,
    test_ctrl_w_closes_the_document,
    test_every_named_shortcut_is_in_the_sheet,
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
