import datetime
import json
import re
import sys
import tempfile
import time
from html import unescape
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "engine"))

import hands
from e2e import App, picker_card, picker_in
from lib.parse import compile_text

BLOCKS = """(() => { const all = S.source.split('\\n'); return all.flatMap((line, i) => {
  if (!line.startsWith(':::table') && !line.startsWith(':::figure')) return [];
  return [{ before: all.slice(0, i).filter((text) => text.trim()).pop() || '', text: all.slice(i, all.findIndex((text, k) => k > i && text.trim() === ':::')).join('\\n') }];
}); })()"""
TOAST = "(() => { const toast = document.querySelector('#toast'); return toast && !toast.hidden ? toast.textContent : ''; })()"
MENU = "[...document.querySelectorAll('.menu:not(.leaving) .menu-label')].map((label) => label.textContent)"
ARABIC = "الاسم,المدينة,العمر\r\nأحمد,القاهرة,17\r\nسارة,الجيزة,16\r\n"
FRENCH = "Prénom;Ville;Âge\r\nZoé;Orléans;17\r\nJürgen;Köln;16\r\n"
QUOTES = '\ufeffName,Said,Path\r\n"Smith, John","He said ""hi""\r\nand left",C:\\temp\\new\r\nLee,a|b|c,_draft_ *x* $5 [a] @sam1 `k`\r\n--,--,--\r\n<<,^^,>>\r\n'
SEMICOLONS = 'Product;Price;Note\r\nTea;1,50;"hot; sweet"\r\nMilk;2,00;cold\r\n;;\r\n;;\r\n'


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def samples():
    folder = Path(tempfile.mkdtemp(prefix="manicule-tables-")).resolve()
    for name, text, coding in (
        ("plain.csv", "Name,City,Score\nAda,Cairo,12\nOmar,Giza,9\n", "utf-8"),
        ("semicolons.csv", SEMICOLONS, "utf-8"),
        ("quotes.csv", QUOTES, "utf-8"),
        ("arabic.csv", ARABIC, "cp1256"),
        ("french.csv", FRENCH, "cp1252"),
        ("wide.csv", "Name\tValue\r\nأحمد\t5\r\n", "utf-16"),
        ("tabs.tsv", "A\tB\tC\n1\t2,5\t3\n4\t\t6\n", "utf-8"),
        ("uneven.csv", "a,b,c\n1,2\n3,4,5,6\n", "utf-8"),
        ("open.csv", 'p,q\n1,"never closed\n2,x\n', "utf-8"),
        ("empty.csv", "", "utf-8"),
        ("long.csv", "Id,Name\n" + "".join(f"{n},Person {n}\n" for n in range(1, 5001)), "utf-8"),
    ):
        (folder / name).write_bytes(text.encode(coding))
    (folder / "wrong.csv").write_bytes(bytes(range(256)) * 20)
    (folder / "old.xls").write_bytes(b"\xd0\xcf\x11\xe0" + b"\0" * 2000)
    book = openpyxl.Workbook()
    sales = book.active
    sales.title = "Sales & more"
    sales.append(["Results", None, None, None])
    sales.merge_cells("A1:D1")
    sales.append([datetime.date(2026, 12, 23), 0.256, 42, "a|b"])
    for cell, shape in (("A2", "dd/mm/yyyy"), ("B2", "0.0%"), ("C2", "00000")):
        sales[cell].number_format = shape
    marks = book.create_sheet("النتائج")
    marks["B3"], marks["C3"], marks["B4"], marks["C4"] = "الاسم", "الدرجة", "أحمد", 95
    book.create_sheet("Nothing")
    hidden = book.create_sheet("Secret")
    hidden["A1"] = "x"
    hidden.sheet_state = "hidden"
    book.save(folder / "book.xlsx")
    from PIL import Image

    Image.new("RGB", (900, 600), (30, 90, 200)).save(folder / "blue.png")
    return folder


FILES = samples()


def rows(text):
    lines = [line for line in text.split("\n") if line.startswith("|") and not re.fullmatch(r"[|\s:-]+", line)]
    return [[cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]] for line in lines]


def start(app):
    hands.normal_window(app)
    app.fresh()
    check(app.caret_to_paragraph("Newcomen"), "the test paragraph should exist")
    app.settled()
    return app.js(BLOCKS)


def added(app, before):
    old = [block["text"] for block in before]
    return [block for block in app.js(BLOCKS) if block["text"] not in old]


def paragraph(app, words, right, down):
    find = f"[...document.querySelectorAll('.ProseMirror p')].find((p) => p.textContent.startsWith({json.dumps(words)}))"
    app.js(f"{find}.scrollIntoView({{ block: 'center' }}); 0")
    time.sleep(0.5)
    return app.js(f"(() => {{ const box = {find}.getBoundingClientRect(); return [box.left + {right}, box.top + {down}]; }})()")


def drop(app, x, y, *names):
    data = {"items": [], "files": [str(FILES / name) for name in names], "dragOperationsMask": 1}
    for kind in ("dragEnter", "dragOver", "drop"):
        app.browser.send("Input.dispatchDragEvent", {"type": kind, "x": x, "y": y, "data": data})


def landed(app, before, count, what):
    app.wait(f"{BLOCKS}.length === {len(before) + count}", 12, what)
    time.sleep(0.8)
    app.settled()
    return added(app, before)


def undone(app, before, what):
    hands.key(app, "z", hands.CTRL)
    app.wait(f"{BLOCKS}.length === {len(before)}", 6, f"one Ctrl+Z to take away {what}")
    time.sleep(0.5)
    app.settled()


def choose(app, name):
    app.js(f"localStorage.setItem('studio.pick.data', {json.dumps(str(FILES))}); 0")
    find = "[...document.querySelectorAll('#panel button')].find((button) => button.textContent.trim() === 'From a file')"
    check(app.js(f"Boolean({find})"), "the table settings should offer a file")
    hands.click(app, find)
    app.wait(picker_in(FILES), 15, "the file window")
    time.sleep(0.6)
    picker_card(app, name)
    picker_card(app, name, "dblclick")
    app.wait("!document.querySelector('.fp-back:not(.leaving)')", 8, "the file window to close")


def new_table(app, words):
    app.js("flowInsertTemplate(TEMPLATES.find((item) => item.id === 'table')); 0")
    app.wait("!!SHEET.root && !!document.querySelector('#panel')", 20, "a new table")
    time.sleep(0.8)
    hands.write(app, words, 0.03)
    app.wait(f"S.source.includes({json.dumps(words)})", 6, "the typed words")
    time.sleep(0.8)
    app.settled()


def test_the_table_settings_fill_a_table_from_a_file(app):
    before = start(app)
    new_table(app, "old words")
    choose(app, "semicolons.csv")
    app.wait("S.source.includes('1,50')", 10, "the cells from the file")
    check("Table replaced" in app.js(TOAST) and "Undo" in app.js(TOAST), f"replacing words should say so and offer Undo: {app.js(TOAST)}")
    time.sleep(0.6)
    app.settled()
    [block] = added(app, before)
    check(rows(block["text"]) == [["Product", "Price", "Note"], ["Tea", "1,50", "hot; sweet"], ["Milk", "2,00", "cold"]], block["text"])
    check("src:" not in block["text"], "the table should hold ordinary cells, not a link")
    hands.key(app, "z", hands.CTRL)
    app.wait("S.source.includes('old words') && !S.source.includes('1,50')", 6, "one Ctrl+Z to bring the old table back")
    time.sleep(0.5)
    choose(app, "book.xlsx")
    app.wait(f"{MENU}.length === 2", 8, "the sheets of the workbook")
    check(app.js(MENU) == ["Sales & more", "النتائج"], app.js(MENU))
    time.sleep(0.5)
    hands.click(app, "document.querySelectorAll('.menu:not(.leaving) button')[1]")
    app.wait("S.source.includes('أحمد')", 8, "the picked sheet")
    app.js("document.querySelector('#toast .toast-act').click(); 0")
    app.wait("S.source.includes('old words') && !S.source.includes('أحمد')", 6, "Undo in the message to bring the old table back")
    check(app.errors() == "[]", app.errors())


def test_messy_files_keep_what_the_cells_say(app):
    before = start(app)
    names = ["quotes.csv", "arabic.csv", "french.csv", "wide.csv", "tabs.tsv", "uneven.csv", "open.csv"]
    drop(app, *paragraph(app, "Newcomen", 3, 10), *names)
    made = [rows(block["text"]) for block in landed(app, before, len(names), "a table for each dropped file")]
    check(made[1] == [line.split(",") for line in ARABIC.split()], made[1])
    check(made[2] == [line.split(";") for line in FRENCH.split()], made[2])
    check(made[3] == [["Name", "Value"], ["أحمد", "5"]], made[3])
    check(made[4] == [["A", "B", "C"], ["1", "2,5", "3"], ["4", "", "6"]], made[4])
    check(made[5] == [["a", "b", "c", ""], ["1", "2", "", ""], ["3", "4", "5", "6"]], made[5])
    check(made[6] == [["p", "q"], ["1", '"never closed'], ["2", "x"]], made[6])
    body = compile_text(app.essay)[2]
    printed = [unescape(re.sub(r"<[^>]+>", "", cell)).replace("\u00a0", " ").strip() for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", body, re.S)]
    for words in ("Smith, John", 'He said "hi" and left', "C:\\temp\\new", "a|b|c", "_draft_ *x* $5 [a] @sam1 `k`", "<<", "^^", ">>"):
        check(words.replace('"', "") in [cell.replace("\u201c", "").replace("\u201d", "").replace('"', "") for cell in printed], f"{words!r} should print as it was: {printed[:16]}")
    check(printed.count("--") + printed.count("\u2013") == 3, f"a row of dashes should stay a row: {printed[:16]}")
    check(app.errors() == "[]", app.errors())


def test_excel_cells_look_as_in_excel(app):
    before = start(app)
    drop(app, *paragraph(app, "Newcomen", 3, 10), "book.xlsx")
    app.wait(f"{MENU}.length === 2", 8, "the sheets of the workbook")
    check(app.js(MENU) == ["Sales & more", "النتائج"], f"empty and hidden sheets stay out: {app.js(MENU)}")
    time.sleep(0.5)
    hands.click(app, "document.querySelectorAll('.menu:not(.leaving) button')[0]")
    [block] = landed(app, before, 1, "the first sheet")
    check(rows(block["text"]) == [["Results", "<<", "<<", "<<"], ["23/12/2026", "25.6%", "00042", "a\\|b"]], block["text"])


def test_long_and_wrong_files_say_so(app):
    before = start(app)
    source = app.js("S.source")
    x, y = paragraph(app, "Newcomen", 3, 10)
    for name, words in (("empty.csv", "empty.csv is empty"), ("wrong.csv", "Choose a .csv or Excel file"), ("old.xls", "Save it in Excel as .xlsx first")):
        drop(app, x, y, name)
        app.wait(f"{TOAST}.includes({json.dumps(words)})", 6, f"a clear message for {name}")
        check(app.js("S.source") == source, f"{name} should change nothing")
    drop(app, x, y, "long.csv")
    app.wait(f"{TOAST}.includes('First 1,000 of 5,001 rows added')", 15, "a note that only part of a long file came in")
    check(len(rows(added(app, before)[0]["text"])) == 1000, "a long file should bring its first 1,000 rows")
    check(app.errors() == "[]", app.errors())


def test_a_dropped_file_lands_where_it_was_dropped(app):
    before = start(app)
    drop(app, *paragraph(app, "Newcomen", 200, 40), "plain.csv")
    [block] = landed(app, before, 1, "a table inside the paragraph")
    check(block["before"].startswith("Newcomen") and len(block["before"]) < 200, f"the table should split the paragraph where it was dropped: {block}")
    undone(app, before, "the dropped table")
    spot = paragraph(app, "Newcomen", 0, 40)
    left = app.js("document.querySelector('.ProseMirror').getBoundingClientRect().left")
    drop(app, left - 40, spot[1], "plain.csv")
    [block] = landed(app, before, 1, "a table from a drop beside the page")
    check(block["before"].startswith("Newcomen"), f"a drop beside the page should land at that height: {block}")
    first = app.js(BLOCKS)
    app.wait("!!SHEET.root", 8, "the open table")
    drop(app, *app.js("(() => { const box = SHEET.root.querySelector('td[data-r=\"2\"]').getBoundingClientRect(); return [box.left + 8, box.top + 8]; })()"), "arabic.csv")
    [block] = landed(app, first, 1, "a second table from a drop on an open one")
    check("أحمد" in block["text"] and any("Cairo" in one["text"] for one in app.js(BLOCKS)), "a drop on a table should add a table beside it, never replace it")
    check(app.errors() == "[]", app.errors())


def test_a_drop_in_the_print_view_adds_a_table(app):
    before = start(app)
    app.js("[...document.querySelectorAll('.view-opt')].find((button) => button.textContent.includes('Print')).click(); 0")
    app.wait("!FLOW.on && document.querySelectorAll('.hit').length > 5", 15, "the print view")
    time.sleep(1.5)
    spot = app.js("(() => { const box = [...document.querySelectorAll('.hit')].map((hit) => hit.getBoundingClientRect()).find((r) => r.top > 120 && r.bottom < innerHeight - 80 && r.height > 20); return [box.left + 40, box.top + 10]; })()")
    drop(app, *spot, "plain.csv")
    app.wait(f"{BLOCKS}.length === {len(before) + 1} && S.source.includes('| Ada | Cairo | 12 |')", 10, "a table from a drop in the print view")
    app.js("[...document.querySelectorAll('.view-opt')].find((button) => button.textContent.includes('Edit')).click(); 0")
    app.wait("FLOW.on", 15, "the edit view")


def test_a_dropped_picture_lands_once(app):
    before = start(app)
    drop(app, *paragraph(app, "Newcomen", 200, 40), "blue.png")
    app.wait(f"{BLOCKS}.length > {len(before)}", 12, "the dropped picture")
    time.sleep(2)
    app.settled()
    made = added(app, before)
    check(len(app.js(BLOCKS)) == len(before) + 1 and len(made) == 1, f"one dropped picture should land once: {made}")
    check(made[0]["before"].startswith("Newcomen"), f"the picture should land where it was dropped: {made}")


def test_insert_in_the_files_window_gives_the_same_cells(app):
    before = start(app)
    app.js(f"openFiles({{ start: {json.dumps(str(FILES))} }}); 0")
    find = "[...document.querySelectorAll('.fv-card')].find((card) => card.textContent.includes('arabic'))"
    app.wait(f"Boolean({find})", 15, "the files")
    time.sleep(0.8)
    app.js(f"{find}.scrollIntoView({{ block: 'center' }}); 0")
    time.sleep(0.4)
    hands.click(app, find)
    time.sleep(0.4)
    hands.click(app, "[...document.querySelectorAll('.fv-acts button')].find((button) => button.textContent.trim() === 'Insert')")
    [block] = landed(app, before, 1, "the table from the files window")
    check(rows(block["text"]) == [line.split(",") for line in ARABIC.split()] and "src:" not in block["text"], block["text"])
    check(not app.js("Boolean(document.querySelector('.fv-card'))"), "the files window should close")


def test_a_phone_fills_a_table_from_its_more_menu(app):
    before = start(app)
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": False})
    try:
        app.wait("document.documentElement.classList.contains('phone')", 8, "the phone layout")
        time.sleep(1)
        app.js("flowInsertTemplate(TEMPLATES.find((item) => item.id === 'table')); 0")
        app.wait("document.documentElement.classList.contains('phone-grid') && !!SHEET.root", 15, "a new table on a phone")
        time.sleep(1.2)
        app.js(f"localStorage.setItem('studio.pick.data', {json.dumps(str(FILES))}); SHEET.root.querySelector('.sheet-more').click(); 0")
        app.wait(f"{MENU}.includes('From a file')", 6, "From a file in the table menu")
        time.sleep(0.5)
        app.js("[...document.querySelectorAll('.menu:not(.leaving) button')].find((button) => button.textContent.includes('From a file')).click(); 0")
        app.wait(picker_in(FILES), 15, "the file window")
        time.sleep(0.6)
        picker_card(app, "plain.csv")
        picker_card(app, "plain.csv", "dblclick")
        app.wait("S.source.includes('| Ada | Cairo | 12 |')", 10, "the cells from the file")
        time.sleep(0.6)
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
        hands.normal_window(app)
    check(len(app.js(BLOCKS)) == len(before) + 1, "the file should fill the same table")
    errors = [error for error in json.loads(app.errors()) if "ResizeObserver loop" not in error]
    check(not errors, errors)


def test_linked_data_opens_in_any_encoding(app):
    before = start(app)
    assets = app.folder / "assets"
    assets.mkdir(exist_ok=True)
    for name, words in (("arabic.csv", "أحمد"), ("book.xlsx", "23/12/2026")):
        (assets / name).write_bytes((FILES / name).read_bytes())
        app.js(f"flowInsertBlocks([':::table', 'src: assets/{name}', ':::'], 'table'); 0")
        app.wait("Boolean(document.querySelector('#panel .table-edit-data'))", 10, f"Edit data for {name}")
        time.sleep(0.8)
        app.settled()
        hands.click(app, "document.querySelector('#panel .table-edit-data')")
        app.wait(f"S.source.includes({json.dumps(words)}) && !S.source.includes('src: assets/{name}')", 8, f"the cells of {name}")
        time.sleep(0.6)
        app.settled()
        hands.key(app, "z", hands.CTRL)
        app.wait(f"S.source.includes('src: assets/{name}')", 6, "Ctrl+Z to bring the link back")
        time.sleep(0.5)
        app.settled()
    check(len(added(app, before)) == 2, "both linked tables should still be there")


def test_file_previews_read_old_windows_files(app):
    from browse import sheet_rows

    check(sheet_rows(FILES / "arabic.csv")["table"][1] == ["أحمد", "القاهرة", "17"], sheet_rows(FILES / "arabic.csv"))
    check(sheet_rows(FILES / "french.csv")["table"][2] == ["Jürgen", "Köln", "16"], sheet_rows(FILES / "french.csv"))


def test_a_slow_file_lands_only_in_its_own_document(app):
    before = start(app)
    app.js("window.__take = tableTake; tableTake = async (...args) => { await new Promise((done) => setTimeout(done, 1500)); return __take(...args); }; 0")
    app.js("tableInsert([new File(['Name,Score\\nAda,12\\n'], 'late.csv', { type: 'text/csv' })]); 0")
    path = app.essay.with_name("Next.txt")
    path.write_text("title: Next\n---\n\nTiny.\n", encoding="utf-8")
    app.js("openPath(" + json.dumps(str(path)) + "); 0")
    app.wait("FLOW.loadedPath === S.path && FLOW.editor.state.doc.textContent.includes('Tiny.')", 20, "the next document")
    time.sleep(2.5)
    app.js("tableTake = window.__take; 0")
    check("Ada" not in app.js("S.source") and "Ada" not in path.read_text(encoding="utf-8"), "a file dropped in one document must not land in another")
    check(app.errors() == "[]", app.errors())


TESTS = [
    test_the_table_settings_fill_a_table_from_a_file,
    test_messy_files_keep_what_the_cells_say,
    test_excel_cells_look_as_in_excel,
    test_long_and_wrong_files_say_so,
    test_a_dropped_file_lands_where_it_was_dropped,
    test_a_drop_in_the_print_view_adds_a_table,
    test_a_dropped_picture_lands_once,
    test_insert_in_the_files_window_gives_the_same_cells,
    test_a_phone_fills_a_table_from_its_more_menu,
    test_linked_data_opens_in_any_encoding,
    test_file_previews_read_old_windows_files,
    test_a_slow_file_lands_only_in_its_own_document,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    app = None
    passed = failed = 0
    started = time.time()
    try:
        for test in chosen:
            began = time.time()
            name = test.__name__[5:]
            try:
                app = app or App()
                test(app)
                passed += 1
                print(f"  pass  {name}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {name}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"\n{passed} passed, {failed} failed in {time.time() - started:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
