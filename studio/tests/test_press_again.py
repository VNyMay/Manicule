import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

FRISCH = "@frisch1967\ntype: book\nauthor: Karl von Frisch\ntitle: The Dance Language and Orientation of Bees\nyear: 1967\npublisher: Harvard University Press\n"
MOSS = "@moss2020\ntype: book\nauthor: Ada Moss\ntitle: Small bees\nyear: 2020\npublisher: Reed\n"
PAGE = (
    "title: Small\ncontents: no\ncover: no\n\n# Bees\n\nBees dance [@frisch1967] and talk with $a+b$ in it and a note^[Old note] and [a site](https://example.com) here.\n\n"
    "Another line to press on.\n\n::: table\ncaption: Old caption\nA | B\n1 | 2\n:::\n\nLast line.\n\n"
    f"::: sources\n{FRISCH}\n{MOSS}:::\n\n# References\n\n::: bibliography\n:::\n"
)
CHIP = "[...FLOW.editor.view.dom.querySelectorAll('.chip')].find((el) => el.classList.contains(%s))"
LAST = "[...FLOW.editor.view.dom.querySelectorAll('p')].find((el) => el.textContent.includes('Last line'))"
LINK = "FLOW.editor.view.dom.querySelector('.rlink')"
FIELD = "document.querySelector('.finput:not(.leaving) :is(math-field, .fpop-input)')"
CAPTION = "document.querySelector('.fb-cap')"
LINE = "(flowCommit(), S.source.split('\\n').find((line) => line.startsWith('Bees dance')))"


def chip(kind):
    return CHIP % json.dumps(kind)


def open_page(app):
    app.fresh()
    app.essay.write_text(PAGE, encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + "); 0")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('Another line to press on')", 30, "the small page")
    app.settled(90)
    time.sleep(0.4)


def place(app, found, down=0.5):
    app.js(f"{found}.scrollIntoView({{ block: 'center' }}); 0")
    time.sleep(0.2)
    return app.js(f"(() => {{ const r = {found}.getClientRects()[0]; return [r.left + r.width / 2, r.top + r.height * {down}]; }})()")


def press(app, found, wait=0.5):
    app.browser.click(*place(app, found))
    time.sleep(wait)


def test_pressing_the_same_source_again_leaves_its_panel_still(app):
    open_page(app)
    spot = place(app, "document.querySelector(\".fb[data-kind='bibliography'] .fb-crop\")")
    app.browser.click(*spot)
    app.wait("SRC.level === 'source' && SRC.key === 'frisch1967' && !document.querySelector('#panel').getAnimations({ subtree: true }).length", 10, "the source to open")
    app.js(
        """(() => { window.KEPT = { page: document.querySelector('#panel .srcs-page'), faint: 1, moved: 0, on: true };
        const left = KEPT.page.getBoundingClientRect().left;
        const look = () => { if (!KEPT.on) return; const page = document.querySelector('#panel .srcs-page:not(.leaving)'); if (page) { KEPT.faint = Math.min(KEPT.faint, +getComputedStyle(page).opacity); KEPT.moved = Math.max(KEPT.moved, Math.abs(page.getBoundingClientRect().left - left)); } requestAnimationFrame(look); };
        look(); return 1; })()"""
    )
    for _ in range(4):
        app.browser.click(*spot)
        time.sleep(0.3)
    seen = app.js("(() => { KEPT.on = false; return [KEPT.page.isConnected, KEPT.faint, Math.round(KEPT.moved), SRC.key]; })()")
    check(seen == [True, 1, 0, "frisch1967"], f"pressing an open source again must not play its arrival again: {seen}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_small_field_stays_open_on_its_own_words(app):
    open_page(app)
    for name, found in (("equation", chip("math")), ("footnote", chip("note")), ("caption", CAPTION)):
        spot = place(app, found)
        opens = []
        for gap in (0.05, 0.3, 0.5):
            app.browser.click(*spot)
            time.sleep(gap)
        time.sleep(0.3)
        for _ in range(3):
            app.browser.click(*spot)
            time.sleep(0.3)
            opens.append(app.js(f"Boolean({FIELD})"))
        check(opens == [True, True, True], f"pressing the {name} again should leave its field open: {opens}")
        app.browser.key("Escape")
        time.sleep(0.4)
        check(not app.js("document.querySelectorAll('.fb-cap.editing').length"), f"the {name} should not stay marked after its field closes")


def test_words_typed_in_a_small_field_are_kept_when_pressing_elsewhere(app):
    open_page(app)
    before = app.js("S.source")
    for found in (chip("math"), chip("note"), CAPTION):
        press(app, found, 0.8)
        press(app, LAST)
    app.settled()
    check(app.js("S.source") == before, "opening a field and leaving it must not change the page")
    for name, found, words, wanted in (
        ("equation", chip("math"), "c+d", "$c+d$"),
        ("footnote", chip("note"), "New note words", "^[New note words]"),
        ("caption", CAPTION, "New caption", "caption: New caption"),
    ):
        press(app, found, 0.9)
        app.js(f"(() => {{ const f = {FIELD}; if (f.select) f.select(); else f.executeCommand('selectAll'); }})()")
        app.browser.type(words)
        press(app, LAST)
        app.settled()
        check(wanted in app.js("S.source"), f"the {name} should be kept when the writer presses somewhere else")
    press(app, CAPTION, 0.6)
    app.browser.type("Thrown away")
    app.browser.key("Escape")
    time.sleep(0.4)
    app.settled()
    check("Thrown away" not in app.js("S.source") and "caption: New caption" in app.js("S.source"), "Escape should leave the caption as it was")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_link_opens_its_menu_on_every_press(app):
    open_page(app)
    press(app, chip("math"), 0.7)
    press(app, LAST)
    opens = []
    for _ in range(4):
        spot = place(app, LINK)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
        app.browser.click(*spot)
        time.sleep(0.4)
        opens.append(app.js("[...document.querySelectorAll('.fmenu:not(.leaving) .frow-main')].some((el) => el.textContent === 'Edit link')"))
        press(app, LAST, 0.3)
    check(opens == [True] * 4, f"every press on a link should open its menu: {opens}")


def test_a_source_is_never_cited_twice_side_by_side(app):
    open_page(app)
    start = app.js(LINE)
    for where in ("at", "at + 1", "at - 1", "at + 2"):
        app.js(f"(() => {{ let at = 0; FLOW.editor.state.doc.descendants((node, pos) => {{ if (node.type.name === 'chip' && node.attrs.kind === 'cite' && !at) at = pos; }}); FLOW.editor.chain().focus().setTextSelection({where}).run(); SRC.spot = FLOW.editor.state.selection.from; SRC.spotPath = S.path; srcCite('frisch1967'); }})()")
        time.sleep(0.4)
        check(app.js(LINE) == start, f"citing the same source at {where} should change nothing: {app.js(LINE)}")
    app.js("(() => { let at = 0; FLOW.editor.state.doc.descendants((node, pos) => { if (node.type.name === 'chip' && node.attrs.kind === 'cite' && !at) at = pos; }); FLOW.editor.chain().focus().setTextSelection(at).run(); SRC.spot = FLOW.editor.state.selection.from; SRC.spotPath = S.path; srcCite('moss2020'); })()")
    time.sleep(0.4)
    line = app.js(LINE)
    check(line.count("[") == start.count("[") and "@moss2020" in line and "@frisch1967" in line and "] and talk" in line, f"another source should join the citation beside the caret: {line}")


def test_the_outline_goes_straight_to_the_heading_that_was_pressed(app):
    app.fresh()
    app.js("if ($('#outline').hidden) toggleOutline(); 0")
    app.wait("document.querySelectorAll('#outline .flow-outline .ol').length > 3", 10, "the outline rows")
    time.sleep(0.6)
    rows = app.js("document.querySelectorAll('#outline .flow-outline .ol').length")
    for index in (rows - 1, 0, rows - 2):
        app.js("(() => { window.WENT = []; const look = () => { if (!window.WENT) return; const now = [...document.querySelectorAll('#outline .flow-outline .ol')].findIndex((row) => row.classList.contains('now')); if (WENT[WENT.length - 1] !== now) WENT.push(now); requestAnimationFrame(look); }; look(); return 1; })()")
        app.browser.click(*app.js(f"(() => {{ const el = document.querySelectorAll('#outline .flow-outline .ol')[{index}]; el.scrollIntoView({{ block: 'nearest' }}); const r = el.getBoundingClientRect(); return [r.left + 30, r.top + r.height / 2]; }})()"))
        time.sleep(1.5)
        went = app.js("(() => { const all = WENT; window.WENT = null; return all; })()")
        check(went[-1] == index and len(went) <= 2, f"the highlight should go straight to row {index}: {went}")


OPEN_OVER_THE_PAGE = {
    "the colour picker": ("openColourPop(document.querySelector('#fbar .fbtn'), '#335577', () => 0)", "!!document.querySelector('.cpop:not(.leaving)')"),
    "the font list": ("openFontPop(document.querySelector('#fbar .fpick.font'), '', () => 0)", "!!fontPop"),
    "the source preview": ("openSourcePeek('frisch1967')", "!!PEEK.root"),
    "the Check panel": ("checkOpen()", "CHECK.open"),
    "the toolbar menu": ("press:document.querySelector('#fbar .fbtn.more')", "!!document.querySelector('.fmenu:not(.leaving)')"),
    "the statistics": ("flowStats()", "!!document.querySelector('#statsSheet:not(.leaving)')"),
    "the equation field": (f"press:{chip('math')}", "!!document.querySelector('.finput:not(.leaving)')"),
}


def test_escape_closes_what_is_open_before_the_outline(app):
    open_page(app)
    outline = "(() => { const node = document.getElementById('outline'); return !shut(node) && node.getBoundingClientRect().width > 0; })()"
    wrong = []
    for name, (start, shown) in OPEN_OVER_THE_PAGE.items():
        if not app.js(outline):
            app.js("toggleOutline(); 0")
            app.wait(outline, 5, "the outline")
        press(app, LAST, 0.3)
        if start.startswith("press:"):
            press(app, start.removeprefix("press:"), 0)
        else:
            app.js(f"{start}; 0")
        app.wait(shown, 8, name)
        time.sleep(0.5)
        app.browser.key("Escape")
        time.sleep(0.5)
        if app.js(shown) or not app.js(outline):
            wrong.append(f"{name}: {'still open' if app.js(shown) else 'closed'}, outline {'open' if app.js(outline) else 'closed'}")
            app.js("closeColourPop(); closeFontPop(); closeSourcePeek(true); checkClose(); 0")
            time.sleep(0.4)
    check(not wrong, f"Escape should close what is open and leave the outline: {wrong}")
    press(app, LAST, 0.3)
    app.browser.key("Escape")
    app.wait(f"!{outline}", 5, "the next Escape to close the outline")


TESTS = [
    test_pressing_the_same_source_again_leaves_its_panel_still,
    test_a_small_field_stays_open_on_its_own_words,
    test_words_typed_in_a_small_field_are_kept_when_pressing_elsewhere,
    test_a_link_opens_its_menu_on_every_press,
    test_a_source_is_never_cited_twice_side_by_side,
    test_the_outline_goes_straight_to_the_heading_that_was_pressed,
    test_escape_closes_what_is_open_before_the_outline,
]


def main():
    app = App()
    only = sys.argv[1:]
    failed = 0
    try:
        for test in TESTS:
            if only and not any(word in test.__name__ for word in only):
                continue
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
