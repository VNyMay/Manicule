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

HEAD = "title: Maths\ncover: no\ncontents: no\n---\n\n"
DUMP = """
const fs = require('fs');
const out = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ id: k.kind, label: k.label, lines: k.template, starter: k.starter || null, body: k.hasBody !== false }));
new Function('registerKit', fs.readFileSync('kit-mathstats.js', 'utf8'))(registerKit);
process.stdout.write(JSON.stringify(out));
"""

PRINTED = {
    "plot": ["(1.87, −6.06)", "(−0.54, 0.88)", "(3, 0)"],
    "piecewise": ["Figure"],
    "parametric": ["π/2"],
    "polarplot": ["2π/3", "11π/6"],
    "region": ["(4, 4)", "(6, 0)", "20"],
    "slopefield": ["dy/dx"],
    "triggraph": ["period 2π/3", "amplitude 2"],
    "unitcircle": ["135°", "330°"],
    "seqplot": ["S = 2"],
    "riemann": ["2.037", "2.667"],
    "matrix": [],
    "simultaneous": [],
    "working": ["divide both sides by 2"],
    "longdivision": ["r 1"],
    "columnmethod": ["Column addition"],
    "factortree": ["360 = 2"],
    "valuetable": ["Values of two functions"],
    "formulas": ["Quadratic formula"],
    "fractionwall": ["fraction wall"],
    "numbergrid": ["100"],
    "geometry": ["53°", "6 cm"],
    "solid": ["45π", "141.4", "150.8"],
    "net": ["4 cm", "2 cm"],
    "bearings": ["060°", "091°", "5.83 km"],
    "transformation": ["A'"],
    "argand": ["3 + 2", "1 − 2"],
    "histogram": ["Frequency density"],
    "cumfreq": ["Median ≈ 18", "IQR ≈ 10.8"],
    "freqtable": ["Cumulative frequency", "0.333"],
    "twoway": ["Total", "27", "40"],
    "regression": ["4.57", "46.6", "0.995", "67.1"],
    "summarystats": ["19.75", "20.143", "5.946", "5.562"],
    "probdist": ["1/5", "1.7", "1.01"],
    "binomial": ["0.6496"],
    "poisson": ["0.1847"],
    "tdist": ["2.228", "0.0373"],
    "chisquare": ["9.488", "0.1257"],
    "chitest": ["13.5", "1.026", "0.3112"],
    "confidence": ["50.77", "53.83"],
    "hypothesis": ["0.02", "reject"],
    "samplespace": ["6/36 = 1/6"],
}

SOURCE_HAS = {
    "matrix": ["det(A) = 1", "A^(-1) = [[3,-1],[-5,2]]", "AB = [[2,0],[5,2]]"],
    "simultaneous": ["x = 3,\\quad y = 2"],
}

MARKS = {
    "numbergrid": ("<rect", 100),
    "samplespace": ("<rect", 6),
    "factortree": ("<circle", 6),
    "fractionwall": ("<rect", 16),
    "freqtable": ('class="ms-tally"', 6),
}

BAD = {
    ":::plot\n---\ny = x^^2\n:::": "cannot read the formula",
    ":::plot\n---\ny = q + 1\n:::": "'q' is not known here",
    ":::plot\nx: 5 to -5\n---\ny = x\n:::": "'x' needs two numbers",
    ":::plot\n---\nf(x) = x^2\narea under f\n:::": "an area needs bounds",
    ":::region\n---\nx + y\n:::": "cannot read",
    ":::matrix\nA = [1 2; 3 4]\nAB\n:::": "matrix 'B' is not defined yet",
    ":::matrix\nA = [1 2; 2 4]\nA^-1\n:::": "has no inverse",
    ":::matrix\nA = [1 2 3; 4 5]\n:::": "same number of entries",
    ":::simultaneous\nx^2 + y = 3\nx - y = 1\n:::": "is not a linear equation",
    ":::longdivision\n---\n17 ÷ 0\n:::": "cannot divide by zero",
    ":::columnmethod\n---\n12 - 45\n:::": "larger number first",
    ":::binomial\nn: 10\np: 1.5\n:::": "binomial needs a whole number",
    ":::tdist\ndf: 5\nalpha: 2\n:::": "'alpha' must be between 0 and 1",
    ":::histogram\n---\n10-5: 3\n:::": "lower bound below the upper bound",
    ":::regression\n---\n1, 2\n2, 3\n:::": "at least three pairs",
    ":::probdist\n---\nx: 0, 1\nP: 0.5\n:::": "as many probabilities as values",
    ":::solid\ntype: cone\nradius: 3\n:::": "needs 'height'",
    ":::geometry\n---\ntriangle A B C\n:::": "point 'A' is not defined yet",
    ":::hypothesis\nh0: mu = 5\n:::": "needs 'h0: mu = 50' and 'h1: mu > 50'",
    ":::triggraph\nshow: wavelength\n---\ny = sin(x)\n:::": "cannot show 'wavelength'",
    ":::bearings\n---\nB: north 5 km\n:::": "write 'B: 060° 5 km from A'",
}


def templates():
    done = subprocess.run(["node", "-e", DUMP], cwd=ROOT / "studio", capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def test_numbers_match_known_values():
    from lib.kits.mathstats_dist import binomial_pmf, chi2_cdf, chi2_inv, poisson_pmf, t_cdf, t_inv
    from lib.kits.mathstats_expr import Formula

    known = [
        (t_inv(0.975, 10), 2.228139),
        (t_inv(0.975, 1), 12.706205),
        (t_inv(0.95, 5), 2.015048),
        (t_cdf(2.0, 10), 0.963306),
        (chi2_inv(0.95, 1), 3.841459),
        (chi2_inv(0.95, 5), 11.070498),
        (chi2_inv(0.99, 10), 23.209251),
        (chi2_cdf(3.0, 2), 0.776870),
        (sum(binomial_pmf(k, 10, 0.5) for k in range(4)), 0.171875),
        (poisson_pmf(2, 3), 0.224042),
        (Formula("sin x cos x")(2.0), -0.378401),
        (Formula("(-8)^(1/3)")(0.0), -2.0),
        (Formula("log_2(x) + |x - 5|")(8.0), 6.0),
        (Formula("2pi x - 3!")(1.0), 0.283185),
    ]
    bad = [f"{got} != {want}" for got, want in known if abs(got - want) > 1e-5]
    check(not bad, f"statistics and formula values must match tables: {bad}")


def test_every_block_builds_and_prints():
    from lib.parse import compile_text

    import pymupdf

    items = templates()
    check(len(items) >= 40, f"the kit should offer at least 40 blocks: {len(items)}")
    check(set(PRINTED) == {item["id"] for item in items}, f"every block needs a print check: {sorted({item['id'] for item in items} ^ set(PRINTED))}")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for item in items:
            source = HEAD + "\n".join(item["lines"]) + "\n"
            path = folder / f"{item['id']}.txt"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(not report.errors, f"{item['id']} template should build cleanly: {report.errors}")
            check(not report.warnings, f"{item['id']} template should build without warnings: {report.warnings}")
            for text in SOURCE_HAS.get(item["id"], []):
                check(text in body, f"{item['id']} should work out {text!r}")
            if item["id"] in MARKS:
                mark, count = MARKS[item["id"]]
                check(body.count(mark) >= count, f"{item['id']} should draw {count} {mark} marks, drew {body.count(mark)}")
        everything = "\n\n".join("\n".join(item["lines"]) for item in items)
        for paper in ("a4", "letter", "a5"):
            for orientation in ("portrait",):
                extra = f"paper: {paper}\n"
                whole = folder / f"all-{paper}-{orientation}.txt"
                whole.write_text(HEAD.replace("---", extra + "---") + everything + "\n", encoding="utf-8")
                pdf = whole.with_suffix(".pdf")
                done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(whole), str(pdf)], capture_output=True, text=True, encoding="utf-8", timeout=900)
                check(done.returncode == 0 and pdf.is_file(), f"the document should build on {paper} {orientation}: {done.stdout[-600:]}{done.stderr[-600:]}")
                check("ERROR" not in done.stdout and "warning" not in done.stdout.lower(), f"no problems on {paper} {orientation}: {done.stdout[-600:]}")
                if paper == "a4" and orientation == "portrait":
                    text = re.sub(r"\s+", " ", " ".join(page.get_text() for page in pymupdf.open(pdf)))
                    flat = text.replace(" ", "")
                    missing = [f"{kind}: {word}" for kind, words in PRINTED.items() for word in words if word.replace(" ", "") not in flat]
                    check(not missing, f"the PDF should show each block's worked-out values: {missing}")


def test_bad_options_are_explained():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "bad.txt"
        for block, words in BAD.items():
            source = HEAD + block + "\n"
            path.write_text(source, encoding="utf-8")
            _, _, _, _, report = compile_text(path, source)
            joined = " ".join(report.errors)
            check(words in joined, f"{block.splitlines()[0]} should explain '{words}', said {report.errors}")


def test_empty_starters_are_quiet():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "empty.txt"
        for item in templates():
            lines = item["starter"] or [item["lines"][0], ":::"]
            source = HEAD + "Before.\n\n" + "\n".join(lines) + "\n\nAfter.\n"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(not report.errors, f"a new {item['id']} should not be an error: {report.errors}")
            if item["body"]:
                check("<svg" not in body and "ms-" not in body and "$$" not in body, f"a new {item['id']} should print nothing until it has content")


def test_features_and_layouts_are_right():
    from lib.parse import compile_text

    cases = {
        ":::plot\ncaption: c.\nx: -4 to 6\ny: -6 to 8\nshow: asymptotes, intercepts\n---\ny = (2x + 1)/(x - 2)\n:::": ["x = 2", "y = 2", "−0.5"],
        ":::plot\ncaption: c.\nx: -1 to 4\n---\nf(x) = x^2 - 2x\ng(x) = x\narea between f and g\ntangent to f at 3\n:::": ["Area = 4.5", "y = 4x − 9"],
        ":::seqplot\ncaption: c.\nshow: terms, limit\n---\nu(n+1) = u(n)/2 + 3\nu(1) = 1\n:::": ["L = 6"],
        ":::longdivision\ncaption: c.\ndecimals: 3\n---\n17 ÷ 8\n:::": [">2<", ">1<", ">5<"],
        ":::columnmethod\ncaption: c.\n---\n1203 - 478\n:::": [">7<", ">2<", ">5<"],
        ":::argand\ncaption: c.\nvectors: no\n---\nroots of z^3 = 8i\n:::": ["1.73 + i", "−1.73 + i", "−2i"],
        ":::solid\ncaption: c.\ntype: cone\nradius: 3\nheight: 4\nunits: cm\n:::": ["12π", "37.7", "24π"],
        ":::regression\ncaption: c.\nmodel: exponential\n---\n0, 2\n1, 4\n2, 8\n3, 16\n:::": ["y = 2 × 2", "R"],
        ":::confidence\ncaption: c.\nlevel: 95\n---\np 0.5, n 100\n:::": ["0.4", "0.6"],
    }
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "f.txt"
        for block, words in cases.items():
            source = HEAD + block + "\n"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(not report.errors, f"{block.splitlines()[0]} should build: {report.errors}")
            plain = re.sub(r"<[^>]+>", "", body)
            missing = [w for w in words if w not in plain and w not in body]
            check(not missing, f"{block.splitlines()[0]} should show {missing}")


LABEL_CASES = {
    "region": ":::region\ncaption: c.\nobjective: P = 3x + 2y\n---\nx + y <= 8\n2x + y <= 12\nx >= 0\ny >= 0\n:::",
    "region-far": ":::region\ncaption: c.\n---\nx + 2y <= 10\n3x + y <= 15\nx >= 0\ny >= 0\n:::",
    "plot": ":::plot\ncaption: c.\nx: -3 to 4\nshow: all\n---\ny = x^3 - 2x^2 - 3x\nA (2, 0)\nB (0, 3)\n:::",
    "plot-roots": ":::plot\ncaption: c.\nshow: roots, intercepts\n---\ny = x^2 - 4\ny = 2x + 2\n:::",
    "piecewise": ":::piecewise\ncaption: c.\nx: -3 to 4\n---\ny = x + 2 for x < 0\ny = x^2 for 0 <= x < 2\ny = 4 for x >= 2\n:::",
    "argand": ":::argand\ncaption: c.\n---\nz = 3\nw = 2i\nz + w\n:::",
    "transformation": ":::transformation\ncaption: c.\nshape: (0, 0), (2, 0), (0, 1)\n---\nreflect in the y-axis\n:::",
    "trig": ":::triggraph\ncaption: c.\nunits: degrees\nshow: amplitude, period, axis, max, min\n---\ny = 3cos(2x)\n:::",
}


def overlap(a, b, gap=2.0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def test_labels_never_touch_axis_numbers():
    from lib.kits import mathstats_draw
    from lib.parse import compile_text

    frames = []
    original = mathstats_draw.Frame.finish

    def keep(self):
        frames.append(self)
        return original(self)

    mathstats_draw.Frame.finish = keep
    problems = []
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "labels.txt"
            for name, block in LABEL_CASES.items():
                frames.clear()
                source = HEAD + block + "\n"
                path.write_text(source, encoding="utf-8")
                _, _, _, _, report = compile_text(path, source)
                check(not report.errors, f"{name} should build: {report.errors}")
                check(frames, f"{name} should draw axes")
                for frame in frames:
                    placed = frame.labels.placed
                    for rect in placed:
                        hits = [tick for tick in frame.ticks if overlap(rect, tick)]
                        if hits:
                            problems.append(f"{name}: label {tuple(round(v) for v in rect)} touches an axis number {tuple(round(v) for v in hits[0])}")
                    for i, a in enumerate(placed):
                        for b in placed[i + 1 :]:
                            if overlap(a, b):
                                problems.append(f"{name}: two labels overlap at {tuple(round(v) for v in a)}")
    finally:
        mathstats_draw.Frame.finish = original
    check(not problems, "labels must keep clear of axis numbers and of each other: " + "; ".join(problems[:8]))


def test_offered_in_insert_and_panels_round_trip(app):
    app.fresh()
    app.settled(60)
    mine = json.dumps([item["id"] for item in templates()])
    found = app.js("""(() => {
      const ids = TEMPLATES.filter((t) => %s.includes(t.id)).map((t) => t.id);
      const items = insertItems();
      const search = (term) => insertFind(items, term).map((item) => item.id || item.kind);
      const words = { 'function graph': 'plot', 'asymptote': 'plot', 'piecewise': 'piecewise', 'linear programming': 'region', 'slope field': 'slopefield', 'unit circle': 'unitcircle', 'riemann': 'riemann', 'trapezium rule': 'riemann', 'matrix': 'matrix', 'determinant': 'matrix', 'simultaneous': 'simultaneous', 'worked solution': 'working', 'long division': 'longdivision', 'column addition': 'columnmethod', 'prime factors': 'factortree', 'table of values': 'valuetable', 'formula sheet': 'formulas', 'hundred square': 'numbergrid', 'times table': 'numbergrid', 'circle theorem': 'geometry', 'cylinder volume': 'solid', 'net': 'net', 'bearings': 'bearings', 'reflection': 'transformation', 'complex numbers': 'argand', 'histogram': 'histogram', 'cumulative frequency': 'cumfreq', 'tally': 'freqtable', 'two-way table': 'twoway', 'line of best fit': 'regression', 'standard deviation': 'summarystats', 'binomial': 'binomial', 'poisson': 'poisson', 't distribution': 'tdist', 'chi-squared test': 'chitest', 'confidence interval': 'confidence', 'hypothesis test': 'hypothesis', 'two dice': 'samplespace' };
      const misses = Object.entries(words).filter(([term, id]) => !search(term).slice(0, 6).includes(id)).map(([term, id]) => `${term} -> ${id}: ${search(term).slice(0, 6).join(',')}`);
      const bad = [];
      ids.forEach((kind) => {
        const template = TEMPLATES.find((t) => t.id === kind);
        const model = parseBlock(kind, template.lines);
        const before = serializeBlock(model).join('\\n');
        const spec = rowSpec(kind);
        if (BLOCKS[kind] && PANELS[kind] && model.body.some((line) => line.trim())) {
          const items = rowItems(kind, model.body);
          if (!items) { bad.push(`${kind}: no row editor`); return; }
          if (items.some((item) => item.type === 'raw')) bad.push(`${kind}: raw rows`);
          const again = rowLines(kind, items).map((line) => line.replace(/\\s+/g, ' ').trim()).join('|');
          const original = model.body.map((line) => line.replace(/\\s+/g, ' ').trim()).filter(Boolean).join('|');
          if (again !== original) bad.push(`${kind}: rows changed ${again} vs ${original}`);
        }
        S.panel = { range: { id: `t-${kind}`, start: 1, end: template.lines.length, kind, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${kind}: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        if (spec && !panel.querySelector('.grid-edit, .rw')) bad.push(`${kind}: panel shows raw text only`);
        if (panel.querySelector('.row label[title]')) bad.push(`${kind}: raw key row`);
        if (serializeBlock(S.panel.model).join('\\n') !== before) bad.push(`${kind}: opening the panel changed the source`);
      });
      S.panel = null;
      closePanel();
      return { ids, misses, bad, help: ids.filter((id) => !HELP[id]), guide: ids.filter((id) => !GUIDE[id]), icons: ids.filter((id) => !ICONS[id]) };
    })()""" % mine)
    check(len(found["ids"]) >= 40, f"Insert should offer the maths and statistics blocks: {found['ids']}")
    check(not found["misses"], f"search should find blocks by everyday words: {found['misses']}")
    check(not found["bad"], f"panels should round-trip with real editors: {found['bad']}")
    check(not found["help"] and not found["guide"] and not found["icons"], f"every block needs help, a guide and an icon: {found}")
    previews = [kind for kind in found["ids"] if not (ROOT / "studio" / "previews" / f"{kind}.webp").is_file()]
    check(not previews, f"every block needs a preview image: {previews}")


ENGINE = [
    test_numbers_match_known_values,
    test_every_block_builds_and_prints,
    test_bad_options_are_explained,
    test_empty_starters_are_quiet,
    test_features_and_layouts_are_right,
    test_labels_never_touch_axis_numbers,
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
