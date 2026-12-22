import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
STUDIO = ROOT / "studio"
sys.path.insert(0, str(ENGINE))

from lib import pdffix  # noqa: E402
from lib.inline import curl, render_inline  # noqa: E402
from lib.parse import compile_text  # noqa: E402

ASTRAL = "\U0001d400\U0001d401\U0001d402 \U0001d465 \U0001f600"
ESSAY = f"""title: Unicode Test
font: Cambria
header: {{title}}
---

# Intro

Plain "quoted" words and it's fine. Maths {ASTRAL} done.

> A blockquote with "double" and 'single' quotes.

| Head "a" | Head 'b' |
|---|---|
| cell "one" | it's 'two' |

- a "listed" item

Inline `code "straight"` stays.
"""


def build(text, name="essay"):
    folder = Path(tempfile.mkdtemp())
    essay = folder / f"{name}.txt"
    essay.write_text(text, encoding="utf-8")
    pdf = folder / f"{name}.pdf"
    done = subprocess.run([sys.executable, str(ENGINE / "build.py"), str(essay), str(pdf)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0 and pdf.is_file(), done.stdout[-400:] + done.stderr[-400:]
    return pdf


def cmap_problems(pdf):
    import pymupdf

    problems = []
    with pymupdf.open(pdf) as doc:
        for ref in pdffix.cmap_refs(doc):
            stream = doc.xref_stream(ref)
            if pdffix.broken(stream):
                problems.append(ref)
    return problems


def test_every_tounicode_map_is_valid_utf16():
    pdf = build(ESSAY)
    assert not cmap_problems(pdf), f"broken ToUnicode maps in {cmap_problems(pdf)}"
    import pypdf

    text = "".join(page.extract_text() for page in pypdf.PdfReader(pdf, strict=True).pages)
    for char in ASTRAL.split():
        assert char in text, f"{char!r} not extracted"
    assert "Plain" in text and "blockquote" in text


def test_metadata_names_manicule_and_project_rides_as_attachment():
    import pymupdf

    pdf = build(ESSAY)
    with pymupdf.open(pdf) as doc:
        meta = doc.metadata
        assert meta["creator"].startswith("Manicule") and meta["producer"].startswith("Manicule"), meta
        info = doc.xref_object(int(doc.pdf_trailer().split("/Info")[1].split()[0]))
        assert "null" not in info, info
        assert "essay-project.zip" in doc.embfile_names()
        words = " ".join(page.get_text() for page in doc)
        assert "essay-project" not in words and "PK\x03\x04" not in words


def test_no_engine_path_blanks_creator_or_producer():
    for file in [*ENGINE.glob("*.py"), *(ENGINE / "lib").glob("*.py")]:
        text = file.read_text(encoding="utf-8")
        assert not re.search(r'"(creator|producer)":\s*""', text), f"{file.name} writes an empty creator or producer"


def test_cmap_rebuild_handles_every_form():
    stream = (
        b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        b"3 beginbfchar\n<0001> <1d400>\n<0002> <0041>\n<0003> <0066006C>\nendbfchar\n"
        b"3 beginbfrange\n<0010> <0012> <1d465>\n<0020> <0021> [<1f600> <0042>]\n<0030> <0032> <0061>\nendbfrange\n"
        b"endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
    )
    assert pdffix.broken(stream)
    fixed = pdffix.rebuilt(stream)
    assert not pdffix.broken(fixed)
    chars, ranges = pdffix.mappings(fixed)
    found = dict(chars)
    assert found[b"0001"] == "\U0001d400" and found[b"0002"] == "A" and found[b"0003"] == "fl"
    assert found[b"0010"] == "\U0001d465" and found[b"0012"] == "\U0001d467"
    assert found[b"0020"] == "\U0001f600" and found[b"0021"] == "B"
    assert (b"0030", b"0032", "a") in ranges
    assert fixed.startswith(b"/CIDInit") and fixed.rstrip().endswith(b"end")


def test_quotes_curl_in_every_block_but_code():
    folder = Path(tempfile.mkdtemp())
    essay = folder / "q.txt"
    essay.write_text(ESSAY, encoding="utf-8")
    body = compile_text(essay)[2]
    quote = re.search(r"<blockquote[\s\S]*?</blockquote>", body).group(0)
    assert "\u201cdouble\u201d" in quote and "\u2018single\u2019" in quote, quote
    table = re.search(r"<table[\s\S]*?</table>", body).group(0)
    assert "\u201ca\u201d" in table and "\u201cone\u201d" in table and "it\u2019s \u2018two\u2019" in table, table
    assert "\u201clisted\u201d" in body and "\u201cquoted\u201d" in body and "it\u2019s fine" in body
    code = re.search(r'<code class="inline">([^<]*)</code>', body).group(1)
    assert "\u201c" not in code and ('"straight"' in code or "&quot;straight&quot;" in code), code


def test_quotes_stay_straight_when_the_document_says_so():
    folder = Path(tempfile.mkdtemp())
    essay = folder / "q.txt"
    essay.write_text(ESSAY.replace("font: Cambria\n", "font: Cambria\nsmart-quotes: no\n"), encoding="utf-8")
    quote = re.search(r"<blockquote[\s\S]*?</blockquote>", compile_text(essay)[2]).group(0)
    assert "double" in quote and "\u201c" not in quote and "\u2019" not in quote, quote


def test_curl_rules():
    cases = {
        '"hi" there': "\u201chi\u201d there",
        "it's 'fine'": "it\u2019s \u2018fine\u2019",
        "the '90s": "the \u201990s",
        '<em>"x"</em>': "<em>\u201cx\u201d</em>",
        '("a")': "(\u201ca\u201d)",
        'say "': "say \u201d",
    }
    for given, wanted in cases.items():
        assert curl(given) == wanted, (given, curl(given))
    shown = render_inline('[“k”](http://a.b/q) ["link"](http://a.b/"q") $a"b$ `"c"`')
    assert "\u201clink\u201d" in shown and 'href="http://a.b/&quot;q&quot;"' in shown and 'a"b$' in shown and '>"c"<' in shown, shown


def test_figure_mention_warnings_can_be_turned_off():
    from lib import checks

    text = "title: Appendix\n{switch}---\n\n# A\n\n![A chart](missing.png){{#fig:one}}\n\nText.\n"
    folder = Path(tempfile.mkdtemp())
    essay = folder / "a.txt"
    for switch, wanted in (("", True), ("figure-mentions: no\n", False)):
        source = text.format(switch=switch)
        essay.write_text(source, encoding="utf-8")
        report = compile_text(essay)[4]
        warned = any("never mentioned" in str(item) for item in report.warnings)
        assert warned == wanted, (switch, report.warnings)
        found = checks.essay_report(folder / "checks.json", essay, source)["findings"]
        listed = any("never mentioned" in item["text"] for item in found)
        assert listed == wanted, (switch, [item["text"] for item in found])
        assert not any("Unknown setting" in item["text"] for item in found)
    panel = (STUDIO / "check.js").read_text(encoding="utf-8")
    assert "setHeader('figure-mentions', 'no')" in panel


TESTS = [
    test_every_tounicode_map_is_valid_utf16,
    test_metadata_names_manicule_and_project_rides_as_attachment,
    test_no_engine_path_blanks_creator_or_producer,
    test_cmap_rebuild_handles_every_form,
    test_quotes_curl_in_every_block_but_code,
    test_quotes_stay_straight_when_the_document_says_so,
    test_curl_rules,
    test_figure_mention_warnings_can_be_turned_off,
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
