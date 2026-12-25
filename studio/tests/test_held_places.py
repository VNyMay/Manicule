import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hands
from e2e import App

HEAD = "title: T\ncover: no\ncontents: no\n---\n# One\n\nWords here.\n\n"
CELL = "document.querySelector('.sheet-scroll > .sheet-table td[data-r=\"{}\"][data-c=\"{}\"]')"
TABLES = """# References

# Appendix

:::table
caption: First
---
| A | B |
| 1 | 2 |
:::

:::table
caption: Second
---
| C | D |
| 3 | 4 |
:::
"""


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def opened(app, name, text):
    path = app.folder / name
    path.write_text(text, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait(f"FLOW.loadedPath === S.path && S.path.endsWith({json.dumps(name)}) && FLOW.on && S.pages.length && !S.dirty && S.lastSent === S.source", 40, f"{name} to open")
    time.sleep(0.8)
    return path


def saved(app):
    app.wait("!S.dirty && S.lastSent === S.source", 30, "the document to be saved")
    time.sleep(0.2)
    return app.js("S.source")


def edit_table(app, nth=0):
    hands.click(app, f"[...document.querySelectorAll('.fb')][{nth}]")
    app.wait("Boolean(SHEET.root) && SHEET.root.querySelectorAll('td[data-r]').length > 1", 15, "the table to open")
    time.sleep(0.7)


def type_cell(app, r, c, text):
    app.js(f"sheetBare(cellAt({r}, {c})); caretPlace(cellAt({r}, {c}), null, true); 0")
    app.browser.send("Input.insertText", {"text": text})


def rows_of(text):
    return [line for line in text.splitlines() if line.startswith("|") and not re.fullmatch(r"[|:\- ]+", line)]


def captions(text):
    return re.findall(r"^caption: (.*)$", text, re.M)


def no_errors(app):
    errors = [error for error in json.loads(app.errors() or "[]") if "ResizeObserver loop" not in error]
    check(not errors, f"no page errors: {errors}")


def ask_for_source(app, nth):
    hands.click(app, f"[...document.querySelectorAll('.fb-cap')][{nth}]")
    time.sleep(0.5)
    app.browser.press_text(" ")
    app.browser.send("Input.insertText", {"text": "@"})
    time.sleep(0.7)
    hands.click(app, "document.querySelector('.fpick-list .frow-add')")
    time.sleep(1.1)


def add_source(app, title):
    hands.click(app, "document.querySelector('#panel .srcs-page:not(.leaving) [aria-label=\"Title\"]')")
    app.browser.send("Input.insertText", {"text": title})
    time.sleep(0.3)
    hands.click(app, "document.querySelector('#panel [data-save]')")
    time.sleep(1.1)
    app.js("flowPopClose(); 0")


def test_a_first_source_from_a_caption_stays_in_that_caption(app):
    opened(app, "captions.txt", HEAD + TABLES)
    ask_for_source(app, 1)
    add_source(app, "Steam")
    now = captions(saved(app))
    check(now[0] == "First" and re.fullmatch(r"Second .*@\w+.*", now[1]), f"only the second caption changes: {now}")
    no_errors(app)


def test_words_added_to_a_caption_meanwhile_stay(app):
    opened(app, "meanwhile.txt", HEAD + TABLES)
    ask_for_source(app, 1)
    hands.click(app, "[...document.querySelectorAll('.fb-cap')][1]")
    time.sleep(0.4)
    app.browser.send("Input.insertText", {"text": " and better"})
    app.browser.key("Enter")
    time.sleep(0.6)
    add_source(app, "Steam")
    now = captions(saved(app))
    check(now[0] == "First" and re.fullmatch(r"Second and better .*@\w+.*", now[1]), f"the new words stay: {now}")


def test_a_deleted_table_takes_its_open_lookup_with_it(app):
    opened(app, "gone.txt", HEAD + TABLES)
    ask_for_source(app, 1)
    app.js("(() => { let at = 0; FLOW.editor.state.doc.forEach((node, offset) => { if (String(node.attrs.src).includes('Second')) at = offset; }); FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(at, at + 1)); })(); 0")
    time.sleep(0.4)
    add_source(app, "Steam")
    check(captions(saved(app)) == ["First"], f"the other caption is left alone: {captions(app.js('S.source'))}")
    opened(app, "first.txt", HEAD + TABLES)
    ask_for_source(app, 1)
    app.js("window.__late = SRC.pending; 0")
    other = HEAD + TABLES.replace("First", "Third").replace("Second", "Fourth")
    opened(app, "second.txt", other)
    app.js("__late('nobody2020', {}); 0")
    time.sleep(0.6)
    check(saved(app) == other, "another document is never written to")
    no_errors(app)


def test_writing_in_a_table_behind_the_sources_page_stays_in_the_table(app):
    text = HEAD + ":::table\ncaption: First\nsource: Me\n---\n| A | B |\n| --- | --- |\n| 1 | 2 |\n:::\n\n# Two\n\nLast words.\n"
    opened(app, "behind.txt", text)
    edit_table(app)
    if not app.js("(() => { const open = document.querySelector('#panel .cite-open'); return Boolean(open && open.offsetParent); })()"):
        hands.click(app, "[...document.querySelectorAll('#panel button')].find((button) => button.textContent.trim() === 'More')")
        time.sleep(0.8)
    hands.click(app, "document.querySelector('#panel .cite-open')")
    time.sleep(0.6)
    hands.click(app, "document.querySelector('.fpick-list .frow-add')")
    time.sleep(1.1)
    check(app.js("srcHome()"), "the sources page is open")
    if app.js("Boolean(SHEET.root)"):
        hands.click(app, CELL.format(1, 1))
        app.browser.key("End")
        app.browser.press_text("7")
        time.sleep(0.8)
        now = saved(app)
        check(now == text.replace("| 1 | 2 |", "| 1 | 27 |"), f"only the cell changes: {now}")
        check(app.js("Boolean(S.panel && S.panel.range.kind === 'table')"), "and the table has its panel again")
    no_errors(app)


NOTES = HEAD + "Alpha one^[First note.] and more.\n\nBeta two^[Second note.] and more.\n\nGamma three $x+1$ and more.\n"


def chip_at(kind, nth):
    return f"[...document.querySelectorAll('.ProseMirror .chip.{kind}')][{nth}]"


def elsewhere(app, old, new):
    app.js(f"S.source = S.source.replace({json.dumps(old)}, {json.dumps(new)}); flowPull(true); schedule(0); 0")
    time.sleep(0.4)


def test_an_open_card_follows_its_place(app):
    opened(app, "notes.txt", NOTES)
    hands.click(app, chip_at("note", 1))
    time.sleep(0.5)
    app.browser.key("a", 2)
    app.browser.send("Input.insertText", {"text": "Changed note."})
    elsewhere(app, "Words here.", "Words here.\n\nA long line that came from another computer.\n\nAnd one more.")
    app.browser.key("Enter")
    text = saved(app)
    check("one^[First note.]" in text and "two^[Changed note.]" in text, f"the note keeps its place: {text}")
    hands.click(app, chip_at("math", 0))
    time.sleep(0.6)
    app.js("window.__pop = FLOW.pop; 0")
    elsewhere(app, "And one more.", "And one more.\n\nYet another line.")
    app.js("(() => { const field = FLOW.pop.querySelector('math-field'); if (field) { field.value = 'y+2'; field.dispatchEvent(new Event('input', { bubbles: true })); } else { const input = FLOW.pop.querySelector('.fpop-input'); input.value = 'y+2'; input.dispatchEvent(new Event('input')); } })(); 0")
    hands.click(app, "FLOW.pop.querySelector('.fpop-ok')")
    time.sleep(0.5)
    text = saved(app)
    check("three $y+2$ and more" in text and text.count("$") == 2, f"the equation keeps its place: {text}")
    app.js("(() => { let at = 0; FLOW.editor.state.doc.descendants((node, pos) => { if (node.isText && node.text.startsWith('Beta')) at = pos + 4; }); FLOW.editor.commands.setTextSelection(at); FLOW.editor.commands.focus(); flowNewChip('note'); })(); 0")
    time.sleep(0.5)
    app.browser.send("Input.insertText", {"text": "Late."})
    elsewhere(app, "Yet another line.", "Yet another line.\n\nLine four.\n\nLine five.")
    app.browser.key("Enter")
    text = saved(app)
    check("Beta^[Late.] two^[Changed note.]" in text, f"a new note lands where it was asked for: {text}")
    no_errors(app)


def test_a_slow_picture_lands_where_it_was_asked_for(app):
    opened(app, "slow.txt", HEAD + "Alpha one.\n\nBeta two.\n\nGamma three.\n")
    caret = "(() => { let at = 0; FLOW.editor.state.doc.descendants((node, pos) => { if (node.isText && node.text.startsWith('%s')) at = pos + node.nodeSize; }); FLOW.editor.commands.setTextSelection(at); FLOW.editor.commands.focus(); })(); 0"
    app.js("window.__upload = upload; window.__go = null; upload = () => new Promise((done) => { __go = done; }); 0")
    try:
        app.js(caret % "Alpha")
        app.js("flowInsertImages([new File(['x'], 'a.png', { type: 'image/png' })]); 0")
        app.js(caret % "Gamma")
        app.browser.send("Input.insertText", {"text": " More."})
        app.js("__go('a.png'); 0")
        time.sleep(1)
        text = saved(app)
        check(text.index("Alpha one.") < text.index("src: a.png") < text.index("Beta two.") and "Gamma three. More." in text, f"the picture stands under its line: {text}")
        app.js(caret % "Alpha")
        app.js("flowInsertImages([new File(['x'], 'b.png', { type: 'image/png' })]); 0")
        other = HEAD + "Nothing to see.\n"
        opened(app, "other.txt", other)
        app.js("__go('b.png'); 0")
        time.sleep(1)
        check(saved(app) == other, "a late picture never lands in another document")
    finally:
        app.js("upload = __upload; 0")
    no_errors(app)


TESTS = [value for name, value in list(globals().items()) if name.startswith("test_")]


def main():
    only = sys.argv[1:]
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    app = App()
    failed = 0
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
        app.fresh()
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
                app.js("window.__errors = []; 0")
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
