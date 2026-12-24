import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from e2e import App  # noqa: E402
from lib import docx_export  # noqa: E402
from lib.parse import compile_text  # noqa: E402
from test_table_editor import BLOCK, KEYS, cell, check, click, grid, key, no_errors, open_table, settle, touch, undo  # noqa: E402

KEYS.update({"Backspace": 8, "Delete": 46, "Home": 36, "End": 35})
DATA = [["Order", "Ratio", "Notes"], ["one", "2", "Fast"], ["two", "3", "Slow"], ["three", "4", "Plain"]]
CHIPS = "[...SHEET.active.querySelectorAll('.chip.math')].map((node) => [node.dataset.src, Boolean(node.querySelector('.katex'))])"
DOLLAR = chr(92) + "$"


def write(app, text):
    for char in text:
        code = 32 if char == " " else ord(char.upper()) if char.isalnum() else 0
        base = {"key": char, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char))
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        time.sleep(0.03)
    time.sleep(0.4)


def into(app, r, c):
    spot = cell(app, r, c)
    click(app, spot["x"], spot["y"])
    time.sleep(0.3)
    app.js(f"caretPlace(cellAt({r}, {c}), null); 0")


def press(app, words, where="#fbar", finger=False):
    spot = app.js(
        f"(() => {{ const e = [...document.querySelectorAll({json.dumps(where + ' button')})].find((b) => b.getClientRects().length && !b.classList.contains('folded') && ((b.title || '') + (b.getAttribute('aria-label') || '') + b.textContent).includes({json.dumps(words)})); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"
    )
    check(spot, f"{where} should show {words}")
    (touch if finger else click)(app, *spot)
    time.sleep(0.7)


def box_ready(app):
    app.wait("FLOW.pop && FLOW.pop.querySelector('math-field') && FLOW.pop.contains(document.activeElement)", 20, "the equation box")
    time.sleep(0.3)


def on_chip(app, r, c, nth=0, finger=False):
    spot = app.js(f"(() => {{ const e = cellAt({r}, {c}).querySelectorAll('.chip.math')[{nth}].getBoundingClientRect(); return [e.left + e.width / 2, e.top + e.height / 2]; }})()")
    (touch if finger else click)(app, *spot)


def test_the_bin_sits_in_the_middle_of_its_button(app):
    open_table(app, DATA)
    into(app, 2, 2)
    write(app, " $k^2$")
    app.js("sheetMath(SHEET.active.querySelector('.chip.math')); 0")
    box_ready(app)
    app.wait("Boolean(FLOW.pop.querySelector('.fpop-bin svg'))", 10, "the bin")
    time.sleep(0.6)
    off = app.js("(() => { const b = FLOW.pop.querySelector('.fpop-bin'); const r = b.getBoundingClientRect(); const s = b.querySelector('svg').getBoundingClientRect(); return [(s.left + s.right - r.left - r.right) / 2, (s.top + s.bottom - r.top - r.bottom) / 2]; })()")
    check(max(map(abs, off)) < 1, f"the bin is {off} away from the middle of its button")


def test_the_table_bar_stays_on_a_phone_screen(app):
    for data in (None, [["A", "B"], ["1", "2"]]):
        open_table(app, *([data] if data else []), width=390, height=844, scale=2, touch=True)
        spot = cell(app, 1, 1)
        touch(app, spot["x"], spot["y"])
        time.sleep(1)
        seen = app.js("(() => { const p = document.getElementById('scroll'); const l = p.getBoundingClientRect().left; const b = document.querySelector('.sheet-bar').getBoundingClientRect(); return [b.left - l, l + p.clientWidth - b.right]; })()")
        check(min(seen) >= 4, f"the bar leaves {seen} beside it")


def test_dollars_typed_in_a_cell_become_an_equation(app):
    open_table(app, DATA)
    into(app, 1, 2)
    write(app, " $k$")
    check(app.js(CHIPS) == [["$k$", True]], f"the closing dollar should draw the equation: {app.js('SHEET.active.innerHTML')}")
    check(grid(app)[1][2] == "Fast $k$", f"the cell should hold a real equation: {grid(app)[1]}")
    undo(app)
    check(grid(app)[1][2] == f"Fast {DOLLAR}k{DOLLAR}" and app.js("SHEET.active.textContent") == "Fast $k$", f"one undo should bring the typed text back: {grid(app)[1]}")
    key(app, "y", 2)
    time.sleep(0.5)
    check(grid(app)[1][2] == "Fast $k$", f"redo should draw it again: {grid(app)[1]}")
    write(app, " and $x^2$ ok")
    check(grid(app)[1][2] == "Fast $k$ and $x^2$ ok", f"words and equations should share a cell: {grid(app)[1]}")
    into(app, 2, 2)
    write(app, " $5 and $10")
    check(grid(app)[2][2] == f"Slow {DOLLAR}5 and {DOLLAR}10" and app.js(CHIPS) == [], f"money should stay money: {grid(app)[2]}")
    into(app, 0, 1)
    write(app, " $|x|$")
    check(grid(app)[0][1] == "Ratio $" + chr(92) + "|x" + chr(92) + "|$", f"a header cell should take an equation with bars: {grid(app)[0]}")
    settle(app)
    kept = app.js(BLOCK)
    app.js("openSheet(S.panel.range); 0")
    time.sleep(0.5)
    check(app.js("[...SHEET.root.querySelectorAll('.chip.math')].map((node) => node.dataset.src)") == ["$|x|$", "$k$", "$x^2$"], "the equations should be there after opening the table again")
    app.js("readSheet(); sheetSave(); 0")
    settle(app)
    check(app.js(BLOCK) == kept, f"opening the table should not change it: {app.js(BLOCK)}")
    no_errors(app)


def test_the_equation_box_works_in_a_cell(app):
    open_table(app, DATA)
    into(app, 3, 2)
    steps = app.js("SHEET.undo.length")
    key(app, "m", 2)
    box_ready(app)
    write(app, "a/b")
    key(app, "Enter")
    time.sleep(0.6)
    check(app.js(CHIPS) == [["$\\frac{a}{b}$", True]] and grid(app)[3][2] == "Plain$\\frac{a}{b}$", f"Ctrl+M should put the equation at the caret: {grid(app)[3]}")
    check(app.js("document.activeElement === SHEET.active && caretOffset(SHEET.active)") == 6, "the caret should stand behind the equation")
    check(app.js("SHEET.undo.length") == steps + 1, "an equation should be one undo step")
    write(app, " z")
    check(grid(app)[3][2].endswith("$ z"), f"writing should go on behind it: {grid(app)[3]}")
    places = []
    for name in ("ArrowLeft", "ArrowLeft", "ArrowLeft", "ArrowRight"):
        key(app, name)
        time.sleep(0.15)
        places.append(app.js("caretOffset(SHEET.active)"))
    check(places == [7, 6, 5, 6], f"arrow keys should pass over the equation in one step: {places}")
    key(app, "Backspace")
    time.sleep(0.4)
    check(grid(app)[3][2] == "Plain z", f"Backspace should take the equation as one piece: {grid(app)[3]}")
    undo(app)
    check(grid(app)[3][2] == "Plain$\\frac{a}{b}$ z", f"one undo should bring it back: {grid(app)[3]}")
    on_chip(app, 3, 2)
    box_ready(app)
    app.js("(() => { const field = FLOW.pop.querySelector('math-field'); field.executeCommand('selectAll'); })(); 0")
    write(app, "c")
    key(app, "Enter")
    time.sleep(0.6)
    check(grid(app)[3][2] == "Plain$c$ z", f"a click should open the equation to change it: {grid(app)[3]}")
    on_chip(app, 3, 2)
    box_ready(app)
    key(app, "Escape")
    time.sleep(0.4)
    check(app.js("document.activeElement === SHEET.active") and grid(app)[3][2] == "Plain$c$ z", "Escape should go back to the cell")
    into(app, 0, 2)
    press(app, "Equation", ".sheet-bar")
    box_ready(app)
    write(app, "y")
    into(app, 3, 0)
    time.sleep(0.5)
    check(grid(app)[0][2] == "Notes$y$" and app.js("SHEET.active.dataset.r") == "3", f"clicking another cell should keep the equation: {grid(app)[0]}")
    app.js("pickLine('row', 0, 0); restyle({ flag: 'bold' }); restyle({ key: 'fill', value: '#ffd6d6' }); 0")
    time.sleep(0.4)
    check(grid(app)[0][2] == "[Notes$y$]{bold fill=#ffd6d6}" and app.js("cellAt(0, 2).querySelectorAll('.chip .katex').length") == 1, f"bold and colour should go around an equation: {grid(app)[0]}")
    no_errors(app)


def test_the_writing_toolbar_works_in_a_cell(app):
    open_table(app, DATA)
    whole = lambda: app.js(BLOCK).count("\n") >= 6 and app.js("Boolean(SHEET.root)")
    into(app, 1, 0)
    press(app, "Equation")
    box_ready(app)
    write(app, "n")
    key(app, "Enter")
    time.sleep(0.6)
    check(whole() and grid(app)[1][0] == "one$n$", f"the equation button of the page should write in the cell: {app.js(BLOCK)}")
    into(app, 2, 0)
    press(app, "Bold")
    write(app, "x")
    check(whole() and grid(app)[2][0] in ("[twox]{bold}", "[two]{bold}x"), f"Bold should act on the cell, then typing goes on: {app.js(BLOCK)}")
    check(app.js("document.querySelector('#fbar').classList.contains('in-cell')"), "the page toolbar should know it is in a cell")
    into(app, 3, 0)
    app.js("floatbarSet('color', '#b3261e'); 0")
    time.sleep(0.4)
    check(whole() and grid(app)[3][0] == "[three]{color=#b3261e}", f"a colour should reach the cell: {grid(app)[3]}")
    into(app, 1, 1)
    app.js("flowRunAction(FLOW_ACTIONS.find((item) => item.id === 'date')); 0")
    time.sleep(0.6)
    app.js("(() => { const row = FLOW.pop.querySelector('.frow'); row.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, button: 0 })); })(); 0")
    time.sleep(0.5)
    check(whole() and grid(app)[1][1].startswith("2") and len(grid(app)[1][1]) > 6, f"today's date should go into the cell: {app.js(BLOCK)}")
    into(app, 2, 1)
    app.js("flowRunAction(FLOW_ACTIONS.find((item) => item.id === 'footnote')); 0")
    time.sleep(0.5)
    check(whole() and grid(app)[2][1] == "3", f"a footnote should not touch the table: {app.js(BLOCK)}")
    settle(app)
    app.js("(() => { deselect(); let at = 0; FLOW.editor.state.doc.forEach((node, offset) => { if (node.attrs.kind === 'table') at = offset; }); FLOW.editor.chain().setNodeSelection(at).focus().run(); closeSheet(); FLOW.editor.commands.focus(); flowPutChip(at, at + 1, 'math', '$q$', 'q'); })(); 0")
    settle(app)
    check(":::table" in app.js("S.source") and "$q$" in app.js("S.source"), "an equation put on a selected block should go beside it")
    no_errors(app)


def test_links_and_sources_go_into_cells(app):
    open_table(app, DATA)
    into(app, 1, 2)
    app.js("(() => { const text = SHEET.active.firstChild; getSelection().setBaseAndExtent(text, 0, text, 4); })(); 0")
    key(app, "k", 2)
    app.wait("FLOW.pop && FLOW.pop.querySelector('.fpop-input') === document.activeElement", 10, "the link box")
    app.browser.type("example.com")
    key(app, "Enter")
    time.sleep(0.6)
    check(grid(app)[1][2] == "[Fast](https://example.com)", f"Ctrl+K should link the picked words: {grid(app)[1]}")
    spot = app.js("(() => { const r = cellAt(1, 2).querySelector('.rlink').getBoundingClientRect(); return [r.left + 8, r.top + r.height / 2]; })()")
    click(app, *spot)
    time.sleep(0.5)
    rows = app.js("[...FLOW.pop.querySelectorAll('.frow')].map((row) => row.textContent.trim())")
    check(rows[1:] == ["Edit link", "Remove link"], f"a click on the link should offer the same menu as in a sentence: {rows}")
    app.js("[...FLOW.pop.querySelectorAll('.frow')][2].dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, button: 0 })); 0")
    time.sleep(0.5)
    check(grid(app)[1][2] == "Fast", f"Remove link should keep the words: {grid(app)[1]}")
    into(app, 2, 2)
    app.js("flowPutCite(0, 0, 'ashton1948'); 0")
    time.sleep(0.4)
    check(grid(app)[2][2].startswith("Slow [@ashton1948") and app.js("SHEET.active.querySelectorAll('.chip.cite').length") == 1, f"a source should go into the cell: {grid(app)[2]}")
    settle(app)
    check(app.js(BLOCK).count("\n") >= 6, "the table should be whole")
    no_errors(app)


MOVE = """(() => {
  const data = new DataTransfer();
  const from = document.activeElement;
  from.dispatchEvent(new ClipboardEvent('%s', { clipboardData: data, bubbles: true, cancelable: true }));
  window.__clip = data;
  return [data.getData('text/plain'), [...data.types]];
})()"""
PASTE = "document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: window.__clip, bubbles: true, cancelable: true })); 0"


def test_copied_cells_keep_their_equations(app):
    rows = [["Order", "Ratio", "Notes"], ["$x^2$", "2", "[Fast]{bold}"], ["see $y$ now", "3", "Slow"], ["three", "4", "Plain"]]
    open_table(app, rows)
    into(app, 1, 0)
    app.js("pickRect([1, 0], [2, 2]); 0")
    text, kinds = app.js(MOVE % "copy")
    check(text == "x^2\t2\tFast\nsee y now\t3\tSlow", f"picked cells should copy as a grid: {text!r}")
    check("text/html" in kinds, "a copy for other apps should be there")
    into(app, 3, 1)
    app.js(PASTE)
    time.sleep(0.6)
    now = grid(app)
    check(now[3][1:] == ["$x^2$", "2", "[Fast]{bold}"] and now[4][1:] == ["see $y$ now", "3", "Slow"], f"pasted cells should be the same cells: {now}")
    undo(app)
    check(grid(app) == rows, f"one undo should take the paste back: {grid(app)}")
    into(app, 2, 0)
    app.js("getSelection().selectAllChildren(SHEET.active); 0")
    text, kinds = app.js(MOVE % "cut")
    time.sleep(0.3)
    check(text == "see y now" and grid(app)[2][0] == "", f"cut should take words and equation: {text!r} {grid(app)[2]}")
    into(app, 3, 2)
    app.js(PASTE)
    time.sleep(0.4)
    check(grid(app)[3][2] == "Plainsee $y$ now", f"the equation should come along: {grid(app)[3]}")
    app.js("pickRect([1, 0], [2, 1]); 0")
    app.js(MOVE % "copy")
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    app.js("FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', { clipboardData: window.__clip, bubbles: true, cancelable: true })); 0")
    settle(app)
    check("| $x^2$ | 2 |" in app.js("S.source"), "cells pasted on the page should become a table with its equations")
    no_errors(app)


def test_chart_data_stays_plain(app):
    open_table(app, [["Drink", "Cups"], ["Tea", "2"], ["Water", "8"]], kind="chart")
    into(app, 1, 0)
    write(app, " $k$")
    check(grid(app)[1][0] == f"Tea {DOLLAR}k{DOLLAR}" and app.js("SHEET.active.querySelectorAll('.chip').length") == 0, f"chart data should stay text: {grid(app)[1]}")
    key(app, "m", 2)
    time.sleep(0.5)
    check(not app.js("Boolean(FLOW.pop)"), "chart data should not open the equation box")
    no_errors(app)


def test_a_number_right_after_an_equation(app):
    open_table(app, DATA)
    into(app, 1, 2)
    write(app, " $k$5")
    check(app.js(CHIPS) == [["$k$", True]] and app.js("SHEET.active.lastChild.nodeValue") == "5", "the number should stand behind the equation")
    settle(app)
    app.js("closeSheet(); 0")
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const { from } = FLOW.editor.state.selection; flowPutChip(from, from, 'math', '$q$', 'q'); })(); 0")
    write(app, "7")
    settle(app)
    path = app.js("S.path")
    app.js(f"openPath({json.dumps(path)}); 0")
    time.sleep(2)
    app.wait("Boolean(FLOW.editor && FLOW.editor.view.dom.querySelector('.chip.math'))", 20, "the essay open again")
    shown = app.js("[...FLOW.editor.view.dom.querySelectorAll('.chip.math')].filter((node) => node.dataset.src === '$q$').map((node) => node.nextSibling && node.nextSibling.nodeValue[0])")
    check(shown == ["7"], f"the equation in the sentence should still be one after opening again: {shown}")
    held = app.js("(() => { const row = S.source.split('\\n').find((line) => line.startsWith('| one |')); const box = document.createElement('div'); box.append(inlineNodes(row)); return [box.querySelectorAll('.chip.math').length, box.textContent.includes('5')]; })()")
    check(held == [1, True], f"the equation in the cell should still be one: {held}")
    no_errors(app)


def test_equations_in_cells_print_and_export():
    text = "title: T\nsection-breaks: no\n---\n# One\n\nText here.\n\n:::table\n| $E_n$ | [Bold $a$]{bold} | [$[0,1)$ part]{fill=#ffd6d6} |\n| --- | --- | --- |\n| so $\\frac{a}{b}$ and $c$ | << | $\\|x\\|$ |\n| \\$5 and \\$10 | $x$ | three $d$\\5 |\n:::\n"
    folder = Path(tempfile.mkdtemp())
    path = folder / "T.txt"
    path.write_text(text, encoding="utf-8")
    body = compile_text(path)[2]
    table = body[body.index("<table") : body.index("</table>")]
    check("&#36;5 and &#36;10" in table and "[" not in table.replace("[0,1)", "").replace("[0, 1)", ""), f"money should print as money, styles as styles: {table}")
    check("d$5<" in table, f"a number right after an equation should print without a mark: {table}")
    docx_export.export(path, folder / "T.docx")
    xml = zipfile.ZipFile(folder / "T.docx").read("word/document.xml").decode("utf-8")
    table = xml[xml.rindex("<w:tbl>") :]
    check(table.count("<m:oMath>") + table.count("<m:oMath ") == 8, f"Word should get eight real equations: {table.count('<m:oMath')}")


def test_equations_in_cells_on_a_phone(app):
    open_table(app, DATA, width=390, height=844, scale=2, touch=True)
    spot = cell(app, 1, 2)
    touch(app, spot["x"], spot["y"])
    time.sleep(0.6)
    app.js("caretPlace(cellAt(1, 2), null); 0")
    press(app, "Equation", ".sheet-bar", True)
    box_ready(app)
    seen = app.js("(() => { const at = cellAt(1, 2).getBoundingClientRect(); return [at.top, at.bottom, FLOW.pop.getBoundingClientRect().top]; })()")
    check(seen[0] > 40 and seen[1] < seen[2], f"the cell should stay in sight above the box: {seen}")
    write(app, "k")
    key(app, "Enter")
    time.sleep(0.6)
    check(grid(app)[1][2] == "Fast$k$", f"the phone should put an equation in the cell: {grid(app)[1]}")
    on_chip(app, 1, 2, finger=True)
    box_ready(app)
    seen = app.js("(() => { const r = FLOW.pop.getBoundingClientRect(); return [r.left, r.right, innerWidth]; })()")
    check(seen[0] >= -1 and seen[1] <= seen[2] + 1, f"the box should fit the phone: {seen}")
    key(app, "Escape")
    no_errors(app)


ENGINE = [test_equations_in_cells_print_and_export]


def test_an_open_equation_is_kept_when_leaving(app):
    open_table(app, DATA)
    into(app, 2, 2)
    press(app, "Equation", ".sheet-bar")
    box_ready(app)
    write(app, "x+1")
    path = app.essay.with_name("Next.txt")
    path.write_text("title: Next\n---\n\nTiny.\n", encoding="utf-8")
    app.js("openPath(" + json.dumps(str(path)) + "); 0")
    app.wait("FLOW.loadedPath === S.path && FLOW.editor.state.doc.textContent.includes('Tiny.')", 20, "the next document")
    check("Slow$x+1$" in app.essay.read_text(encoding="utf-8").replace(" ", ""), "an equation in the open box should be saved on leaving")
    check(app.js("!FLOW.pop && !document.querySelector('.fmenu.finput:not(.leaving)')"), "and the box should not follow into the next document")
    no_errors(app)


TESTS = [
    test_the_bin_sits_in_the_middle_of_its_button,
    test_dollars_typed_in_a_cell_become_an_equation,
    test_the_equation_box_works_in_a_cell,
    test_the_writing_toolbar_works_in_a_cell,
    test_links_and_sources_go_into_cells,
    test_copied_cells_keep_their_equations,
    test_a_number_right_after_an_equation,
    test_chart_data_stays_plain,
    test_equations_in_cells_on_a_phone,
    test_the_table_bar_stays_on_a_phone_screen,
    test_an_open_equation_is_kept_when_leaving,
]


def main():
    only = sys.argv[1:]
    chosen = [test for test in [*ENGINE, *TESTS] if not only or any(word in test.__name__ for word in only)]
    app = None
    failed = 0
    try:
        for test in chosen:
            started = time.time()
            try:
                if test in ENGINE:
                    test()
                else:
                    app = app or App()
                    test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
