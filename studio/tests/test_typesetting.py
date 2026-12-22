import io
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(ENGINE))

BROKEN = """title: Broken maths
cover: no
contents: no
---

# One

A bad formula $x^{2$ sits in a sentence and a good one $y^2$ follows.

$$
\\frac{a}{b
$$

| Cell | Value |
|---|---|
| $\\foo{x}$ | 1 |

:::chart
type: nonsense
src: nowhere.csv
caption: A chart that cannot be drawn with $\\left( x$ in it.
:::

The text after every problem still prints.
"""

PROSE = """title: Spacing
cover: no
contents: no
---

# Paragraphs

""" + "\n\n".join(
    "Industrialisation transformed manufacturing communities, establishing extraordinary transportation infrastructure internationally while "
    "contemporaries documented overcrowded neighbourhoods, unprecedented urbanisation and remarkable technological experimentation across "
    "northern England during the nineteenth century, pages 25-52 and the years 1990-2000."
    for _ in range(8)
)


def run(*args):
    return subprocess.run([sys.executable, str(ENGINE / "build.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", timeout=600)


def built(text, name="essay"):
    folder = Path(tempfile.mkdtemp(prefix="mc-type-"))
    essay = folder / f"{name}.txt"
    essay.write_text(text, encoding="utf-8")
    pdf = folder / f"{name}.pdf"
    done = run(essay, pdf)
    assert done.returncode == 0 and pdf.is_file(), done.stdout[-600:] + done.stderr[-600:]
    return pdf


def sample(relative):
    folder = Path(tempfile.mkdtemp(prefix="mc-sample-"))
    source = EXAMPLES / relative
    if source.parent != EXAMPLES:
        shutil.copytree(source.parent, folder / source.parent.name)
        essay = folder / source.parent.name / source.name
    else:
        for name in ("data", "images", "code"):
            if (EXAMPLES / name).is_dir():
                shutil.copytree(EXAMPLES / name, folder / name)
        essay = folder / source.name
        shutil.copy(source, essay)
    pdf = folder / "out.pdf"
    done = run(essay, pdf)
    assert done.returncode == 0, done.stdout[-600:] + done.stderr[-600:]
    return pdf


def test_bad_maths_is_named_by_line_and_never_crashes():
    folder = Path(tempfile.mkdtemp(prefix="mc-maths-"))
    essay = folder / "maths.txt"
    essay.write_text(BROKEN, encoding="utf-8")
    done = run("--check", essay)
    out = done.stdout + done.stderr
    assert "Traceback" not in out, out[-800:]
    assert done.returncode != 0, "a document with broken maths must not pass the check"
    lines = sorted(set(int(n) for n in re.findall(r"maths\.txt:(\d+): maths:", out)))
    for wanted in (8, 10, 14):
        assert wanted in lines, f"line {wanted} should be named: {out}"
    assert "a { is never closed" in out and "unknown command \\foo" in out, out

    import build

    result = build.studio_build(essay, BROKEN, folder / "studio.pdf")
    assert not result.get("fatal"), result.get("fatal")
    assert any("maths:" in item for item in result["errors"]), result["errors"]
    import pymupdf

    with pymupdf.open(folder / "studio.pdf") as doc:
        text = "".join(page.get_text() for page in doc)
    assert "The text after every problem still prints." in text
    assert "$x^{2$" in text, "the broken formula should stay visible in place"


def test_every_block_kind_survives_broken_input():
    import build

    kinds = sorted({line.strip()[3:].split()[0] for path in EXAMPLES.rglob("*.txt") for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if re.match(r"^:::[a-z]", line.strip())})
    assert len(kinds) > 40, kinds
    body = "1,2\n3\n,,,\n$x^{$\ncaption: $\\frac{a$"
    text = "title: T\ncover: no\ncontents: no\n---\n\n# H\n\n" + "".join(f":::{kind}\n{body}\n:::\n\nAfter {kind}.\n\n" for kind in kinds)
    folder = Path(tempfile.mkdtemp(prefix="mc-kinds-"))
    essay = folder / "kinds.txt"
    essay.write_text(text, encoding="utf-8")
    result = build.studio_build(essay, text, folder / "kinds.pdf")
    assert not result.get("fatal"), result.get("fatal")
    assert result["errors"], "broken blocks should report problems"


def word_gaps(pdf):
    import pymupdf

    gaps = []
    with pymupdf.open(pdf) as doc:
        lines = []
        for page in doc:
            for block in page.get_text("rawdict")["blocks"]:
                for line in block.get("lines", []):
                    chars = [c for span in line["spans"] for c in span["chars"]]
                    sizes = [span["size"] for span in line["spans"] if span["chars"]]
                    if chars and sizes:
                        lines.append((chars, statistics.median(sizes)))
        widest = max(chars[-1]["bbox"][2] - chars[0]["bbox"][0] for chars, _ in lines)
        for chars, size in lines:
            if chars[-1]["bbox"][2] - chars[0]["bbox"][0] < widest * 0.97:
                continue
            for i in range(1, len(chars) - 1):
                if chars[i]["c"] == " " and chars[i - 1]["c"] != " " and chars[i + 1]["c"] != " ":
                    gaps.append((chars[i + 1]["bbox"][0] - chars[i - 1]["bbox"][2]) / size)
    return gaps


def extracted_words(pdf):
    import pymupdf
    import pypdf

    found = {}
    with pymupdf.open(pdf) as doc:
        found["pymupdf"] = "\n".join(page.get_text() for page in doc)
    found["pypdf"] = "\n".join(page.extract_text() for page in pypdf.PdfReader(pdf, strict=True).pages)
    try:
        from pdfminer.high_level import extract_text
    except ImportError:
        pass
    else:
        found["pdfminer"] = extract_text(str(pdf))
    return found


def body_words(text):
    return [word for word in re.findall(r"[\w\u00ad\u2010-]+", text) if not word.isdigit()]


def test_justified_text_layer_keeps_whole_words():
    pdf = built(PROSE)
    source = body_words(PROSE.split("# Paragraphs", 1)[1].replace("-", "\u2013"))
    for reader, text in extracted_words(pdf).items():
        assert "\xad" not in text, f"{reader} sees soft hyphens"
        words = body_words(text.replace("\u2013", "-").replace("-", "\u2013"))
        words = [word for word in words if word not in {"Spacing", "Paragraphs"}]
        assert words == source, f"{reader} words differ from the source: {[w for w in words if w not in source][:8]}"
    text = extracted_words(pdf)["pymupdf"]
    assert "25\u201352" in text and "1990\u20132000" in text, "number ranges should take an en dash"


def test_hyphenation_is_opt_in_and_never_leaks_soft_hyphens():
    pdf = built(PROSE.replace("contents: no\n", "contents: no\nhyphenation: yes\n"))
    for reader, text in extracted_words(pdf).items():
        assert "\xad" not in text, f"{reader} sees soft hyphens"
    assert re.search(r"\w-\n", extracted_words(pdf)["pymupdf"]), "hyphenation: yes should break some words at line ends"
    folder = Path(tempfile.mkdtemp(prefix="mc-hy-"))
    shutil.copytree(EXAMPLES / "Demo Essay", folder / "Demo Essay")
    essay = folder / "Demo Essay" / "Industrial Revolution Essay.txt"
    essay.write_text(essay.read_text(encoding="utf-8").replace("---", "hyphenation: yes\n---", 1), encoding="utf-8")
    done = run(essay, folder / "out.pdf")
    assert done.returncode == 0, done.stdout[-400:]
    gaps = word_gaps(folder / "out.pdf")
    plain = word_gaps(sample("Demo Essay/Industrial Revolution Essay.txt"))
    assert max(gaps) < max(plain) and statistics.mean(gaps) < statistics.mean(plain), f"hyphenation should tighten spacing: {max(gaps):.2f}/{statistics.mean(gaps):.2f} vs {max(plain):.2f}/{statistics.mean(plain):.2f}"


def test_latex_numbers_keep_reading_order():
    import pymupdf

    pdf = sample("Example Essay.txt")
    with pymupdf.open(pdf) as doc:
        text = " ".join(page.get_text() for page in doc)
    flat = " ".join(text.split())
    assert "Nature, 261, 459\u2013467." in flat, flat[flat.find("Nature") : flat.find("Nature") + 60]
    assert "19(1), 25\u201352." in flat


def figure_holes(pdf):
    import build
    import pymupdf

    holes = []
    with pymupdf.open(pdf) as doc:
        for index in range(1, len(doc)):
            page = doc[index]
            items = build.page_items(page)
            if not items:
                continue
            first = min(items, key=lambda box: box.y0)
            pictures = [box for box in build.page_items(page) if box.height > 40 and box.y0 <= first.y0 + 6]
            if not pictures or any(w[1] < first.y0 + 2 and w[4].strip() for w in page.get_text("words")):
                continue
            before = doc[index - 1]
            bottom = max((box.y1 for box in build.page_items(before)), default=0)
            holes.append((before.rect.height - 71 - bottom) / before.rect.height)
    return holes


def test_text_moves_up_to_fill_holes_before_figures():
    pdf = sample("Demo Essay/Industrial Revolution Essay.txt")
    holes = figure_holes(pdf)
    assert all(hole < 0.18 for hole in holes), f"holes before figures: {[round(h, 2) for h in holes]}"


def test_wrapped_figure_stays_with_its_paragraph():
    import pymupdf

    pdf = sample("Example Essay.txt")
    with pymupdf.open(pdf) as doc:
        for page in doc:
            if re.search(r"Figure \d+: A wrapped figure", page.get_text()):
                assert "This paragraph flows around the figure" in page.get_text(), "the wrapped figure and its paragraph should share a page"
                return
    raise AssertionError("wrapped figure not found")


def test_chart_ticks_share_decimals_and_group_thousands():
    data = Path(tempfile.mkdtemp(prefix="mc-chart-"))
    folder = data / "doc"
    (folder / "data").mkdir(parents=True)
    (folder / "data" / "v.csv").write_text("region,visitors\nNorth,15000\nSouth,1250000\nEast,48000\nWest,920000\n", encoding="utf-8")
    (folder / "data" / "e.csv").write_text("n,est\n2,4.7514\n3,4.6563\n4,4.6682\n5,4.6687\n", encoding="utf-8")
    essay = folder / "charts.txt"
    essay.write_text(
        "title: Charts\ncover: no\ncontents: no\n---\n\n# C\n\n:::chart\ntype: bar\nsrc: data/v.csv\nx: region\ny: visitors\nlabels: yes\ncaption: Visitors.\nid: v\n:::\n\n"
        ":::chart\ntype: line\nsrc: data/e.csv\nx: n\ny: est\ncaption: Estimates.\nid: e\n:::\n\nSee @fig:v and @fig:e.\n",
        encoding="utf-8",
    )
    done = run(essay, folder / "charts.pdf")
    assert done.returncode == 0, done.stdout[-400:]
    import pymupdf

    with pymupdf.open(folder / "charts.pdf") as doc:
        words = [w[4] for page in doc for w in page.get_text("words")]
    assert "1,250,000" in words and "15,000" in words, words
    ticks = [w for w in words if re.fullmatch(r"4\.\d+", w)]
    assert ticks and len({len(t) for t in ticks if t != "4.6692"}) == 1, f"ticks should share decimals: {ticks}"


def test_every_figure_and_formula_has_alt_text():
    import pymupdf

    pdf = sample("Example Essay.txt")
    total = named = 0
    with pymupdf.open(pdf) as doc:
        for xref in range(1, doc.xref_length()):
            try:
                kind = doc.xref_get_key(xref, "S")
            except Exception:
                continue
            if kind[1] == "/Figure":
                total += 1
                named += doc.xref_get_key(xref, "Alt")[0] != "null"
    assert total > 20 and named == total, f"{named} of {total} figures have alt text"


def test_map_labels_fit_inside_the_frame():
    from lib.halos import settle

    svg = '<svg style="font-size:12px"><text x="5" y="20" font-size="11" stroke="#fff" stroke-width="3" paint-order="stroke">Greece</text></svg>'
    out = settle(svg, "Cambria")
    width = float(re.search(r'width="([\d.]+)"', out).group(1))
    assert 30 < width < 40, f"backing for 'Greece' at 11px should hug the word: {width}"
    script = "import('./maps/draw.mjs').then((m) => { const p = new m.Placer(200, 200); p.within(100, 100, 90); console.log(JSON.stringify([p.placeCentered('Japan', 185, 100, 11), p.placeCentered('Egypt', 100, 100, 11)])); })"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, cwd=ENGINE)
    assert json.loads(done.stdout) == [False, True], done.stdout + done.stderr


def test_project_pictures_are_stored_once_and_restored_exactly():
    import build
    import pymupdf

    pdf = sample("Demo Essay/Industrial Revolution Essay.txt")
    with pymupdf.open(pdf) as doc:
        data = doc.embfile_get("essay-project.zip")
        size = len(doc.tobytes())
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert build.SHARED in names and not any(name.endswith(".jpg") for name in names), names
    folder = Path(tempfile.mkdtemp(prefix="mc-restore-"))
    zipfile.ZipFile(io.BytesIO(data)).extractall(folder)
    assert build.restore_shared(folder, pdf) == 4
    for picture in (EXAMPLES / "Demo Essay" / "images").glob("*.jpg"):
        assert (folder / "images" / picture.name).read_bytes() == picture.read_bytes(), picture.name
    assert size < 1_300_000, f"PDF is {size} bytes"


def test_engine_import_skips_layout_models():
    done = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, '.'); import build, pymupdf; print('onnxruntime' in sys.modules)"], capture_output=True, text=True, cwd=ENGINE)
    assert done.stdout.strip() == "False", done.stdout + done.stderr


TESTS = [
    test_bad_maths_is_named_by_line_and_never_crashes,
    test_every_block_kind_survives_broken_input,
    test_justified_text_layer_keeps_whole_words,
    test_hyphenation_is_opt_in_and_never_leaks_soft_hyphens,
    test_latex_numbers_keep_reading_order,
    test_text_moves_up_to_fill_holes_before_figures,
    test_wrapped_figure_stays_with_its_paragraph,
    test_chart_ticks_share_decimals_and_group_thousands,
    test_every_figure_and_formula_has_alt_text,
    test_map_labels_fit_inside_the_frame,
    test_project_pictures_are_stored_once_and_restored_exactly,
    test_engine_import_skips_layout_models,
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
