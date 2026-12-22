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

HEAD = "title: Charts\ncover: no\ncontents: no\n---\n\n"
DUMP = """
const fs = require('fs');
const out = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ id: k.kind, label: k.label, lines: k.template, starter: k.starter || null }));
new Function('registerKit', fs.readFileSync('kit-charts.js', 'utf8'))(registerKit);
process.stdout.write(JSON.stringify(out));
"""

PRINTED = {
    "stackedbar": ["Coal", "Solar", "407"],
    "area": ["Search", "Direct", "Jun"],
    "combo": ["Revenue", "Margin", "40%"],
    "radar": ["Speed", "Shooting", "Ana"],
    "heatmap": ["Sat", "6pm", "52"],
    "slope": ["Before", "After", "Riverside"],
    "dotplot": ["Pharmacist", "Women", "Men"],
    "multiples": ["Lisbon", "Sydney", "Dec"],
    "candlestick": ["1 Mar", "$110"],
    "poppyramid": ["Male", "Female", "80+"],
    "likert": ["Strongly agree", "Training is useful", "44%"],
    "datatable": ["Region", "Total", "1,980"],
    "bubble": ["Drift", "Bubble area: units sold"],
    "sparklines": ["Last 8 weeks", "Change", "+127%"],
    "waterfall": ["Net profit", "145", "−210"],
    "funnel": ["Purchase", "12,000", "7% of first"],
    "pareto": ["Late delivery", "Cumulative %", "80%"],
    "lollipop": ["Delivery", "82%"],
    "waffle": ["Agree", "54%"],
    "progress": ["Literature review", "75%"],
    "bullet": ["New customers", "2,500"],
    "gauge": ["78", "Last year"],
    "treemap": ["Housing", "$1,200", "Groceries"],
    "sankey": ["Budget $3,600", "Savings $800"],
    "keyfigures": ["$4.2m", "Customers", "on last year"],
    "compare": ["Basic", "Version history", "Forever"],
    "rating": ["Battery life", "4.5 / 5"],
    "parliament": ["486", "244 for a majority", "Blue Party 202"],
    "rangebar": ["25°C", "Dec"],
}

MARKS = {
    "waffle": ("<rect", 100),
    "parliament": ("<circle", 486),
    "rating": ("<circle", 20),
    "candlestick": ("<rect", 10),
    "funnel": ("<rect", 5),
    "compare": ('class="ck-mark"', 9),
    "keyfigures": ('class="ck-kf', 4),
    "sparklines": ('class="ck-spark"', 4),
}

BAD = {
    ":::stackedbar\n---\n| a | b |\n|---|---|\n| x | y |\n:::": "needs a column of numbers",
    ":::waterfall\nRevenue 500\n:::": "write 'Name: value'",
    ":::sankey\nA -> B: 3\nB -> A: 2\n:::": "go round in a circle",
    ":::gauge\nmin: 10\nmax: 5\n---\nA: 7\n:::": "max must be above min",
    ":::candlestick\n---\n| d | o |\n|---|---|\n| 1 | 2 |\n:::": "needs columns Date, Open, High, Low, Close",
    ":::lollipop\ncolors: notacolour!\n---\nA: 3\n:::": "colors must be like",
    ":::funnel\ndecimals: x\n---\nA: 3\n:::": "decimals must be a whole number",
    ":::radar\n---\n| s | a |\n|---|---|\n| x | 1 |\n| y | 2 |\n:::": "at least three rows",
    ":::area\nsrc: missing.csv\n:::": "data file not found",
    ":::parliament\nA: 0\n:::": "nothing to draw",
    ":::dotplot\nsort: sideways\n---\n| a | m |\n|---|---|\n| x | 2 |\n:::": "sort must be",
    ":::bubble\nxlog: yes\n---\n| n | x | y | s |\n|---|---|---|---|\n| a | 0 | 2 | 3 |\n:::": "log axis needs every value above 0",
    ":::rating\nA: 9/5\n:::": "must be between 0 and 5",
    ":::treemap\nA: lots\n:::": "needs a number",
}


def templates():
    done = subprocess.run(
        ["node", "-e", DUMP],
        cwd=ROOT / "studio",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(done.stdout)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def test_every_block_builds_and_prints():
    from lib.parse import compile_text

    import pymupdf

    items = templates()
    check(
        len(items) >= 25,
        f"the charts kit should offer at least 25 blocks: {len(items)}",
    )
    check(
        set(PRINTED) == {item["id"] for item in items},
        f"every chart block needs a print check: {sorted({item['id'] for item in items} ^ set(PRINTED))}",
    )
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for item in items:
            source = HEAD + "\n".join(item["lines"]) + "\n"
            path = folder / f"{item['id']}.txt"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(
                not report.errors,
                f"{item['id']} template should build cleanly: {report.errors}",
            )
            check(
                not report.warnings,
                f"{item['id']} template should build without warnings: {report.warnings}",
            )
            if item["id"] in MARKS:
                mark, count = MARKS[item["id"]]
                check(
                    body.count(mark) >= count,
                    f"{item['id']} should draw {count} {mark} marks, drew {body.count(mark)}",
                )
        whole = folder / "all.txt"
        whole.write_text(
            HEAD + "\n\n".join("\n".join(item["lines"]) for item in items) + "\n",
            encoding="utf-8",
        )
        for paper in ("a4", "letter"):
            for orientation in ("portrait", "landscape"):
                head = (
                    HEAD.replace(
                        "---", f"paper: {paper}\norientation: {orientation}\n---"
                    )
                    if orientation == "landscape"
                    else HEAD.replace("---", f"paper: {paper}\n---")
                )
                whole.write_text(
                    head
                    + "\n\n".join("\n".join(item["lines"]) for item in items)
                    + "\n",
                    encoding="utf-8",
                )
                pdf = folder / f"all-{paper}-{orientation}.pdf"
                done = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "engine" / "build.py"),
                        str(whole),
                        str(pdf),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=600,
                )
                check(
                    done.returncode == 0 and pdf.is_file(),
                    f"the charts document should build on {paper} {orientation}: {done.stdout[-600:]}{done.stderr[-600:]}",
                )
                check(
                    "ERROR" not in done.stdout,
                    f"no problems on {paper} {orientation}: {done.stdout[-600:]}",
                )
                if paper == "a4" and orientation == "portrait":
                    text = " ".join(page.get_text() for page in pymupdf.open(pdf))
                    text = re.sub(r"\s+", " ", text)
                    missing = [
                        f"{kind}: {word}"
                        for kind, words in PRINTED.items()
                        for word in words
                        if word not in text
                    ]
                    check(
                        not missing, f"the PDF should show each block's text: {missing}"
                    )


def test_bad_options_are_explained():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "bad.txt"
        for block, words in BAD.items():
            source = HEAD + block + "\n"
            path.write_text(source, encoding="utf-8")
            _, _, _, _, report = compile_text(path, source)
            joined = " ".join(report.errors)
            check(
                words in joined,
                f"{block.splitlines()[0]} should explain '{words}', said {report.errors}",
            )


def test_compare_keeps_numbers():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        source = HEAD + ":::compare\n---\n| | A | B |\n|---|---|---|\n| Spare seats | 1 | 0 |\n| Offline | yes | no |\n:::\n"
        path = Path(folder) / "numbers.txt"
        path.write_text(source, encoding="utf-8")
        _, _, body, _, report = compile_text(path, source)
        check(not report.errors, f"the table should build: {report.errors}")
        check(body.count('class="ck-mark"') == 2, "only yes and no turn into marks")
        check(">0</td>" in body and ">1</td>" in body, "a typed 0 or 1 stays a number")


def test_empty_starters_never_print():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "empty.txt"
        for item in templates():
            lines = item["starter"] or [item["lines"][0], ":::"]
            source = HEAD + "Before.\n\n" + "\n".join(lines) + "\n\nAfter.\n"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(
                not report.errors,
                f"a new {item['id']} should not be an error: {report.errors}",
            )
            check(
                "<svg" not in body and "ck-" not in body,
                f"a new {item['id']} should print nothing yet",
            )


def test_data_file_is_read(tmp=None):
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "sales.csv").write_text(
            "Region,Q1,Q2\nNorth,120,135\nSouth,90,95\n", encoding="utf-8"
        )
        source = (
            HEAD
            + ":::stackedbar\ncaption: From a file.\nsrc: sales.csv\n:::\n\n:::datatable\ncaption: Same file.\nsrc: sales.csv\ntotal: row\n:::\n"
        )
        path = folder / "file.txt"
        path.write_text(source, encoding="utf-8")
        _, _, body, _, report = compile_text(path, source)
        check(
            not report.errors,
            f"chart blocks should read a CSV in the document folder: {report.errors}",
        )
        check(
            "North" in body and ">210<" in body and ">230<" in body,
            "the file's rows and the computed totals should print",
        )


def test_offered_in_insert_and_panels_round_trip(app):
    app.fresh()
    app.settled(60)
    found = app.js("""(() => {
      const ids = TEMPLATES.filter((t) => t.group === 'Charts').map((t) => t.id);
      const items = insertItems();
      const search = (term) => insertFind(items, term).map((item) => item.id || item.kind);
      const words = { 'stacked bar': 'stackedbar', 'waterfall': 'waterfall', 'sankey': 'sankey', 'spider': 'radar', 'heat map': 'heatmap', 'survey': 'likert', 'population pyramid': 'poppyramid', 'candlestick': 'candlestick', 'kpi': 'keyfigures', 'big number': 'keyfigures', 'treemap': 'treemap', 'funnel': 'funnel', 'pareto': 'pareto', 'seats': 'parliament', 'ticks crosses': 'compare', 'feature comparison': 'compare', 'sparkline': 'sparklines', 'dumbbell': 'dotplot', 'progress': 'progress', 'gauge': 'gauge', 'totals': 'datatable' };
      const misses = Object.entries(words).filter(([term, id]) => !search(term).slice(0, 6).includes(id)).map(([term, id]) => `${term} -> ${id}: ${search(term).slice(0, 6).join(',')}`);
      const bad = [];
      ids.forEach((kind) => {
        const template = TEMPLATES.find((t) => t.id === kind);
        const model = parseBlock(kind, template.lines);
        const before = serializeBlock(model).join('\\n');
        const items = rowItems(kind, model.body);
        if (!items) { bad.push(`${kind}: no row editor`); return; }
        if (!rowSpec(kind).grid && items.some((item) => item.type === 'raw')) bad.push(`${kind}: raw rows`);
        const again = rowLines(kind, items).map((line) => line.replace(/\\s+/g, ' ').trim()).join('|');
        const original = model.body.map((line) => line.replace(/\\s+/g, ' ').trim()).filter(Boolean).join('|');
        if (again !== original) bad.push(`${kind}: rows changed ${again} vs ${original}`);
        S.panel = { range: { id: `t-${kind}`, start: 1, end: template.lines.length, kind, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${kind}: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        if ((!panel.querySelector('.data-sec') || panel.querySelector('.data-lost'))) bad.push(`${kind}: panel has no editor for its data`);
        if (panel.querySelector('.row label[title]')) bad.push(`${kind}: raw key row`);
        if (serializeBlock(S.panel.model).join('\\n') !== before) bad.push(`${kind}: opening the panel changed the source`);
      });
      S.panel = null;
      closePanel();
      return { ids, misses, bad, help: ids.filter((id) => !HELP[id]), icons: ids.filter((id) => !ICONS[id]) };
    })()""")
    check(
        len(found["ids"]) >= 25, f"Insert should offer the chart blocks: {found['ids']}"
    )
    check(
        not found["misses"],
        f"search should find chart blocks by everyday words: {found['misses']}",
    )
    check(
        not found["bad"],
        f"chart panels should round-trip with real editors: {found['bad']}",
    )
    check(
        not found["help"] and not found["icons"],
        f"every chart block needs help and an icon: {found}",
    )
    previews = [
        kind
        for kind in found["ids"]
        if not (ROOT / "studio" / "previews" / f"{kind}.webp").is_file()
    ]
    check(not previews, f"every chart block needs a preview image: {previews}")


ENGINE = [
    test_every_block_builds_and_prints,
    test_bad_options_are_explained,
    test_compare_keeps_numbers,
    test_empty_starters_never_print,
    test_data_file_is_read,
]
BROWSER = [test_offered_in_insert_and_panels_round_trip]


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
    chosen = [
        test
        for test in BROWSER
        if not wanted or any(word in test.__name__ for word in wanted)
    ]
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
