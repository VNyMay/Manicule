import hashlib
import json
import random
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import build
import pymupdf

LINE = "The valley keeps its shape for many years while the water runs down to the sea without a stop. "
HILL = '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="330"><rect width="600" height="330" fill="#dfe6ff"/><path d="M0 330L300 40 600 330z" fill="#3f51b5"/></svg>'
HEAD = "title: Rivers\ncontents: no\ncover: {cover}\nline-spacing: 1.3\n---\n"


def document(lines, order, cover="no"):
    full, rest = divmod(lines, 4)
    fill = "\n\n".join([f"Part {at}. {LINE * 4}" for at in range(full)] + ([LINE * rest] if rest else []))
    parts = {
        "fill": f"# Opening\n\n{fill}",
        "hill": ":::figure\nsrc: hill.svg\nid: hill\nwidth: 80%\ncaption: The hill.\n:::",
        "lake": ":::figure\nsrc: hill.svg\nid: lake\nwidth: 70%\ncaption: The lake.\n:::",
        "short": "Short one. " + LINE,
        "one": "First of two shows @fig:hill. " + LINE * 2,
        "two": "Second of two. " + LINE * 3,
        "long": "Long one. " + LINE * 7,
        "more": "\n\n".join(f"More {at}. {LINE * 3}" for at in range(5)),
    }
    return HEAD.format(cover=cover) + "\n\n".join(parts[part] for part in order) + "\n\n## Ending\n\nThe last line of the page.\n"


def pages(essay, source, work):
    essay.write_text(source, encoding="utf-8")
    began = time.time()
    output = work / "out.pdf"
    result = build.studio_build(essay, source, output)
    took = time.time() - began
    assert not result.get("errors"), result["errors"]
    made = next(path for path in (output, *work.rglob("*.pdf")) if path.is_file())
    with pymupdf.open(made) as doc:
        return [re.sub(r"\s+", " ", page.get_text()).strip() for page in doc], took


def test_edited_pages_equal_fresh_pages():
    dice = random.Random(5)
    orders = [
        ("fill", "one", "hill", "two", "more"),
        ("fill", "hill", "one", "two", "more"),
        ("fill", "hill", "long", "more"),
        ("fill", "hill", "short", "lake", "two", "more"),
        ("fill", "one", "hill", "two", "more", "lake", "long", "short"),
    ]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        (folder / "hill.svg").write_text(HILL, encoding="utf-8")
        wrong, times = [], [[], []]
        for step in range(18):
            source = document(dice.choice((26, 28, 30, 31, 32, 34, 36)), dice.choice(orders), dice.choice(("no", "yes")))
            again = source.replace("The last line", "The very last line")
            for text in (source, again):
                spots = [folder / name for name in (f"edit{step}{len(text)}", f"new{step}{len(text)}")]
                for spot in spots:
                    spot.mkdir()
                edited, slow = pages(folder / "Edited.txt", text, spots[0])
                fresh, first = pages(folder / f"New {step} {len(text)}.txt", text, spots[1])
                times[0].append(slow)
                times[1].append(first)
                if edited != fresh:
                    wrong.append((step, len(edited), len(fresh)))
        middle = [sorted(lot)[len(lot) // 2] for lot in times]
        print(f"  an edited page takes {middle[0]:.2f} s, a fresh one {middle[1]:.2f} s")
        assert not wrong, f"after edits the page differs from a fresh one (step, its pages, fresh pages): {wrong}"


def test_few_prints_are_enough():
    from lib import cdp

    prints = []
    real = cdp.print_pdf

    def counted(page, pdf, light=False):
        prints.append(light)
        return real(page, pdf, light)

    text = document(120, ("fill", "two", "more")).replace("contents: no", "contents: yes")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        essay = folder / "Rivers.txt"
        cdp.print_pdf = counted
        try:
            shown, _ = pages(essay, text, folder)
            assert prints == [True, True], f"a first drawing needs two light prints, not {prints}"
            prints.clear()
            pages(essay, text.replace("Second of two", "The second of two"), folder)
            assert prints == [True], f"a small edit needs one light print, not {prints}"
            build.PAGE_MEMO[str(essay.resolve())] = {key: 1 for key in build.PAGE_MEMO[str(essay.resolve())]}
            build.FIGURES.clear()
            again, _ = pages(essay, text, folder)
            assert again == shown, "wrong page numbers from before must be put right"
            prints.clear()
            build.build(essay, folder / "export.pdf")
            assert prints == [True, False], f"an export needs one light check and one full print, not {prints}"
        finally:
            cdp.print_pdf = real
        with pymupdf.open(folder / "export.pdf") as doc:
            made = [re.sub(r"\s+", " ", page.get_text()) for page in doc]
            assert doc.get_toc(), "the exported PDF should keep its outline"
            assert "StructTreeRoot" in doc.xref_object(doc.pdf_catalog()), "the exported PDF should stay readable aloud"
        assert len(made) == len(shown), f"the export should have the pages on the screen: {len(shown)} and {len(made)}"
        assert not any("@@" in text for text in made), "no helper marks may stay in the export"


def test_a_letter_before_a_moved_picture_needs_one_print():
    from lib import cdp

    prints = []
    real = cdp.print_pdf
    cdp.print_pdf = lambda page, pdf, light=False: (prints.append(light), real(page, pdf, light))[1]
    moved = 0
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            folder = Path(folder)
            (folder / "hill.svg").write_text(HILL, encoding="utf-8")
            for lines in (26, 28, 30, 32):
                essay = folder / f"Edited {lines}.txt"
                text = document(lines, ("fill", "hill", "one", "two", "more"))
                pages(essay, text, folder)
                if str(essay.resolve()) not in build.FIGURES:
                    continue
                moved += 1
                for number, (old, new) in enumerate((("Part 2. The valley", "Part 2. The valleys"), ("Part 2. The valley", "Part 2. A much longer line now says that the valley of the river"))):
                    prints.clear()
                    edited, _ = pages(essay, text.replace(old, new), folder)
                    used = len(prints)
                    fresh, _ = pages(folder / f"New {lines} {number}.txt", text.replace(old, new), folder)
                    assert edited == fresh, f"an edit before a moved picture should give the pages of a fresh drawing ({lines} lines, edit {number})"
                    assert number or used == 1, f"one letter before a moved picture needs one print, not {used}"
    finally:
        cdp.print_pdf = real
    assert moved, "at least one of these documents should move text before its picture"


MEMOS = ("MARKS", "SCANNED", "SHAPES", "PAGE_MEMO", "FIGURES", "STUCK", "NOTES", "PRINTED", "DIGESTS", "HELD")


def looks(essay, source, work):
    output = work / "look.pdf"
    result = build.studio_build(essay, source, output)
    assert not result.get("errors"), result["errors"]
    with pymupdf.open(output) as doc:
        sheets = [(re.sub(r"\s+", " ", page.get_text()).strip(), hashlib.sha1(page.get_pixmap(dpi=60).samples).hexdigest()) for page in doc]
    return sheets, json.dumps([result[key] for key in ("regions", "notes", "footnotes", "ranges", "sectionWords", "labels")], sort_keys=True, default=str)


def looks_from_nothing(essay, source, work):
    kept = {name: dict(getattr(build, name)) for name in MEMOS}
    worker = build.WORKER
    build.WORKER = build.Worker()
    try:
        for name in MEMOS:
            getattr(build, name).clear()
        return looks(essay, source, work)
    finally:
        build.WORKER.process.kill()
        build.WORKER = worker
        for name in MEMOS:
            getattr(build, name).clear()
            getattr(build, name).update(kept[name])


def parted(count):
    parts = [f"# Part {at}\n\nPart {at} opens here with $x_{{{at}}} = {at}^2$ in one line." for at in range(1, count + 1)]
    return HEAD.format(cover="no").replace("contents: no", "contents: yes") + "\n\n:::pagebreak\n\n".join(parts) + "\n"


def edits():
    lifted = document(28, ("fill", "hill", "one", "two", "more"), "yes").replace("contents: no", "contents: yes\nlist-of-figures: yes")
    yield "a moved picture", lifted, [
        ("a letter", lambda text: text.replace("Part 2. The valley", "Part 2. The valleys")),
        ("a new heading", lambda text: text.replace("Part 4. The valley", "# Another part\n\nPart 4. The valley")),
        ("a longer heading", lambda text: text.replace("# Opening", "# Opening of the whole story of the valley and its river")),
        ("a caption", lambda text: text.replace("caption: The hill.", "caption: The hill seen from the lake.")),
        ("undo", lambda text: text),
    ]
    page = "\n\n".join(LINE * 4 for _ in range(12))
    yield "a page number growing to 10", parted(12), [
        ("one page more", lambda text: text.replace("Part 7 opens", f"{page}\n\nPart 7 opens")),
        ("undo", lambda text: text),
        ("one letter", lambda text: text.replace("Part 8 opens", "Parts 8 opens")),
        ("a formula", lambda text: text.replace("= 9^2$", "= 99^2$")),
    ]
    yield "a page number growing to 100", parted(100), [
        ("one page more", lambda text: text.replace("Part 97 opens", f"{page}\n\nPart 97 opens")),
        ("undo", lambda text: text),
    ]
    notes = HEAD.format(cover="no") + "# Opening\n\n" + "\n\n".join(f"Line {at}. {LINE * 3}{f'It is said so.^[Note number {at} of the river book, page {at}.]' if at % 3 == 0 else ''}" for at in range(30)) + "\n"
    yield "footnotes", notes, [
        ("a letter", lambda text: text.replace("Line 4. The", "Line 4. Then the")),
        ("a longer note", lambda text: text.replace("Note number 9 of", "Note number 9, which is a good deal longer than the other notes on this page and so needs a second line, of")),
        ("a new note", lambda text: text.replace("Line 10. The valley", "Line 10. The valley^[A new note.]")),
        ("two quick edits", lambda text: text.replace("Line 10. The valley", "Line 10. The valley^[A new note.]").replace("Line 12. The", "Line 12. Then the")),
        ("undo", lambda text: text),
    ]
    rows = "\n".join(f"| {at} | {at * at} | row {at} of the list |" for at in range(1, 60))
    table = document(20, ("fill", "one", "two"), "no") .replace("## Ending", f"Table: Squares. {{#squares}}\n\n| Number | Square | Words |\n|:--|--:|:--|\n{rows}\n\n## Ending").replace("@fig:hill", "@tbl:squares")
    yield "a table over a page end", table, [
        ("a letter", lambda text: text.replace("Part 1. The valley", "Part 1. The valleys")),
        ("a line more", lambda text: text.replace("Part 1. The", f"Part 1. {LINE}The")),
        ("a cell", lambda text: text.replace("row 30 of", "row thirty of")),
        ("undo", lambda text: text),
    ]


def test_every_kind_of_edit_looks_like_a_fresh_drawing():
    wrong = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        (folder / "hill.svg").write_text(HILL, encoding="utf-8")
        for number, (name, text, steps) in enumerate(edits()):
            essay = folder / f"Edited {number}.txt"
            looks(essay, text, folder)
            for at, (step, change) in enumerate(steps):
                source = change(text)
                assert step == "undo" or source != text, f"{name}: the edit '{step}' should change the text"
                edited = looks(essay, source, folder)
                fresh = looks_from_nothing(folder / f"Fresh {number} {at}.txt", source, folder)
                if edited != fresh:
                    wrong.append(f"{name}, {step}: pages {[i + 1 for i, (a, b) in enumerate(zip(edited[0], fresh[0])) if a != b][:6]} of {len(edited[0])} and {len(fresh[0])}, {'places differ' if edited[1] != fresh[1] else 'same places'}")
    assert not wrong, f"an edited essay should look like a freshly drawn one: {wrong}"


def noted(size, lead):
    body = "\n\n".join(f"{LINE * 3}Here lies stone{at}^[Note{at} of the river book, which was kept for {at} years.] by the water. {LINE * 3}" for at in range(16))
    short = "\n\n".join(["A short line."] * lead)
    return f"title: Rivers\ncontents: no\ncover: no\nfont-size: {size}\n---\n# Opening\n\n{short}\n\n{body}\n"


def notes_apart(sheets):
    page_of = lambda word: next((number for number, (text, _) in enumerate(sheets, 1) if re.search(rf"{word}\b", text)), 0)
    return [(at, page_of(f"stone{at}"), page_of(f"Note{at}")) for at in range(16) if page_of(f"stone{at}") != page_of(f"Note{at}")]


def test_footnotes_near_a_page_end_follow_every_edit():
    lost, wrong, apart = [], [], []
    real = build.band_pages

    def seen(raw):
        spots, found = real(raw)
        lost.extend(number for number in range(1, 17) if f".FN{number}" not in found)
        return spots, found

    build.band_pages = seen
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            folder = Path(folder)
            for number, (size, lead, at) in enumerate((("10.5", 6, 12), ("9.5", 2, 15), ("11", 2, 3))):
                essay, text = folder / f"Edited {number}.txt", noted(size, lead)
                spot = f"Here lies stone{at}^"
                assert text.count(spot) == 1
                steps = [
                    ("opened", text),
                    ("a letter", text.replace(spot, f"Here lies a stone{at}^")),
                    ("a longer line", text.replace(spot, f"{LINE}{spot}")),
                    ("the line deleted", text),
                    ("a new footnote", text.replace(spot, f"One more^[A new note between the others.] here. {spot}")),
                    ("the footnote removed", text),
                    ("a line removed", text.replace(f"A short line.\n\n{LINE}", LINE)),
                    ("undo", text),
                ]
                for turn, (step, source) in enumerate(steps):
                    edited = looks(essay, source, folder)
                    fresh = looks_from_nothing(folder / f"Fresh {number} {turn}.txt", source, folder)
                    if edited != fresh:
                        wrong.append(f"{size} pt, {step}")
                    if notes_apart(edited[0]):
                        apart.append((f"{size} pt, {step}", notes_apart(edited[0])))
    finally:
        build.band_pages = real
    assert not lost, f"a footnote mark at a page end was not found in the print: {sorted(set(lost))}"
    assert not apart, f"a footnote should stand on the page of its mark (note, page of the mark, page of the note): {apart}"
    assert not wrong, f"after an edit the pages, marks and notes should be those of a fresh drawing: {wrong}"


SQUARE = '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400"><rect width="400" height="400" fill="#dfe6ff"/><circle cx="200" cy="200" r="150" fill="#3f51b5"/></svg>'


def picture_first(pdf):
    with pymupdf.open(pdf) as doc:
        spots = [next((number, page.search_for(text)[0].y0) for number, page in enumerate(doc) if page.search_for(text)) for text in ("The square.", "After it.")]
    return spots[0] < spots[1]


def test_a_smaller_picture_goes_back_to_its_place():
    moved, kept, wrong = 0, 0, []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        (folder / "square.svg").write_text(SQUARE, encoding="utf-8")
        for lines in (6, 7, 9):
            fill = "\n\n".join([LINE * 4] * 6 + ["A short line."] * lines)
            text = f"title: Rivers\ncontents: no\ncover: no\npaper: a4\nline-spacing: 1.3\n---\n{fill}\n\n:::figure\nsrc: square.svg\nid: square\nwidth: 80%\ncaption: The square.\n:::\n\nAfter it. {LINE * 3}\n"
            essay = folder / f"Edited {lines}.txt"
            looks(essay, text, folder)
            if str(essay.resolve()) not in build.FIGURES:
                continue
            moved += 1
            small = text.replace("width: 80%", "width: 10%")
            edited, fresh = looks(essay, small, folder), looks_from_nothing(folder / f"Fresh {lines}.txt", small, folder)
            stays = picture_first(folder / "look.pdf")
            kept += stays
            if edited != fresh:
                wrong.append(lines)
            for old, new in (("paper: a4", "paper: letter"), ("line-spacing: 1.3", "line-spacing: 1.2"), ("width: 80%", "width: 60%"), ("paper: a4", "paper: a4\nfont-size: 10")):
                other = text.replace(old, new)
                looks(essay, text, folder)
                if looks(essay, other, folder) != looks_from_nothing(folder / f"Other {lines}.txt", other, folder):
                    wrong.append(f"{lines} with {new!r}")
            looks(essay, text, folder)
            essay.write_text(small, encoding="utf-8")
            build.build(essay, folder / "export.pdf")
            if picture_first(folder / "export.pdf") != stays:
                wrong.append(f"export {lines}")
    assert moved and kept, "at least one of these documents should move the text before its large picture and keep it after the small one"
    assert not wrong, f"a picture made small should stand before the text after it, as in a fresh drawing: {wrong}"


def page_of(sheets, word):
    return next((number for number, text in enumerate(sheets, 1) if re.search(rf"{word}(?=\D|$)", text)), 0)


def test_a_footnote_in_a_long_list_stands_with_its_mark():
    head = "cover: no\ncontents: no\nnotes: footnotes\n---\n# Body\n\n"
    rows = "\n".join(["- row"] * 200)
    texts = {
        "the last item": f"{rows}\n- Last^[Final note]\n",
        "three items": f"{rows}\n- Second^[Middle note]\n{rows}\n- Third^[Later note] and more^[Same item]\n- row\n- Last^[Final note]\n",
        "long items": "\n".join(f"- {LINE * 9}Item{at}^[Note{at}] {LINE * 4}" for at in range(12)) + "\n",
        "nested items": f"{rows}\n- Second^[Middle note]\n" + "\n".join(["    - row"] * 60) + "\n    - Last^[Final note]\n",
        "a numbered list": "\n".join(f"{at}. row" for at in range(1, 201)) + "\n201. Last^[Final note]\n",
    }
    pairs = (("Last", "Final note"), ("Second", "Middle note"), ("Third", "Later note"), ("Third", "Same item"), *((f"Item{at}", f"Note{at}") for at in range(12)))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        for number, (name, body) in enumerate(texts.items()):
            essay, output = folder / f"List {number}.txt", folder / "out.pdf"
            essay.write_text(head + body, encoding="utf-8")
            for how in ("first", "a letter later", "undo", "export"):
                source = (head + body).replace("- row", "- rows", 1).replace("1. row", "1. rows", 1).replace("- The valley", "- The valleys", 1) if how == "a letter later" else head + body
                if how == "export":
                    build.build(essay, output)
                else:
                    made = build.studio_build(essay, source, output)
                    assert not any("Footnote" in text for text in made["warnings"]), f"{name}: no footnote to warn about: {made['warnings']}"
                with pymupdf.open(output) as doc:
                    sheets = [page.get_text() for page in doc]
                    found = [page.search_for(note)[0].y0 for page in doc for note in ("Later note", "Same item") if page.search_for(note)]
                for mark, note in pairs:
                    if f"{mark}^" in body:
                        assert page_of(sheets, mark) == page_of(sheets, note) > 0, f"{name}, {how}: '{mark}' is on page {page_of(sheets, mark)} and its note on page {page_of(sheets, note)}"
                assert found == sorted(found), f"{name}, {how}: two notes of one item should stand in their order"
                assert sum(text.count("row") for text in sheets) - source.count("row") == 0, f"{name}, {how}: every row should be there once"


def test_a_footnote_that_cannot_stand_with_its_mark_is_said():
    rows = "\n".join(f"| {at} | row |" for at in range(1, 160))
    text = f"cover: no\ncontents: no\nnotes: footnotes\n---\n# Body\n\n| Number | Words |\n|---|---|\n{rows}\n| 160 | Last^[Final note] |\n"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        for source in (text, text.replace("| 1 | row |", "| 1 | rows |"), text):
            made = build.studio_build(folder / "Table.txt", source, folder / "out.pdf")
            with pymupdf.open(folder / "out.pdf") as doc:
                sheets = [page.get_text() for page in doc]
            together = page_of(sheets, "Last") == page_of(sheets, "Final note")
            assert together or any("Footnote 1" in text for text in made["warnings"]), f"a footnote on another page than its mark must be said: {made['warnings']}"


def test_contents_and_footers_show_the_same_numbers():
    body = "---\n# First\n\nFirst paragraph.\n\n# Second\n\nSecond paragraph.\n"
    heads = {
        "a start number": "page-number-start: 9\n",
        "a cover too": "page-number-start: 9\ncover: yes\n",
        "roman numbers": "page-number-format: roman\n",
        "counted from the first page": "page-numbering: continuous\npage-number-start: 4\n",
        "nothing set": "",
    }
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        for number, (name, more) in enumerate(heads.items()):
            essay, output = folder / f"Numbering {number}.txt", folder / "out.pdf"
            head = f"title: Numbering\n{'' if 'cover' in more else 'cover: no' + chr(10)}contents: yes\nsection-breaks: yes\n{more}"
            essay.write_text(head + body, encoding="utf-8")
            for how in ("draw", "export"):
                build.studio_build(essay, head + body, output) if how == "draw" else build.build(essay, output)
                with pymupdf.open(output) as doc:
                    words = [[word for word in page.get_text("words") if "@@" not in word[4]] for page in doc]
                contents = next(page for page in words if any(word[4] == "Contents" for word in page))
                for title, text in (("First", "First paragraph."), ("Second", "Second paragraph.")):
                    line = next(word for word in contents if word[4] == title)
                    listed = max((word for word in contents if abs(word[1] - line[1]) < 4), key=lambda word: word[2])[4]
                    footer = max(next(page for page in words if text in " ".join(word[4] for word in page)), key=lambda word: word[1])[4]
                    assert listed == footer, f"{name}, {how}: the contents say {listed} for {title}, its page says {footer}"


def main():
    failed = 0
    wanted = sys.argv[1:]
    for name, test in [(name, value) for name, value in globals().items() if name.startswith("test_") and (not wanted or any(word in name for word in wanted))]:
        began = time.time()
        try:
            test()
            print(f"  pass  {name}  ({time.time() - began:.1f}s)", flush=True)
        except Exception as error:
            failed += 1
            print(f"  FAIL  {name}  {error}", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
