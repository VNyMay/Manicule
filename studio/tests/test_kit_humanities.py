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

HEAD = "title: Humanities\ncover: no\ncontents: no\n---\n\n"
DUMP = """
const fs = require('fs');
const out = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ id: k.kind, group: spec.group, lines: k.template, starter: k.starter || null, body: k.hasBody !== false }));
new Function('registerKit', fs.readFileSync('kit-humanities.js', 'utf8'))(registerKit);
process.stdout.write(JSON.stringify(out));
"""

PRINTED = {
    "extract": ["Source A", "5 March 1946", "iron curtain"],
    "sourceanalysis": ["Origin", "Limitation", "Fulton, 1946"],
    "causechain": ["Long-term causes", "Trigger", "The French Revolution"],
    "timescale": ["Elizabeth I", "1588", "Spanish Armada"],
    "keypeople": ["Emmeline Pankhurst", "1858–1928"],
    "historiography": ["Historian", "Orthodox", "Gaddis"],
    "perspectives": ["Perspective", "Shop owners"],
    "climate": ["Rainfall (mm)", "Temperature", "Total rainfall 603 mm"],
    "transect": ["Hill fort", "Vertical exaggeration"],
    "longprofile": ["Waterfall", "Distance from source (km)"],
    "windrose": ["Calm 4%", "SW", "over 20 km/h"],
    "kite": ["Marram grass", "Scale: 50%"],
    "ternary": ["Clay (%)", "Sample 2"],
    "hydrograph": ["Lag time 12 h", "Peak discharge"],
    "dtm": ["Stage 3", "Late expanding", "Japan"],
    "spearman": ["Rank", "Site 6", "−0.943"],
    "conjugation": ["parlons", "Imperfect", "ils/elles"],
    "declension": ["Genitive", "Männern"],
    "ipa": ["/kæt/", "Pronunciation"],
    "translation": ["Idiomatic", "It is pouring"],
    "closereading": ["temperate", "legal metaphor", "Sonnet 18"],
    "scansion": ["com", "pare", "A"],
    "motifs": ["Guilt", "Act 5"],
    "quotebank": ["Paradox", "Out, damned spot!"],
    "chords": ["Am"],
    "chordsheet": ["Twinkle, twinkle,", "Verse", "Key: C"],
    "musicscale": ["D major", "A harmonic minor"],
    "piano": ["D minor"],
    "fifths": ["Major outside", "F♯"],
    "setlist": ["Autumn Leaves", "Total", "9:45"],
    "artlabel": ["Artemisia Gentileschi", "1593–1656", "Oil on canvas"],
    "visualanalysis": ["Composition", "Principles"],
    "premises": ["∴", "Socrates is mortal."],
}

MARKS = {
    "chords": ("<circle", 9),
    "piano": ("<rect", 24),
    "timescale": ("<rect", 5),
    "windrose": ("<path", 20),
    "motifs": ('class="hm-dot', 14),
    "conjugation": ('class="hm-end"', 12),
    "fifths": ("<line", 12),
    "ternary": ("<circle", 3),
}

BAD = {
    ":::climate\nJan: 5\n:::": "needs a temperature and a rainfall",
    ":::climate\nunits: kelvin\n---\nJan: 5, 50\nFeb: 6, 40\n:::": "units must be one of",
    ":::transect\n0: 10\n:::": "needs at least two lines",
    ":::windrose\nUP: 3\nN: 2\n:::": "compass point",
    ":::kite\nat: 0, 10\n---\nHeather: 1, 2, 3\n:::": "at must list 3 distances",
    ":::ternary\nSample: 1, 2\n:::": "cannot read",
    ":::hydrograph\n0: 1, 2\n:::": "at least three lines",
    ":::dtm\nNiger: 9\n:::": "stage 1 to 5",
    ":::spearman\nA: 1, 2\nB: 3, 4\n:::": "at least three rows",
    ":::timescale\n1600-1500: Odd\n:::": "ends before it starts",
    ":::causechain\nLong-term causes: x\n:::": "needs 'event: ...'",
    ":::causechain\nevent: E\n---\nFood: x\n:::": "cause or a consequence",
    ":::motifs\nA: 1\n:::": "needs 'parts:",
    ":::motifs\nparts: A, B\n---\nX: 7\n:::": "is not one of the parts",
    ":::chords\nH7\n:::": "not in the built-in guitar chords",
    ":::chords\nC: x3201\n:::": "must give 6 strings",
    ":::musicscale\nD wobbly\n:::": "unknown scale",
    ":::piano\nC major: H4\n:::": "is not a note",
    ":::fifths\nkey: Q\n:::": "is not on the circle",
    ":::scansion\n---\nShall I com-pare\nx / x\n:::": "4 syllables but 3 stress marks",
    ":::setlist\nSong | C | 90 | long\n:::": "must look like 3:45",
    ":::conjugation\nendings: maybe\n---\nje parle\n:::": "must be yes or no",
    ":::ipa\nbrackets: round\n---\ncat: kat\n:::": "brackets must be one of",
    ":::sourceanalysis\njust text\n:::": "cannot read",
    ":::premises\ntherefore: maybe\n---\nA.\nC: B.\n:::": "therefore must be one of",
}

COMPLETE = {"dtm", "fifths"}
TEXT_KINDS = {"extract", "closereading", "scansion", "chordsheet", "artlabel"}
DRAWN = {"causechain", "timescale", "climate", "transect", "longprofile", "windrose", "kite", "ternary", "hydrograph", "dtm", "chords", "piano", "fifths"}


def templates():
    done = subprocess.run(["node", "-e", DUMP], cwd=ROOT / "studio", capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def test_every_block_builds_and_prints():
    from lib.parse import compile_text

    import pymupdf

    items = templates()
    check(len(items) >= 30, f"the humanities kit should offer at least 30 blocks: {len(items)}")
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
            if item["id"] in MARKS:
                mark, count = MARKS[item["id"]]
                check(body.count(mark) >= count, f"{item['id']} should draw {count} {mark} marks, drew {body.count(mark)}")
        whole = folder / "all.txt"
        blocks = "\n\n".join("\n".join(item["lines"]) for item in items)
        for paper, orientation in (("a4", "portrait"), ("letter", "landscape")):
            extra = f"paper: {paper}\n" + ("orientation: landscape\n" if orientation == "landscape" else "")
            whole.write_text(HEAD.replace("---", extra + "---") + blocks + "\n", encoding="utf-8")
            pdf = folder / f"all-{paper}.pdf"
            done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(whole), str(pdf)], capture_output=True, text=True, encoding="utf-8", timeout=900)
            check(done.returncode == 0 and pdf.is_file(), f"the document should build on {paper} {orientation}: {done.stdout[-600:]}{done.stderr[-600:]}")
            check("ERROR" not in done.stdout, f"no problems on {paper} {orientation}: {done.stdout[-800:]}")
            if paper == "a4":
                text = re.sub(r"\s+", " ", " ".join(page.get_text() for page in pymupdf.open(pdf)))
                missing = [f"{kind}: {word}" for kind, words in PRINTED.items() for word in words if word not in text]
                check(not missing, f"the PDF should show each block's text: {missing}")


def test_bad_options_are_explained():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "bad.txt"
        for block, words in BAD.items():
            source = HEAD + block + "\n"
            path.write_text(source, encoding="utf-8")
            try:
                _, _, _, _, report = compile_text(path, source)
            except Exception as error:
                raise AssertionError(f"{block.splitlines()[0]} crashed: {type(error).__name__}: {error}")
            joined = " ".join(report.errors + report.warnings)
            check(words in joined, f"{block.splitlines()[0]} should explain '{words}', said {report.errors} {report.warnings}")


def test_empty_starters_never_print():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "empty.txt"
        for item in templates():
            if not item["body"] or item["id"] in COMPLETE:
                continue
            lines = item["starter"] or [item["lines"][0], ":::"]
            source = HEAD + "Before.\n\n" + "\n".join(lines) + "\n\nAfter.\n"
            path.write_text(source, encoding="utf-8")
            _, _, body, _, report = compile_text(path, source)
            check(not report.errors, f"a new {item['id']} should not be an error: {report.errors}")
            check("<svg" not in body and "hm-" not in body and "<table" not in body, f"a new {item['id']} should print nothing yet")


def test_names_are_its_own():
    from lib import parse
    from lib.kits import KITS

    mine = next(kit for kit in KITS if kit.__module__.endswith(".humanities"))
    others = {name for kit in KITS if kit is not mine for name in getattr(kit, "DIRS", ())}
    clash = sorted(mine.DIRS & others)
    check(not clash, f"humanities block names must not clash with other kits: {clash}")
    lost = sorted(name for name in mine.DIRS if getattr(parse.Compiler, f"dir_{name}") is not vars(mine)[f"dir_{name}"])
    check(not lost, f"humanities blocks must run their own code: {lost}")
    methods = {name for name in vars(mine) if not name.startswith("__")} - {"DIRS"}
    taken = {name for kit in KITS if kit is not mine for name in vars(kit)}
    check(not (methods & taken), f"humanities methods must not clash with other kits: {sorted(methods & taken)}")
    files = [*(ROOT / "engine" / "lib" / "kits").glob("humanities*.py"), ROOT / "engine" / "css" / "humanities.css", ROOT / "studio" / "kit-humanities.js", ROOT / "ai" / "parts" / "kits" / "humanities.md"]
    dashes = [file.name for file in files if "—" in file.read_text(encoding="utf-8")]
    check(not dashes, f"no em dashes in the humanities files: {dashes}")


def test_offered_in_insert_and_panels_round_trip(app):
    app.fresh()
    app.settled(60)
    text_kinds = json.dumps(sorted(TEXT_KINDS))
    found = app.js("""(() => {
      const textKinds = new Set(%s);
      const ids = TEMPLATES.filter((t) => %s.includes(t.id) && t.kind === t.id).map((t) => t.id);
      const items = insertItems();
      const search = (term) => insertFind(items, term).map((item) => item.id || item.kind);
      const words = { 'climate graph': 'climate', 'rainfall': 'climate', 'cross section': 'transect', 'wind rose': 'windrose', 'kite': 'kite', 'soil texture': 'ternary', 'hydrograph': 'hydrograph', 'demographic transition': 'dtm', 'spearman': 'spearman', 'conjugation': 'conjugation', 'verb': 'conjugation', 'declension': 'declension', 'ipa': 'ipa', 'phonetic': 'ipa', 'scansion': 'scansion', 'iambic': 'scansion', 'close reading': 'closereading', 'quotations': 'quotebank', 'motif': 'motifs', 'guitar chords': 'chords', 'ukulele': 'chords', 'lyrics': 'chordsheet', 'scale': 'musicscale', 'piano': 'piano', 'circle of fifths': 'fifths', 'set list': 'setlist', 'museum label': 'artlabel', 'syllogism': 'premises', 'historians': 'historiography', 'primary source': 'extract', 'opvl': 'sourceanalysis', 'causes': 'causechain', 'choropleth': 'datamap', 'north arrow': 'locationmap' };
      const misses = Object.entries(words).filter(([term, id]) => !search(term).slice(0, 8).includes(id)).map(([term, id]) => `${term} -> ${id}: ${search(term).slice(0, 8).join(',')}`);
      const bad = [];
      ids.forEach((kind) => {
        const template = TEMPLATES.find((t) => t.id === kind);
        const model = parseBlock(kind, template.lines);
        const before = serializeBlock(model).join('\\n');
        if (!textKinds.has(kind) && kind !== 'fifths') {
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
        if (!textKinds.has(kind) && kind !== 'fifths' && !panel.querySelector('.grid-edit, .rw')) bad.push(`${kind}: panel shows raw text only`);
        if (panel.querySelector('.row label[title]')) bad.push(`${kind}: raw key row`);
        if (serializeBlock(S.panel.model).join('\\n') !== before) bad.push(`${kind}: opening the panel changed the source`);
      });
      S.panel = null;
      closePanel();
      const all = ids.concat(['datamap', 'locationmap']);
      return { ids, misses, bad, help: all.filter((id) => !HELP[id]), guide: ids.filter((id) => !GUIDE[id]), icons: ids.filter((id) => !ICONS[id]) };
    })()""" % (text_kinds, json.dumps(sorted(PRINTED))))
    check(len(found["ids"]) >= 30, f"Insert should offer the humanities blocks: {found['ids']}")
    check(not found["misses"], f"search should find humanities blocks by everyday words: {found['misses']}")
    check(not found["bad"], f"humanities panels should round-trip with real editors: {found['bad']}")
    check(not found["help"] and not found["guide"] and not found["icons"], f"every humanities block needs help, a guide and an icon: {found}")
    previews = [kind for kind in found["ids"] + ["datamap", "locationmap"] if not (ROOT / "studio" / "previews" / f"{kind}.webp").is_file()]
    check(not previews, f"every humanities block needs a preview image: {previews}")


FOCUSED = {
    "Luxembourg": ["49.61, 6.13"],
    "Brazil": ["-15.79, -47.88", "-3.12, -60.02"],
    "Kenya": ["-1.29, 36.82", "-4.04, 39.67"],
    "Norway": ["59.91, 10.75", "69.65, 18.96"],
    "Philippines": ["14.60, 120.98", "7.19, 125.46"],
    "Fiji": ["-18.14, 178.44", "-16.85, -179.97"],
}


def test_focused_maps_are_whole():
    import pymupdf

    blocks = [":::map\nfocus: world\ncaption: World.\n:::"]
    for country, points in FOCUSED.items():
        lines = "\n".join(f"point: {spot} | Spot {index + 1}" for index, spot in enumerate(points))
        blocks.append(f":::map\nfocus: {country}\n{lines}\ncaption: {country}.\n:::")
    with tempfile.TemporaryDirectory() as folder:
        essay = Path(folder) / "maps.txt"
        essay.write_text(HEAD + "\n\n".join(blocks) + "\n", encoding="utf-8")
        pdf = Path(folder) / "maps.pdf"
        done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(pdf), "--keep-html"], capture_output=True, text=True, encoding="utf-8", timeout=900)
        check(done.returncode == 0 and pdf.is_file() and "ERROR" not in done.stdout, f"the maps should build: {done.stdout[-600:]}{done.stderr[-400:]}")
        page = (Path(folder) / "maps.built.html").read_text(encoding="utf-8")
        svgs = re.findall(r"<svg viewBox=\"0 0 [\d.]+ [\d.]+\"[^>]*role=\"img\"[\s\S]*?</svg>", page)
        check(len(svgs) == len(blocks), f"every map should be drawn: {len(svgs)} of {len(blocks)}")
        ids = re.findall(r'<clipPath id="([^"]+)"', page)
        check(len(ids) == len(set(ids)), f"each map needs its own clip shape, or later maps are cut to the first one's size: {ids}")
        for country, svg in zip(["world", *FOCUSED], svgs):
            for used in re.findall(r"url\(#([^)]+)\)", svg):
                check(f'id="{used}"' in svg, f"{country}: the map points at a shape it does not define ({used})")
            if country == "world":
                continue
            box = re.search(r'<clipPath id="[^"]+"><rect width="([\d.]+)" height="([\d.]+)"/>', svg)
            check(box, f"{country}: the map should have a frame")
            width, height = float(box.group(1)), float(box.group(2))
            dots = [(float(x), float(y)) for x, y in re.findall(r'<circle cx="([-\d.]+)" cy="([-\d.]+)" r="5" fill="#c0392b"', svg)]
            check(len(dots) == len(FOCUSED[country]), f"{country}: every point should be drawn, found {len(dots)}")
            outside = [dot for dot in dots if not (4 <= dot[0] <= width - 4 and 4 <= dot[1] <= height - 4)]
            check(not outside, f"{country}: points must sit inside the picture: {outside} in {width}x{height}")
            if len(dots) > 1:
                spread = max(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a in dots for b in dots)
                check(spread > width * 0.12, f"{country}: the map should zoom to the country, points are only {spread:.0f}px apart")
            check(f">{country}</text>" in svg, f"{country}: the focused country should be named on the map")
        text = " ".join(sheet.get_text() for sheet in pymupdf.open(pdf))
        check(all(f"{country}." in text for country in FOCUSED), "every focused map should reach the PDF with its caption")


def test_us_states_and_counties_draw():
    blocks = [":::map\nfocus: United States\nlevel: 1\ncaption: States.\n:::", ":::map\nfocus: United States\nlevel: 2\ncaption: Counties.\n:::"]
    with tempfile.TemporaryDirectory() as folder:
        essay = Path(folder) / "us.txt"
        essay.write_text(HEAD + "\n\n".join(blocks) + "\n", encoding="utf-8")
        pdf = Path(folder) / "us.pdf"
        done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(pdf), "--keep-html"], capture_output=True, text=True, encoding="utf-8", timeout=900)
        check(done.returncode == 0 and pdf.is_file() and "ERROR" not in done.stdout, f"the US maps should build: {done.stdout[-600:]}{done.stderr[-400:]}")
        page = (Path(folder) / "us.built.html").read_text(encoding="utf-8")
        check("clipExtent" not in page, "the albers-usa projection has no clipExtent and must not be asked for one")
        svgs = re.findall(r"<svg viewBox=\"0 0 [\d.]+ [\d.]+\"[^>]*role=\"img\"[\s\S]*?</svg>", page)
        check(len(svgs) == 2, f"both US maps should be drawn: {len(svgs)} of 2")
        states, counties = (svg.count("<path") for svg in svgs)
        check(states >= 50, f"the states map should draw every state, found {states} shapes")
        check(counties >= 3000, f"the counties map should draw every county, found {counties} shapes")


ENGINE = [test_names_are_its_own, test_focused_maps_are_whole, test_us_states_and_counties_draw, test_bad_options_are_explained, test_empty_starters_never_print, test_every_block_builds_and_prints]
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
