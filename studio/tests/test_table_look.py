import base64
import io
import json
import os
import re
import tempfile
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))

from PIL import Image

from e2e import App
import build
import docx
import hands
import pymupdf
from docx.oxml.ns import qn
from lib import docx_export
from lib.parse import compile_text
from lib.tables import decimals_map, format_cell, is_number
from test_table_editor import BLOCK, EDITOR, cell, check, click, grid, key, no_errors, settle, size, undo

SHOTS = os.environ.get("TABLE_SHOTS", "")
CENTRED = ["| $k$ | Ratio | Best |", "| :-: | :-: | :-: |", "| 1 | 6.35 | 5.27 |", "| 2 | 4.51 | 4.67 |"]
SEEN = "[...document.querySelectorAll('.sheet-table tr:not(.sheet-handles)')].map((row) => [...row.querySelectorAll('td')].map((td) => td.textContent))"


def place(app, lines, **view):
    size(app, **(view or {"width": 1707, "height": 1000, "scale": 1.5}))
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js(f"flowInsertBlocks({json.dumps([':::table', *lines, ':::'])}, 'table'); 0")
    app.wait(EDITOR, 20, "the table editor")
    settle(app)
    app.js("SHEET.root.scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.8)


def shoot(app, name, selector=".sheet"):
    if not SHOTS:
        return
    spot = app.js(f"(() => {{ const b = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return {{ x: b.left - 12, y: b.top - 24, width: b.width + 24, height: b.height + 36 }}; }})()")
    data = app.browser.send("Page.captureScreenshot", {"format": "png", "clip": {**spot, "scale": 1}})["data"]
    (Path(SHOTS) / f"{name}.png").write_bytes(base64.b64decode(data))


def test_one_dash_lines_centre_the_columns(app):
    place(app, ["---", *CENTRED])
    check([row[1:] for row in app.js(SEEN)] == [["Ratio", "Best"], ["6.35", "5.27"], ["4.51", "4.67"]], f"the alignment line is not data: {app.js(SEEN)}")
    check(app.js("[...document.querySelectorAll('.sheet-table td[data-c=\"1\"]')].map((td) => getComputedStyle(td).textAlign)") == ["center"] * 3, "the columns should be centred")
    spot = cell(app, 2, 2)
    click(app, spot["x"], spot["y"])
    app.js("caretPlace(cellAt(2, 2), null); 0")
    app.browser.press_text("9")
    time.sleep(0.4)
    settle(app)
    check(app.js(BLOCK).splitlines()[-5:] == ["| $k$ | Ratio | Best |", "| :-: | :-: | :-: |", "| 1 | 6.35 | 5.27 |", "| 2 | 4.51 | 4.679 |", ":::"], f"saving keeps the alignment line: {app.js(BLOCK)}")
    no_errors(app)


def test_every_reader_knows_the_alignment_line(app):
    app.fresh()
    lines = json.dumps(CENTRED)
    check(app.js(f"parseGrid({lines}).rows.length") == 3, "the table reader")
    check(app.js(f"flowChartTable({lines}).header") == ["$k$", "Ratio", "Best"] and app.js(f"flowChartTable({lines}).first") == ["1", "2"], "a chart made from the table")
    check(app.js(f"DATA_KINDS.landscape.read({lines}) && 1") == 1, "a wide table")
    check(app.js("parseGrid(['| - | - |', '| A | B |', '| - | - |']).rows.length") == 3, "single dashes are data")
    check(app.js(f"flowCopyRows({{ attrs: {{ kind: 'pipetable', src: {json.dumps(chr(10).join(CENTRED))} }} }}).length") == 3, "copying the table")


def test_dashes_typed_in_a_row_stay(app):
    place(app, ["---", "| A | B |", "|---|---|", "| 1 | 2 |", "|  |  |"])
    spot = cell(app, 2, 0)
    click(app, spot["x"], spot["y"])
    app.browser.send("Input.insertText", {"text": "---"})
    time.sleep(0.5)
    typed = app.js("cellAt(2, 0).textContent")
    settle(app)
    app.js("refreshSheet(); 0")
    check(len(grid(app)) == 3 and app.js("cellAt(2, 0).textContent") == typed, f"a row of dashes should stay a row: {app.js(BLOCK)}")
    check(compile_text(app.essay, app.js(BLOCK))[2].count("<tr") == 3, "the page prints the row too")


def picture(app, left, top, width, height, scale=4):
    data = app.browser.send("Page.captureScreenshot", {"format": "png", "clip": {"x": left, "y": top, "width": width, "height": height, "scale": scale}})["data"]
    return Image.open(io.BytesIO(base64.b64decode(data))).convert("L")


def seam(app, r, c):
    here, right, below = cell(app, r, c), cell(app, r, c + 1), cell(app, r + 1, c)
    across = picture(app, here["right"] - 4, here["y"] - 2, 8, 4)
    down = picture(app, here["left"] + 4, here["bottom"] - 4, 4, 8)
    check(right and below, "the neighbours")
    return min(across.getdata()), min(down.getdata())


def test_cells_have_faint_lines_while_editing(app):
    place(app, ["| A | B | C |", "|---|---|---|", "| 1 | 2 | 3 |", "| 4 | 5 | 6 |", "| 7 | 8 | 9 |", "| 10 | 11 | 12 |"])
    app.js("SHEET.root.querySelectorAll('.sheet-layer').forEach((node) => { node.style.visibility = 'hidden'; }); 0")
    for theme in ("", "dark"):
        app.js(f"document.documentElement.dataset.theme = {json.dumps(theme)}; 0")
        for look in ("classic", "striped", "minimal", "ruled", "grid"):
            app.js(f"rowSet(S.panel.model, 'style', {json.dumps(look)}); drawSheet(); 0")
            time.sleep(0.5)
            for light in seam(app, 2, 0):
                check(90 <= light <= 228, f"{look} {theme}: the line between cells should be faint and clear, it is {light} of 255")
    boxes = "JSON.stringify([...SHEET.root.querySelectorAll('td')].map((td) => { const b = td.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; }))"
    app.js("rowSet(S.panel.model, 'style', ''); drawSheet(); 0")
    before = app.js(boxes)
    app.js("SHEET.root.style.setProperty('--sheet-ui', '0px'); 0")
    check(app.js(boxes) == before, "the lines should not move the text")
    app.js("delete document.documentElement.dataset.theme; 0")
    no_errors(app)


def test_cell_lines_show_on_a_phone(app):
    size(app, 390, 844, 2, True)
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js(f"flowInsertBlocks({json.dumps([':::table', '| A | B |', '|---|---|', '| 1 | 2 |', '| 4 | 5 |', '| 6 | 7 |', ':::'])}, 'table'); 0")
    app.wait(EDITOR, 20, "the table editor")
    settle(app)
    app.js("SHEET.root.scrollIntoView({ block: 'center' }); SHEET.root.querySelectorAll('.sheet-layer').forEach((node) => { node.style.visibility = 'hidden'; }); 0")
    time.sleep(0.8)
    for light in seam(app, 1, 0):
        check(90 <= light <= 228, f"the line between cells on a phone is {light} of 255")
    size(app)


def test_a_fraction_keeps_its_thin_bar(app):
    place(app, ["| $k$ | [$\\frac{E_2}{E_3}$]{size=14} |", "| :-: | :-: |", "| 1 | 6.35 |", "| 2 | 4.51 |"])
    spot = app.js("(() => { const e = cellAt(0, 1).querySelector('.frac-line').parentNode.parentNode; const b = cellAt(0, 1).querySelector('.frac-line').getBoundingClientRect(); return [b.right, b.top, b.bottom, parseFloat(getComputedStyle(e).fontSize), b.width / cellAt(0, 1).querySelector('.frac-line').offsetWidth]; })()")
    column = picture(app, spot[0] - 1, spot[1] - 1, 0.6, spot[2] - spot[1] + 2, 8)
    dark = sum(1 for y in range(column.height) if column.getpixel((1, y)) < 128) / 8 / 1.5
    check(0 < dark < 0.062 * spot[3] * spot[4], f"the bar is {dark:.2f} px thick, an equation this size has {0.04 * spot[3] * spot[4]:.2f}")


def test_columns_stay_where_the_page_has_them(app):
    place(app, ["| k | First | Second | Third |", "|---|---|---|---|", "| 1 | 13.50 | 2.08 | 6.65 |", "| 2 | 4.65 | 4.66 | 4.67 |"])
    shown = app.js("[...SHEET.root.querySelectorAll('tr.head td')].map((td) => td.offsetWidth)")
    check(shown[0] < 0.62 * shown[1], f"a narrow column should be as narrow as on the page: {shown}")


RESULTS = "k,n,delta_n,absolute_error,p_value,T_max,GDP_USD,Notes,orbit_residual\n1,2,4.751446,0.0822,0.05,300,12,ok,3.38112e-65\n1,3,4.656251,0.0129,0.04,310,13,fine,4.35028E-07\n2,2,4.542933,0.1262,0.03,320,14,ok,1.5e+12\n"


def bring(app, text, name="results.csv"):
    app.js(f"tableInsert([new File([{json.dumps(text)}], {json.dumps(name)})]).then(() => 0)")
    app.wait(EDITOR, 20, "the table from the file")
    settle(app)
    time.sleep(0.4)


def test_a_data_file_reads_like_a_written_table(app):
    size(app, 1707, 1000, 1.5)
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    bring(app, RESULTS)
    rows = grid(app)
    check(rows[0] == ["$k$", "$n$", "$\\delta_n$", "Absolute error", "$p$ value", "$T_{\\text{max}}$", "GDP USD", "Notes", "Orbit residual"], f"headings: {rows[0]}")
    check([row[-1] for row in rows[1:]] == ["$3.38112\\times 10^{-65}$", "$4.35028\\times 10^{-7}$", "$1.5\\times 10^{12}$"], f"powers of ten stay exact: {rows}")
    aligns = app.js("[...SHEET.root.querySelectorAll('tr:not(.sheet-handles):not(.head)')].map((row) => row.lastElementChild.style.textAlign)")
    check(aligns == ["right"] * 3, f"powers of ten line up like numbers: {aligns}")
    check(app.js("document.querySelectorAll('.sheet-table .math-error, .sheet-table .katex-error').length") == 0, "every equation should draw")
    body = compile_text(app.essay, app.js(BLOCK))[2]
    check(body.count('<td class="r">') == 24, f"the page lines the numbers up too: {body.count('<td class=')} cells")
    app.js("sheetSort(8, false); 0")
    check([row[-1] for row in grid(app)[1:]] == ["$3.38112\\times 10^{-65}$", "$4.35028\\times 10^{-7}$", "$1.5\\times 10^{12}$"], f"sorting reads their size: {grid(app)}")
    app.js("sheetSort(8, true); 0")
    check(grid(app)[1][-1] == "$1.5\\times 10^{12}$", "and the other way")
    no_errors(app)


def test_ordinary_headings_stay_as_written(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    bring(app, "Name,Q1 sales,k,e-mail,iPhone\nAda,12,1,a,b\nOmar,9,2,c,d\n")
    check(grid(app)[0] == ["Name", "Q1 sales", "k", "e-mail", "iPhone"], f"plain headings: {grid(app)[0]}")
    check(app.js("tableHeadings([['item_a', '5'], ['item_b', '6']]).length") == 0, "a first row with numbers is data")
    check(app.js("tableCell('2E5')") == "2E5", "a code like 2E5 is not a number")


def test_decimal_places_round_the_front_of_a_power(app):
    for text, digits, wanted in (
        (r"$3.38512\times 10^{-65}$", 2, r"$3.39\times 10^{-65}$"),
        (r"$9.996\times 10^{-7}$", 2, r"$1.00\times 10^{-6}$"),
        (r"$1.5\times 10^{12}$", None, r"$1.5\times 10^{12}$"),
        ("3.38512e-65", 2, r"$3.39\times 10^{-65}$"),
        ("1.5e3", 1, "1500.0"),
        ("2.345", 2, "2.35"),
    ):
        made = format_cell(text, digits, False)
        check(made == wanted, f"{text} with {digits} places is {made}")
    check(is_number(r"$3.44948\,97427\,83$") and is_number(r"$3.3\times 10^{-6}$") and not is_number("$k$"), "numbers in equations")


SHOPS = ["| Shop | Item | Sold |", "|---|---|---|", "| North | Tea | 3 |", "| North | Milk | 4 |", "| North | Bread | 9 |", "| South | Tea | 7 |", "| South | Milk | 1 |"]


def look(app, name):
    hands.click(app, f"[...document.querySelectorAll('#panel .card')].find((card) => card.textContent.includes({json.dumps(name)}))")
    time.sleep(0.9)
    settle(app)


def saved(app):
    settle(app)
    return [[part.strip() for part in line.strip("|").split("|")] for line in app.js(BLOCK).splitlines() if line.startswith("|")]


def spans(app):
    return app.js("[...SHEET.root.querySelectorAll('td[data-c=\"0\"]')].map((td) => [td.textContent, td.rowSpan])")


def test_grouped_is_a_look_you_press(app):
    place(app, SHOPS)
    plain = saved(app)
    look(app, "Grouped")
    check("group: #1" in app.js(BLOCK) and saved(app) == plain, f"the words stay as they were: {app.js(BLOCK)}")
    check(spans(app) == [["Shop", 1], ["North", 3], ["South", 2]], f"equal shops become one cell: {spans(app)}")
    check(app.js("[...document.querySelectorAll('#panel .card.on')].map((card) => card.textContent).join()") == "Grouped", "the card is on")
    app.js("caretPlace(cellAt(1, 0), null); 0")
    app.browser.send("Input.insertText", {"text": " shop"})
    time.sleep(0.5)
    check([row[0] for row in saved(app)] == ["Shop", "---", "North shop", "North shop", "North shop", "South", "South"], f"typing in the group names all its rows: {saved(app)}")
    app.js("caretPlace(cellAt(3, 1), null); changeShape('rowBelow'); 0")
    time.sleep(0.8)
    check(spans(app)[1:] == [["North shop", 4], ["South", 2]], f"a row added below stays in its group: {spans(app)}")
    app.js("caretPlace(cellAt(5, 1), null); changeShape('rowAbove'); 0")
    time.sleep(0.8)
    check(spans(app)[1:] == [["North shop", 4], ["South", 3]], f"and above: {spans(app)}")
    check([row[0] for row in saved(app)][2:] == ["North shop"] * 4 + ["South"] * 3, f"the file names every row: {saved(app)}")
    undo(app)
    undo(app)
    check(spans(app)[1:] == [["North shop", 3], ["South", 2]], f"undo: {spans(app)}")
    app.js("sheetSort(2, false); 0")
    time.sleep(0.8)
    check([row[2] for row in saved(app)][2:] == ["3", "4", "9", "1", "7"] and spans(app)[1:] == [["North shop", 3], ["South", 2]], f"sorting stays inside the groups: {saved(app)}")
    look(app, "Classic")
    check("group:" not in app.js(BLOCK) and spans(app)[1] == ["North shop", 1], f"another look shows every row again: {spans(app)}")
    no_errors(app)


def test_a_group_follows_its_column(app):
    place(app, ["group: #1", "---", *SHOPS])
    app.js("sheetMoveLine('col', 0, 1); 0")
    time.sleep(0.8)
    check("group: #2" in app.js(BLOCK), f"moving: {app.js(BLOCK)}")
    app.js("caretPlace(cellAt(1, 0), null); changeShape('colLeft'); 0")
    time.sleep(0.8)
    check("group: #3" in app.js(BLOCK), f"adding a column: {app.js(BLOCK)}")
    app.js("pickLine('col', 2, 2); changeShape('delCols'); 0")
    time.sleep(0.8)
    check("group" not in app.js(BLOCK) and "North" not in app.js(BLOCK), f"deleting the column ends the groups: {app.js(BLOCK)}")
    no_errors(app)


def page(lines, app):
    compiled = compile_text(app.essay, "\n".join([":::table", *lines, ":::"]))
    return compiled[2], [item for item in compiled[4].errors]


def test_groups_print_with_merges_blanks_and_a_total(app):
    body, errors = page(["group: #1", "total: yes", "---", "| Shop | Item | Sold |", "|---|---|---|", "| North | Tea | 3 |", "| North | Milk | << |", "| North | Milk | 5 |", "|  | Eggs | 1 |", "| South | Tea | 7 |", "| South | All | 20 |"], app)
    check(not errors, f"merged cells and groups go together: {errors}")
    rows = re.findall(r"<tr[^>]*>.*?</tr>", body.split("<tbody>")[1], re.S)
    check('rowspan="3"' in rows[0] and 'colspan="2"' in rows[1], f"rows: {rows}")
    check(rows[5].count("<td") == 3 and "total" in rows[5], f"the total row stands alone: {rows[5]}")
    check(rows[3].count("<td") == 3 and 'class="first' not in rows[3], f"a blank cell joins nothing: {rows[3]}")
    named, errors = page(["group: Shop", "---", *SHOPS], app)
    numbered, _ = page(["group: #1", "---", *SHOPS], app)
    cut = lambda text: text.split("<tbody>")[1].split("</tbody>")[0]
    check(not errors and cut(named) == cut(numbered), "a group by name prints the same")
    check(page(["group: #9", "---", *SHOPS], app)[1], "a column that is not there is told")


def test_a_caption_stays_with_its_grouped_table(app):
    folder = Path(tempfile.mkdtemp(prefix="manicule-look-"))
    essay = folder / "essay.txt"
    rows = [f"| {n // 9 + 1} | {n % 9 + 1} | {n * 7} |" for n in range(36)]
    filler = "Some words to fill the page so that the table starts lower down. " * 14
    essay.write_text("\n".join(["title: Test", "look: essay", "contents: no", "cover: no", "---", "", "# One", "", filler, "", filler, "", ":::table", "caption: Counted things.", "group: #1", "---", "| k | n | v |", "|---|---|---|", *rows, ":::", ""]), encoding="utf-8")
    build.build(essay, folder / "essay.pdf")
    with pymupdf.open(folder / "essay.pdf") as doc:
        texts = [leaf.get_text() for leaf in doc]
    at = next(i for i, text in enumerate(texts) if "Counted things" in text)
    check("56" in texts[at], f"the caption stands on a page without its table: {[text[-60:] for text in texts]}")



def test_the_bottom_line_runs_under_every_cell(app):
    low = "(() => { const all = [...SHEET.root.querySelectorAll('td[data-r]')]; const end = Math.max(...all.map((td) => td.getBoundingClientRect().bottom)); return all.filter((td) => td.getBoundingClientRect().bottom > end - 1).map((td) => { const s = getComputedStyle(td); return `${s.borderBottomWidth} ${s.borderBottomColor}`; }); })()"
    for rows in ([*SHOPS], ["| Shop | Item | Sold |", "|---|---|---|", "| North | Tea | 3 |", "| ^^ | Milk | 4 |"]):
        place(app, rows)
        if len(rows) > 4:
            look(app, "Grouped")
        for style in ("classic", "striped", "grid"):
            app.js(f"rowSet(S.panel.model, 'style', {json.dumps(style)}); drawSheet(); 0")
            time.sleep(0.4)
            seen = app.js(low)
            check(len(seen) == 3 and len(set(seen)) == 1 and not seen[0].startswith("0px"), f"{style}: the bottom line stops: {seen}")
    no_errors(app)


def test_look_names_have_room(app):
    place(app, SHOPS)
    room = app.js("[...document.querySelectorAll('#panel .cards.many .card')].map((card) => { const box = card.getBoundingClientRect(); const range = document.createRange(); range.selectNodeContents(card.querySelector('.cap')); const text = range.getBoundingClientRect(); return [card.textContent, Math.round((text.left - box.left) * 10) / 10, Math.round((box.right - text.right) * 10) / 10]; })")
    check(len(room) == 5 and all(min(left, right) >= 2.5 for _, left, right in room), f"a name touches the edge of its button: {room}")


def cuts(page):
    lines, posts = [], []
    for item in page.get_drawings():
        box, ink = item["rect"], item.get("fill") or item.get("color")
        if ink and sum(ink) < 1.2 and box.height < 2.4 and box.width > 6:
            lines.append(box)
        elif ink and sum(ink) >= 1.2 and box.width < 2.4 and box.height > 3:
            posts.append(box)
    lines.sort(key=lambda box: (round(box.y0), box.x0))
    gaps = [(a, b) for a, b in zip(lines, lines[1:]) if abs(a.y0 - b.y0) < 0.4 and 0.2 < b.x0 - a.x1 < 2.4]
    return [(round(a.x1), round(a.y0)) for a, b in gaps if any(post.x0 <= a.x1 + 0.4 and post.x1 >= b.x0 - 0.4 and post.y0 < a.y1 + 0.4 and post.y1 > a.y0 - 0.4 for post in posts)]


def test_thin_lines_never_cut_the_dark_ones(app):
    folder = Path(tempfile.mkdtemp(prefix="manicule-look-"))
    essay = folder / "essay.txt"
    tables = [line for style in ("classic", "grid", "striped", "minimal") for line in (":::table", f"style: {style}", "group: #1", "---", *SHOPS, ":::", "")]
    week = [":::timetable", "title: Open day", "---", "Hall 09:00-09:30: Welcome", "Room 2 09:30-10:30: Workshop", "Room 3 10:00-12:00: Clinic", ":::", ""]
    month = [":::calendar", "month: March 2027", "---", "3: Meeting", ":::", ""]
    essay.write_text("\n".join(["title: Test", "contents: no", "cover: no", "---", "", "# One", "", *tables, *week, *month]), encoding="utf-8")
    build.build(essay, folder / "essay.pdf")
    with pymupdf.open(folder / "essay.pdf") as doc:
        found = {leaf.number + 1: cuts(leaf) for leaf in doc if cuts(leaf)}
    check(not found, f"a thin line runs through a dark one: {found}")

LONG = ["| k | $r_n$ | Error |", "|---|---|---|", "| 1 | 3.4494897427831780981 | $3.38512\\times 10^{-65}$ |", "| 1 | 3.0 | 0.0 |", "| 2 | -2.23606797749978 | $9.996\\times 10^{-7}$ |"]


def places(app, name, digits):
    hands.click(app, "document.querySelector('.places-col')")
    time.sleep(0.5)
    hands.click(app, f"[...document.querySelectorAll('.menu:not(.leaving) button')].find((item) => item.textContent.trim() === {json.dumps(name)})")
    time.sleep(0.4)
    hands.click(app, "document.querySelector('.places input')")
    app.browser.key("a", 2)
    for char in digits:
        app.browser.press_text(char)
    time.sleep(0.9)
    settle(app)


def test_decimal_places_for_one_column(app):
    place(app, LONG)
    was = saved(app)
    hands.click(app, "[...document.querySelectorAll('#panel button')].find((button) => button.textContent.trim() === 'More')")
    time.sleep(0.8)
    places(app, "rₙ", "14")
    places(app, "Error", "2")
    hands.click(app, "[...document.querySelectorAll('#panel .line')].find((row) => row.textContent.includes('Space long decimals')).querySelector('button, input')")
    time.sleep(1)
    settle(app)
    check("decimals: #2=14, #3=2" in app.js(BLOCK) and "group-digits: 5" in app.js(BLOCK) and saved(app) == was, f"only the settings change: {app.js(BLOCK)}")
    shown = app.js("[1, 2, 3].map((r) => [1, 2].map((c) => [...cellAt(r, c).querySelectorAll('.chip.math')].map((node) => node.dataset.src)[0] || cellAt(r, c).textContent))")
    check(shown == [["$3.44948\\,97427\\,8318$", "$3.39\\times 10^{-65}$"], ["$3.00000\\,00000\\,0000$", "0"], ["$−2.23606\\,79774\\,9978$", "$1.00\\times 10^{-6}$"]], f"the table shows the page's numbers: {shown}")
    hands.click(app, "cellAt(1, 1)")
    time.sleep(0.5)
    check(app.js("cellAt(1, 1).textContent") == "3.4494897427831780981", "the cell you are in shows the whole number")
    app.js("caretPlace(cellAt(1, 1), null); 0")
    app.browser.press_text("7")
    time.sleep(0.4)
    hands.click(app, "cellAt(2, 0)")
    time.sleep(0.5)
    check(saved(app)[2][1] == "3.44948974278317809817" and app.js("cellAt(1, 1).querySelector('.chip.math').dataset.src") == "$3.44948\\,97427\\,8318$", f"typing changes the whole number only: {saved(app)}")
    app.js("sheetMoveLine('col', 1, 2); 0")
    time.sleep(0.8)
    check("decimals: #2=2, #3=14" in app.js(BLOCK), f"the places follow their column: {app.js(BLOCK)}")
    no_errors(app)


def test_the_table_and_the_page_write_numbers_alike(app):
    numbers = ["3.4494897427831780981", "3.0", "-2.5", "0.005", "1234567.891", "9.999999", "1.5e3", "3.38112e-65", "-0.0004", "12", "0", "$3.38512\\times 10^{-65}$", "$-9.996\\times 10^{4}$", "word", "5%"]
    place(app, ["| n | v |", "|---|---|", *[f"| {at} | {number} |" for at, number in enumerate(numbers)]])
    for settings in (["decimals: 2"], ["decimals: 1, #2=4"], ["group-digits: 5"], ["thousands: yes", "decimals: #2=1"], ["sci: #2=3"], ["sci: #2=0"], ["decimals: #2=7", "group-digits: 5"]):
        app.js(f"['decimals', 'sci', 'thousands', 'group-digits'].forEach((key) => rowSet(S.panel.model, key, '')); {json.dumps(settings)}.forEach((text) => {{ const at = text.indexOf(':'); rowSet(S.panel.model, text.slice(0, at), text.slice(at + 1).trim()); }}); 0")
        shown = app.js("(() => { const format = sheetFormat(); return SHEET.grid.rows.slice(1).map((row) => format(row[1], 1)); })()")
        spec = dict(text.split(": ") for text in settings)
        head = ["n", "v"]
        digits = decimals_map(spec.get("decimals"), head, None, "").get(1)
        sci = decimals_map(spec.get("sci"), head, None, "").get(1)
        wanted = ["0" if digits is not None and number == "0" else format_cell(number, digits, "thousands" in spec, sci, int(spec.get("group-digits", 0))) for number in numbers]
        check(shown == wanted, f"{settings}: {[pair for pair in zip(numbers, shown, wanted) if pair[1] != pair[2]]}")


def test_word_equations_have_the_size_of_their_table(app):
    folder = Path(tempfile.mkdtemp(prefix="manicule-look-"))
    essay = folder / "essay.txt"
    rows = [f"| {n // 3 + 1} | {n % 3 + 1} | $3.3{n}\\times 10^{{-6{n}}}$ |" for n in range(9)]
    essay.write_text("\n".join(["title: Test", "look: essay", "---", "", "# One", "", ":::table", "group: #1", "---", "| k | n | v |", "|---|---|---|", *rows, ":::", ""]), encoding="utf-8")
    docx_export.export(essay, folder / "essay.docx", comments=False)
    table = docx.Document(folder / "essay.docx").tables[-1]._tbl
    words = {mark.get(qn("w:val")) for run in table.iter(qn("w:r")) for mark in run.iter(qn("w:sz"))}
    maths = [[mark.get(qn("w:val")) for mark in run.iter(qn("w:sz"))] for run in table.iter("{http://schemas.openxmlformats.org/officeDocument/2006/math}r")]
    check(maths and all(len(sizes) == 1 and sizes[0] in words for sizes in maths), f"equations {maths[:4]}, words {words}")
    merged = [mark.get(qn("w:val")) for mark in table.iter(qn("w:vMerge"))]
    check(merged.count("restart") == 3 and len(merged) == 9, f"three groups of three in Word: {merged}")


TESTS = [value for name, value in list(globals().items()) if name.startswith("test_")]


def main():
    only = sys.argv[1:]
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    app = App()
    failed = 0
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
