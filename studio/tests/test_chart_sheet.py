import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402
from test_table_editor import cell, click, dot, move, open_table  # noqa: E402
from test_table_menu import item  # noqa: E402

TEXT = """title: Tea, Coffee and Sleep
font: Cambria
section-breaks: no
---
# Introduction

Most people have a drink before bed. This report asks whether the choice of drink makes a difference to the night that follows.

# Method

Twelve volunteers kept a sleep diary for three weeks. Each week they changed one thing only: the last drink of the day.

# Results

The results were clear. People slept longest in the week they drank water, and shortest in the week they drank coffee.

Tea sat in the middle. Most of the group said they had expected it to be closer to coffee, but the diaries showed a smaller change than that.

# Discussion

A diary depends on memory, so the times are close rather than exact. The pattern was the same for almost everyone, and it did not depend on age.
"""

WATCH = """(() => {
  window.SEEN = { tables: 1, moved: 0 };
  const place = () => document.querySelector('.sheet.below').closest('.fb').getBoundingClientRect().top;
  const top = place();
  const until = performance.now() + 1800;
  const tick = () => {
    const sheets = [...document.querySelectorAll('#flow .sheet')];
    SEEN.tables = Math.max(SEEN.tables, sheets.length);
    if (sheets.length) SEEN.moved = Math.max(SEEN.moved, Math.abs(place() - top));
    if (performance.now() < until) requestAnimationFrame(tick);
    else SEEN.done = true;
  };
  tick();
  return 1;
})()"""

BLOCKS = """(() => {
  const list = [...document.querySelectorAll('.flow-doc > :is(p, h1, .fb), .flow-doc .ProseMirror > :is(p, h1, .fb)')].filter((e) => e.getClientRects().length);
  return list.map((e, i) => {
    const r = e.getBoundingClientRect();
    return [e.classList.contains('fb') ? 'chart' : e.tagName, e.textContent.trim().slice(0, 18), i ? r.top - list[i - 1].getBoundingClientRect().bottom : 99];
  });
})()"""


def chart(app):
    app.fresh()
    folder = app.essays / "Tea"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "Tea.txt"
    path.write_text(TEXT, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(path))})")
    app.wait("FLOW.editor && FLOW.editor.state.doc.textContent.includes('volunteers')", 20)
    app.settled(30)
    app.js("Object.keys(LEARN_TIPS).forEach((k) => delete LEARN_TIPS[k]); window.learnTip = () => {}; 0")
    app.caret_to_paragraph("The results were")
    time.sleep(0.4)
    app.browser.key("Enter")
    time.sleep(0.2)
    for char in "/chart":
        app.browser.type(char)
        time.sleep(0.06)
    time.sleep(0.6)
    app.browser.key("Enter")
    app.wait("!!document.querySelector('.sheet.below td')", 10)
    time.sleep(0.8)
    for i, word in enumerate(["Drink", "Hours", "Water", "8", "Tea", "7", "Coffee", "5"]):
        app.browser.type(word)
        if i < 7:
            app.browser.key("Tab")
        time.sleep(0.05)
    app.wait("!!document.querySelector('#flow .fb svg')", 15)
    time.sleep(2.5)


def pick(app, name):
    spot = app.js(f"(() => {{ const b = [...document.querySelectorAll('#panel button.card')].find((b) => b.textContent.trim() === {json.dumps(name)}); const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")
    app.js(WATCH)
    app.browser.click(*spot)
    app.wait("SEEN.done", 6)
    return app.js("SEEN")


def test_text_stays_below_the_open_table(app):
    chart(app)
    for kind, text, gap in app.js(BLOCKS)[1:]:
        check(gap > -1, f"{kind} '{text}' sits {-gap:.0f}px over the block above it")


def test_pushed_text_keeps_its_spacing(app):
    rows = app.js(BLOCKS)
    pairs = [row for prev, row in zip(rows, rows[1:]) if prev[0] == "H1" and row[0] == "P"]
    check(len(pairs) >= 3, f"expected headings with text under them: {rows}")
    gaps = [round(row[2]) for row in pairs]
    check(max(gaps) - min(gaps) <= 6, f"space under headings differs: {gaps}")


def test_a_new_chart_type_never_doubles_or_moves_the_table(app):
    for name in ("Bar", "Pie", "Line"):
        seen = pick(app, name)
        check(seen["tables"] == 1, f"{name}: {seen['tables']} tables were on the page at once")
        check(seen["moved"] <= 4, f"{name}: the page jumped {seen['moved']:.0f}px")
    errors = app.errors()
    check(errors == "[]", f"errors on the page: {errors}")


LISTS = """(() => ({
  x: [...document.querySelectorAll('#panel .line, #panel .setting')].filter((e) => e.textContent.startsWith('X axis')).map((e) => e.querySelector('.drop-text').textContent)[0],
  values: [...document.querySelectorAll('#panel .chips.wide .chip')].map((b) => [b.textContent, b.classList.contains('on')]),
  y: rowGet(S.panel.model, 'y'), ref: rowGet(S.panel.model, 'x'),
}))()"""
AXIS = "[...document.querySelectorAll('#panel .drop')].find((b) => b.closest('.field') && b.closest('.field').parentNode.textContent.startsWith('X axis'))"
MASSES = [["Mass", "", "Time"], ["1", "5", "2"], ["2", "7", "4"], ["3", "9", "6"]]


def press(app, find):
    spot = app.js(f"(() => {{ const e = {find}; if (!e) return null; e.scrollIntoView({{ block: 'center' }}); const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    check(spot, f"nothing to press: {find}")
    app.browser.click(*spot)
    time.sleep(1)


def value(app, name):
    press(app, f"[...document.querySelectorAll('#panel .chips.wide .chip')].find((b) => b.textContent === {json.dumps(name)})")


def column_menu(app, at, words):
    head = cell(app, 0, at)
    move(app, head["x"], head["top"] - 8)
    time.sleep(0.5)
    grip = dot(app, "col", at)
    click(app, grip["x"], grip["y"])
    time.sleep(0.7)
    item(app, words)
    app.browser.key("Escape")
    time.sleep(1)


def test_a_column_with_no_name_is_listed_by_its_letter(app):
    open_table(app, data=MASSES, kind="chart", width=1707, height=1000)
    app.wait(f"{LISTS}.values.length > 1", 10, "the values list")
    check(app.js(LISTS)["values"] == [["Column B", True], ["Time", True]], f"the values list should name the empty column: {app.js(LISTS)}")
    value(app, "Time")
    seen = app.js(LISTS)
    check(seen["values"] == [["Column B", True], ["Time", False]] and seen["y"] == "2", f"only column B should be drawn: {seen}")
    app.wait("S.lastSent === S.source && !S.dirty && document.querySelectorAll('#flow .fb svg').length", 20, "the new chart")
    column_menu(app, 1, "Insert column left")
    seen = app.js(LISTS)
    check(seen["values"] == [["Column B", False], ["Column C", True], ["Time", False]] and seen["y"] == "3", f"the choice should follow its column: {seen}")
    app.js("SHEET.grid.rows[0][2] = 'Speed'; drawSheet(); sheetCommit(100); 0")
    time.sleep(1)
    seen = app.js(LISTS)
    check(["Speed", True] in seen["values"] and ["Time", False] in seen["values"], f"a name given later should keep the choice: {seen}")
    column_menu(app, 2, "Delete column")
    seen = app.js(LISTS)
    check(seen["y"] == "" and seen["values"] == [["Column B", True], ["Time", True]], f"a deleted column should leave the list: {seen}")
    errors = app.errors()
    check(errors == "[]", f"errors on the page: {errors}")


def test_the_x_axis_can_be_a_column_with_no_name(app):
    open_table(app, data=MASSES, kind="chart", width=1707, height=1000)
    app.wait(f"!!{AXIS}", 10, "the X axis list")
    press(app, "document.querySelector('#panel .rows-more .more-head:not(.open)')")
    press(app, AXIS)
    names = app.js("[...document.querySelectorAll('.menu:not(.leaving) .menu-label')].map((e) => e.textContent)")
    check(names == ["First column", "Mass", "Column B", "Time"], f"the X axis list should hold every column: {names}")
    item(app, "Column B")
    seen = app.js(LISTS)
    check(seen["ref"] == "2" and [name for name, on in seen["values"]] == ["Mass", "Time"], f"column B should be the axis: {seen}")
    check(app.js(f"{AXIS}.textContent") == "Column B", "the X axis line should say Column B")


def test_a_linked_file_lists_a_column_with_no_name(app):
    app.fresh()
    assets = app.folder / "assets"
    assets.mkdir(exist_ok=True)
    (assets / "masses.csv").write_text(",Mass,Time\n1,5,2\n2,7,4\n3,9,6\n", encoding="utf-8")
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertBlocks([':::chart', 'type: line', 'src: assets/masses.csv', ':::'], 'chart'); 0")
    app.wait(f"{LISTS}.values.length", 15, "the values list")
    check([name for name, on in app.js(LISTS)["values"]] == ["Mass", "Time"], f"the first column is the axis, so two values are left: {app.js(LISTS)}")
    app.js("rowSet(S.panel.model, 'x', 'Mass'); renderPanel(); 0")
    app.wait(f"{LISTS}.values.length && {LISTS}.values[0][0] !== 'Mass'", 10, "the new values list")
    check([name for name, on in app.js(LISTS)["values"]] == ["Column A", "Time"], f"the empty name should be listed by its letter: {app.js(LISTS)}")


TESTS = [test_text_stays_below_the_open_table, test_pushed_text_keeps_its_spacing, test_a_new_chart_type_never_doubles_or_moves_the_table, test_a_column_with_no_name_is_listed_by_its_letter, test_the_x_axis_can_be_a_column_with_no_name, test_a_linked_file_lists_a_column_with_no_name]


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
