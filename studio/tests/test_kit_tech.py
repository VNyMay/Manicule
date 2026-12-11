import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))

from e2e import App  # noqa: E402

HEAD = "title: Tech\ncover: no\ncontents: no\n---\n\n"
DUMP = """
const fs = require('fs');
const out = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ id: k.kind, group: spec.group, label: k.label, lines: k.template, starter: k.starter || null }));
new Function('registerKit', fs.readFileSync('kit-tech.js', 'utf8'))(registerKit);
process.stdout.write(JSON.stringify(out));
"""

PRINTED = {
    "diff": ["total.py", "range(len(items))", "def total(items)"],
    "codecompare": ["Before", "After", "math.pi"],
    "annotated": ["Opens the file and closes it again", "f.read()"],
    "filetree": ["project/", "entry point", "test_main.py"],
    "shortcuts": ["Open the command palette", "Shift", "Redo"],
    "commands": ["git status", "Stage a file", "<file>"],
    "endpoint": ["POST", "/api/users/", "201 Created", "The user id."],
    "sql": ["Cleo", "2 rows", "ORDER BY"],
    "changelog": ["1.2.0", "Added", "Export to PDF"],
    "regex": ["word character", "2 or more times", "start"],
    "grammar": ["number", "digits", "0–9"],
    "testcases": ["Valid login", "Pass", "Fail", "3 tests: 2 passed, 1 failed"],
    "requirements": ["Must", "Should", "4 requirements"],
    "traceability": ["R3 Offline", "none", "3 of 4 requirements covered by a test"],
    "userstory": ["US-12", "Reset password", "Acceptance criteria", "within a minute"],
    "usecase": ["Library system", "Member", "Check membership", "include"],
    "dbtable": ["Students", "class_id", "classes.id"],
    "kmap": ["F =", "00", "10"],
    "automaton": ["q"],
    "tape": ["q"],
    "memory": ["Stack", "Heap", "0x1000"],
    "bitfield": ["Version", "Total length", "31"],
    "binarith": ["carry", "13"],
    "ieee754": ["exponent (8 bits)", "negative", "1.5625"],
    "trie": ["c", "d"],
    "huffman": ["Symbol", "23 bits, against 88 with 8-bit codes"],
    "dptable": ["Longest common subsequence: BCBA, length 4"],
    "complexity": ["merge sort", "Stable", "log"],
    "scheduling": ["Round robin, quantum 2", "Average", "Turnaround"],
    "paging": ["Frame 1", "9 faults, 4 hits"],
    "subnet": ["192.168.10.64", "192.168.10.127", "Usable hosts"],
    "timing": ["clk", "addr", "A1"],
    "pinout": ["NE555", "TRIG", "VCC"],
    "bom": ["Total", "$2.70"],
    "resistor": ["4.7 kΩ ±5%", "yellow", "violet"],
    "controlloop": ["PID controller", "Tachometer", "Load"],
    "confusion": ["Predicted", "Actual", "Accuracy 0.91"],
    "metrics": ["Random forest", "Best value in each column in bold"],
}

MARKS = {
    "automaton": ("<circle", 4),
    "tape": ("<rect", 6),
    "trie": ("<circle", 9),
    "kmap": ('rx="13"', 3),
    "usecase": ("<ellipse", 5),
    "pinout": ("<rect", 9),
    "timing": ("<path", 8),
    "huffman": ("<circle", 4),
    "confusion": ("<rect", 9),
    "bitfield": ("<line", 16),
    "resistor": ("<rect", 5),
    "controlloop": ("<rect", 4),
}

BAD = {
    ":::diff\n---\njust a line\nanother line\n:::": "diff needs lines starting with + or -",
    ":::codecompare\n---\nold\nnew\n:::": "a line of ===",
    ":::annotated\n---\nx = 1  # (1)\n===\n1. A note.\nstray words\n:::": "start each note with its number",
    ":::filetree\nwrap: sideways\n---\nsrc/\n:::": "wrap must be",
    ":::shortcuts\n---\nCtrl+S Save\n:::": "write the keys, a colon",
    ":::commands\nheads: One\n---\nls: list\n:::": "heads needs two names",
    ":::endpoint\nmethod: FETCH\npath: /x\n---\nHello.\n:::": "method must be one of",
    ":::sql\n---\nSELECT * FROM nothere;\n:::": "the query failed: no such table: nothere",
    ":::changelog\n---\nAdded: x\n:::": "start the changelog with a version line",
    ":::regex\n---\n(abc\n:::": "the pattern has a mistake",
    ":::grammar\n---\nnumber digit\n:::": "start each rule with its name and =",
    ":::testcases\n---\na | b | c | d | e | f | g | h | i\n:::": "write a header row",
    ":::requirements\nsort: name\n---\nR1 | A | must\n:::": "sort can only be: priority",
    ":::traceability\n---\nR1 T1\n:::": "write a requirement, a colon and its tests",
    ":::userstory\n---\nHello there\n:::": "userstory needs lines like",
    ":::usecase\n---\n" + "\n".join(f"A{i}: Case" for i in range(9)) + "\n:::": "up to 8 actors",
    ":::dbtable\n---\nid | INTEGER | PK\n===\n1 | 2 | 3\n:::": "a sample row has 3 cells but the table has 1 fields",
    ":::kmap\n---\nm(0, 16)\n:::": "a Karnaugh map takes 2 to 4 variables",
    ":::automaton\n---\nq0 q1 a\n:::": "write q0 -> q1 : a",
    ":::tape\nhead: 9\n---\n1 0 1\n:::": "head must be between 1 and 3",
    ":::memory\n---\nAddress | Content\n:::": "memory needs one row per line",
    ":::bitfield\n---\nVersion: four\n:::": "write a field name and its width in bits",
    ":::binarith\n---\n1012 + 1\n:::": "'1012' is not a base 2 number",
    ":::ieee754\n---\nabc\n:::": "'abc' is not a number",
    ":::trie\nhighlight: zebra\n---\ncar, cat\n:::": "'zebra' is not in the trie",
    ":::huffman\n---\nAAAA\n:::": "needs at least two different symbols",
    ":::dptable\nproblem: sudoku\n---\nA\nB\n:::": "problem must be one of",
    ":::complexity\n---\nbogo sort\n:::": "is not a known algorithm",
    ":::scheduling\nalgorithm: lottery\n---\nP1 | 0 | 5\n:::": "algorithm must be one of",
    ":::paging\nframes: 20\n---\n1 2 3\n:::": "frames must be between 1 and 8",
    ":::subnet\n---\n300.1.1.1/24\n:::": "cannot read the address",
    ":::timing\n---\nclk: pqq\n:::": "is not a wave",
    ":::pinout\n---\n1: A\n2: B\n3: C\n4: D\n5: E\n:::": "even number of pins",
    ":::bom\n---\na | b | c | d | e | f | g\n:::": "write a header row",
    ":::resistor\nbands: 4\n---\n4.75k 5%\n:::": "needs more digits than 4 bands can show",
    ":::controlloop\nloop: closed\n:::": "needs at least a controller or a plant",
    ":::confusion\n---\n1 2 3\n4 5 6\n:::": "must be square",
    ":::metrics\n---\nModel | Score\n:::": "needs a header row and one row per model",
}

SEARCH = {
    "diff": "diff", "patch": "diff", "before and after code": "codecompare", "callouts": "annotated", "folder structure": "filetree",
    "keyboard shortcuts": "shortcuts", "terminal commands": "commands", "api endpoint": "endpoint", "sql": "sql", "release notes": "changelog",
    "regular expression": "regex", "ebnf": "grammar", "test plan": "testcases", "moscow": "requirements", "traceability": "traceability",
    "user story": "userstory", "use case": "usecase", "database table": "dbtable", "karnaugh": "kmap", "dfa": "automaton", "turing": "tape",
    "stack frames": "memory", "packet header": "bitfield", "binary addition": "binarith", "floating point": "ieee754", "trie": "trie",
    "huffman": "huffman", "knapsack": "dptable", "big o": "complexity", "round robin": "scheduling", "lru": "paging", "subnet": "subnet",
    "waveform": "timing", "pinout": "pinout", "parts list": "bom", "resistor": "resistor", "feedback": "controlloop",
    "confusion matrix": "confusion", "model comparison": "metrics",
}
TEXT_BODIES = {"diff", "codecompare", "annotated", "endpoint", "sql", "regex", "grammar", "userstory", "confusion", "huffman", "binarith", "ieee754", "controlloop"}


def templates():
    done = subprocess.run(["node", "-e", DUMP], cwd=ROOT / "studio", capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def build_pdf(folder, name, source):
    path = folder / f"{name}.txt"
    path.write_text(source, encoding="utf-8")
    pdf = folder / f"{name}.pdf"
    done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(path), str(pdf)], capture_output=True, text=True, encoding="utf-8", timeout=900)
    return done, pdf


def test_every_block_builds_and_prints():
    from lib.parse import compile_text

    import pymupdf

    items = templates()
    check(len(items) >= 30, f"the tech kit should offer at least 30 blocks: {len(items)}")
    check(set(PRINTED) == {item["id"] for item in items}, f"every tech block needs a print check: {sorted({item['id'] for item in items} ^ set(PRINTED))}")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for item in items:
            source = HEAD + "\n".join(item["lines"]) + "\n"
            path = folder / f"{item['id']}.txt"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(not report.errors, f"{item['id']} template should build cleanly: {report.errors}")
            check(not report.warnings, f"{item['id']} template should build without warnings: {report.warnings}")
            if item["id"] in MARKS:
                mark, count = MARKS[item["id"]]
                check(body.count(mark) >= count, f"{item['id']} should draw {count} {mark} marks, drew {body.count(mark)}")
        blocks = "\n\nSome words between the blocks.\n\n".join("\n".join(item["lines"]) for item in items)
        for paper in ("A4", "Letter", "A5"):
            done, pdf = build_pdf(folder, f"all-{paper}", HEAD.replace("---", f"paper: {paper}\n---") + blocks + "\n")
            check(done.returncode == 0 and pdf.is_file(), f"the tech document should build on {paper}: {done.stdout[-600:]}{done.stderr[-600:]}")
            check("ERROR" not in done.stdout, f"no problems on {paper}: {done.stdout[-600:]}")
            if paper == "A4":
                text = re.sub(r"\s+", " ", " ".join(page.get_text() for page in pymupdf.open(pdf)))
                missing = [f"{kind}: {word}" for kind, words in PRINTED.items() for word in words if word not in text]
                check(not missing, f"the PDF should show each block's text: {missing}")
        done, pdf = build_pdf(folder, "narrow", HEAD.replace("---", "paper: A5\nmargins: 30\nfont-size: 12\n---") + blocks + "\n")
        check(done.returncode == 0 and "ERROR" not in done.stdout, f"the blocks should fit a very narrow column: {done.stdout[-600:]}{done.stderr[-600:]}")


def test_long_content_splits_across_pages():
    from lib.parse import compile_text

    rows = "\n".join(f"T{i} | Case {i} | Works | Works | pass" for i in range(1, 80))
    lines = "\n".join(f"+    line_{i} = {i}" for i in range(1, 120))
    source = HEAD + f":::testcases\ncaption: Many tests.\n---\n{rows}\n:::\n\n:::diff\ncaption: A long diff.\nlang: python\n---\n{lines}\n:::\n"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "long.txt"
        path.write_text(source, encoding="utf-8")
        _, _, body, _, report = compile_text(path, source)
        check(not report.errors, f"long blocks should build: {report.errors}")
        check('class="tbl tech breakable' in body, "a long test table should be allowed to break across pages")
        check(body.count('class="cg"') == 2, "a long diff keeps three lines together at each end of a page break")
        import pymupdf

        done, pdf = build_pdf(Path(folder), "long", source)
        check(done.returncode == 0, f"the long document should build: {done.stdout[-400:]}")
        check(len(pymupdf.open(pdf)) >= 3, "long blocks should flow over several pages")


def test_bad_options_are_explained():
    from lib.parse import compile_text

    kinds = {re.match(r":::(\w+)", block).group(1) for block in BAD}
    check(kinds >= set(PRINTED), f"every block needs a bad-input check: {sorted(set(PRINTED) - kinds)}")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "bad.txt"
        for block, words in BAD.items():
            source = HEAD + block + "\n"
            path.write_text(source, encoding="utf-8")
            _, _, _, _, report = compile_text(path, source)
            joined = " ".join(report.errors)
            check(words in joined, f"{block.splitlines()[0]} should explain '{words}', said {report.errors}")
            check("could not be drawn" not in joined, f"{block.splitlines()[0]} crashed instead of explaining: {joined}")


def test_odd_input_never_crashes():
    from lib.parse import compile_text

    samples = ["", "x", "|", "-", "===", "1 2 3", "a: b", "->", "# h", "[ ]", "0x", "999999999999 + 1", "q0 -> q0 :", "   ", "éè ☃"]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "odd.txt"
        for kind in PRINTED:
            for sample in samples:
                source = HEAD + f":::{kind}\n---\n{sample}\n:::\n"
                path.write_text(source, encoding="utf-8")
                _, _, _, _, report = compile_text(path, source)
                crashed = [e for e in report.errors if "could not be drawn" in e]
                check(not crashed, f":::{kind} with {sample!r} crashed: {crashed}")


def test_empty_starters_never_print():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "empty.txt"
        for item in templates():
            lines = item["starter"] or [item["lines"][0].split()[0], ":::"]
            source = HEAD + "Before.\n\n" + "\n".join(lines) + "\n\nAfter.\n"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(not report.errors, f"a new {item['id']} should not be an error: {report.errors}")
            check("<svg" not in body and "<table" not in body and "codecard" not in body and "tclog" not in body and "tstory" not in body, f"a new {item['id']} should print nothing yet")


def test_offered_in_insert_and_panels_round_trip(app):
    app.fresh()
    app.settled(60)
    found = app.js(
        """((words, textual) => {
      const ids = %s;
      const items = insertItems();
      const search = (term) => insertFind(items, term).map((item) => item.id || item.kind);
      const missing = ids.filter((id) => !items.some((item) => (item.id || item.kind) === id));
      const misses = Object.entries(words).filter(([term, id]) => !search(term).slice(0, 6).includes(id)).map(([term, id]) => `${term} -> ${id}: ${search(term).slice(0, 6).join(',')}`);
      const bad = [];
      ids.forEach((kind) => {
        const template = TEMPLATES.find((t) => t.id === kind);
        const model = parseBlock(kind, template.lines);
        const before = serializeBlock(model).join('\\n');
        if (!textual.includes(kind)) {
          const rows = rowItems(kind, model.body);
          if (!rows) { bad.push(`${kind}: no row editor`); return; }
          if (!rowSpec(kind).grid && rows.some((item) => item.type === 'raw')) bad.push(`${kind}: raw rows`);
          const again = rowLines(kind, rows).map((line) => line.replace(/\\s+/g, ' ').trim()).join('|');
          const original = model.body.map((line) => line.replace(/\\s+/g, ' ').trim()).filter(Boolean).join('|');
          if (again !== original) bad.push(`${kind}: rows changed ${again} vs ${original}`);
        }
        S.panel = { range: { id: `t-${kind}`, start: 1, end: template.lines.length, kind, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${kind}: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        if (!textual.includes(kind) && !panel.querySelector('.grid-edit, .rw, .dgrid, table')) bad.push(`${kind}: panel shows raw text only`);
        if (panel.querySelector('.row label[title]')) bad.push(`${kind}: raw key row`);
        if (serializeBlock(S.panel.model).join('\\n') !== before) bad.push(`${kind}: opening the panel changed the source`);
      });
      S.panel = null;
      closePanel();
      return { missing, misses, bad, help: ids.filter((id) => !HELP[id]), guide: ids.filter((id) => !GUIDE[id]), icons: ids.filter((id) => !ICONS[id]) };
    })(%s, %s)"""
        % (json.dumps(sorted(PRINTED)), json.dumps(SEARCH), json.dumps(sorted(TEXT_BODIES)))
    )
    check(not found["missing"], f"Insert should offer every tech block: {found['missing']}")
    check(not found["misses"], f"search should find tech blocks by everyday words: {found['misses']}")
    check(not found["bad"], f"tech panels should round-trip with real editors: {found['bad']}")
    check(not found["help"] and not found["guide"] and not found["icons"], f"every tech block needs help, a guide and an icon: {found}")
    previews = [kind for kind in PRINTED if not (ROOT / "studio" / "previews" / f"{kind}.webp").is_file()]
    check(not previews, f"every tech block needs a preview image: {previews}")
    errors = app.errors()
    check(errors == "[]", f"no script errors: {errors}")


def test_new_blocks_start_empty_and_show_on_the_page(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'kmap')); 0")
    app.wait("S.source.includes(':::kmap')", 10, "the kmap block in the document")
    app.js("closePanel && closePanel(); 0")
    block = app.js("S.source").replace("\r\n", "\n").split(":::kmap", 1)[1].split("\n:::", 1)[0]
    lines = [line for line in block.split("\n") if line.strip() and not line.startswith("id:")]
    check(not lines, f"a new Karnaugh map should start empty: {lines}")
    app.wait("!!document.querySelector('.fb[data-kind=kmap] .fb-starter')", 10, "the empty Karnaugh map to show its starter")
    text = app.essay.read_text(encoding="utf-8")
    wanted = {kind: lines for kind, lines in ((t["id"], t["lines"]) for t in templates()) if kind in {"kmap", "timing", "diff", "testcases", "usecase"}}
    added = "\n\n".join("\n".join(lines) for lines in wanted.values())
    try:
        app.essay.write_text(text.rstrip() + "\n\n# Tech blocks\n\n" + added + "\n", encoding="utf-8")
        app.browser.go(app.url)
        app.wait("typeof openPath === 'function' && typeof flowLoad === 'function'", 20, "the app scripts")
        app.js(f"openPath({json.dumps(str(app.essay))})")
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('Tech blocks')", 30, "the essay to open")
        app.settled(90)
        kinds = list(wanted)
        app.wait(f"{json.dumps(kinds)}.every((k) => [...document.querySelectorAll(`.fb[data-kind=${{k}}] .fb-view`)].some((v) => !/fb-wait|fb-info/.test(v.className) && v.querySelector('.fb-crop')))", 90, "every tech block to show a picture on the page")
        errors = app.js("(S.errors || []).filter((e) => /Tech|kmap|timing|diff|testcases|usecase/.test(JSON.stringify(e)))")
        check(not errors, f"the tech blocks should open without problems: {errors}")
    finally:
        app.reset_essay()


ENGINE = [test_every_block_builds_and_prints, test_long_content_splits_across_pages, test_bad_options_are_explained, test_odd_input_never_crashes, test_empty_starters_never_print]
BROWSER = [test_offered_in_insert_and_panels_round_trip, test_new_blocks_start_empty_and_show_on_the_page]


def main():
    wanted = sys.argv[1:]
    failed = 0
    for test in ENGINE:
        name = test.__name__.removeprefix("test_")
        if wanted and not any(word in name for word in wanted):
            continue
        started = time.time()
        try:
            test()
            print(f"  pass  {name}  ({time.time() - started:.1f}s)", flush=True)
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {name}  {error}", flush=True)
    chosen = [test for test in BROWSER if not wanted or any(word in test.__name__ for word in wanted)]
    if chosen:
        app = App()
        try:
            for test in chosen:
                name = test.__name__.removeprefix("test_")
                started = time.time()
                try:
                    test(app)
                    print(f"  pass  {name}  ({time.time() - started:.1f}s)", flush=True)
                except AssertionError as error:
                    failed += 1
                    print(f"  FAIL  {name}  {error}", flush=True)
        finally:
            app.close()
    print(f"{'FAILED' if failed else 'OK'}: {failed} failing", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
