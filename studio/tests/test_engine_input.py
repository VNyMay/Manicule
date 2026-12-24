import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

from lib.parse import compile_text

TEXT = "# Caf\u00e9 na\u00efve\nR\u00e9sum\u00e9 \u2013 \u201cquoted\u201d text.\n"
TABLE = "Name,Price\nCr\u00e8me,4\nPi\u00f1a,5\n"


def check(path):
    return subprocess.run([sys.executable, str(ENGINE / "build.py"), str(path), "--check"], capture_output=True, text=True, encoding="utf-8")


def test_documents_in_any_windows_encoding_open():
    folder = Path(tempfile.mkdtemp())
    for name, data in (("ansi.txt", TEXT.encode("cp1252")), ("wide.txt", TEXT.encode("utf-16")), ("bom.txt", TEXT.encode("utf-8-sig"))):
        (folder / name).write_bytes(data)
        done = check(folder / name)
        assert "Traceback" not in done.stderr, f"{name}: {done.stderr[-300:]}"
        assert done.returncode == 0, f"{name}: {done.stdout[-200:]} {done.stderr[-200:]}"
        body = compile_text(folder / name)[2]
        assert "Caf\u00e9" in body and "R\u00e9sum\u00e9" in body, f"{name}: text not decoded"


def test_data_and_music_files_in_any_encoding_open():
    folder = Path(tempfile.mkdtemp())
    (folder / "prices.csv").write_bytes(TABLE.encode("cp1252"))
    (folder / "wide.csv").write_bytes(TABLE.encode("utf-16"))
    (folder / "tune.abc").write_bytes("X:1\nT:Caf\u00e9\nK:C\nCDEF|\n".encode("cp1252"))
    (folder / "doc.txt").write_text("# Data\n:::table\nsrc: prices.csv\n:::\n\n:::table\nsrc: wide.csv\n:::\n\n:::music\nsrc: tune.abc\n:::\n", encoding="utf-8")
    done = check(folder / "doc.txt")
    assert "Traceback" not in done.stderr, done.stderr[-300:]
    assert done.returncode == 0, done.stdout[-300:]
    body = compile_text(folder / "doc.txt")[2]
    assert body.count("Cr\u00e8me") == 2 and body.count("Pi\u00f1a") == 2, "table data not decoded"


def test_arabic_data_files_from_windows_open():
    folder = Path(tempfile.mkdtemp())
    (folder / "names.csv").write_bytes("\u0627\u0644\u0627\u0633\u0645,\u0627\u0644\u0639\u0645\u0631\n\u0623\u062d\u0645\u062f,17\n".encode("cp1256"))
    (folder / "prices.csv").write_bytes(TABLE.encode("cp1252"))
    (folder / "doc.txt").write_text("# Data\n:::table\nsrc: names.csv\n:::\n\n:::table\nsrc: prices.csv\n:::\n", encoding="utf-8")
    body = compile_text(folder / "doc.txt")[2]
    assert "\u0623\u062d\u0645\u062f" in body and "\u0627\u0644\u0639\u0645\u0631" in body, "Arabic data not decoded"
    assert "Cr\u00e8me" in body and "Pi\u00f1a" in body, "French and Spanish data should stay as they are"


def test_a_wide_table_never_shrinks_the_essay():
    import pymupdf

    folder = Path(tempfile.mkdtemp())
    names = "Country Region Population Growth Age Urban Expectancy Income Literacy Internet Unemployment Emissions Forest Exports Imports Currency Capital Language Independence Government".split()
    row = "Egypt Africa 114535772 1.57% 24.5 43.1% 70.2 Lower 74.5% 81.9% 7.0% 2.33 0.05% 53278000000 88210000000 Pound Cairo Arabic 1922 Republic".split()
    table = "\n".join(f"| {' | '.join(cells)} |" for cells in (names, ["---"] * 20, row, row))
    (folder / "doc.txt").write_text(f"cover: no\ncontents: no\nfont-size: 11\n---\n# Data\nPlain words.\n\n:::table\n{table}\n:::\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(ENGINE / "build.py"), str(folder / "doc.txt"), str(folder / "doc.pdf")], capture_output=True, text=True, encoding="utf-8")
    assert (folder / "doc.pdf").is_file(), done.stdout[-300:] + done.stderr[-300:]
    pages = list(pymupdf.open(folder / "doc.pdf"))
    spans = [span for page in pages for block in page.get_text("dict")["blocks"] for row in block.get("lines", []) for span in row["spans"]]
    size = [span["size"] for span in spans if "Plain words" in span["text"]]
    assert size and abs(size[0] - 11) < 0.2, f"a wide table should not shrink the words around it: {size}"
    assert max(span["bbox"][2] for span in spans) <= pages[0].rect.width - 60, "the table should stay inside the margins"
    text = "".join("".join(page.get_text().split()) for page in pages)
    assert "Republic" in text and "Government" in text, "the last column should print"
    assert "too wide for the page" in done.stdout + done.stderr, "Check should say the words print small"


def test_a_wide_table_fits_its_letters_to_the_page():
    folder = Path(tempfile.mkdtemp())
    table = "\n".join(["| " + " | ".join(f"Heading {number} longer" for number in range(9)) + " |", "|" + " --- |" * 9, "| " + " | ".join(f"Cell {number} longwords" for number in range(9)) + " |"])
    sizes = {}
    for size, chosen in ((9, ""), (12, ""), (14, ""), (12, "table-size: 7\n")):
        (folder / "doc.txt").write_text(f"font-size: {size}\n{chosen}---\n# Data\n\n{table}\n", encoding="utf-8")
        found = re.search(r"--tbl:([\d.]+)pt", compile_text(folder / "doc.txt")[2])
        sizes[size, chosen] = float(found.group(1)) * size / 12 if found else None
    assert sizes[9, ""] is None or sizes[9, ""] > 7, f"a table that fits at 9 pt should not shrink: {sizes}"
    assert sizes[12, ""] and sizes[14, ""] and abs(sizes[14, ""] - sizes[12, ""]) < 0.3, f"the room on the page is the same at every text size: {sizes}"
    assert sizes[12, "table-size: 7\n"] is None or sizes[12, "table-size: 7\n"] <= 7, f"a wide table should never print larger than a small one: {sizes}"


def test_exports_name_the_author_and_space_bookmarks():
    import docx
    import pymupdf

    from lib import docx_export

    folder = Path(tempfile.mkdtemp())
    source = folder / "doc.txt"
    source.write_text(
        "title: Iron Roads\nauthor: [Ada **Lane**]{font=Cambria}\ndate: [12 *May* 2026]{size=12}\ncover: no\ncontents: no\nheader: {author} | {date}\nfooter: {author}\nheading-numbers: yes\n---\n# One\n\nText.\n\n## Part *two*\n\nMore.\n",
        encoding="utf-8",
    )
    done = subprocess.run([sys.executable, str(ENGINE / "build.py"), str(source), str(folder / "doc.pdf")], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, f"{done.stdout[-300:]} {done.stderr[-300:]}"
    with pymupdf.open(folder / "doc.pdf") as doc:
        assert doc.metadata.get("author") == "Ada Lane", f"PDF author: {doc.metadata.get('author')!r}"
        header = doc[0].get_text().replace("\xa0", " ")
        marks = [entry[1] for entry in doc.get_toc()]
    assert marks == ["1 One", "1.1 Part two"], f"bookmarks: {marks}"
    assert "Ada Lane" in header and "12 May 2026" in header, f"header values: {header[:200]!r}"
    assert not any(mark in header for mark in ("]{", "**", "*May*")), f"header markup: {header[:200]!r}"
    docx_export.export(source, folder / "doc.docx")
    made = docx.Document(str(folder / "doc.docx"))
    assert made.core_properties.author == "Ada Lane", f"Word author: {made.core_properties.author!r}"
    stories = [story for section in made.sections for story in (section.header, section.footer) if not story.is_linked_to_previous]
    furniture = [" ".join(paragraph.text.split()) for story in stories for paragraph in story.paragraphs if paragraph.text.strip()]
    assert "Ada Lane 12 May 2026" in furniture and "Ada Lane" in furniture, f"Word header and footer: {furniture}"
    assert not any(mark in line for line in furniture for mark in ("]{", "**", "*May*")), f"Word furniture markup: {furniture}"


def test_options_on_the_block_line_are_read():
    folder = Path(tempfile.mkdtemp())
    (folder / "sales.csv").write_text("Year,Sales\n2020,4\n2021,7\n", encoding="utf-8")
    (folder / "doc.txt").write_text(
        '# Data\n\n:::chart type=bar data=sales.csv x=Year y=Sales caption="Sales by year"\n:::\n\n'
        ":::table src=sales.csv caption='Yearly sales'\n:::\n\n:::chart data=gone.csv\n:::\n\n:::code python\nprint(1)\n:::\n",
        encoding="utf-8",
    )
    _, _, body, _, report = compile_text(folder / "doc.txt")
    assert "Sales by year" in body and "Yearly sales" in body, "options on the ':::' line were dropped"
    assert any("gone.csv" in error for error in report.errors), f"missing data file not an error: {report.errors} {report.warnings}"
    assert not any("is empty" in warning for warning in report.warnings), report.warnings
    assert "print" in body and not report.errors[1:], report.errors


def test_titles_on_the_block_line_stay_titles():
    folder = Path(tempfile.mkdtemp())
    cases = {
        "steps E=mc2": ("Mix", "E: mc2"),
        "keypoints F=ma": ("- one", "F: ma"),
        "tip x=1": ("Body", "x: 1"),
        "warning title=Careful": ("Body", "title: Careful"),
        "chapter n=1": ("Text", "n: 1"),
        "appendix A=1": ("Text", "A: 1"),
        "sidebar k=v": ("Text", "k: v"),
        "code lang=python": ("print(1)", "lang: python"),
    }
    for head, (inner, moved) in cases.items():
        (folder / "doc.txt").write_text(f"# T\n\n:::{head}\n{inner}\n:::\n", encoding="utf-8")
        body = compile_text(folder / "doc.txt")[2]
        assert moved not in body, f"':::{head}' moved its title into the block"
        assert head.split(" ", 1)[1] in body, f"':::{head}' lost its title"


def test_block_lines_and_numbers_parse_in_linear_time():
    folder = Path(tempfile.mkdtemp())
    hostile = {
        "chart": ":::chart " + "a=" * 34 + "a (\n---\nk,v\na,1\n:::",
        "steps": ":::steps " + "a=" * 34 + "a (\nOne\n:::",
        "ymax": ":::chart\ntype: line\nymax: " + "1" * 6000 + "x\n---\nx,y\n1,2\n:::",
        "spaces": ":::chart\ntype: line\nymax: 1" + " " * 1500 + "x\n---\nx,y\n1,2\n:::",
        "long": ":::chart " + 'caption="x" ' * 4000 + "a=" * 20000 + "a (\n---\nk,v\na,1\n:::",
    }
    for name, text in hostile.items():
        (folder / "doc.txt").write_text(f"# T\n\n{text}\n", encoding="utf-8")
        started = time.time()
        compile_text(folder / "doc.txt")
        assert time.time() - started < 1, f"{name}: a hostile block line stalls the compile ({time.time() - started:.1f}s)"


def test_log_bars_with_a_zero_still_draw():
    folder = Path(tempfile.mkdtemp())
    for kind in ("bar", "hbar"):
        (folder / "doc.txt").write_text(f"# T\n\n:::chart\ntype: {kind}\nylog: yes\n---\nk,v\na,0\nb,5\nc,50\n:::\n", encoding="utf-8")
        errors = compile_text(folder / "doc.txt")[4].errors
        assert not errors, f"{kind}: a zero bar on a log axis blocks the export: {errors}"


def test_missing_files_show_in_the_block():
    folder = Path(tempfile.mkdtemp())
    blocks = {
        "chart": ":::chart\ntype: bar\ndata: gone-chart.csv\n:::",
        "table": ":::table\nsrc: gone-table.csv\n:::",
        "figure": ":::figure\nsrc: gone-figure.png\ncaption: A picture\n:::",
        "code": ":::code\nsrc: gone-code.py\n:::",
        "area": ":::area\ndata: gone-area.csv\n:::",
    }
    (folder / "doc.txt").write_text("# Data\n\n" + "\n\n".join(blocks.values()) + "\n", encoding="utf-8")
    _, _, body, _, report = compile_text(folder / "doc.txt", None, True)
    for kind in blocks:
        assert any(f"gone-{kind}" in error for error in report.errors), f"{kind}: missing file is not an error"
        assert f'class="slot-box miss"><span>gone-{kind}' in body, f"{kind}: the block does not show the missing file"
    assert "slot-box miss" not in compile_text(folder / "doc.txt")[2], "missing-file box leaked into the printed document"


def test_hostile_chart_numbers_give_clear_errors():
    folder = Path(tempfile.mkdtemp())
    (folder / "doc.txt").write_text(
        "# Data\n\n:::chart\ntype: bar\n---\nk,v\na,1\nb,nan\nc,inf\n:::\n\n:::chart\ntype: hist\nbins: 100000000\n---\nv\n1\n2\n3\n:::\n\n"
        ":::chart\ntype: hist\nbins: nan\n---\nv\n1\n2\n:::\n\n:::chart\ntype: bar\n---\nk,v\na,1\nb,2\n:::\n",
        encoding="utf-8",
    )
    compiler, head, body, _, report = compile_text(folder / "doc.txt")
    assert all(job["spec"].get("bins") is None or job["spec"]["bins"] <= 500 for job in compiler.jobs if job["kind"] == "chart"), "bins not capped"
    assert any("'bins' must be a number" in error for error in report.errors), report.errors
    started = time.time()
    compiler.run_jobs(f"<html>{head}<body>{body}</body></html>", "Cambria")
    assert time.time() - started < 60, "a huge bin count stalls the build"
    assert not any("chart failed" in error for error in report.errors), f"one bad value broke every chart: {report.errors}"


def test_bad_chart_axes_are_plain_problems():
    folder = Path(tempfile.mkdtemp())
    (folder / "doc.txt").write_text(
        "# Data\n\n:::chart\ntype: bar\nymax: 1..2\nhline: . | limit\n---\nk,v\na,1\n:::\n\n"
        ":::chart\ntype: line\nxmin: 10\nxmax: 1\n---\nx,y\n1,2\n2,3\n:::\n\n:::chart\ntype: scatter\nylog: yes\n---\nx,y\n1,0\n2,5\n:::\n",
        encoding="utf-8",
    )
    errors = compile_text(folder / "doc.txt")[4].errors
    for said in ("'ymax' must be a number", "'hline' needs a number", "'xmin' must be less than 'xmax'", "'ylog' needs every y value above 0"):
        assert any(said in error for error in errors), f"missing: {said} in {errors}"
    for name, option in (("chart", "ratio: 1..2"), ("chart", "ratio: 3:0"), ("map", "focus: Egypt\nratio: 1..2"), ("filltable", "rows: inf"), ("flashcards", "cols: inf")):
        (folder / "doc.txt").write_text(f"# Data\n\n:::{name}\n{option}\n---\na,b\n1,2\n:::\n", encoding="utf-8")
        compile_text(folder / "doc.txt")


def test_empty_frameworks_say_their_names():
    folder = Path(tempfile.mkdtemp())
    doc = folder / "doc.txt"
    doc.write_text("title: Plans\n---\n\n# One\n\nText.\n\n:::swot\n:::\n\n:::pestle\n:::\n\n:::fsm\n:::\n", encoding="utf-8")
    said = [item.split(": ", 1)[-1] for item in compile_text(doc)[4].warnings if item.endswith(" is empty")]
    assert said == ["SWOT is empty", "PESTLE is empty", "State machine is empty"], said


def test_empty_blocks_leave_no_numbered_ghosts_in_check():
    from lib import checks

    folder = Path(tempfile.mkdtemp())
    doc = folder / "doc.txt"
    doc.write_text("title: Figures\n---\n\n# One\n\nText.\n\n:::figure\nsrc: a.png\ncaption: One.\n:::\n\n:::figures\n:::\n\n:::figures\n:::\n\n:::figures\n:::\n\n:::figure\n:::\n", encoding="utf-8")
    texts = [item["text"] for item in checks.run(doc, doc.read_text(encoding="utf-8"))["findings"]]
    ghosts = [text for text in texts if "has no caption" in text or "is never mentioned" in text]
    assert len(ghosts) == len(set(ghosts)), texts
    assert not any(text.startswith(("Figure 2", "Image has no caption")) for text in ghosts), texts


def test_only_reference_lines_hang_under_sources():
    folder = Path(tempfile.mkdtemp())
    doc = folder / "doc.txt"
    doc.write_text(
        "title: Refs\n---\n\n# One\n\nBody text.\n\n# Sources\n\nThese are the sources I used while writing, in plain prose.\n\nSmith, J. (2019). A book title. Publisher.\n\nDoe, A. (n.d.). A web page. Site.\n\nLee, K. 2021b. Another paper.\n",
        encoding="utf-8",
    )
    body = compile_text(doc)[2]
    assert "<p>These are the sources" in body, body[-600:]
    for name in ("Smith", "Doe", "Lee"):
        assert f'<p class="ref">{name}' in body, f"{name}: {body[-600:]}"


def test_the_welcome_example_prints_clean_tables():
    import re

    compiler, head, body, title, report = compile_text(ROOT / "examples" / "Welcome.txt")
    cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", body)
    assert cells and not any("|" in cell for cell in cells), cells
    assert not report.errors and not report.warnings, (report.errors, report.warnings)


FAKE_NPM = """
import sys, time
from pathlib import Path

home = Path(sys.argv[sys.argv.index("--prefix") + 1])
name = sys.argv[2].split("/")[1]
busy = home / "busy"
try:
    busy.open("x").close()
except FileExistsError:
    sys.exit(1)
time.sleep(0.3)
folder = home / "node_modules" / "@fontsource" / name
folder.mkdir(parents=True, exist_ok=True)
(folder / "package.json").write_text("{}")
busy.unlink()
"""


PLAIN = {
    "g = 9.81": "g = 9.81",
    "f = 1/T": "f = \\frac{1}{T}",
    "1/f = T": "\\frac{1}{f} = T",
    "f + g": "f + g",
    "(f - g)(x)": "\\left ( f - g \\right ) \\left ( x \\right )",
    "f(x) = 3": "f{\\left ( x \\right )} = 3",
    "f^2 = 4": "f^{2} = 4",
    "sin = 3/5": "\\sin = \\frac{3}{5}",
    "sin x = 1": "\\sin{x} = 1",
    "v = u + gt": "v = u + g t",
    "I = neAv": "I = n e A v",
    "x ne 3": "x \\ne 3",
    "x in RR": "x \\in \\mathbb{R}",
    "2xx3": "2 \\times 3",
}


def test_plain_equations_read_as_written():
    script = "const A = require('./ascii.js'); const a = new A(); process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map((text) => a.parse(text))))"
    done = subprocess.run(["node", "-e", script, json.dumps(list(PLAIN))], cwd=ENGINE, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-300:]
    wrong = {text: got for (text, want), got in zip(PLAIN.items(), json.loads(done.stdout)) if got != want}
    assert not wrong, f"plain equations read wrongly: {wrong}"
    for name in ("render.js", "lib/docx_export.py"):
        assert "require('asciimath2tex')" not in (ENGINE / name).read_text(encoding="utf-8"), f"{name} should read plain equations like the page does"


def test_fonts_download_one_at_a_time():
    folder = Path(tempfile.mkdtemp())
    (folder / "npm.py").write_text(FAKE_NPM, encoding="utf-8")
    if sys.platform == "win32":
        npm = folder / "npm.cmd"
        npm.write_text(f'@"{sys.executable}" "{folder / "npm.py"}" %*\n', encoding="utf-8")
    else:
        npm = folder / "npm"
        npm.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{folder / "npm.py"}" "$@"\n', encoding="utf-8")
        npm.chmod(0o755)
    home = folder / "fonts"
    script = (
        "import sys\nfrom pathlib import Path\nfrom lib import fonts\n"
        "fonts.HOME = Path(sys.argv[1])\nfonts.PACKAGES = fonts.HOME / 'node_modules' / '@fontsource'\n"
        "fonts.shutil.which = lambda name: sys.argv[2]\nsys.exit(0 if fonts.install(sys.argv[3]) else 1)\n"
    )
    names = ["lora", "bitter", "karla", "inter", "lora"]
    runs = [subprocess.Popen([sys.executable, "-c", script, str(home), str(npm), name], cwd=ENGINE) for name in names]
    failed = [name for name, run in zip(names, runs) if run.wait(60)]
    assert not failed, f"fonts lost when several documents build at once: {failed}"


TESTS = [
    test_plain_equations_read_as_written,
    test_fonts_download_one_at_a_time,
    test_documents_in_any_windows_encoding_open,
    test_data_and_music_files_in_any_encoding_open,
    test_arabic_data_files_from_windows_open,
    test_a_wide_table_never_shrinks_the_essay,
    test_a_wide_table_fits_its_letters_to_the_page,
    test_exports_name_the_author_and_space_bookmarks,
    test_options_on_the_block_line_are_read,
    test_titles_on_the_block_line_stay_titles,
    test_block_lines_and_numbers_parse_in_linear_time,
    test_log_bars_with_a_zero_still_draw,
    test_missing_files_show_in_the_block,
    test_hostile_chart_numbers_give_clear_errors,
    test_bad_chart_axes_are_plain_problems,
    test_empty_frameworks_say_their_names,
    test_empty_blocks_leave_no_numbered_ghosts_in_check,
    test_only_reference_lines_hang_under_sources,
    test_the_welcome_example_prints_clean_tables,
]


def main():
    wanted = sys.argv[1:]
    failed = 0
    for test in TESTS:
        if wanted and not any(word in test.__name__ for word in wanted):
            continue
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__.removeprefix('test_')}  ({time.time() - started:.1f}s)")
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__.removeprefix('test_')}  {error}")
    print(f"{'all passed' if not failed else f'{failed} failed'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
