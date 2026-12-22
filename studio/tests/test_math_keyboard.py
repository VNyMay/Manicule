import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

STUDIO = Path(__file__).resolve().parent.parent
SIZES = [(1280, 760), (1707, 1000), (2560, 1440), (820, 1180), (1180, 820)]
THEMES = ["", "light", "docs", "dark", "contrast"]
SHOWN = "!!(window.mathVirtualKeyboard && mathVirtualKeyboard.visible)"
POPPED = "!!document.querySelector('.finput math-field')"


def rect(app, code):
    return app.js(f"(() => {{ const n = {code}; if (!n) return null; const r = n.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }})()")


def centre(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def size(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.4)


def open_box(app):
    app.js("flowPopClose && flowPopClose()")
    start = app.js(
        "(() => { let found = null; FLOW.editor.state.doc.descendants((n) => { if (!found && n.type.name === 'paragraph' && n.textContent.length > 60) found = n.textContent.slice(0, 24); }); return found; })()"
    )
    app.caret_to_paragraph(start)
    time.sleep(0.3)
    app.js("flowNewChip('math')")
    app.wait(POPPED, 20, "the maths box")
    time.sleep(0.4)


def toggle_box(app):
    return rect(app, "document.querySelector('.finput .mf-shape[data-shape=more]')")


def show(app):
    box = toggle_box(app)
    check(box and box[2] > box[0], f"the maths box should show a keyboard button: {box}")
    app.browser.click(*centre(box))
    app.wait(SHOWN, 10, "the keyboard to open from its button")
    app.wait("!!document.querySelector('.ML__keyboard.is-visible .mk-close')", 10, "the close button")
    time.sleep(0.5)


def hidden(app, what):
    app.wait(f"!({SHOWN})", 10, what)


def test_keyboard_closes_every_way(app):
    app.fresh()
    open_box(app)
    show(app)
    seven = app.js(
        "(() => { const c = [...document.querySelectorAll('.ML__keyboard.is-visible .MLK__keycap')].find((n) => n.textContent.trim().startsWith('7') && n.getBoundingClientRect().width); const r = c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()"
    )
    app.browser.click(*centre(seven))
    time.sleep(0.4)
    check(app.js(SHOWN), "pressing a key should keep the keyboard open")
    check("7" in app.js("document.querySelector('.finput math-field').value"), "the key should type into the field")
    tab = rect(app, "[...document.querySelectorAll('.ML__keyboard.is-visible .MLK__toolbar .left > *')].filter((n) => n.getBoundingClientRect().width)[1]")
    check(tab, "the keyboard should show its page tabs")
    if tab:
        app.browser.click(*centre(tab))
        time.sleep(0.4)
        check(app.js(SHOWN), "switching keyboard pages should keep it open")
    app.browser.key("Escape")
    hidden(app, "Escape to close the keyboard")
    check(app.js(POPPED), "the first Escape should close only the keyboard")
    app.browser.key("Escape")
    app.wait(f"!{POPPED}", 10, "the second Escape to close the maths box")
    open_box(app)
    show(app)
    app.browser.click(*centre(rect(app, "[...document.querySelectorAll('.ML__keyboard.is-visible .mk-close')].find((n) => n.getBoundingClientRect().width)")))
    hidden(app, "the close button to close the keyboard")
    show(app)
    app.browser.click(*centre(toggle_box(app)))
    hidden(app, "the same button to close the keyboard again")
    show(app)
    app.browser.click(30, 200)
    hidden(app, "a click outside to close the keyboard")
    open_box(app)
    show(app)
    app.js("flowPopClose()")
    hidden(app, "closing the maths box to close the keyboard")
    open_box(app)
    show(app)
    app.js("document.querySelector('.finput math-field').blur(); document.body.focus()")
    hidden(app, "leaving the field to close the keyboard")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_close_button_fits_every_size(app):
    app.fresh()
    bad = []
    try:
        for width, height in SIZES:
            size(app, width, height)
            open_box(app)
            show(app)
            boxes = app.js(
                "(() => { const bar = [...document.querySelectorAll('.ML__keyboard.is-visible .MLK__toolbar')].find((b) => b.getBoundingClientRect().width); const box = (n) => { const r = n.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }; return { close: box(bar.querySelector('.mk-close')), others: [...bar.querySelectorAll('.ML__edit-toolbar > *, .left > *')].filter((n) => n.getBoundingClientRect().width).map(box), keyboard: box(document.querySelector('.ML__keyboard.is-visible .MLK__plate')) }; })()"
            )
            close = boxes["close"]
            if close[2] - close[0] < 30 or close[0] < 0 or close[2] > width:
                bad.append(f"{width}x{height}: close button off screen or too small {close}")
            for other in boxes["others"]:
                if close[0] < other[2] - 1 and other[0] < close[2] - 1 and close[1] < other[3] - 1 and other[1] < close[3] - 1:
                    bad.append(f"{width}x{height}: close button {close} overlaps {other}")
            app.browser.key("Escape")
            hidden(app, "Escape")
            app.browser.key("Escape")
    finally:
        size(app, 1280, 760)
    check(not bad, "; ".join(bad))


def test_keyboard_wears_the_app_theme(app):
    app.fresh()
    open_box(app)
    show(app)
    bad = []
    try:
        for theme in THEMES:
            app.js(f"document.documentElement.dataset.theme = {json.dumps(theme)}" if theme else "delete document.documentElement.dataset.theme")
            time.sleep(0.3)
            seen = app.js(
                "(() => { const k = document.querySelector('.ML__keyboard.is-visible'); const out = []; for (const n of [k, ...k.querySelectorAll('.MLK__backdrop, .MLK__keycap, .MLK__toolbar *')]) { const s = getComputedStyle(n); out.push(s.color, s.backgroundColor, s.borderTopColor); } const accent = getComputedStyle(document.body).getPropertyValue('--keyboard-accent-color').trim(); const calm = getComputedStyle(document.body).getPropertyValue('--calm-accent').trim(); return { colours: [...new Set(out)], accent, calm }; })()"
            )
            old = [c for c in seen["colours"] if re.search(r"rgba?\((238, 241, 239|217, 223, 219|201, 209, 204|228, 236, 231|244, 247, 245)", c)]
            if old:
                bad.append(f"{theme or 'default'}: old keyboard colours {old}")
            if seen["accent"] != seen["calm"]:
                bad.append(f"{theme or 'default'}: keyboard accent {seen['accent']} is not the app accent {seen['calm']}")
    finally:
        app.js("delete document.documentElement.dataset.theme; UI && applyAppearance && applyAppearance()")
    check(not bad, "; ".join(bad))
    css = (STUDIO / "statusbar.css").read_text(encoding="utf-8") + (STUDIO / "mathkeys.css").read_text(encoding="utf-8")
    check("#188038" not in css and "24 128 56" not in css, "the maths field and keyboard should not keep the old green")


def test_keyboard_slides_up_opaque(app):
    app.fresh()
    open_box(app)
    tops = app.js(
        "(async () => { document.querySelector('.finput math-field').focus(); mathVirtualKeyboard.show(); const out = []; for (let i = 0; i < 16; i++) { await new Promise((r) => requestAnimationFrame(r)); const b = document.querySelector('.ML__keyboard.is-visible .MLK__backdrop'); if (b) out.push([b.getBoundingClientRect().top, Number(getComputedStyle(b).opacity)]); } return out; })()"
    )
    check(len({round(top) for top, _ in tops}) >= 4, f"the keyboard should slide in over several frames: {tops}")
    check(all(top_a >= top_b - 0.5 for (top_a, _), (top_b, _) in zip(tops, tops[1:])), f"the keyboard should rise without bouncing: {tops}")
    check(all(alpha == 1 for _, alpha in tops), f"the keyboard should stay opaque while it moves: {tops}")
    app.browser.key("Escape")
    hidden(app, "Escape")


def test_keyboard_files_load_in_desktop_and_web_app(app):
    for page in (STUDIO / "index.html", STUDIO.parent / "site" / "app" / "index.html"):
        text = page.read_text(encoding="utf-8")
        check("mathkeys.css" in text and "mathkeys.js" in text, f"{page} should load mathkeys.css and mathkeys.js")


TESTS = [test_keyboard_files_load_in_desktop_and_web_app, test_keyboard_slides_up_opaque, test_keyboard_closes_every_way, test_close_button_fits_every_size, test_keyboard_wears_the_app_theme]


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
