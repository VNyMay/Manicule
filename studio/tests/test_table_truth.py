import html
import json
import random
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))

import docx
from e2e import App
from lib import docx_export
from lib.docx_import import import_docx
from lib.parse import compile_text
from lib.tables import decimals_map, format_cell
from test_held_places import HEAD, check, edit_table, no_errors, opened, rows_of, saved, type_cell


PIECES = ["-", "- -", "--", "---", ":-:", ": - :", "|", "||", "^^", "<<", ">>", ":::", ":::table", "%", "%%", "%% x", "\\", "\\\\", "{", "}", "{bold}", "[a]{fill=#f00}", "[b](c)", "=", "==", "a = b", "*", "**", "* x", "_", "_x_", "#", "`", "~~", "&amp;", "<b>", '"', "'", "5\" x", "مرحبا", "سطر (١)", "שלום", "é", "1e5", "±", "3 ± 0.1", "word", "two words", "key: value", "caption: x", ",", ";", "a,b", "...", "^[n]", "!", "//", "1.", "+", "/"]
LONE = ["-", "- -", "--", "---", "-- -", ":-", ":-:", "- - -", "^^", "<<", ">>", "|", "\\", "*", "%", "%%", ":::", "=", "{}", "[]", "[]{}", "#", "`", "~", "_", "&", "<", "\"", "مرحبا"]


def spoken(text):
    for old, new in (("\u2014", "---"), ("\u2013", "--"), ("\u2026", "..."), ("\u201c", '"'), ("\u201d", '"'), ("\u2018", "'"), ("\u2019", "'"), ("\u00a0", " ")):
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", re.sub("[\u200b-\u200f\u2060-\u2069\ufeff]", "", text)).strip()


def printed(path):
    body = compile_text(path)[2]
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S)
    return [[spoken(html.unescape(re.sub(r"<[^>]+>", "", cell))) for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)] for row in rows]


def shown(app):
    return [[spoken(cell) for cell in row] for row in app.js("[...SHEET.root.querySelectorAll('.sheet-table tr:not(.sheet-handles)')].map((row) => [...row.querySelectorAll('td[data-r]')].map((td) => td.textContent))")]


def trip(app, name, rows, body):
    path = opened(app, name, f"{HEAD}:::table\n---\n{body}\n:::\n")
    edit_table(app)
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            type_cell(app, r, c, text)
    app.js("document.activeElement.blur(); 0")
    saved(app)
    wanted = [[spoken(cell) for cell in row] for row in rows]
    opened(app, "between.txt", HEAD)
    opened_again = path.read_text(encoding="utf-8")
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait(f"FLOW.loadedPath === S.path && S.path.endsWith({json.dumps(name)}) && S.pages.length && !S.dirty && S.lastSent === S.source", 40, "the table again")
    time.sleep(0.8)
    edit_table(app)
    wrong = []
    for label, found in (("editor", shown(app)), ("print", printed(path))):
        if [len(row) for row in found] != [len(row) for row in wanted]:
            wrong.append((label, "shape", [len(row) for row in found]))
        wrong += [(label, *pair) for row, seen in zip(wanted, found) for pair in zip(row, seen) if pair[0] != pair[1]]
    check(not wrong, f"{name}: {wrong[:12]}\n{opened_again if len(wrong) > 40 else ''}")


def cells(seed, count, wide):
    dice = random.Random(seed)
    made = []
    for _ in range(count):
        row = []
        for _ in range(wide):
            style = dice.random()
            row.append(dice.choice(LONE) if style < 0.45 else "" if style < 0.55 else " ".join(dice.choice(PIECES) for _ in range(dice.randint(1, 4))))
        made.append(row if any(row) else [dice.choice(LONE), *row[1:]])
    return made


def test_any_text_in_a_cell_comes_back(app):
    trip(app, "dashes.txt", [["Item", "Value"], ["- -", ""], ["--", "- - -"], [":-", ":-:"], ["^^", "<<"], ["", ":::"]], "\n".join(["| a | b |", "|---|---|", *["| c | d |"] * 5]))
    for seed in (3, 11):
        trip(app, f"cells{seed}.txt", cells(seed, 8, 3), "\n".join(["| a | b | c |", "|---|---|---|", *["| d | e | f |"] * 7]))
    no_errors(app)


def test_any_text_in_a_comma_table_comes_back(app):
    trip(app, "firsts.txt", [["Name"], ["%% x"], [":::"], ["| a"], ["---"], ["```"], ["// y"], ["z"]], "\n".join(["a", *["b"] * 7]))
    trip(app, "commas.txt", cells(5, 8, 3), "\n".join(["a,b,c", *["d,e,f"] * 7]))
    no_errors(app)


def test_tables_from_other_places_keep_rows_of_dashes(app):
    app.fresh()
    made = app.js("(() => { const box = document.createElement('div'); box.innerHTML = flowPasteTables('<table border=1><tr><th>Item</th><th>Value</th></tr><tr><td>- -</td><td></td></tr><tr><td>^^</td><td>--</td></tr></table>'); return box.querySelector('[data-fb]').dataset.src; })()")
    check(len(app.js(f"parseGrid({json.dumps(made.splitlines())}).rows")) == 3 and app.js(f"MERGE_MARKS.has(parseGrid({json.dumps(made.splitlines())}).rows[2][0])") is False, f"a pasted table: {made}")
    check(app.js("parseGrid(tableLines([['Item', 'Value'], ['- -', ''], ['b', '1']], { flat: false, names: false })).rows.length") == 3, "a table from a file")
    folder = Path(tempfile.mkdtemp(prefix="manicule-truth-"))
    book = docx.Document()
    grid = book.add_table(rows=3, cols=2)
    for r, row in enumerate((("Item", "Value"), ("- -", ""), ("b", "1"))):
        for c, text in enumerate(row):
            grid.cell(r, c).text = text
    book.save(folder / "in.docx")
    made, _ = import_docx(folder / "in.docx", folder / "out")
    check(len(printed(made)) == 3, f"a table from Word: {made.read_text(encoding='utf-8')}")


LOOKS = [["group: #1"], ["group: Team"], ["decimals: 1"], ["sci: 2"], ["group-digits: 5"], ["thousands: yes"], ["group: #1", "decimals: #2=2", "style: grid"], ["total: yes", "group: #1"]]
ODD = ["| [A]{fill=#ff0000} | 1.123456789 | x |", "| [A]{fill=#00ff00} | -0.5 | [y]{fill=#eeeeee bold} |", "| A | 1e-9 | \\*z |", "| ^^ | 12345.678 | a  b |", "| [B]{bold} | 5e-3 | [ ]{} |", "| [B]{bold fill=#123456} | +7.25 | $\\frac{1}{2}$ |", "| B | 100 | <<|"]


def test_a_look_never_changes_what_is_stored(app):
    for number, look in enumerate(LOOKS):
        body = ["| Team | Score | Note |", "| --- | --- | --- |", *ODD]
        opened(app, f"look{number}.txt", HEAD + "\n".join([":::table", *look, "---", *body, ":::", ""]))
        edit_table(app)
        type_cell(app, 1, 1, "3")
        app.js("caretPlace(cellAt(5, 2), null); 0")
        time.sleep(0.5)
        want = [["Team", "Score", "Note"], *[[part.strip() for part in re.split(r"(?<!\\)\|", line.strip("|"))] for line in ODD]]
        want[1][1] = "3"
        now = [[part.strip() for part in re.split(r"(?<!\\)\|", line[1:-1])] for line in rows_of(saved(app))]
        check(now == want, f"{look}: only the edited cell changes: {[pair for pair in zip(want, now) if pair[0] != pair[1]]}")
    no_errors(app)


def test_a_grouped_label_is_one_cell_with_its_own_colours_below(app):
    body = ["| Team | Score |", "| --- | --- |", "| [A]{fill=#ff0000} | 1 |", "| [A]{fill=#00ff00} | 2 |", "| B | 3 |"]
    opened(app, "label.txt", HEAD + "\n".join([":::table", "group: #1", "---", *body, ":::", ""]))
    edit_table(app)
    check(app.js("cellAt(2, 0) === cellAt(1, 0) && cellAt(1, 0).rowSpan") == 2, "equal labels show as one cell")
    type_cell(app, 1, 0, "North")
    time.sleep(0.4)
    check(rows_of(saved(app))[1:3] == ["| [North]{fill=#ff0000} | 1 |", "| [North]{fill=#00ff00} | 2 |"], f"a new name reaches every row and leaves the colours: {rows_of(app.js('S.source'))}")
    app.js("SHEET.picked = new Set(); caretPlace(cellAt(1, 0), null); 0")
    check(not app.js("canUnmerge()"), "a label shown once is not a merged cell")
    app.js("SHEET.picked = new Set(['1,0', '2,0']); unmergeCells(); 0")
    time.sleep(0.4)
    check(rows_of(saved(app))[2] == "| [North]{fill=#00ff00} | 2 |", "and splitting it takes no words away")
    app.js("SHEET.picked = new Set(); caretPlace(cellAt(1, 1), null); changeShape('rowBelow'); 0")
    time.sleep(0.6)
    check([line.split("|")[1].strip()[1:6] for line in rows_of(saved(app))[1:4]] == ["North"] * 3, f"a row added inside joins its group: {rows_of(app.js('S.source'))}")
    app.js("SHEET.picked = new Set(); SHEET.active = cellAt(1, 0); restyle({ key: 'fill', value: '#abcdef' }); 0")
    time.sleep(0.4)
    check(app.js("S.source").count("fill=#abcdef") == 3, "a colour picked for the label is for all its rows")
    no_errors(app)


NUMBERS = ["5e-3", "4.9e-3", "0.005", "0.0049", "-0.005", "-0.004", "-0", "-0.5", "+0.5", "+5e3", "2.345", "2.355", "2.5", "3.5", "1e30", "1e28", "1e29", "123e26", "1e-400", "1e400", "-1e-400", "0e5", "0e-9", "1e100000", "1e-100000", "-1e-100000", "123456789012345678901234567890.125", "0.1234567890123456789012345678901234567890", "3.4494897427831780981", "-3.4494897427831780981e-7", "007", "1234567.891", "-1234.5", "1500e3", "1.5e3", "-1.5e-3", "9.996", "9.9999e4", "0.0001e7", "3,14", "1,204", "5%", "12.5 ± 0.3", "−7.25", "–7.25", "—7", "5e−3", "٣.٤٥٦", "٣٫٤٥", "$9.996\\times 10^{-7}$", "$0.0001\\times 10^{5}$", "$-3.385\\times 10^{-65}$", "$+1.5\\times 10^{3}$", ".5", "5.", "1e", "0x10", "word", ""]
WAYS = [["decimals: 0"], ["decimals: 2"], ["decimals: ٢"], ["decimals: #2=14"], ["decimals: 4000"], ["sci: 3"], ["sci: 0"], ["sci: 1"], ["sci: 4000"], ["thousands: yes"], ["thousands: yes", "decimals: 1"], ["group-digits: 5"], ["group-digits: 3", "decimals: 9"], ["group-digits: -3"]]


def test_a_huge_power_never_stops_the_table(app):
    table = ":::table\n{}\n---\n| Sample | Value |\n| --- | --- |\n| A | {} |\n:::\n"
    opened(app, "power.txt", HEAD + table.format("sci: 3", "1e3"))
    edit_table(app)
    took, shown_as = app.js("(() => { const began = performance.now(); const made = sheetFormat()('1e5000000', 1); return [performance.now() - began, made]; })()")
    check(took < 60 and shown_as == "$1.00\\times 10^{5000000}$", f"the size of a power costs nothing: {took:.0f} ms, {shown_as[:60]}")
    for way in ("sci: 3", "decimals: 2"):
        opened(app, "huge.txt", HEAD + table.format(way, "1e10000000000000000"))
        edit_table(app)
        check(shown(app)[1][1] == "1e10000000000000000", f"{way}: a number past counting stays as typed: {shown(app)[1][1][:60]}")
    no_errors(app)


def test_the_table_the_page_and_word_write_one_number(app):
    opened(app, "numbers.txt", HEAD + "\n".join([":::table", "---", "| n | v |", "|---|---|", *[f"| {at} | {number} |" for at, number in enumerate(NUMBERS)], ":::", ""]))
    edit_table(app)
    wrong = []
    for way in WAYS:
        started = time.time()
        seen = app.js(f"['decimals', 'sci', 'thousands', 'group-digits'].forEach((key) => rowSet(S.panel.model, key, '')); {json.dumps(way)}.forEach((text) => {{ const at = text.indexOf(':'); rowSet(S.panel.model, text.slice(0, at), text.slice(at + 1).trim()); }}); (() => {{ const format = sheetFormat(); return SHEET.grid.rows.slice(1).map((row) => format ? format(row[1], 1) : row[1]); }})()")
        check(time.time() - started < 5, f"{way} should be quick")
        spec = dict(text.split(": ") for text in way)
        digits = decimals_map(spec.get("decimals"), ["n", "v"], None, "").get(1)
        sci = decimals_map(spec.get("sci"), ["n", "v"], None, "").get(1)
        wanted = ["0" if digits is not None and re.fullmatch(r"[-+−]?0+(?:\.0+)?", number) else format_cell(number, digits, "thousands" in spec, sci, int(spec.get("group-digits", 0))) for number in NUMBERS]
        wrong += [(way, *trio) for trio in zip(NUMBERS, seen, wanted) if trio[1] != trio[2]]
    check(not wrong, f"{len(wrong)} differ: {wrong[:10]}")
    no_errors(app)


def test_numbers_print_with_the_value_they_have(app):
    for number, way, wanted in (
        ("5e-3", {"digits": 2}, "0.01"),
        ("-0.5", {"digits": None, "thousands": True}, "−0.5"),
        ("-1234.5", {"digits": None, "thousands": True}, "−1,234.5"),
        ("5e3", {"digits": None, "thousands": True}, "5e3"),
        ("1e30", {"digits": 2}, r"$1.00\times 10^{30}$"),
        ("1e20", {"digits": 1}, "100000000000000000000.0"),
        ("+0.25", {"digits": 1}, "+0.3"),
        ("2.345", {"digits": None, "sci": 3}, r"$2.35\times 10^{0}$"),
        ("1e10000000000000000", {"digits": 2}, "1e10000000000000000"),
        ("$0.0001\\times 10^{5}$", {"digits": 2}, r"$1.00\times 10^{1}$"),
        ("-1.5e-3", {"digits": None}, "−1.5e−3"),
    ):
        made = format_cell(number, way["digits"], way.get("thousands", False), way.get("sci"))
        check(made == wanted, f"{number} {way} is {made}, not {wanted}")


def test_one_value_on_screen_page_and_word(app):
    path = opened(app, "value.txt", HEAD + "\n".join([":::table", "decimals: 2", "---", "| Test | Value |", "|---|---|", "| A | 5e-3 |", "| B | -2.345 |", "| C | -0.5 |", ":::", ""]))
    edit_table(app)
    app.js("caretPlace(cellAt(1, 0), null); 0")
    time.sleep(0.4)
    seen = [row[1] for row in shown(app)[1:]]
    page = [row[1] for row in printed(path)[1:]]
    docx_export.export(path, path.with_suffix(".docx"), comments=False)
    word = [row.cells[1].text.strip() for row in docx.Document(path.with_suffix(".docx")).tables[-1].rows[1:]]
    check(seen == page == word == ["0.01", "−2.35", "−0.50"], f"screen {seen}, page {page}, Word {word}")


def test_a_quote_mark_in_a_cell_never_stops_the_table(app):
    opened(app, "quote.txt", HEAD + ":::table\n---\n| Item | Value |\n| --- | --- |\n| 5\" screen | 3 |\n| other | 12 |\n:::\n")
    edit_table(app)
    app.js("caretPlace(cellAt(2, 1), null); changeShape('rowBelow'); 0")
    time.sleep(0.8)
    check(app.js("SHEET.root.querySelectorAll('td[data-r]').length") == 8 and saved(app).count("\n|") == 5, "the new row is shown and saved")
    no_errors(app)


def test_a_full_table_has_the_letters_of_its_page(app):
    names = [f"Measurement{n}" for n in range(1, 11)]
    path = opened(app, "wide.txt", HEAD + "\n".join([":::table", "---", f"| {' | '.join(names)} |", f"|{'---|' * 10}", f"| {' | '.join(['123.4567'] * 10)} |", ":::", ""]))
    edit_table(app)
    want = float(re.search(r"--tbl:([\d.]+)pt", compile_text(path)[2]).group(1))
    check(abs(app.js("parseFloat(SHEET.root.style.getPropertyValue('--sheet-pt'))") - want) < 0.6, f"the page has {want} pt, the table {app.js('SHEET.root.style.getPropertyValue(`--sheet-pt`)')}")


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
