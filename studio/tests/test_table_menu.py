import base64
import io
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from e2e import App  # noqa: E402
from lib import cdp, docx_export  # noqa: E402
from lib.parse import compile_text  # noqa: E402
from test_table_editor import BLOCK, DATA, cell, check, click, dot, grid, key, mouse, move, no_errors, open_table, settle, size, touch  # noqa: E402

MENU = """(() => {
  const node = document.querySelector('.menu:not(.leaving)');
  if (!node) return null;
  if (!node.dataset.seen) node.dataset.seen = String(Math.random());
  const box = node.getBoundingClientRect();
  const list = node.querySelector('.menu-list').getBoundingClientRect();
  const rows = [...node.querySelectorAll('.list-row')];
  const last = rows[rows.length - 1].getBoundingClientRect();
  return {
    seen: node.dataset.seen, box: [box.left, box.top, box.width, box.height].map(Math.round), inside: last.bottom <= list.bottom + 1 && box.bottom <= innerHeight + 1 && box.top >= -1,
    faded: node.querySelector('.menu-list').classList.contains('feel-edge') || getComputedStyle(node.querySelector('.menu-list')).maskImage !== 'none',
    rows: rows.map((row) => row.querySelector('.menu-label').textContent), off: rows.filter((row) => row.disabled).map((row) => row.querySelector('.menu-label').textContent),
    active: SHEET.active && [Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c)], undo: SHEET.undo.length,
  };
})()"""
BLANK = [["", "", "", ""], ["", "", "", ""], ["", "", "", ""], ["", "", "", ""]]
STEPS = [
    ("Insert row below", 1, 0),
    ("Insert row below", 1, 0),
    ("Insert column right", 0, 1),
    ("Insert column left", 0, 1),
    ("Delete column", 0, -1),
    ("Delete row", -1, 0),
    ("Insert row above", 1, 0),
]


def item(app, label, finger=False):
    spot = app.js(f"(() => {{ const e = [...document.querySelectorAll('.menu:not(.leaving) .list-row')].find((b) => b.textContent.includes({json.dumps(label)})); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left + 30, r.top + r.height / 2]; }})()")
    check(spot, f"the open menu should hold {label}: {app.js(MENU)}")
    (touch if finger else click)(app, *spot)
    time.sleep(0.7)


def tool(app, words, finger=False):
    find = "[...document.querySelectorAll('.sheet-bar button')].find((b) => !b.classList.contains('folded') && b.getClientRects().length && (b.textContent.includes(%s) || (b.getAttribute('aria-label') || '').includes(%s)))" % (json.dumps(words), json.dumps(words))
    spot = app.js(f"(() => {{ const e = {find}; if (!e) return null; const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    if spot:
        (touch if finger else click)(app, *spot)
        time.sleep(0.8)
    return bool(spot)


def grid_menu(app, finger=False):
    if tool(app, "Rows and columns", finger):
        return
    check(tool(app, "More", finger), "the table bar should offer More")
    item(app, "Rows and columns", finger)


def right_click(app, x, y):
    move(app, x, y)
    mouse(app, "mousePressed", x, y, "right", 2, 1)
    mouse(app, "mouseReleased", x, y, "right", 0, 1)
    time.sleep(0.8)


def press_many(app, steps, label, finger=False):
    first = app.js(MENU)
    check(first, f"{label}: the menu should open")
    undo = app.js("SHEET.undo.length")
    for number, (words, down, across) in enumerate(steps):
        before = grid(app)
        item(app, words, finger)
        now = app.js(MENU)
        check(now, f"{label}: the menu should stay open after press {number + 1}, {words}")
        check(now["seen"] == first["seen"] and now["box"] == first["box"], f"{label}: the menu should not move or open again after {words}: {first['box']} {now['box']}")
        after = grid(app)
        check((len(after) - len(before), len(after[0]) - len(before[0])) == (down, across), f"{label}: {words} should do its job: {len(before)}x{len(before[0])} to {len(after)}x{len(after[0])}")
        check(app.js("SHEET.undo.length") == undo + number + 1, f"{label}: every press should be one undo step")
    return first, app.js(MENU)


def pixels(app):
    data = app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]
    return Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")


def test_the_rows_and_columns_menu_stays_open(app):
    open_table(app, width=1707, height=1000, scale=1.5)
    spot = cell(app, 2, 1)
    click(app, spot["x"], spot["y"])
    time.sleep(0.4)
    grid_menu(app)
    first, last = press_many(app, STEPS, "table bar")
    check("Delete row 3" in first["rows"] and "Delete column B" in first["rows"], f"the labels should name the line: {first['rows']}")
    row, column = last["active"]
    check(f"Delete row {row + 1}" in last["rows"] and f"Delete column {'ABCDEFG'[column]}" in last["rows"], f"the labels should follow the selected cell {last['active']}: {last['rows']}")
    while len(grid(app)) > 2:
        item(app, "Delete row")
    ended = app.js(MENU)
    check(any(label.startswith("Delete row") for label in ended["off"]), f"the last row under the header should grey the line in the open menu: {ended['off']}")
    key(app, "Escape")
    time.sleep(0.4)
    check(app.js(MENU) is None and app.js("!!SHEET.root"), "Escape should close the menu and keep the table open")
    grid_menu(app)
    beside = cell(app, 0, 0)
    click(app, beside["x"], beside["y"])
    time.sleep(0.4)
    check(app.js(MENU) is None, "a click outside should close the menu")
    grid_menu(app)
    app.js("closeSheet(); 0")
    time.sleep(0.4)
    check(app.js("document.querySelector('.menu:not(.leaving)') === null"), "the menu should go when the table goes")
    no_errors(app)


def test_the_line_and_cell_menus_stay_open(app):
    open_table(app, width=1707, height=1000, scale=1.5)
    first = cell(app, 2, 0)
    move(app, first["left"] - 10, first["y"])
    time.sleep(0.5)
    grip = dot(app, "row", 2)
    click(app, grip["x"], grip["y"])
    time.sleep(0.7)
    press_many(app, [("Insert row below", 1, 0), ("Insert row above", 1, 0), ("Delete row", -1, 0), ("Delete row", -1, 0)], "row handle")
    key(app, "Escape")
    time.sleep(0.4)
    top = cell(app, 0, 2)
    move(app, top["x"], top["top"] - 8)
    time.sleep(0.5)
    grip = dot(app, "col", 2)
    click(app, grip["x"], grip["y"])
    time.sleep(0.7)
    press_many(app, [("Insert column right", 0, 1), ("Insert column left", 0, 1), ("Delete column", 0, -1), ("Delete column", 0, -1)], "column handle")
    key(app, "Escape")
    time.sleep(0.4)
    check(grid(app) == DATA, f"the same lines should be left: {grid(app)}")
    spot = cell(app, 1, 1)
    right_click(app, spot["x"], spot["y"])
    press_many(app, STEPS, "cell")
    key(app, "ArrowDown")
    time.sleep(0.2)
    lit = app.js("document.querySelector('.menu:not(.leaving) .list-row.active .menu-label').textContent")
    before = len(grid(app))
    key(app, "Enter")
    time.sleep(0.5)
    key(app, "Enter")
    time.sleep(0.5)
    check(lit == "Insert row below" and len(grid(app)) == before + 2 and app.js(MENU), f"the keyboard should press the lit line many times: {lit}, {before} to {len(grid(app))}")
    no_errors(app)


def test_the_chart_menus_stay_open(app):
    open_table(app, data=[["Drink", "Hours"], ["Water", "8"], ["Tea", "7"], ["Coffee", "5"]], kind="chart", width=1707, height=1000, scale=1.5)
    spot = cell(app, 1, 1)
    click(app, spot["x"], spot["y"])
    time.sleep(0.4)
    tool(app, "Insert")
    press_many(app, [("Insert row below", 1, 0), ("Insert column right", 0, 1), ("Insert column right", 0, 1)], "chart insert")
    check(grid(app)[0] == ["Drink", "Hours", "", ""], f"new chart columns should be empty: {grid(app)[0]}")
    key(app, "Escape")
    time.sleep(0.4)
    tool(app, "Delete")
    press_many(app, [("Delete column", 0, -1), ("Delete column", 0, -1), ("Delete row", -1, 0)], "chart delete")
    no_errors(app)


def test_the_menus_stay_open_on_a_phone(app):
    open_table(app, width=390, height=844, scale=2, touch=True)
    spot = cell(app, 1, 1)
    touch(app, spot["x"], spot["y"])
    time.sleep(0.8)
    grid_menu(app, finger=True)
    for words in ("Insert row below", "Insert row below", "Insert column right"):
        press_many(app, [(words, 1, 0) if "row" in words else (words, 0, 1)], "phone", finger=True)
        time.sleep(0.5)
        seen = app.js("(() => { const cell = SHEET.active.getBoundingClientRect(); const menu = document.querySelector('.menu:not(.leaving)').getBoundingClientRect(); return [cell.bottom, menu.top]; })()")
        check(seen[0] <= seen[1], f"the new cell should stay in view above the menu: {seen}")
    size(app, 1280, 760, 1)
    no_errors(app)


def test_every_line_of_a_menu_that_fits_can_be_read(app):
    for view in ({"width": 1707, "height": 1000, "scale": 1.5}, {"width": 1280, "height": 720, "scale": 1}, {"width": 1100, "height": 560, "scale": 1}):
        open_table(app, **view)
        for at in ("center", "start", "end"):
            app.js(f"SHEET.root.scrollIntoView({{ block: '{at}' }}); 0")
            time.sleep(0.5)
            grid_menu(app)
            time.sleep(0.5)
            menu = app.js(MENU)
            check(menu["inside"] and not menu["faded"], f"{view} {at}: every line should be readable: {menu}")
            key(app, "Escape")
            time.sleep(0.3)
            check(app.js("!!SHEET.root"), "the table should stay open")


def test_the_delete_lines_show_what_goes(app):
    open_table(app, width=1707, height=1000, scale=1.5)
    spot = cell(app, 1, 1)
    right_click(app, spot["x"], spot["y"])
    menu = app.js(MENU)
    check("Delete row 2" in menu["rows"] and "Delete column B" in menu["rows"], f"the delete lines should hold the line name only: {menu['rows']}")
    for label, selector in (("Delete row", '[data-r="1"]'), ("Delete column", '[data-c="1"]')):
        row = app.js(f"(() => {{ const e = [...document.querySelectorAll('.menu .list-row')].find((b) => b.textContent.includes({json.dumps(label)})); const r = e.getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]; }})()")
        move(app, *row)
        time.sleep(0.5)
        shown = app.js(
            f"""(() => {{
          const el = SHEET.preview.getBoundingClientRect();
          const cells = [...document.querySelectorAll('.sheet-scroll > .sheet-table td{selector}')].map((td) => td.getBoundingClientRect());
          const box = [Math.min(...cells.map((r) => r.left)), Math.min(...cells.map((r) => r.top)), Math.max(...cells.map((r) => r.right)), Math.max(...cells.map((r) => r.bottom))];
          return {{ on: SHEET.preview.classList.contains('on') && SHEET.preview.classList.contains('gone'), off: Math.max(...[el.left, el.top, el.right, el.bottom].map((v, i) => Math.abs(v - box[i]))) }};
        }})()"""
        )
        check(shown["on"] and shown["off"] < 2, f"{label} should mark the line that goes: {shown}")
    no_errors(app)


@contextmanager
def drawn_like_a_window(app, scale):
    plain = cdp.browser_flags
    cdp.browser_flags = lambda: ["--headless", f"--force-device-scale-factor={scale}", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"]
    try:
        app.launch()
        yield
    finally:
        cdp.browser_flags = plain
        app.launch()


def test_the_row_and_column_bands_are_painted_on_the_cells(app):
    for scale, zooms in ((1.5, (1.0, 1.25, 1.66)), (1.25, (1.0, 1.4))):
        with drawn_like_a_window(app, scale):
            bands_on_the_cells(app, scale, zooms)


def bands_on_the_cells(app, scale, zooms):
    open_table(app, data=BLANK, width=1707, height=1000, scale=0)
    for zoom in zooms:
        app.js(f"setZoom({zoom}); 0")
        time.sleep(1.3)
        app.js("SHEET.root.scrollIntoView({ block: 'center' }); 0")
        time.sleep(0.5)
        spot = cell(app, 2, 1)
        click(app, spot["x"], spot["y"])
        time.sleep(0.9)
        move(app, 5, 500)
        time.sleep(0.3)
        view = pixels(app)
        tint = lambda x, y: min(view.getpixel((round(x * scale), round(y * scale)))) < 252
        up = cell(app, 1, 1)
        side = cell(app, 2, 3)
        near = cell(app, 2, 0)
        marks = {
            "column left edge": tint(up["left"] + 3, up["y"]),
            "column right edge": tint(up["right"] - 3, up["y"]),
            "column top": tint(up["x"], up["top"] + 3),
            "column bottom": tint(up["x"], up["bottom"] - 3),
            "row right end": tint(side["right"] - 3, side["y"]),
            "row top": tint(side["x"], side["top"] + 3),
            "row bottom": tint(side["x"], side["bottom"] - 3),
            "row left end": tint(near["left"] + 3, near["y"]),
            "nothing left of the column": not tint(up["left"] - 4, up["y"]),
            "nothing right of the column": not tint(up["right"] + 4, up["y"]),
            "nothing above the row": not tint(side["x"], side["top"] - 4),
            "nothing under the row": not tint(side["x"], side["bottom"] + 4),
        }
        wrong = [name for name, fine in marks.items() if not fine]
        check(not wrong, f"at zoom {zoom} and {scale} pixels the bands should be painted on the cells: {wrong}")


def test_new_rows_and_columns_are_empty(app):
    open_table(app)
    spot = cell(app, 1, 3)
    click(app, spot["x"], spot["y"])
    time.sleep(0.3)
    app.js("changeShape('colRight'); changeShape('rowBelow'); 0")
    check(grid(app)[0] == [*DATA[0], ""] and grid(app)[2] == [""] * 5, f"new lines should be empty: {grid(app)}")
    spot = cell(app, 1, 4)
    click(app, spot["x"], spot["y"])
    time.sleep(0.3)
    app.js("pasteGrid(SHEET.active, 'a\\tb\\nc\\td'); 0")
    time.sleep(0.4)
    check(grid(app)[0] == [*DATA[0], "", ""] and grid(app)[1][4:] == ["a", "b"], f"pasted columns should not invent names: {grid(app)}")
    settle(app)
    kept = app.js(BLOCK)
    check("Column" not in kept and "| Region | Q1 sales | Q2 sales | Notes |  |  |" in kept, f"the saved table should keep the empty names: {kept}")
    path = app.js("S.path")
    app.js("closeSheet(); 0")
    app.js(f"openPath({json.dumps(path)}); 0")
    time.sleep(2)
    app.wait("S.source.includes('Q1 sales') && !S.dirty", 20, "the essay open again")
    check(app.js(BLOCK) == kept, f"opening again should keep the table: {app.js(BLOCK)}")
    grids = app.js("(() => { const grid = parseGrid(['| A | B |', '|---|---|', '| 1 | 2 |']); const box = gridEditor(grid, () => {}); document.body.append(box); box.querySelector('[data-add=\"column\"]').click(); box.remove(); const named = { rows: [['Name', 'Set 1'], ['a', '1']] }; const other = gridEditor(named, () => {}, { spec: { col: 'Set', sep: ',' } }); document.body.append(other); other.querySelector('[data-add=\"column\"]').click(); other.remove(); return [grid.rows, named.rows]; })()")
    check(grids[0] == [["A", "B", ""], ["1", "2", ""]], f"the panel grid should add an empty column: {grids[0]}")
    check(all(grids[1][0]), f"a set that needs a name should still get one: {grids[1]}")
    page = app.js("TEMPLATES.find((t) => t.id === 'landscape').lines.join('\\n')")
    check("Column" not in page and page.count("|  |  |  |  |") == 3, f"the sideways page should start empty: {page}")
    no_errors(app)


def shape(app, rows, act):
    app.js(f"SHEET.grid.rows = {json.dumps(rows)}; SHEET.picked = new Set(); drawSheet(); 0")
    app.js(f"{act}; 0")
    time.sleep(0.6)
    return grid(app)


def test_merges_and_colours_follow_their_cells(app):
    open_table(app)
    merged = [["A", "B", "C", "D"], ["1", "2", "<<", "3"], ["4", "^^", "^^", "5"], ["6", "7", "8", "9"]]
    now = shape(app, merged, "pickLine('col', 1, 1); changeShape('colRight')")
    check(now[1] == ["1", "2", "<<", "<<", "3"] and now[2] == ["4", "^^", "^^", "^^", "5"], f"a column inside merged cells should join them: {now}")
    now = shape(app, merged, "pickLine('row', 1, 1); changeShape('rowBelow')")
    check(now[2] == ["", "^^", "^^", ""] and now[3] == ["4", "^^", "^^", "5"], f"a row inside merged cells should join them: {now}")
    now = shape(app, merged, "pickLine('col', 1, 1); changeShape('delCols')")
    check(now[1] == ["1", "2", "3"] and now[2] == ["4", "^^", "5"], f"deleting the first column of merged cells should keep their text: {now}")
    now = shape(app, merged, "pickRect([1, 0], [2, 3]); sheetClear()")
    check(now[1] == ["", "", "<<", ""] and now[2] == ["", "^^", "^^", ""], f"clearing should not split merged cells: {now}")
    red = [["A", "B"], ["[one]{fill=#ffd6d6}", "[two]{fill=#ffd6d6}"], ["3", "4"]]
    now = shape(app, red, "pickRect([1, 0], [1, 1]); mergeCells()")
    check(now[1] == ["[one two]{fill=#ffd6d6}", "<<"], f"merging coloured cells should keep the words and the colour: {now}")
    now = shape(app, red, "pickRect([1, 0], [1, 1]); sheetClear()")
    check(now[1] == ["[]{fill=#ffd6d6}", "[]{fill=#ffd6d6}"], f"clearing contents should keep the colour: {now}")
    open_table(app, data=[["Drink", "Hours", "Cups"], ["Water", "8", "1"], ["Tea", "7", "2"]], kind="chart")
    app.js("rowSet(S.panel.model, 'colors', '#112233, #445566'); pickLine('col', 1, 1); changeShape('colLeft'); 0")
    check(app.js("rowGet(S.panel.model, 'colors')") == "auto, #112233, #445566", f"chart colours should stay with their columns: {app.js('rowGet(S.panel.model, `colors`)')}")
    app.js("pickLine('col', 1, 1); changeShape('delCols'); 0")
    check(app.js("rowGet(S.panel.model, 'colors')") == "#112233, #445566", f"deleting should move the colours back: {app.js('rowGet(S.panel.model, `colors`)')}")
    no_errors(app)


def test_arabic_cells_start_from_the_right(app):
    open_table(app, data=[["المدينة", "الوصف", "Notes"], ["القاهرة", "كبيرة", "Old"], ["دبي", "القيمة $7 + 9$", "New"]])
    spot = cell(app, 1, 1)
    click(app, spot["x"], spot["y"])
    time.sleep(0.4)
    sides = app.js("[[0, 0], [1, 1], [1, 2]].map(([r, c]) => { const td = cellAt(r, c); const text = document.createRange(); text.selectNodeContents(td); const a = td.getBoundingClientRect(); const b = text.getBoundingClientRect(); return a.right - b.right < b.left - a.left; })")
    check(sides == [True, True, False], f"arabic cells should start from the right as in print, English ones from the left: {sides}")
    maths = app.js("(() => { const at = Object.fromEntries([...cellAt(2, 1).querySelectorAll('.katex-html .mord')].map((node) => [node.textContent, node.getBoundingClientRect().left])); return at[7] < at[9]; })()")
    check(maths, "7 + 9 should not be drawn as 9 + 7 in an arabic cell")
    places = []
    app.js("caretInCell(cellAt(1, 1), false); 0")
    for name in ("ArrowRight", "ArrowLeft", "ArrowLeft"):
        key(app, name)
        time.sleep(0.2)
        places.append(app.js("[Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c), caretOffset(SHEET.active)]"))
    check(places == [[1, 2, 0], [1, 1, 0], [1, 1, 1]], f"the arrows should follow what is seen: {places}")
    app.js("caretInCell(cellAt(1, 1), true); 0")
    key(app, "ArrowLeft")
    time.sleep(0.2)
    check(app.js("[Number(SHEET.active.dataset.c), caretOffset(SHEET.active)]") == [0, 0], "the left arrow at the left end of a cell should go to the cell on its left")
    no_errors(app)


def test_empty_names_survive_print_and_word(app):
    text = "title: T\nsection-breaks: no\n---\n# One\n\nText here.\n\n:::table\n| Region |  | Notes |\n| --- | --- | --- |\n| a | b | c |\n|  |  |  |\n:::\n"
    folder = Path(tempfile.mkdtemp())
    path = folder / "T.txt"
    path.write_text(text, encoding="utf-8")
    body = compile_text(path)[2]
    check("<th>Region</th><th></th><th>Notes</th>" in body, f"print should keep the empty name: {body[-600:]}")
    docx_export.export(path, folder / "T.docx")
    xml = zipfile.ZipFile(folder / "T.docx").read("word/document.xml").decode("utf-8")
    table = xml[xml.rindex("<w:tbl>") :]
    check(table.count("<w:tc>") == 9 and "Region" in table and "Column " not in table, "Word should keep three columns and three rows")
    css = (ROOT / "engine" / "essay.css").read_text(encoding="utf-8")
    heights = app.js(
        f"""(() => {{
      const frame = document.createElement('iframe');
      frame.style.cssText = 'position:fixed;left:-900px;width:800px;height:600px';
      document.body.append(frame);
      frame.contentDocument.body.innerHTML = {json.dumps(body[body.index('<figure class="tbl"'):body.index('</figure>') + 9])};
      const style = frame.contentDocument.createElement('style');
      style.textContent = {json.dumps(css)};
      frame.contentDocument.head.append(style);
      const out = [...frame.contentDocument.querySelectorAll('tbody tr')].map((row) => row.getBoundingClientRect().height);
      frame.remove();
      return out;
    }})()"""
    )
    check(abs(heights[0] - heights[1]) < 1.5, f"a blank row should print as tall as it looks while writing: {heights}")


def test_unnamed_lines_leave_the_key_alone(app):
    line = {"x": [1, 2, 3], "xlabels": ["1", "2", "3"]}
    named = {"name": "Hours", "y": [1, 2, 3], **line}
    blank = {"name": "", "y": [3, 2, 4], **line}
    specs = [{"type": kind, "width": 600, "series": series, "legend": legend} for kind in ("line", "bar") for series, legend in (([named, blank], None), ([blank, blank], None))]
    specs.append({"type": "scatter", "width": 600, "series": [named, blank], "trend": True})
    done = subprocess.run(["node", str(ROOT / "engine" / "charts.js")], input=json.dumps(specs).encode("utf-8"), capture_output=True, timeout=60)
    out = [entry["svg"] for entry in json.loads(done.stdout.decode("utf-8"))]
    check(all("></text>" not in svg for svg in out), "a column without a name should leave no empty line in the key")
    check(all(svg.count(">Hours<") == 1 for svg in (out[0], out[2])), "a named column should stay in the key")
    check(">: y" not in out[4] and "Hours: y" in out[4], "a trend line without a name should not start with a colon")


def test_bold_and_merge_respect_merged_cells(app):
    open_table(app)
    merged = [["A", "<<", "C"], ["1", "2", "3"], ["4", "5", "6"]]
    now = shape(app, merged, "pickRect([0, 0], [0, 2]); restyle({ flag: 'bold' })")
    check(now[0][1] == "<<" and "bold" in now[0][0] and "bold" in now[0][2], f"bold should leave the merge alone: {now}")
    check(app.js("document.querySelector('.sheet-bar [data-flag=bold]').classList.contains('on')"), "and the button should show that the row is bold")
    now = shape(app, merged, "pickRect([0, 0], [1, 0]); mergeCells()")
    check([row[:2] for row in now[:2]] == [["A 1 2", "<<"], ["^^", "^^"]], f"merging a part of merged cells should take them whole: {now}")
    app.settled(60)
    check(not [item for item in app.js("S.issues") if item["level"] == "error"], f"and the table should still print: {app.js('S.issues')}")
    no_errors(app)


def test_typed_merge_signs_are_words(app):
    open_table(app)
    spot = cell(app, 1, 1)
    click(app, spot["x"], spot["y"])
    key(app, "a", 2)
    app.browser.type("<<")
    time.sleep(0.4)
    check(app.js("MERGE_MARKS.has(SHEET.grid.rows[1][1])") is False, f"two typed signs must not merge cells: {grid(app)}")
    settle(app)
    now = shape(app, [["A", "B", "C"], ["1", "2", "3"]], "pasteGrid(cellAt(1, 1), '^^\\t<<')")
    check(not app.js("mergeMark(1, 1) || mergeMark(1, 2)"), f"nor pasted ones: {now}")
    no_errors(app)


def test_a_press_near_a_column_edge_writes_there(app):
    open_table(app)
    for scale in (1, 1.5):
        size(app, width=1500, height=900, scale=scale)
        time.sleep(1)
        for off in (-3, 3):
            app.js("document.activeElement.blur(); 0")
            first = cell(app, 2, 0)
            before = grid(app)
            click(app, first["right"] + off, first["y"])
            time.sleep(0.2)
            now = app.js("[Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c), SHEET.active === document.activeElement]")
            check(now == [2, 0 if off < 0 else 1, True], f"at {scale} a press {off} px from the edge should put the cursor in that cell: {now} {first}")
            check(grid(app) == before, "and change nothing")
    no_errors(app)


TESTS = [
    test_the_rows_and_columns_menu_stays_open,
    test_the_line_and_cell_menus_stay_open,
    test_the_chart_menus_stay_open,
    test_the_menus_stay_open_on_a_phone,
    test_every_line_of_a_menu_that_fits_can_be_read,
    test_the_delete_lines_show_what_goes,
    test_the_row_and_column_bands_are_painted_on_the_cells,
    test_new_rows_and_columns_are_empty,
    test_merges_and_colours_follow_their_cells,
    test_arabic_cells_start_from_the_right,
    test_empty_names_survive_print_and_word,
    test_unnamed_lines_leave_the_key_alone,
    test_bold_and_merge_respect_merged_cells,
    test_typed_merge_signs_are_words,
    test_a_press_near_a_column_edge_writes_there,
]


def main():
    app = App()
    failed = 0
    ran = 0
    only = sys.argv[1:]
    try:
        for test in TESTS:
            if only and not any(word in test.__name__ for word in only):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
