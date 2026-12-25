import json
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "engine"))

from e2e import App, check  # noqa: E402
from hands import window  # noqa: E402

LINE = "The valley keeps its shape for many years while the water runs down to the sea without a stop. "
HILL = '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="330"><rect width="600" height="330" fill="#dfe6ff"/></svg>'


def printed(text):
    import build
    import pymupdf

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        essay = folder / "Rivers.txt"
        essay.write_text(text, encoding="utf-8")
        (folder / "hill.svg").write_text(HILL, encoding="utf-8")
        made = []
        for name, make in (("view", lambda out: build.studio_build(essay, text, out)), ("export", lambda out: build.build(essay, out))):
            out = folder / f"{name}.pdf"
            result = make(out)
            check(not (result or {}).get("errors"), f"the document should print: {result and result.get('errors')}")
            with pymupdf.open(out) as doc:
                made.append([page_lines(page) for page in doc])
        return made


def page_lines(page):
    found = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = re.sub(r"@@[\w -]*@@", "", "".join(span["text"] for span in line["spans"])).strip()
            if text:
                found.append((text, round(line["bbox"][1], 1), round(max(span["size"] for span in line["spans"]), 2)))
    return found


def open_text(app, text, has):
    app.essay.write_text(text, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))}); 1")
    app.wait(f"typeof FLOW !== 'undefined' && FLOW.editor && S.path && S.path.endsWith({json.dumps(app.essay.name)}) && S.source.includes({json.dumps(has)})", 20, "the text to open")
    app.settled(60)


def test_print_view_is_the_exported_pdf(app):
    for style in ("rule", "accent"):
        text = f"title: Rivers\ncover: no\ncontents: no\nheading-style: {style}\nsection-breaks: no\n---\n\n# First part\n\n## Right below\n\n{LINE * 3}\n\n## Later on\n\n{LINE}\n\n# Second part\n\n## Below again\n\n{LINE}\n"
        view, export = printed(text)
        check(len(view) == len(export), f"Print view has {len(view)} pages and the PDF {len(export)}")
        moved = [(a, b) for one, two in zip(view, export) for a, b in zip(sorted(one), sorted(two)) if a[0] != b[0] or abs(a[1] - b[1]) > 0.6]
        check(not moved, f"the PDF should have every line where Print view shows it ({style}): {moved[:3]}")


def test_exported_page_numbers_are_those_of_print_view(app):
    long = "\n\n".join(LINE * 5 for _ in range(16))
    for cover in ("no", "yes"):
        view, export = printed(f"title: Rivers\ncover: {cover}\ncontents: no\n---\n\n{long}\n\n# Works Cited\n\n{LINE}\n")
        marks = [[[text for text, y, _ in page if y > 780] for page in pages] for pages in (view, export)]
        first = 1 if cover == "yes" else 0
        wanted = [[]] * first + [[str(n + 1)] for n in range(len(view) - first)]
        check(len(view) > 2 and marks[0] == wanted, f"Print view should count from the first page of text: {marks[0]}")
        check(marks[1] == wanted, f"the PDF should have the same page numbers as Print view: {marks[1]}")


def test_letters_print_at_the_size_you_set(app):
    spill = "cover: yes\ncover-style: free\ncover-box: image | x=0 y=10 w=104 h=40 fit=fill | hill.svg\ncover-box: text | x=12 y=60 w=70 size=20 | Rivers\n"
    maths = "\n\n".join(f"{'word ' * n}and then the value $x_n$ represents a part of it. {LINE}" for n in range(8, 20))
    for name, head, body in (("a cover picture past the page edge", spill, LINE), ("a line that ends with an equation", "cover: no\n", maths)):
        for pages in printed(f"title: Rivers\nfont-size: 12\nfont: Times New Roman\ncontents: no\n{head}---\n\n# One\n\n{body}\n"):
            sizes = {size for page in pages for text, _, size in page if text.startswith("The valley") or text.startswith("word word")}
            check(sizes and min(sizes) > 11.98, f"{name} should not make the letters smaller: {sizes}")


def test_a_table_never_leaves_its_caption_behind(app):
    rows = "\n".join(f"| {site} | {day} | {day * 3.1:.2f} |" for site in (1, 2) for day in range(24))
    for fill in (9, 14, 20):
        lines = "\n\n".join(f"Line {n}." for n in range(fill))
        view, _ = printed(f"title: Rivers\ncover: no\ncontents: no\n---\n\n# One\n\n{lines}\n\n:::table\ncaption: Every value of the run.\ngroup: Site\n---\n| Site | Day | Depth |\n| :-: | :-: | :-: |\n{rows}\n:::\n")
        for page in view:
            caption = next((y for text, y, _ in page if "Every value" in text), None)
            if caption is not None:
                check(sum(caption + 4 < y < 780 for _, y, _ in page) > 5, f"the caption should stay with the first rows of its table (after {fill} lines)")


def test_equations_look_the_same_in_edit_as_in_print(app):
    app.fresh()
    open_text(app, "title: Rivers\nfont-size: 12\nnumbers: latex\n---\n\n# The value $k$ in 1935\n\nIn 1935 the value was 4.75 for case A113, **and here $k = 1$ is strong**, while $n = 4$, was not.\n\n$$ a > 1 $$ {tag=\"(Rivers).\"}\n\n$$ b = 2 $$ {#two}\n", "(Rivers).")
    seen = app.js(
        """(() => { const weight = (el) => getComputedStyle(el).fontWeight; const all = (sel) => [...document.querySelectorAll(`.flow-doc ${sel}`)];
        return { marks: all('.fb-math-mark').map((el) => el.textContent), head: weight(all('h1 .fchip.math .katex')[0]), strong: weight(all('strong .fchip.math .katex')[0]), plain: weight(all('p > .fchip.math .katex')[0]),
          tight: all('p .fchip.math').map((el) => getComputedStyle(el.querySelector('.katex')).whiteSpace), digits: all('.tex-num').map((el) => [el.textContent, getComputedStyle(el).fontFamily.includes('KaTeX')]) }; })()"""
    )
    check(seen["marks"] == ["(Rivers).", "(1)"], f"an equation should carry its own label and its number: {seen['marks']}")
    check(seen["head"] == "700" and seen["strong"] == "700" and seen["plain"] == "400", f"maths in bold text should be bold, other maths not: {seen}")
    check(seen["tight"] == ["normal", "nowrap"], f"an equation next to a comma should never break over two lines: {seen['tight']}")
    check([text for text, _ in seen["digits"]] == ["1935", "1935", "4.75"] and all(tex for _, tex in seen["digits"]), f"numbers in LaTeX style should show in Edit: {seen['digits']}")
    app.js("setHeader('numbers', ''); 1")
    app.settled(60)
    check(app.js("document.querySelectorAll('.flow-doc .tex-num').length") == 0, "without LaTeX numbers the digits should go back to the font of the text")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_an_equation_with_its_own_label_can_be_changed(app):
    app.fresh()
    open_text(app, "title: Rivers\n---\n\n# One\n\nText.\n\n$$ a > 1 $$ {tag=\"(Rivers).\"}\n\nMore.\n", "(Rivers).")
    app.js("document.querySelector('.fb[data-kind=math]').scrollIntoView({ block: 'center' }); 1")
    time.sleep(0.4)
    x, y = app.js("(() => { const box = document.querySelector('.fb[data-kind=math] .katex-display').getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; })()")
    app.browser.click(x, y)
    app.wait("!!document.querySelector('#panel') && !document.querySelector('#panel').hidden && document.querySelector('#panel').textContent.includes('Numbered')", 10, "the equation panel")
    shown = app.js("(() => { const fold = document.querySelector('#panel .fold-line'); return [fold.hidden, fold.querySelector('input').value]; })()")
    check(shown == [False, "(Rivers)."], f"the panel should show the label the equation prints: {shown}")


def tap(app, finder, dx=0.5, dy=0.5):
    app.js(f"(() => {{ const node = {finder}; const box = node.getBoundingClientRect(); if (!node.closest('#panel, .finput') && (box.top < 130 || box.bottom > innerHeight - 60)) node.scrollIntoView({{ block: 'center', behavior: 'instant' }}); return 1; }})()")
    time.sleep(0.4)
    x, y = app.js(f"(() => {{ const box = {finder}.getBoundingClientRect(); return [box.left + box.width * {dx}, box.top + box.height * {dy}]; }})()")
    app.browser.click(x, y)
    time.sleep(0.6)


SOURCES = ":::sources\n@may1976\ntype: article\nauthor: May, Robert\nyear: 1976\ntitle: Simple models\njournal: Nature\n:::\n"


def test_a_size_reaches_the_equations_and_citations_in_the_text(app):
    app.fresh()
    open_text(app, f"title: Rivers\n---\n\n# One\n\nThe flow [@may1976] has the value $x_n$ in summer.\n\n# References\n\n:::bibliography\nall: yes\n:::\n\n{SOURCES}", "in summer")
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((node, offset) => { if (node.textContent.startsWith('The flow')) at = [offset + 1, offset + node.nodeSize - 1]; }); FLOW.editor.chain().focus().setTextSelection({ from: at[0], to: at[1] }).run(); flowSetFmt('size', '14'); return 1; })()")
    app.settled(60)
    source = app.essay.read_text(encoding="utf-8")
    check("[The flow [@may1976] has the value $x_n$ in summer.]{size=14}" in source, f"the whole line should get the size: {[line for line in source.splitlines() if 'flow' in line]}")
    check(app.js("flowSizeNow()") == "14", "the size box should show the new size")
    app.js("(() => { let at = null; FLOW.editor.state.doc.descendants((node, pos) => { if (node.type.name === 'chip' && node.attrs.kind === 'math') at = pos; }); flowPutChip(at + 1, at + 1, 'math', '$y$', 'y'); return 1; })()")
    app.settled(60)
    check("$x_n$$y$ in summer.]{size=14}" in app.essay.read_text(encoding="utf-8").replace("$x_n$ $y$", "$x_n$$y$"), "a new equation should take the look of the text around it")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_equations_in_a_caption_are_never_code(app):
    app.fresh()
    (app.folder / "hill.svg").write_text(HILL, encoding="utf-8")
    open_text(app, "title: Rivers\n---\n\n# One\n\nText.\n\n:::figure\nsrc: hill.svg\ncaption: The depth $x_n$ over the days.\nid: hill\n:::\n\nMore.\n", "over the days")
    tap(app, "document.querySelector('.fb[data-kind=figure] .fb-cap')")
    app.wait("!!document.querySelector('.finput .cite-chip.math .katex')", 5, "the equation in the caption box")
    check("$" not in app.js("document.querySelector('.finput .cite-view').textContent"), "the caption box should not show the code of the equation")
    app.browser.type(" Then $y^2$ too")
    time.sleep(0.4)
    check(app.js("document.querySelectorAll('.finput .cite-chip.math').length") == 2, "a typed equation should turn into an equation")
    check(app.js("document.querySelector('.finput .fpop-preview').hidden"), "a caption without bold or italics needs no second copy below")
    tap(app, "document.querySelector('.finput .cite-chip.math')")
    app.wait("!!document.querySelector('.finput math-field')", 8, "the equation box")
    time.sleep(0.4)
    app.browser.key("End")
    app.browser.type("+7")
    app.browser.key("Enter")
    app.wait("!!document.querySelector('.finput .cite-view')", 5, "the caption box again")
    app.browser.key("Enter")
    app.settled(60)
    caption = [line for line in app.essay.read_text(encoding="utf-8").splitlines() if line.startswith("caption:")][0]
    check(re.fullmatch(r"caption: The depth \$x_\{?n\}?\+7\$ over the days\. Then \$y\^2\$ too", caption), f"the caption should keep every word and equation: {caption}")
    tap(app, "document.querySelector('.fb[data-kind=figure]')", 0.5, 0.3)
    app.wait("!!document.querySelector('#panel .cap-text .cite-view .cite-chip.math')", 8, "the caption in the panel")
    time.sleep(0.4)
    clear = app.js("(() => { const label = document.querySelector('#panel .cap-label').getBoundingClientRect(); const range = document.createRange(); range.setStart(document.querySelector('#panel .cap-text .cite-view').firstChild, 0); range.collapse(true); return range.getBoundingClientRect().left - label.right; })()")
    check(clear >= 0, f"the label should not lie over the first words of the caption: {clear}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_the_reference_list_opens_at_the_one_you_clicked(app):
    app.fresh()
    parts = "\n\n".join(f"## Part {n} {{#part{n}}}\n\nWords of part {n}." for n in range(14))
    open_text(app, f"title: Rivers\n---\n\n# One\n\n{parts}\n\nThis is in @sec:part12 of the text.\n", "part12 of")
    tap(app, "document.querySelector('.flow-doc .fchip.ref')")
    app.wait("!!document.querySelector('.fpick-list .frow.kb')", 5, "the list of references")
    label = app.js("document.querySelector('.flow-doc .fchip.ref').textContent")
    seen = app.js("(() => { const row = document.querySelector('.fpick-list .frow.kb'); const list = row.parentElement.getBoundingClientRect(); const box = row.getBoundingClientRect(); return [row.querySelector('.frow-main').textContent, box.top >= list.top && box.bottom <= list.bottom]; })()")
    check(seen == [label, True], f"the list should show the current reference ({label}): {seen}")
    app.browser.key("Enter")
    time.sleep(0.4)
    check(app.js("document.querySelector('.flow-doc .fchip.ref').textContent") == label, "Enter should keep the reference")


def test_a_space_block_is_a_blank_gap(app):
    app.fresh()
    open_text(app, "title: Rivers\nfont-size: 12\n---\n\n# One\n\nAbove.\n\n:::spacer 20mm\n\nBelow.\n", "Below.")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 5, "y": 5})
    time.sleep(0.5)
    seen = app.js("(() => { const block = document.querySelector('.fb[data-kind=spacer]'); const view = block.querySelector('.fb-view'); return [Math.round(view.offsetHeight), getComputedStyle(view.firstElementChild).opacity]; })()")
    check(abs(seen[0] - 20 * 96 / 25.4) <= 2, f"the gap should be as high as in print: {seen}")
    check(seen[1] == "0", "no word should stand in the text where print has a gap")
    tap(app, "document.querySelector('.fb[data-kind=spacer]')")
    app.wait("!document.querySelector('#panel').hidden && document.querySelector('#panel').textContent.includes('Height')", 8, "the height of the gap")
    check(app.js("getComputedStyle(document.querySelector('.fb[data-kind=spacer] .fb-view > span')).opacity") == "1", "a clicked gap should say what it is")
    open_text(app, "title: Rivers\nfont-size: 12\n---\n\n# One\n\nAbove.\n\n:::spacer 2mm\n\nBelow here.\n", "Below here.")
    x, y = app.js("(() => { const box = document.querySelector('.fb[data-kind=spacer]').getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.6)
    app.browser.click(x, y)
    app.wait("!document.querySelector('#panel').hidden && document.querySelector('#panel').textContent.includes('Height')", 8, "the height of a small gap, not the Insert window")


def test_a_and_an_before_a_single_letter(app):
    app.fresh()
    open_text(app, "title: Rivers\n---\n\n# One\n\nThis is an N-position and a P-position. It is an X-ray, a T-shirt and an A-level. Here is a N-shape and an P-value.\n", "P-value")
    app.wait("document.querySelectorAll('.flow-doc .gr-miss').length > 0", 15, "the grammar marks")
    time.sleep(0.5)
    marks = app.js("[...document.querySelectorAll('.flow-doc .gr-miss')].map((mark) => [mark.textContent, mark.nextSibling && mark.nextSibling.textContent.trim().slice(0, 7)])")
    check([mark[0] for mark in marks] == ["a", "an"], f"only the two wrong ones should be marked: {marks}")


def test_text_boxes_show_equations_and_keep_every_line(app):
    app.fresh()
    open_text(app, "title: Rivers\n---\n\n# One\n\n:::columns\ncount: 2\n---\nTake the position\\\\\n$(5, 3)$ here.\n\n$$ 5 = (101)_2 $$\n\nThe last words.\n:::\n\nMore.\n", "The last words")
    tap(app, "document.querySelector('.fb[data-kind=columns]')")
    app.wait("!!document.querySelector('#panel .cite-view .cite-chip.math .katex')", 8, "the text of the columns")
    shown = app.js("document.querySelector('#panel .cite-view').innerText")
    check("$" not in shown and "\\\\" not in shown, f"the box should show equations and lines, not their code: {shown!r}")
    app.js("(() => { const view = document.querySelector('#panel .cite-view'); view.focus(); const range = document.createRange(); range.selectNodeContents(view); range.collapse(false); getSelection().removeAllRanges(); getSelection().addRange(range); return 1; })()")
    app.browser.type(" And a price of $5")
    app.settled(60)
    source = app.essay.read_text(encoding="utf-8")
    check("Take the position\\\\\n$(5, 3)$ here.\n\n$$ 5 = (101)_2 $$\n\nThe last words. And a price of $5\n:::" in source, f"the text should keep every line and equation: {source[source.index(':::columns'):][:220]!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_study_words_are_no_mistakes(app):
    app.fresh()
    open_text(app, "title: Rivers\n---\n\n# One\n\nThe titration gave the enthalpy, and each quartile has an asymptote. It is counterintuitive for influencers and wellbeing. He moved to St. Zemlograd with J. Quarbleton. This wrod is wrong.\n", "wrod is")
    app.wait("[...document.querySelectorAll('.flow-doc .sp-miss')].some((mark) => mark.textContent === 'wrod')", 25, "the spelling marks")
    time.sleep(0.6)
    marks = app.js("[...document.querySelectorAll('.flow-doc .sp-miss')].map((mark) => mark.textContent)")
    check(marks == ["wrod"], f"only the wrong word should be marked: {marks}")


def test_text_that_runs_over_starts_at_the_top_line_of_the_next_page(app):
    app.fresh()
    long = " ".join([LINE.strip()] * 60)
    open_text(app, f"title: Rivers\nline-spacing: 1.8\n---\n\n# One\n\n{long}\n", "without a stop")
    app.js("(() => { const gap = FLOW.gaps.find((item) => item.kind === 'inline'); gap.el.scrollIntoView({ block: 'center', behavior: 'instant' }); return 1; })()")
    time.sleep(0.6)
    off = app.js("(() => { const gap = FLOW.gaps.find((item) => item.kind === 'inline'); return (gap.el.getBoundingClientRect().bottom - FLOW.sheet.getBoundingClientRect().top) / flowZoom() - flowPageTop(gap.page) - marginPt() * FLOW_L; })()")
    check(abs(off) < 1, f"the first line of the page should start at the margin, as in print: {off} px off")


def test_web_addresses_look_like_in_print(app):
    app.fresh()
    open_text(app, "title: Rivers\naccent: #aa3300\n---\n\n# One\n\nSee https://www.example.com/some-long-name_here. Then read [the page](https://example.com/b) too.\n", "Then read")
    app.wait("SPELL.known.size > 3 && !spellBusy()", 25, "the spelling check")
    time.sleep(0.6)
    seen = app.js("(() => { const url = document.querySelector('.flow-doc .web-url'); const link = document.querySelector('.flow-doc .rlink'); return [url.textContent, getComputedStyle(url).color, getComputedStyle(link).color, [...document.querySelectorAll('.flow-doc .sp-miss')].map((mark) => mark.textContent)]; })()")
    check(seen == ["https://www.example.com/some-long-name_here", "rgb(170, 51, 0)", "rgb(170, 51, 0)", []], f"a web address should have the colour of print and no spelling marks: {seen}")


def test_text_after_a_coloured_heading_is_plain_text(app):
    app.fresh()
    open_text(app, "title: Rivers\n---\n\n# One\n\n## ***[The source]{color=#cc0000 size=22 font=Georgia}***\n\nText.\n", "The source")
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((node, offset) => { if (node.textContent === 'The source') at = offset + node.nodeSize - 1; }); FLOW.editor.chain().focus().setTextSelection(at).run(); return 1; })()")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "text": "\r"})
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
    app.browser.type("New words")
    app.settled(60)
    lines = app.essay.read_text(encoding="utf-8").splitlines()
    check("[New words]{font=Georgia}" in lines, f"words after a heading should be plain text in the same font: {[line for line in lines if 'New' in line]}")


def test_a_size_you_pick_is_the_size_in_print(app):
    body = "# One\n\n[Twenty points]{size=20} and normal words.\n\n:::text\nsize: 14\n---\nFourteen points\n:::\n\n## [Sixteen points]{size=16}\n\nMore.\n"
    for base in (11, 12, 10):
        for pages in printed(f"title: Rivers\nfont: Times New Roman\nfont-size: {base}\ncover: no\ncontents: no\nheading-numbers: no\n---\n\n{body}"):
            sizes = {text[:7]: size for page in pages for text, _, size in page}
            got = [sizes.get("Twenty "), sizes.get("Fourtee"), sizes.get("Sixteen"), sizes.get("More.")]
            check(all(size and abs(size - want) < 0.06 for size, want in zip(got, (20, 14, 16, base))), f"at {base} points the picked sizes should print as picked: {got}")
    app.fresh()
    open_text(app, f"title: Rivers\nfont-size: 11\n---\n\n{body}", "Fourteen")
    ratio = app.js("(() => { const whole = parseFloat(getComputedStyle(document.querySelector('.flow-doc')).fontSize); return [...document.querySelectorAll('.flow-doc .fmt')].slice(0, 1).map((el) => parseFloat(getComputedStyle(el).fontSize) / parseFloat(getComputedStyle(el.parentElement).fontSize))[0]; })()")
    check(abs(ratio - 20 / 11) < 0.02, f"Edit should show the same size as print: {ratio}")


def test_word_keeps_the_size_you_pick(app):
    import docx
    from lib import docx_export

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        essay = Path(folder) / "Rivers.txt"
        essay.write_text("title: Rivers\nfont-size: 11\ncover: no\ncontents: no\n---\n\n# One\n\n[Twenty points]{size=20} and normal words.\n\n:::text\nsize: 14\n---\nFourteen points\n:::\n", encoding="utf-8")
        target = Path(folder) / "Rivers.docx"
        docx_export.export(essay, target)
        runs = {run.text: run.font.size.pt for part in docx.Document(target).paragraphs for run in part.runs if run.font.size}
    check(runs.get("Twenty points") == 20 and runs.get("Fourteen points") == 14, f"Word should get the picked sizes: {runs}")


KINDS = ("box", "question", "note", "definition", "theorem", "proof", "tip", "warning", "abstract")


def test_every_text_box_is_as_high_in_edit_as_in_print(app):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
    boxes = "\n\n".join(f":::{kind}\n{LINE.strip()} {LINE.strip()}\n\n{LINE.strip()}\n:::" for kind in KINDS)
    ref = "Smith, J. (2020). A long title of a book about rivers and the many ways they turn over the land and the wide and quiet sea of the north. *Water*, 12(3), 4."
    for spacing in ("1.25", "1.8"):
        open_text(app, f"title: Rivers\nfont: Times New Roman\nline-spacing: {spacing}\nsection-breaks: no\n---\n\n# One\n\n{boxes}\n\nAfter.\n\n# Works Cited\n\n{ref}\n\nLast {spacing}.\n", f"Last {spacing}")
        seen = app.js(
            """(() => { const zoom = flowZoom(); const out = []; let k = 0; const list = []; FLOW.editor.state.doc.forEach((node, offset) => { if (!flowNodeLines(node).length) return; list.push([node, offset, FLOW.lastRects[k] || []]); k += 1; });
            list.forEach(([node, offset, rects], index) => { const next = list[index + 1]; const dom = FLOW.editor.view.nodeDOM(offset); if (!next || !next[2].length || rects.length !== 1 || next[2][0].page !== rects[0].page) return; const box = dom.getBoundingClientRect(); const top = (one) => one[2][0].y0 - (one[0].attrs.kind === 'note' ? (8 * 11) / 12 : 0); const print = (top(next) - top(list[index])) * FLOW_L; out.push([node.attrs.kind || (dom.classList.contains('ref-entry') ? 'reference' : node.type.name), box.height / zoom, print]); }); return out; })()"""
        )
        rows = [row for row in seen if row[0] in KINDS or row[0] == "reference"]
        check(len(rows) >= 7 and any(row[0] == "reference" for row in rows), f"the boxes and the reference should be measured: {seen}")
        gaps = {"box": 19.6, "question": 19.6, "tip": 19.6, "warning": 19.6, "abstract": 19.6, "reference": 9.8}
        off = [(kind, round(edit), round(print_ - gaps.get(kind, 17.1))) for kind, edit, print_ in rows if abs(edit - print_ + gaps.get(kind, 17.1)) > 5]
        check(not off, f"at line spacing {spacing} these are not as high as in print (kind, Edit, print): {off}")


ARABIC = "\u064a\u062d\u0627\u0641\u0638 \u0627\u0644\u0648\u0627\u062f\u064a \u0639\u0644\u0649 \u0634\u0643\u0644\u0647 \u0633\u0646\u0648\u0627\u062a \u0637\u0648\u064a\u0644\u0629 \u0628\u064a\u0646\u0645\u0627 \u064a\u062c\u0631\u064a \u0627\u0644\u0645\u0627\u0621 \u0625\u0644\u0649 \u0627\u0644\u0628\u062d\u0631."


def test_arabic_reads_from_the_right_in_print_view_and_in_edit(app):
    import build
    import pymupdf

    text = f"title: Rivers\nlanguage: Arabic\ncover: no\ncontents: no\n---\n\n# {ARABIC[:12]}\n\n{ARABIC}\n\n- {ARABIC}\n\n## {ARABIC[13:20]}\n\n1. {ARABIC}\n\n:::note\n{ARABIC}\n:::\n\n:::tip\n{ARABIC}\n:::\n\n{ARABIC}\n"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        essay = Path(folder) / "Rivers.txt"
        essay.write_text(text, encoding="utf-8")
        shown = []
        for name, make in (("view", lambda out: build.studio_build(essay, text, out)), ("export", lambda out: build.build(essay, out))):
            make(Path(folder) / f"{name}.pdf")
            with pymupdf.open(Path(folder) / f"{name}.pdf") as doc:
                page = doc[0]
                picture = page.get_pixmap(dpi=50, clip=pymupdf.Rect(60, 60, page.rect.width - 60, 700))
                shown.append(bytes(picture.samples))
    apart = sum(abs(a - b) > 60 for a, b in zip(*shown)) / len(shown[0])
    check(apart < 0.002, f"Print view of an Arabic page should look like its PDF, {apart:.1%} is different")
    app.fresh()
    open_text(app, text, ARABIC)
    off = app.js(
        """(() => { const zoom = flowZoom(); const base = FLOW.sheet.getBoundingClientRect().top; const out = []; let k = 0; FLOW.editor.state.doc.forEach((node, offset) => { if (!flowNodeLines(node).length) return; const rect = (FLOW.lastRects[k] || [])[0]; k += 1; if (!rect) return;
        const want = (rect.top === undefined ? rect.y0 : rect.top) - (node.attrs.kind === 'note' ? (8 * 11) / 12 : 0); out.push([node.attrs.kind || node.type.name, Math.round((FLOW.editor.view.nodeDOM(offset).getBoundingClientRect().top - base) / zoom - flowPageTop(rect.page) - want * FLOW_L)]); }); return out.filter((item) => Math.abs(item[1]) > 2); })()"""
    )
    check(not off, f"every Arabic block should stand where print has it: {off}")


def test_a_full_page_picture_is_never_cut_at_the_sides(app):
    app.fresh()
    (app.folder / "hill.svg").write_text(HILL, encoding="utf-8")
    open_text(app, "title: Rivers\ncover: no\ncontents: no\n---\n\n:::fullpage\nsrc: hill.svg\n:::\n\n# One\n\nText after.\n", "Text after")
    wide = app.js("(() => { const crop = document.querySelector('.fb[data-kind=fullpage] .fb-crop').getBoundingClientRect(); const page = document.querySelector('.pg-sheet').getBoundingClientRect(); return [Math.round(crop.left - page.left), Math.round(crop.width - page.width)]; })()")
    check(all(abs(value) <= 2 for value in wide), f"the picture should reach both edges of the page: {wide}")


def test_an_equation_number_stays_with_its_equation_at_a_page_end(app):
    for size in (1, 7):
        for fill in (21, 22, 23):
            lines = "\n\n".join(f"Line {n}." for n in range(fill))
            view, _ = printed(f"title: x\ncover: no\ncontents: no\n---\n\n:::spacer {size}mm\n\n{lines}\n\n$$ q = 5 $$ {{#one}}\n\n{LINE * 2}\n")
            for page in view:
                spots = {text: y for text, y, _ in page if text.startswith("q") or text == "(1)"}
                check(not spots or (len(spots) == 2 and max(spots.values()) - min(spots.values()) < 6), f"the number should stand beside its equation: {spots}")


def test_equations_side_by_side_are_edited_as_equations(app):
    app.fresh()
    open_text(app, "title: Rivers\n---\n\n# One\n\n:::eq-pair\nx_0 = 1\ny_0 = 2\n:::\n\n:::pagebreak\n\nLast words.\n", "Last words")
    tap(app, "document.querySelector('.fb[data-kind=eq-pair]')")
    app.wait("document.querySelectorAll('#panel math-field').length === 2", 12, "both equations in the panel")
    check(not app.js("document.querySelector('#panel textarea') !== null"), "the panel should show no code")
    check(app.js("getComputedStyle(document.querySelector('#panel .rw-add')).display !== 'none' && !document.querySelector('#panel .mf-list').classList.contains('many')"), "two equations can grow to three, never shrink to one")
    tap(app, "document.querySelectorAll('#panel math-field')[1]", 0.9)
    app.browser.key("End")
    app.browser.type("+7")
    app.settled(60)
    source = app.essay.read_text(encoding="utf-8")
    check(re.search(r":::eq-pair\nx_\{?0\}?\s*=\s*1\ny_\{?0\}?\s*=\s*2\+7\n:::", source), f"both equations should be saved: {source[source.index(':::eq-pair'):][:60]!r}")
    app.browser.key("Escape")
    time.sleep(0.5)
    tap(app, "document.querySelector('.fb[data-kind=pagebreak]')")
    check(app.js("document.querySelector('#panel').hidden || document.querySelector('#panel').classList.contains('leaving')"), "a page break has no settings, so no empty panel should open")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_new_footnote_shows_its_equation(app):
    app.fresh()
    open_text(app, "title: Rivers\n---\n\n# One\n\nThe river runs down.\n", "runs down")
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((node, offset) => { if (node.textContent.startsWith('The river')) at = offset + node.nodeSize - 1; }); FLOW.editor.chain().focus().setTextSelection(at).run(); flowNewChip('note'); return 1; })()")
    app.wait("!!document.querySelector('.finput textarea')", 5, "the footnote box")
    time.sleep(0.4)
    app.browser.type("About $x_n$ here")
    time.sleep(0.4)
    check(app.js("document.querySelectorAll('.finput .cite-chip.math .katex').length") >= 1, "the footnote box should show the equation, not its code")
    tap(app, "document.querySelector('.finput .cite-chip.math')")
    app.wait("!!document.querySelector('.finput math-field')", 8, "the equation box")
    time.sleep(0.4)
    app.browser.key("End")
    app.browser.type("+7")
    app.browser.key("Enter")
    app.wait("!!document.querySelector('.finput .cite-view')", 5, "the footnote box again")
    app.browser.key("Enter")
    app.settled(60)
    source = app.essay.read_text(encoding="utf-8")
    check(re.search(r"The river runs down\.\^\[About \$x_\{?n\}?\+7\$ here\]\n", source), f"one footnote with the changed equation should be saved: {[line for line in source.splitlines() if 'river' in line]}")


def test_a_card_never_covers_its_citation(app):
    app.fresh()
    cite = "[...document.querySelectorAll('.flow-doc .fchip.cite')][2]"
    spot = f"(() => {{ const r = {cite}.getClientRects()[0]; return [r.left + r.width / 2, r.top + r.height / 2]; }})()"
    try:
        for width, height in ((1100, 700), (900, 600), (1280, 620)):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(1)
            app.js(f"document.querySelector('#scroll').scrollTop += {cite}.getBoundingClientRect().top - innerHeight / 2; 0")
            time.sleep(0.5)
            app.browser.click(*app.js(spot))
            app.wait("Boolean(FLOW.pop)", 5, "the citation card")
            time.sleep(0.8)
            seen = app.js(f"(() => {{ const a = FLOW.pop.getBoundingClientRect(); const c = {cite}.getClientRects()[0]; return {{ over: a.left < c.right && a.right > c.left && a.top < c.bottom && a.bottom > c.top, inside: a.left >= 0 && a.top >= 0 && a.right <= innerWidth && a.bottom <= innerHeight }}; }})()")
            check(not seen["over"] and seen["inside"], f"the card should stand beside its citation at {width}x{height}: {seen}")
            app.browser.key("Escape")
            time.sleep(0.5)
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


TESTS = [
    test_a_card_never_covers_its_citation,
    test_print_view_is_the_exported_pdf,
    test_exported_page_numbers_are_those_of_print_view,
    test_letters_print_at_the_size_you_set,
    test_a_table_never_leaves_its_caption_behind,
    test_equations_look_the_same_in_edit_as_in_print,
    test_an_equation_with_its_own_label_can_be_changed,
    test_a_size_reaches_the_equations_and_citations_in_the_text,
    test_equations_in_a_caption_are_never_code,
    test_the_reference_list_opens_at_the_one_you_clicked,
    test_a_space_block_is_a_blank_gap,
    test_a_and_an_before_a_single_letter,
    test_text_boxes_show_equations_and_keep_every_line,
    test_study_words_are_no_mistakes,
    test_text_that_runs_over_starts_at_the_top_line_of_the_next_page,
    test_web_addresses_look_like_in_print,
    test_text_after_a_coloured_heading_is_plain_text,
    test_a_size_you_pick_is_the_size_in_print,
    test_word_keeps_the_size_you_pick,
    test_every_text_box_is_as_high_in_edit_as_in_print,
    test_arabic_reads_from_the_right_in_print_view_and_in_edit,
    test_a_full_page_picture_is_never_cut_at_the_sides,
    test_an_equation_number_stays_with_its_equation_at_a_page_end,
    test_equations_side_by_side_are_edited_as_equations,
    test_a_new_footnote_shows_its_equation,
]


def main():
    wanted = sys.argv[1:]
    tests = [test for test in TESTS if not wanted or any(word in test.__name__ for word in wanted)]
    app = App()
    failed = 0
    try:
        for test in tests:
            started = time.time()
            try:
                app.recover()
                window(app, 1700, 1000, 1)
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(tests) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
