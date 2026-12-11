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
    "dropcap": "drop cap", "ornament": "scene break", "chapter": "chapter", "dedication": "dedication", "copyright": "copyright",
    "bio": "author", "letterhead": "letterhead", "closing": "yours sincerely", "experience": "cv", "education": "degree",
    "skills": "skills", "titleblock": "affiliations", "keypoints": "key points", "paragraphs": "numbered paragraphs",
    "passage": "line numbers", "sidebar": "sidebar", "interlinear": "gloss", "abbreviations": "abbreviations", "index": "index",
    "facts": "document control", "notice": "disclaimer", "masthead": "newsletter", "headline": "headline", "screenplay": "screenplay",
    "play": "stage play", "transcript": "interview", "parallel": "translation",
}
LONG = " ".join(f"Sentence {n} of a long passage that keeps going so the lines wrap." for n in range(1, 90))
BODY = f"""
:::dedication
For Quillon,
who kept the light on.
:::

:::copyright
Copyright 2026 Mara Ellis. All rights reserved.

First edition, 2026
:::

:::chapter The Storm
:::

:::dropcap
“The storm came in from the west,” said the keeper, and the lighthouse shook.
:::

The World Health Organization (WHO) issued no warning. The harbour was full.

:::ornament
:::

:::ornament hedera
:::

:::ornament dinkus
:::

:::chapter The Log
look: numeral
:::

:::sidebar Kept daily
Keepers wrote the weather every four hours.
:::

:::passage Extract
every: 5
---
{LONG}
:::

The lighthouse keeper kept a logbook.

:::pagebreak
:::

The harbour master read the logbook again.

:::chapter Part of the Sea
look: part
:::

:::titleblock Tidal Range
date: Received 3 March 2026
---
Ada Lovelace | University of London; Royal Society | ada@example.org
Mary Somerville | Royal Society
:::

:::keypoints
Tides vary between estuaries.
Two sites meet demand.
:::

:::paragraphs
The Council asked for a review.

  The review covered six sites.

The findings follow.
:::

:::interlinear
[Turkish]
Ev-ler-de otur-uyor-uz.
house-PL-LOC sit-PROG-1PL
We sit in the houses.
:::

:::facts Document control
Reference: TE-2026-014
Version: 1.2
:::

:::notice Confidential
For the Council only.
:::

:::letterhead Northern Press
layout: split
---
12 Harbour Street | Whitby
:::

:::closing
close: Yours sincerely,
name: Thomas Reed
enclosures: Draft contract
copies: Agent
:::

:::experience
Senior editor | Northern Press | 2019 - now
- Led a team of six
:::

:::education
MA English | University of York | 2012 - 2013
:::

:::skills
Languages: English, French
:::

:::bio About the author
name: Anna Hale
photo: {IMAGE.as_posix()}
---
writes on the sea.
:::

:::masthead The Harbour Gazette
issue: Issue 12
date: December 2026
:::

:::headline Storm closes harbour
kicker: Weather
byline: By Anna Hale
---
Boats stayed in port.
:::

:::screenplay
INT. LAMP ROOM - NIGHT

Rain on the glass.

MARA
(quietly)
Hold on.

CUT TO:
:::

:::play
## Scene 1
(Night.)
Mara: Hold on.
:::

:::transcript
[00:00:04] Anna: When did it start?
[00:00:09] Mara: On Tuesday.
:::


:::parallel
left: English
right: French
---
The storm came.
===
La tempête arriva.
:::

:::abbreviations
MW: megawatt
:::

:::index
harbour: harbor
keeper: keepers
  logbook: logbooks
beacon: see harbour
:::
"""
EXPECTED = [
    "Quillon", "All rights reserved", "The Storm", "Tidal Range", "University of London", "Royal Society", "ada@example.org",
    "Two sites meet demand", "1.1", "Turkish", "We sit in the houses", "Document control", "TE-2026-014", "Confidential",
    "Northern Press", "Yours sincerely", "Thomas Reed", "Draft contract", "Senior editor", "2019 – now", "MA English", "2012–2013",
    "Languages", "Anna Hale", "The Harbour Gazette", "Issue 12", "Storm closes harbour", "Boats stayed in port", "INT. LAMP ROOM - NIGHT",
    "MARA", "(quietly)", "CUT TO:", "Scene 1", "Hold on.", "00:00:04", "When did it start?", "English", "La tempête arriva",
    "World Health Organization", "megawatt", "See harbour", "Kept daily",
]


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
        for paper in ("A4", "Letter"):
            done, pdf = build(folder, f"title: Publishing\ncover: no\nheading-numbers: no\npaper: {paper}\n", BODY, paper)
            assert done.returncode == 0, f"{paper}: the document should build: {done.stdout[-600:]}{done.stderr[-600:]}"
            assert not problems(done), f"{paper}: no problems expected: {problems(done)}"
            with pymupdf.open(pdf) as doc:
                pages = [page.get_text() for page in doc]
                text = " ".join(pages)
                missing = [word for word in EXPECTED if word not in text]
                assert not missing, f"{paper}: missing from the PDF: {missing}"
                assert "@@" not in text and "@PG" not in text, f"{paper}: no layout marks may print"
                squeezed = re.sub(r"\s", "", text).lower()
                assert "chapter1" in squeezed and "keypoints" in squeezed and "parti" in squeezed, f"{paper}: small-caps labels print"
                contents = pages[0]
                for title in ("The Storm", "The Log", "Part of the Sea"):
                    assert title in contents, f"{paper}: chapter '{title}' belongs in the contents: {contents[:300]}"
                dedication = next(i for i, page in enumerate(pages) if "Quillon" in page)
                assert pages[dedication].split() == ["For", "Quillon,", "who", "kept", "the", "light", "on."], f"{paper}: the dedication stands alone without a page number: {pages[dedication]!r}"
                notice = next(i for i, page in enumerate(pages) if "All rights reserved" in page)
                assert notice == dedication + 1 and not re.search(r"^\d+$", pages[notice], re.M), f"{paper}: the copyright page follows, without a number"
                foot = [word for word in doc[notice].get_text("words") if "reserved" in word[4]][0]
                assert foot[3] > doc[notice].rect.height * 0.7, f"{paper}: the copyright notice sits at the page foot"
                part = next(i for i, page in enumerate(pages) if "Part of the Sea" in page and i > 0)
                assert re.sub(r"\s", "", pages[part]).startswith("PartIPartoftheSea") and "Tidal Range" not in pages[part], f"{paper}: a part page stands alone: {pages[part][:80]!r}"
                ornaments = next(doc[i] for i, page in enumerate(pages) if "World Health Organization" in page)
                assert ornaments.get_text().count("*") >= 6, f"{paper}: asterism and three stars print the font's asterisks"
                assert len([d for d in ornaments.get_drawings() if d.get("fill")]) >= 1, f"{paper}: the leaf ornament is drawn"
                numbered = [w[4] for i, page in enumerate(doc) for w in page.get_text("words") if w[4] in {"5", "10", "15", "20"} and w[0] < page.rect.width * 0.16]
                assert {"5", "10", "15"} <= set(numbered), f"{paper}: the passage prints line numbers beside the text: {numbered}"
                index = next(i for i, page in enumerate(pages) if "See harbour" in page)
                labels = [page.get_label() for page in doc]
                entry = re.search(r"logbook, ([\d, –]+)", pages[index])
                assert entry, f"{paper}: logbook has page numbers: {pages[index][-300:]}"
                shown = set()
                for part_text in entry.group(1).replace(" ", "").strip(",").split(","):
                    low, _, high = part_text.partition("–")
                    shown |= set(range(int(low), int(high or low) + 1))
                truth = {int(labels[i]) for i, page in enumerate(pages) if re.search(r"\blogbook\b", page) and i != index and labels[i].isdigit()}
                assert shown == truth, f"{paper}: index pages for logbook must match the printed pages: {shown} vs {truth}"
                for page in doc:
                    for x0, y0, x1, y1, *_ in page.get_text("words"):
                        assert x0 >= 0 and x1 <= page.rect.width + 1 and y1 <= page.rect.height + 1, f"{paper}: text runs off page {page.number + 1}"


def test_counts_and_numbering_carry_on():
    import pymupdf

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        body = "# One\n\n:::paragraphs\nFirst.\n\nSecond.\n:::\n\nBetween.\n\n:::paragraphs\nThird.\n:::\n\n:::interlinear\nOne\n:::\n\n:::interlinear\nTwo\n\nThree\n:::\n"
        done, pdf = build(folder, "title: Counts\ncover: no\ncontents: no\n", body)
        assert done.returncode == 0 and not problems(done), done.stdout + done.stderr
        with pymupdf.open(pdf) as doc:
            text = doc[0].get_text()
        assert "3." in text and "(2)" in text and "a." in text and "b." in text, f"paragraph and example numbers continue across blocks: {text}"


def test_short_and_empty_blocks_build_quietly():
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        empty = "\n\n".join(f":::{name}\n:::" for name in KINDS if name not in {"ornament", "chapter"})
        done, pdf = build(folder, "title: Empty\ncover: no\ncontents: no\n", "# One\n\nText.\n\n" + empty + "\n")
        assert done.returncode == 0, done.stdout + done.stderr
        assert not problems(done), f"empty blocks are not problems: {problems(done)}"
        import pymupdf

        with pymupdf.open(pdf) as doc:
            assert len(doc) == 1, "empty blocks print nothing and add no pages"


def test_bad_options_are_plain_problems():
    cases = {
        ":::dropcap\nlines: 7\n---\nText.\n:::": "lines must be 2, 3 or 4",
        ":::dropcap\nsmallcaps: lots\n---\nText.\n:::": "smallcaps must be line, none",
        ":::ornament\nmark: wavy\n:::": "mark must be one of",
        ":::chapter One\nnumber: x\n:::": "number must be a whole number",
        ":::chapter One\nlook: fancy\n:::": "look must be one of",
        ":::copyright\nplace: middle\n---\nText\n:::": "place must be one of",
        ":::sidebar\nwidth: 90%\n---\nText\n:::": "width must be a percentage",
        ":::passage\nevery: 50\n---\nText\n:::": "every must be a whole number",
        ":::paragraphs\nstart: a\n---\nText\n:::": "start must be a whole number",
        ":::index\ncolumns: 5\n---\nharbour\n:::": "columns must be 1, 2 or 3",
        ":::parallel\nOne side only\n:::": "a line with ===",
        ":::transcript\nno speaker here\n:::": "each turn starts with a speaker",
        ":::titleblock\n| University\n:::": "starts with a name",
        ":::facts\nno colon\n:::": "'Label: value'",
        ":::abbreviations\nno colon here\n:::": "'ABBR: what it stands for'",
        ":::letterhead Me\nlayout: diagonal\n:::": "layout must be one of",
        ":::closing\nalign: up\nname: Me\n:::": "align must be one of",
        ":::screenplay\nfont: comic\n---\nINT. ROOM - DAY\n:::": "font must be one of",
        ":::play\nnames: under\n---\nA: Hi\n:::": "names must be one of",
        ":::experience\n- a point first\n:::": "a point needs an entry above it",
        ":::bio\nname: Me\nphoto: nowhere.png\n:::": "image not found",
        ":::dropcap\n**Bold** start.\n:::": "start with a letter",
    }
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for n, (block, said) in enumerate(cases.items()):
            done, _ = build(folder, "title: Bad\ncover: no\ncontents: no\n", f"# One\n\n{block}\n\nAfter.\n", f"bad{n}")
            out = done.stdout + done.stderr
            assert "Traceback" not in out, f"{block!r} crashed: {out[-400:]}"
            assert said in out, f"{block!r} should say '{said}': {out[-400:]}"


def test_word_export_keeps_text():
    import docx

    sys.path.insert(0, str(ENGINE))
    from lib import docx_export

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        source = folder / "doc.txt"
        source.write_text("title: Blocks\ncover: no\n---\n" + BODY.replace("The lighthouse keeper kept a logbook.", "The lighthouse keeper kept a logbook.\n\nBetween the chapters."), encoding="utf-8")
        docx_export.export(source, folder / "doc.docx")
        made = docx.Document(str(folder / "doc.docx"))
        text = "\n".join(paragraph.text for paragraph in made.paragraphs) + "\n".join(cell.text for table in made.tables for row in table.rows for cell in row.cells)
        assert "Between the chapters." in text, "ordinary text stays text in Word"
        missing = [word for word in ("Yours sincerely", "Thomas Reed", "Senior editor") if word not in text]
        assert not missing, f"typeset text blocks come across as Word text, not pictures: {missing}"
        assert "@@" not in text and "@PG" not in text, "no layout marks may leak into Word"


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
    assert not bad, f"every block is in Insert, found by its words and has help: {bad}"
    previews = [kind for kind in KINDS if not (ROOT / "studio" / "previews" / f"{kind}.webp").is_file()]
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
    rows = app.js(f"""(() => {json.dumps([k for k in ("experience", "education", "skills", "facts", "abbreviations", "keypoints", "letterhead", "titleblock", "transcript", "index")])}.filter((kind) => !rowSpec(kind)))()""")
    assert not rows, f"list bodies get a row editor: {rows}"


def test_inserted_at_the_caret_and_shown_on_the_page(app):
    app.fresh()
    for kind in ("ornament", "keypoints", "closing"):
        app.caret_to_paragraph("Newcomen")
        app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === '{kind}')); closePanel(); closeSheet && closeSheet(); 0")
        time.sleep(0.5)
        app.settled(60)
        lines = app.js("S.source").split("\n")
        assert any(text.startswith(f":::{kind}") for text in lines), f"{kind} should be in the source"
    app.js("flowInsertBlocks(TEMPLATES.find((t) => t.id === 'facts').lines, 'facts'); 0")
    app.settled(60)
    app.wait("!!document.querySelector('.fb[data-kind=facts] .fb-crop')", 30, "the fact box drawn on the page from the PDF")
    assert not json.loads(app.errors()), f"no script errors: {app.errors()}"


TESTS = [
    test_blocks_print_on_every_paper,
    test_counts_and_numbering_carry_on,
    test_short_and_empty_blocks_build_quietly,
    test_bad_options_are_plain_problems,
    test_word_export_keeps_text,
]
BROWSER = [test_offered_in_insert_and_found_by_words, test_panels_round_trip_unchanged, test_inserted_at_the_caret_and_shown_on_the_page]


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
