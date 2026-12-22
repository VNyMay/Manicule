import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

CTRL, SHIFT = 2, 8
LINE = "(() => { const v = FLOW.editor.view; const at = v.coordsAtPos(v.state.selection.head); const b = document.querySelector('#scroll').getBoundingClientRect(); return at.top - (b.top + b.height * 0.42); })()"


def calm(app):
    app.js("localStorage.setItem('studio.focus', '0'); flowFocusMode(false, true)")
    app.wait("!document.documentElement.classList.contains('focus-mode')", 5, "focus mode to be off")


def enter(app):
    calm(app)
    check(app.caret_to_paragraph("In 1801") is not None, "the demo paragraph should exist")
    time.sleep(0.3)
    app.browser.key("F", CTRL | SHIFT)
    app.wait("document.documentElement.classList.contains('focus-mode')", 5, "focus mode to start")
    time.sleep(0.8)


def layouts(app):
    metrics = app.browser.send("Performance.getMetrics")["metrics"]
    return next(item["value"] for item in metrics if item["name"] == "LayoutCount")


def type_keys(app, text):
    for char in text:
        app.browser.press_text(char)
        time.sleep(0.03)


def test_shortcut_starts_focus_and_remembers_it(app):
    app.fresh()
    enter(app)
    check(app.js("localStorage.getItem('studio.focus')") == "1", "starting focus should be remembered")
    shortcut = app.js("FLOW_SHORTCUTS.flat(2).join(' ')")
    check("Ctrl+Shift+F" in shortcut and "Focus mode" in shortcut, "the shortcuts sheet should list Ctrl+Shift+F for Focus mode")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_typewriter_keeps_the_caret_line_steady(app):
    app.fresh()
    enter(app)
    offsets = []
    for _ in range(8):
        app.browser.key("Enter")
        app.browser.type("Another line of steady writing")
        time.sleep(0.45)
        offsets.append(app.js(LINE))
    check(all(abs(off) < 8 for off in offsets), f"the caret line should stay at the typewriter line: {offsets}")


def test_other_paragraphs_dim_and_the_current_one_stays_clear(app):
    app.fresh()
    enter(app)
    time.sleep(0.6)
    now = app.js("Number(getComputedStyle(document.querySelector('.flow-doc > .focus-now')).opacity)")
    other = app.js("Number(getComputedStyle(document.querySelector('.flow-doc > :not(.focus-now)')).opacity)")
    check(now == 1, f"the current paragraph should be fully clear: {now}")
    check(0.2 < other < 0.5, f"other paragraphs should dim gently: {other}")


def test_chrome_fades_while_typing_and_returns_on_mouse_move(app):
    app.fresh()
    enter(app)
    type_keys(app, "ab")
    time.sleep(0.8)
    check(app.js("Number(getComputedStyle(document.querySelector('#bar')).opacity)") < 0.05, "the top bar should be gone while typing")
    for x in (600, 640, 700):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": 420})
        time.sleep(0.05)
    time.sleep(0.5)
    check(app.js("document.documentElement.classList.contains('focus-awake')"), "moving the mouse should wake the chrome")
    check(app.js("Number(getComputedStyle(document.querySelector('#bar')).opacity)") > 0.95, "the top bar should come back on mouse move")
    check(app.js("Number(getComputedStyle(document.querySelector('#focusExit')).opacity)") > 0.8, "the exit button should come back on mouse move")
    type_keys(app, "c")
    time.sleep(0.8)
    check(not app.js("document.documentElement.classList.contains('focus-awake')"), "typing should send the chrome away again")
    check(app.js("Number(getComputedStyle(document.querySelector('#bar')).opacity)") < 0.05, "the top bar should fade out again when typing")


def test_a_remembered_focus_mode_returns_on_open(app):
    app.fresh()
    app.js("localStorage.setItem('studio.focus', '1')")
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "Home")
    check(not app.js("document.documentElement.classList.contains('focus-mode')"), "Home should never be in focus mode")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("document.documentElement.classList.contains('focus-mode')", 15, "focus mode to come back when the document opens in Write")


def test_focus_is_write_only_and_comes_back(app):
    app.fresh()
    enter(app)
    app.js("modeSet('think')")
    app.wait("document.documentElement.classList.contains('think-mode')", 10, "Think")
    app.wait("!document.documentElement.classList.contains('focus-mode')", 5, "focus mode to pause outside Write")
    check(app.js("localStorage.getItem('studio.focus')") == "1", "leaving Write should not forget the preference")
    app.js("modeSet('write')")
    app.wait("!document.documentElement.classList.contains('think-mode')", 10, "Write")
    app.wait("document.documentElement.classList.contains('focus-mode')", 5, "focus mode to resume in Write")


def test_escape_leaves_and_forgets(app):
    app.fresh()
    enter(app)
    app.browser.key("Escape")
    app.wait("!document.documentElement.classList.contains('focus-mode')", 5, "Escape to leave focus mode")
    check(app.js("localStorage.getItem('studio.focus')") == "0", "leaving with Escape should switch the preference off")
    check(not app.js("document.documentElement.classList.contains('focus-awake')"), "no awake chrome state should be left behind")


def test_settings_has_a_focus_switch(app):
    app.fresh()
    app.js("localStorage.setItem('studio.focus', '0')")
    row = app.js("(() => { const kids = settingsEditing().kids; const host = document.createElement('div'); kids.forEach((k) => host.append(k)); const box = host.querySelector('.set-focus input[type=checkbox]'); return box ? box.checked : null; })()")
    check(row is False, f"Settings should show Focus mode as a switch reflecting the preference: {row}")
    app.js("localStorage.setItem('studio.focus', '1')")
    row = app.js("(() => { const kids = settingsEditing().kids; const host = document.createElement('div'); kids.forEach((k) => host.append(k)); return host.querySelector('.set-focus input').checked; })()")
    check(row is True, "the switch should follow the saved preference")


def test_focus_adds_no_layout_work_per_key(app):
    app.fresh()
    app.browser.send("Performance.enable")
    calm(app)
    check(app.caret_to_paragraph("In 1801") is not None, "the demo paragraph should exist")
    time.sleep(1.5)
    start = layouts(app)
    type_keys(app, "abcdefghijklmnopqrst")
    time.sleep(1.5)
    normal = layouts(app) - start
    app.browser.key("F", CTRL | SHIFT)
    app.wait("document.documentElement.classList.contains('focus-mode')", 5, "focus mode to start")
    time.sleep(1.5)
    start = layouts(app)
    type_keys(app, "abcdefghijklmnopqrst")
    time.sleep(1.5)
    focused = layouts(app) - start
    check(focused <= normal * 1.25 + 4, f"focus mode should not add layout work per key: {focused} layouts vs {normal} outside focus")


TESTS = [
    test_shortcut_starts_focus_and_remembers_it,
    test_typewriter_keeps_the_caret_line_steady,
    test_other_paragraphs_dim_and_the_current_one_stays_clear,
    test_chrome_fades_while_typing_and_returns_on_mouse_move,
    test_focus_is_write_only_and_comes_back,
    test_a_remembered_focus_mode_returns_on_open,
    test_escape_leaves_and_forgets,
    test_settings_has_a_focus_switch,
    test_focus_adds_no_layout_work_per_key,
]


def main():
    app = App()
    failed = 0
    try:
        for test in TESTS:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
