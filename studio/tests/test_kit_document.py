import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
IMAGE = ROOT / "examples" / "images" / "bifurcation-small.png"
KINDS = {
    "pullquote": "pullquote", "epigraph": "epigraph", "verse": "poem", "letter": "letter", "memo": "memo", "signature": "signature",
    "form": "form", "qr": "qr", "pdf": "pdf", "divider": "divider", "contents": "contents", "list-of-figures": "figures",
    "list-of-tables": "tables", "appendix": "appendix", "numbering": "numbering", "watermark": "draft", "nocount": "word count",
    "figures": "side by side", "tree": "hierarchy", "landscape-start": "landscape", "landscape-end": "portrait",
}
LONG = "\n".join(f"Line {n} of a long poem that keeps going across the page so that it has to wrap at least once here," for n in range(1, 61))
BODY = f"""
:::contents

:::list-of-figures

:::list-of-tables

# Introduction

:::epigraph
by: T. S. Eliot
---
We shall not cease from exploration.
:::

Counted words here.

:::nocount
Zebra question words never counted.
:::

:::pullquote
by: Ada Lovelace
---
Quokka weaves algebraic patterns.
:::

:::divider
:::

:::divider
look: stars
:::

:::verse
title: Long Poem
by: Someone
numbers: 5
---
{LONG}

  Indented closing line.
:::

:::qr
link: example.com/register
label: Scan to register
:::

:::memo
to: All staff
from: Jane Smith
date: 3 March 2026
subject: Office closure
:::

:::letter
date: 3 March 2026
---
From:
Jane Smith
12 High Street
To:
Ali Hassan
4 Mill Lane
:::

:::form
Full name
Date: half
Phone: half
I agree to the terms: tick
Comments: 3 lines
:::

:::watermark
text: Draft
:::

# Results

:::figures
cols: 2
caption: Two views.
---
{IMAGE.as_posix()} | First
{IMAGE.as_posix()} | Second
:::

:::table
caption: Raw numbers.
---
| a | b |
|---|---|
| 1 | 2 |
:::

:::tree
caption: Company structure.
---
Director
  Finance
  Sales
:::

:::signature
date: yes
---
Jane Smith | Director
Ali Hassan | Witness
:::

:::numbering restart 7

:::appendix Consent form
:::

:::pdf
src: sample.pdf
pages: 1-2
:::
"""
EXPECTED = [
    "List of Figures", "List of Tables", "Figure 1", "Table 1", "We shall not cease", "Quokka weaves", "Long Poem", "Line 60 of a long poem",
    "Indented closing line", "Scan to register", "example.com/register", "Memo", "Office closure", "12 High Street", "4 Mill Lane", "Full name",
    "Phone", "I agree to the terms", "Comments", "Jane Smith", "Witness", "Appendix A: Consent form",
]


def sample_pdf(folder):
    import pymupdf

    doc = pymupdf.open()
    for n in (1, 2, 3):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 96), f"Sample page {n}", fontsize=20)
    doc.save(str(folder / "sample.pdf"))


def build(folder, head, body, name="doc"):
    source = folder / f"{name}.txt"
    source.write_text(head + "---\n" + body, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ENGINE / "build.py"), str(source), str(folder / f"{name}.pdf")], capture_output=True, text=True, encoding="utf-8")
    return done, folder / f"{name}.pdf"


def problems(done):
    return [line for line in (done.stdout + done.stderr).splitlines() if re.match(r"\s*(ERROR|error|warning)\b", line.strip())]


def test_blocks_print_on_every_paper():
    import pymupdf

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        sample_pdf(folder)
        for paper in ("A4", "Letter", "A5", "Legal"):
            done, pdf = build(folder, f"title: Blocks\ncover: no\npaper: {paper}\n", BODY, paper)
            assert done.returncode == 0, f"{paper}: the document should build: {done.stdout[-600:]}{done.stderr[-600:]}"
            assert not problems(done), f"{paper}: no problems expected: {problems(done)}"
            with pymupdf.open(pdf) as doc:
                text = " ".join(page.get_text() for page in doc)
                missing = [word for word in EXPECTED if word not in text]
                assert not missing, f"{paper}: missing from the PDF: {missing}"
                assert "Zebra" in text, f"{paper}: not-counted text must still print"
                heads = [page.get_text().split("\n", 1)[0] for page in doc][:4]
                assert heads[:3] == ["Contents", "List of Figures", "List of Tables"] and "Introduction" in doc[3].get_text(), f"{paper}: placed pages keep their order: {heads}"
                marked = [i for i, page in enumerate(doc) if "Draft" in page.get_text()]
                results = next(i for i, page in enumerate(doc) if "Results" in page.get_text() and "Raw numbers" in page.get_text())
                assert marked and marked[0] == results and marked[-1] == len(doc) - 1, f"{paper}: the watermark starts at its block's page: {marked}, Results on {results}"
                labels = [page.get_label() for page in doc]
                appendix = next(i for i, page in enumerate(doc) if "Appendix A: Consent form" in page.get_text() and i > 1)
                assert labels[appendix] == "7", f"{paper}: numbering restarts at 7 on the appendix page: {labels}"
                assert len([info for page in doc for info in page.get_image_info()]) >= 4, f"{paper}: two figure images and two PDF pages"
                qr = next(page for page in doc if "Scan to register" in page.get_text())
                assert len(qr.get_drawings()) >= 1, f"{paper}: the QR code is drawn as vector paths"
                for page in doc:
                    for x0, y0, x1, y1, *_ in page.get_text("words"):
                        assert x0 >= 0 and x1 <= page.rect.width + 1 and y1 <= page.rect.height + 1, f"{paper}: text runs off page {page.number + 1}"
        parts = BODY.split(":::verse")[0].split("# Introduction")[1] + BODY.split(":::watermark")[0].split(":::qr")[1].join([":::qr", ""])
        done, _ = build(folder, "title: Count\ncover: no\ncontents: no\n", "# Introduction\n" + parts + "\n\n:::signature\n---\nJane Smith\n:::\n", "count")
        assert done.returncode == 0, done.stdout + done.stderr
        assert re.search(r"\b4 words", done.stdout), f"only the heading and 'Counted words here.' are counted next to these blocks: {done.stdout[-200:]}"


def test_short_and_empty_blocks_build_quietly():
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        empty = "\n\n".join(f":::{name}\n:::" for name in ("pullquote", "epigraph", "verse", "letter", "memo", "form", "qr", "pdf", "divider", "nocount", "figures", "appendix"))
        done, pdf = build(folder, "title: Empty\ncover: no\ncontents: no\n", "# One\n\nText.\n\n" + empty + "\n\n:::signature\n:::\n")
        assert done.returncode == 0, done.stdout + done.stderr
        bad = [line for line in problems(done) if "figures is empty" not in line]
        assert not bad, f"empty blocks are not problems: {bad}"
        import pymupdf

        with pymupdf.open(pdf) as doc:
            text = " ".join(page.get_text() for page in doc)
        assert "Figure 1" not in text, "an empty set of images must not print a caption number"
        assert "Signature" in text and "Appendix A" in text, "an empty signature block prints one blank line and an empty appendix still gets its letter"


def test_bad_options_are_plain_problems():
    cases = {
        ":::divider\nlook: wavy\n:::": "look must be one of",
        ":::qr\nlink: example.com\nsize: huge\n:::": "size must be one of",
        ":::pdf\nsrc: nowhere.pdf\n:::": "PDF not found",
        ":::verse\nnumbers: often\n---\nA line\n:::": "numbers must be a number",
        ":::memo\ntitle: letter\nto: Sam\n:::": "title must be one of",
        ":::letter\n---\nStray line\n:::": "go under 'From:' or 'To:'",
        ":::watermark\ntext: This is far too long to be a watermark on a printed page\n:::": "a word or two",
    }
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        sample_pdf(folder)
        cases[":::pdf\nsrc: sample.pdf\npages: 2-x\n:::"] = "pages must look like"
        cases[":::pdf\nsrc: sample.pdf\npages: 9\n:::"] = "none of '9' exist"
        for n, (block, said) in enumerate(cases.items()):
            done, _ = build(folder, "title: Bad\ncover: no\ncontents: no\n", f"# One\n\n{block}\n\nAfter.\n", f"bad{n}")
            out = done.stdout + done.stderr
            assert "Traceback" not in out, f"{block!r} crashed: {out[-400:]}"
            assert said in out, f"{block!r} should say '{said}': {out[-400:]}"


def test_word_export_keeps_document_parts_as_text():
    import docx

    sys.path.insert(0, str(ENGINE))
    from lib import docx_export

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        sample_pdf(folder)
        source = folder / "doc.txt"
        source.write_text("title: Blocks\ncover: no\n---\n" + BODY, encoding="utf-8")
        docx_export.export(source, folder / "doc.docx")
        made = docx.Document(str(folder / "doc.docx"))
        text = "\n".join(paragraph.text for paragraph in made.paragraphs)
        for word in ("Quokka weaves", "Line 60 of a long poem", "Office closure", "4 Mill Lane", "Full name", "Jane Smith", "Appendix A: Consent form", "List of Figures"):
            assert word in text, f"Word copy should keep '{word}' as text"
        assert "@@" not in text, "no layout marks may leak into Word"
        assert len(made.inline_shapes) >= 5, f"QR, two figure images and two PDF pages are pictures: {len(made.inline_shapes)}"


WIDE = """
# Plan

Upright text.

:::landscape-start
:::

# Wide pages

:::timetable
title: Open day
---
Hall 09:00-09:30: Welcome | Ana Silva
Room 2 09:30-10:30: Workshop A
Room 3 10:00-12:00: Advice clinic
:::

:::datatable
caption: Sales by month.
---
| Region | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| North | 120 | 135 | 150 | 170 | 120 | 135 | 150 | 170 | 120 | 135 | 150 | 170 |
:::

:::landscape-end
:::

# Upright again

Text.

:::landscape
| Short | form |
|---|---|
| still | works |
:::
"""


def test_landscape_pages_hold_any_blocks():
    import docx
    import pymupdf

    sys.path.insert(0, str(ENGINE))
    from lib import docx_export

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        done, pdf = build(folder, "title: Wide\ncover: no\ncontents: no\n", WIDE, "wide")
        assert done.returncode == 0 and not [line for line in problems(done) if "caption" not in line], done.stdout + done.stderr
        with pymupdf.open(pdf) as doc:
            shapes = [("wide" if page.rect.width > page.rect.height else "tall", page.get_text()) for page in doc]
        wide = [text for shape, text in shapes if shape == "wide"]
        assert len(wide) == 2 and "Advice clinic" in wide[0] and "Sales by month" in wide[0] and "still" in wide[1], f"blocks between the markers print sideways: {[s for s, _ in shapes]}"
        assert all("Upright" not in text for text in wide), "pages after the end marker are upright again"
        done, pdf = build(folder, "title: Wide\ncover: no\ncontents: no\norientation: landscape\n", "# One\n\nText.\n", "all")
        with pymupdf.open(pdf) as doc:
            assert all(page.rect.width > page.rect.height for page in doc), "orientation: landscape turns every page"
        source = folder / "wide.txt"
        docx_export.export(source, folder / "wide.docx")
        made = docx.Document(str(folder / "wide.docx"))
        turns = [section.page_width > section.page_height for section in made.sections]
        assert turns.count(True) >= 2 and not turns[0], f"Word gets landscape sections too: {turns}"


def test_bad_option_values_are_not_hidden_as_empty():
    sys.path.insert(0, str(ENGINE))
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "a.txt"
        for block, said in ((":::chart\ntype: wavy\n:::", "wavy"), (":::grid\ncols: x\n:::", "cols"), (":::figures\nwidth: huge\n:::", "huge")):
            _, _, _, _, report = compile_text(path, f"title: T\ncover: no\ncontents: no\n---\n# One\n\n{block}\n")
            assert any(said in error for error in report.errors), f"{block!r} should report its bad value, got {report.errors} {report.warnings}"
        _, _, _, _, report = compile_text(path, "title: T\ncover: no\ncontents: no\n---\n# One\n\n:::chart\ntype: bar\n:::\n")
        assert not report.errors and any("chart is empty" in warning for warning in report.warnings), "a valid but empty starter is still a quiet warning"


def test_word_export_writes_text_kits_as_text():
    import docx

    sys.path.insert(0, str(ENGINE))
    from lib import docx_export

    code = "const fs=require('fs');const out={};const registerKit=(s)=>s.kinds.forEach((k)=>{out[k.kind]=k.template;});for (const f of fs.readdirSync('.').filter((f)=>/^kit-.*\\.js$/.test(f))) new Function('registerKit', fs.readFileSync(f,'utf8'))(registerKit);process.stdout.write(JSON.stringify(out));"
    templates = json.loads(subprocess.run(["node", "-e", code], cwd=ROOT / "studio", capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    kinds = ["letterhead", "closing", "paragraphs", "experience", "budget", "invoice", "minutes", "filltable", "results"]
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        source = folder / "kits.txt"
        source.write_text("title: T\ncover: no\ncontents: no\n---\n# One\n\n" + "\n\n".join("\n".join(templates[kind]) for kind in kinds) + "\n", encoding="utf-8")
        docx_export.export(source, folder / "kits.docx")
        made = docx.Document(str(folder / "kits.docx"))
        text = "\n".join(paragraph.text for paragraph in made.paragraphs)
        cells = " ".join(cell.text for table in made.tables for row in table.rows for cell in row.cells)
        for word in ("Northern Press", "Yours sincerely", "tidal energy", "Senior editor", "Committee meeting", "Bill to"):
            assert word in text + cells, f"'{word}' should be Word text"
        for word in ("Ticket sales", "photosynthesis", "Temperature"):
            assert word in cells, f"'{word}' should be in a Word table cell"
        assert len(made.inline_shapes) == 0, f"text blocks must not become pictures: {len(made.inline_shapes)}"


def test_offered_in_insert_and_found_by_words(app):
    app.fresh()
    found = app.js(f"""(() => {{
      const out = {{}};
      Object.entries({json.dumps(KINDS)}).forEach(([kind, term]) => {{
        const template = TEMPLATES.find((t) => t.id === kind);
        out[kind] = !template ? 'missing' : !templateMatches(template, term) && !(template.words && templateMatches({{ label: template.words, group: '' }}, term)) ? 'not found by ' + term : !HELP[kind] ? 'no help' : 'ok';
      }});
      return out;
    }})()""")
    bad = {kind: state for kind, state in found.items() if state != "ok"}
    assert not bad, f"every new block is in Insert, found by its words and has help: {bad}"
    labels = app.js("({ groups: [...new Set(TEMPLATES.map((t) => t.group))], tree: TEMPLATES.find((t) => t.id === 'tree').label, kpi: (TEMPLATES.find((t) => t.id === 'kpi') || {}).label })")
    assert not {"Philosophy", "Art", "Earth and space"} & set(labels["groups"]), f"tiny groups are folded: {labels['groups']}"
    assert labels["tree"] == "Tree" and labels["kpi"] in ("KPIs", None), f"labels do not clash: {labels}"
    previews = [kind for kind in KINDS if kind not in ("numbering", "watermark", "landscape-start", "landscape-end") and not (ROOT / "studio" / "previews" / f"{kind}.webp").is_file()]
    assert not previews, f"missing preview images: {previews}"


def test_panels_round_trip_unchanged(app):
    app.fresh()
    found = app.js(f"""(() => {{
      const bad = [];
      Object.keys({json.dumps(KINDS)}).forEach((kind) => {{
        const template = TEMPLATES.find((t) => t.id === kind);
        const model = parseBlock(template.kind, template.lines);
        S.panel = {{ range: {{ id: `t-${{kind}}`, start: 1, end: template.lines.length, kind: template.kind, uid: 'probe' }}, model }};
        try {{ renderPanel(); }} catch (error) {{ bad.push(`${{kind}}: ${{error.message}}`); return; }}
        const panel = document.querySelector('#panel');
        if (panel.querySelector('.row label[title]')) bad.push(`${{kind}}: raw key row`);
        const back = serializeBlock(S.panel.model).join('\\n');
        if (back !== template.lines.join('\\n')) bad.push(`${{kind}}: ${{JSON.stringify(back)}}`);
      }});
      S.panel = null;
      closePanel();
      return bad;
    }})()""")
    assert not found, f"panels must show real controls and keep the source unchanged: {found}"


def test_inserted_at_the_caret_and_shown_on_the_page(app):
    app.fresh()
    for kind in ("pullquote", "divider", "signature", "contents", "numbering", "qr"):
        app.caret_to_paragraph("Newcomen")
        app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === '{kind}')); closePanel(); closeSheet && closeSheet(); 0")
        time.sleep(0.5)
        app.settled(60)
        lines = app.js("S.source").split("\n")
        added = [i for i, text in enumerate(lines) if text.startswith(f":::{kind}")]
        assert added, f"{kind} should be in the source"
        above = next(i for i in range(added[0], -1, -1) if lines[i].strip() and not lines[i].startswith(":::"))
        assert lines[above].startswith("Newcomen") or "Newcomen" in lines[above], f"{kind} should land after the caret's paragraph, found after {lines[above][:40]!r}"
    app.js("flowInsertBlocks(TEMPLATES.find((t) => t.id === 'memo').lines, 'memo'); 0")
    app.settled(60)
    app.wait("!!document.querySelector('.fb[data-kind=memo] .fb-crop')", 30, "the memo drawn on the page from the PDF")
    assert not json.loads(app.errors()), f"no script errors: {app.errors()}"


def test_contents_switch_follows_a_placed_contents_page(app):
    app.fresh()
    app.js("setHeader('contents', 'no'); 0")
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'contents')); closePanel(); 0")
    app.settled(60)
    show = "(() => { const row = [...document.querySelectorAll('#panel .set-row')].find((r) => r.querySelector('label').textContent === 'Contents page' && r.closest('.panel-body') && r.querySelector('input[type=checkbox]')); return row ? row.querySelector('input').checked : null; })()"
    app.js("openSettings('contents'); 0")
    time.sleep(0.8)
    assert app.js(show) is True, "Contents page is on while a contents page is placed"
    app.js("placedSetting('contents', 'no'); closeSettings(); 0")
    app.settled(60)
    assert not app.js("placedPage('contents')"), "turning Contents page off removes the placed contents page"
    app.js("openSettings('contents'); 0")
    time.sleep(0.8)
    assert app.js(show) is False, "and the switch then reads off"
    app.js("closeSettings()")


TESTS = [
    test_blocks_print_on_every_paper,
    test_short_and_empty_blocks_build_quietly,
    test_bad_options_are_plain_problems,
    test_word_export_keeps_document_parts_as_text,
    test_landscape_pages_hold_any_blocks,
    test_bad_option_values_are_not_hidden_as_empty,
    test_word_export_writes_text_kits_as_text,
]
BROWSER = [test_offered_in_insert_and_found_by_words, test_panels_round_trip_unchanged, test_inserted_at_the_caret_and_shown_on_the_page, test_contents_switch_follows_a_placed_contents_page]


def main():
    wanted = sys.argv[1:]
    failed = 0
    for test in TESTS + BROWSER:
        if wanted and not any(word in test.__name__ for word in wanted):
            continue
        started = time.time()
        app = None
        try:
            if test in BROWSER:
                app = App()
                test(app)
            else:
                test()
            print(f"  pass  {test.__name__.removeprefix('test_')}  ({time.time() - started:.1f}s)")
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__.removeprefix('test_')}  {error}")
        finally:
            if app:
                app.close()
    print(f"{'all passed' if not failed else f'{failed} failed'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
