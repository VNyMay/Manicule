import html
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

from lib import docx_export  # noqa: E402
from lib.docx_import import import_docx  # noqa: E402
from lib.parse import compile_text  # noqa: E402

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
SPACES = (
    f'xmlns:w="{W}" xmlns:m="{M}" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"'
)
CACHE = {}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def sample(folder, name):
    shutil.copytree(ROOT / "examples", folder / "ex", dirs_exist_ok=True)
    return folder / "ex" / name


def exported(folder, name, edit=None):
    key = (name, edit)
    if key not in CACHE:
        essay = sample(folder, name)
        if edit:
            essay.write_text(edit(essay.read_text(encoding="utf-8")), encoding="utf-8")
        target = folder / f"{essay.stem}.docx"
        done = docx_export.export(essay, target)
        CACHE[key] = (essay, target, done)
    return CACHE[key]


def part(path, name):
    with zipfile.ZipFile(path) as bundle:
        return bundle.read(name).decode("utf-8")


def rewrite(path, name, change):
    with zipfile.ZipFile(path) as bundle:
        files = {item: bundle.read(item) for item in bundle.namelist()}
    files[name] = change(files[name].decode("utf-8")).encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
        for item, data in files.items():
            bundle.writestr(item, data)


def word_file(folder, body, parts=None):
    source = folder / "made.docx"
    types = (
        '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    styles = (
        f'<w:styles {SPACES}><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="caption"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style></w:styles>'
    )
    with zipfile.ZipFile(source, "w") as bundle:
        bundle.writestr("[Content_Types].xml", types)
        bundle.writestr("_rels/.rels", rels)
        bundle.writestr("word/document.xml", f"<w:document {SPACES}><w:body>{body}</w:body></w:document>")
        bundle.writestr("word/styles.xml", styles)
        for name, data in (parts or {}).items():
            bundle.writestr(name, data)
    return source


def brought_in(source, folder):
    target, warnings = import_docx(source, folder / "back")
    return target.read_text(encoding="utf-8"), warnings


def test_every_formula_becomes_word_maths(folder):
    _, target, done = exported(folder, "Example Essay.txt")
    check(not done["math_missed"], f"every formula should become a Word equation, these fell back to text: {done['math_missed']}")
    xml = part(target, "word/document.xml")
    words = html.unescape(" ".join(re.findall(r"<m:t[^>]*>([^<]*)</m:t>", xml)))
    check(not re.search(r"\b(lt|gt|dots|frac|quad)\b", words), f"TeX command names leaked into Word maths: {words[:300]}")
    check("<m:eqArr>" in xml and "<m:t>&amp;</m:t>" in xml, "an aligned derivation should be a Word equation array aligned on its relation")
    check("<m:sepChr m:val=\"&#8722;\"/>" not in xml and 'm:sepChr m:val="−"' not in xml, "a minus inside brackets must not become a bracket separator")


def test_page_total_counts_the_body_pages(folder):
    _, target, _ = exported(folder, "Kits/documents/layout.txt")
    xml = part(target, "word/document.xml")
    footers = " ".join(part(target, name) for name in zipfile.ZipFile(target).namelist() if name.startswith("word/footer"))
    check("PAGEREF _ManiculeEnd" in footers, "the page total should point at the last page so it counts only numbered pages")
    check('w:name="_ManiculeEnd"' in xml, "the end bookmark the page total points at is missing")
    check(" - " not in "".join(re.findall(r"<w:instrText[^>]*>([^<]*)</w:instrText>", footers)), "the page total should not subtract a guessed number of front pages")


def test_watermark_reaches_word(folder):
    def stamped(text):
        return text.replace("font: Cambria\n", "font: Cambria\nwatermark: DRAFT\n", 1)

    _, target, _ = exported(folder, "Demo Essay/Industrial Revolution Essay.txt", stamped)
    heads = [part(target, name) for name in zipfile.ZipFile(target).namelist() if name.startswith("word/header")]
    check(any('string="DRAFT"' in head and "PowerPlusWaterMarkObject" in head for head in heads), "the watermark should be a Word watermark in the page header")
    check("DRAFT" not in part(target, "word/document.xml"), "the watermark must not be baked into the body or its pictures")


def test_wrapped_figures_float_with_text_around_them(folder):
    _, target, _ = exported(folder, "Example Essay.txt")
    xml = part(target, "word/document.xml")
    floats = re.findall(r"<wp:anchor[\s\S]*?</wp:anchor>", xml)
    wrapped = [item for item in floats if "<wp:wrapSquare" in item and "txbxContent" in item]
    check(wrapped, "a wrap: right figure should float in a frame with square text wrapping")
    check(any("A wrapped figure" in item for item in wrapped), "the wrapped figure's caption should travel inside its frame")


def test_code_cards_have_no_window_dots(folder):
    _, target, _ = exported(folder, "Example Essay.txt")
    check("●" not in part(target, "word/document.xml"), "code cards in Word should not have window dots the PDF does not draw")


def test_cross_references_are_live_word_fields(folder):
    _, target, _ = exported(folder, "Example Essay.txt")
    xml = part(target, "word/document.xml")
    refs = re.findall(r"REF (\S+) \\h", xml)
    names = set(re.findall(r'w:bookmarkStart w:id="\d+" w:name="([^"]+)"', xml))
    check(len(refs) >= 8, f"figure, table and equation references should be REF fields, found {len(refs)}")
    check(all(ref in names for ref in refs), f"every REF field needs its bookmark: {sorted(set(refs) - names)}")


def test_round_trip_without_edits_gives_the_source_back(folder):
    for name in ("Example Essay.txt", "Kits/documents/layout.txt"):
        essay, target, _ = exported(folder, name)
        text, warnings = brought_in(target, folder / name.replace("/", "_"))
        before = essay.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
        check(text.rstrip("\n") == before, f"{name} should come back from Word unchanged")
        check(not warnings, f"an untouched round trip should raise no warnings: {warnings}")


def test_edits_in_word_come_back_as_just_those_edits(folder):
    essay, target, _ = exported(folder, "Example Essay.txt")
    edited = folder / "edited.docx"
    shutil.copy2(target, edited)

    def change(xml):
        xml = xml.replace("is the simplest system", "is the plainest system", 1)
        at = xml.index("is read directly from a CSV file")
        start = xml.rindex('<w:bookmarkStart w:id="', 0, at)
        added = '<w:p><w:r><w:t xml:space="preserve">A sentence a teacher typed.</w:t></w:r></w:p>'
        return xml[:start] + added + xml[start:]

    rewrite(edited, "word/document.xml", change)
    text, warnings = brought_in(edited, folder / "edits")
    before = essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    want = before.replace("is the simplest system", "is the plainest system", 1)
    check("is the plainest system" in text and "@fig:bif, @tbl:est and @eq:ratio" in text, "a one-word edit should keep the paragraph's references and markup")
    check("A sentence a teacher typed." in text, "a paragraph typed in Word should come back")
    kept = text.replace("A sentence a teacher typed.\n\n", "").replace("\n\nA sentence a teacher typed.", "")
    check(kept.rstrip("\n") == want.rstrip("\n"), "nothing but the Word edits should change")
    check((folder / "edits" / "back" / "images" / "bifurcation.png").is_file(), "pictures the document uses should come along")


def test_word_comments_become_manicule_comments(folder):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">The results </w:t></w:r><w:commentRangeStart w:id="0"/>'
        '<w:r><w:t>prove the claim</w:t></w:r><w:commentRangeEnd w:id="0"/>'
        '<w:r><w:commentReference w:id="0"/></w:r><w:r><w:t xml:space="preserve"> beyond doubt.</w:t></w:r></w:p>'
    )
    comments = (
        f'<w:comments {SPACES}>'
        '<w:comment w:id="0" w:author="Ms Rivera" w:date="2026-12-01T10:00:00Z"><w:p w14:paraId="00000001"><w:r><w:t>Too strong.</w:t></w:r></w:p></w:comment>'
        '<w:comment w:id="1" w:author="Sam" w:date="2026-12-02T10:00:00Z"><w:p w14:paraId="00000002"><w:r><w:t>Changed it.</w:t></w:r></w:p></w:comment>'
        "</w:comments>"
    )
    extended = (
        '<w15:commentsEx xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">'
        '<w15:commentEx w15:paraId="00000001" w15:done="0"/><w15:commentEx w15:paraId="00000002" w15:paraIdParent="00000001" w15:done="0"/>'
        "</w15:commentsEx>"
    )
    text, _ = brought_in(word_file(folder, body, {"word/comments.xml": comments, "word/commentsExtended.xml": extended}), folder)
    check("comments: on" in text, f"comments should be switched on: {text}")
    lines = [line for line in text.splitlines() if line.startswith("%% comment: ")]
    check(len(lines) == 1, f"one comment with one reply should come in as one comment: {lines}")
    check('"q": "prove the claim"' in lines[0] and '"t": "Too strong."' in lines[0] and '"Changed it."' in lines[0], f"the comment should keep its words, quote and reply: {lines[0]}")
    check('"s": " beyond doubt."' in lines[0] and '"p": "The results "' in lines[0], f"the comment should know the words around it: {lines[0]}")
    check("Ms Rivera" in text, "the comment's author should be kept as its colour name")


def test_word_captions_references_and_equations_come_in_by_meaning(folder):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">See </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> REF _Ref1 \\h </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>Table 1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r><w:r><w:t xml:space="preserve"> for numbers.</w:t></w:r></w:p>'
        '<w:p><w:pPr><w:pStyle w:val="Caption"/></w:pPr><w:bookmarkStart w:id="1" w:name="_Ref1"/><w:r><w:t xml:space="preserve">Table </w:t></w:r>'
        '<w:fldSimple w:instr=" SEQ Table \\* ARABIC "><w:r><w:t>1</w:t></w:r></w:fldSimple><w:bookmarkEnd w:id="1"/>'
        '<w:r><w:t>: Results by group.</w:t></w:r></w:p>'
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Group</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Mean</w:t></w:r></w:p></w:tc></w:tr>"
        "<w:tr><w:tc><w:p><w:r><w:t>A</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>4.2</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
        "<w:p><m:oMathPara><m:oMath><m:r><m:t>a=b</m:t></m:r></m:oMath></m:oMathPara></w:p>"
        '<w:p><w:r><w:t xml:space="preserve">Kept </w:t></w:r><w:ins w:id="7" w:author="T"><w:r><w:t xml:space="preserve">added </w:t></w:r></w:ins>'
        '<w:del w:id="8" w:author="T"><w:r><w:delText xml:space="preserve">removed </w:delText></w:r></w:del><w:r><w:t>end.</w:t></w:r></w:p>'
    )
    text, warnings = brought_in(word_file(folder, body), folder)
    check("See @tbl:tbl1 for numbers." in text, f"a Word cross reference should become a live reference: {text}")
    check("Table: Results by group. {#tbl1}" in text, f"a Word table caption should become a captioned table with an id: {text}")
    check("$$a=b$$" in text, f"an equation on its own line should stay a display equation: {text}")
    check("Kept added end." in text and "removed" not in text, f"tracked changes should be accepted: {text}")
    check(any("tracked change" in warning for warning in warnings), f"accepting tracked changes should be said: {warnings}")


COMMENTED = [
    {"id": "n1", "q": "an entire era", "p": "often used to stand for ", "s": ": fire, smoke", "t": "Nice image", "m": 1766200000000, "c": "#3b82f6"},
    {"id": "n2", "q": "Historians agree", "s": " that Britain", "t": "Which historians?\nName two.", "m": 1766200100000, "r": [{"t": "Mokyr and Allen", "m": 1766200200000}]},
    {"id": "n3", "q": "necessary enabler", "t": "Done this", "m": 1766200300000, "d": 1766200400000, "c": "#e8457c"},
    {"id": "n4", "q": "words the essay never says", "t": "Kept anyway", "m": 1766200500000},
]


def commented(text):
    lines = ["comments: on", '%% comment-colours: {"#3b82f6": "Ms Teacher"}'] + ["%% comment: " + json.dumps(note) for note in COMMENTED]
    return text.replace("---\n", "\n".join(lines) + "\n---\n", 1)


def test_comments_reach_word_as_real_comments(folder):
    _, target, _ = exported(folder, "Demo Essay/Industrial Revolution Essay.txt", commented)
    names = zipfile.ZipFile(target).namelist()
    check("word/comments.xml" in names and "word/commentsExtended.xml" in names, f"comments should be written as Word comment parts: {names}")
    xml = part(target, "word/document.xml")
    spans = {}
    for ident in re.findall(r'<w:commentRangeStart w:id="(\d+)"/>', xml):
        inside = re.search(rf'<w:commentRangeStart w:id="{ident}"/>([\s\S]*?)<w:commentRangeEnd w:id="{ident}"/>', xml).group(1)
        spans[ident] = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", inside))
    check(sorted(spans.values()) == sorted(["an entire era", "Historians agree", "Historians agree", "necessary enabler"]), f"each comment and reply should cover exactly its quoted words: {spans}")
    check(len(re.findall(r"<w:commentReference ", xml)) == 4, "every comment needs its reference mark")
    notes = part(target, "word/comments.xml")
    check('w:author="Ms Teacher"' in notes and "Which historians?" in notes and "Name two." in notes, f"authors and every line of the text should reach Word: {notes[:400]}")
    extended = part(target, "word/commentsExtended.xml")
    check(extended.count("paraIdParent") == 1, "the reply should hang under its comment")
    check(extended.count('w15:done="1"') == 1, "a resolved comment should stay resolved in Word")


def test_comments_can_be_left_out(folder):
    essay = sample(folder, "Demo Essay/Industrial Revolution Essay.txt")
    essay.write_text(commented(essay.read_text(encoding="utf-8")), encoding="utf-8")
    target = folder / "without.docx"
    docx_export.export(essay, target, comments=False)
    names = zipfile.ZipFile(target).namelist()
    check("word/comments.xml" not in names, f"leaving comments out should write no comment parts: {names}")
    check("commentReference" not in part(target, "word/document.xml"), "no comment marks should reach the text")


def test_comments_survive_the_round_trip_and_follow_word_edits(folder):
    essay, target, _ = exported(folder, "Demo Essay/Industrial Revolution Essay.txt", commented)
    text, _ = brought_in(target, folder)
    check(text == essay.read_text(encoding="utf-8"), "an untouched Word file should give back every comment exactly as it was")
    edited = folder / "edited.docx"
    shutil.copy(target, edited)
    rewrite(edited, "word/commentsExtended.xml", lambda xml: xml.replace('w15:done="0"/>', 'w15:done="1"/>', 1))
    rewrite(edited, "word/document.xml", lambda xml: re.sub(r'<w:commentRangeStart w:id="4"/>|<w:commentRangeEnd w:id="4"/>|<w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:commentReference w:id="4"/></w:r>', "", xml))
    rewrite(edited, "word/comments.xml", lambda xml: re.sub(r'<w:comment w:id="4"[\s\S]*?</w:comment>', "", xml))
    target2, _ = import_docx(edited, folder / "back-edited")
    lines = [line for line in target2.read_text(encoding="utf-8").splitlines() if line.startswith("%% comment: ")]
    notes = {json.loads(line.split(": ", 1)[1])["id"]: json.loads(line.split(": ", 1)[1]) for line in lines}
    check(set(notes) == {"n1", "n2", "n4"}, f"a comment deleted in Word should go, one Word never saw should stay: {sorted(notes)}")
    check(notes["n1"].get("d"), "a comment resolved in Word should come back resolved")
    check(notes["n1"]["c"] == "#3b82f6" and notes["n2"]["r"] == COMMENTED[1]["r"], "comments should keep their colour and replies")


def noted(props, words, number):
    return f'<w:p>{props}<w:r><w:t>{words}</w:t></w:r><w:r><w:footnoteReference w:id="{number}"/></w:r></w:p>'


def test_notes_in_headings_captions_and_titles_come_in(folder):
    body = "".join(noted(f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>', words, number) for number, (style, words) in enumerate((("Title", "My title"), ("Heading1", "First part"), ("Caption", "Figure 1: A thing")), 1))
    notes = "".join(f'<w:footnote w:id="{number}"><w:p><w:r><w:t>Note {number}.</w:t></w:r></w:p></w:footnote>' for number in (1, 2, 3))
    text, _ = brought_in(word_file(folder, body + "<w:p><w:r><w:t>Words.</w:t></w:r></w:p>", {"word/footnotes.xml": f"<w:footnotes {SPACES}>{notes}</w:footnotes>"}), folder)
    check("title: My title\n" in text, f"the title setting should stay plain: {text}")
    for words in ("My title", "First part", "A thing"):
        mark = re.search(rf"{words}(\[\^\d+\])", text)
        check(mark and f"{mark.group(1)}: Note " in text, f"the note on {words!r} should come in: {text}")


def test_web_addresses_come_in_whole(folder):
    link = "https://example.com/my_long_page"
    rels = f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="{link}" TargetMode="External"/></Relationships>'
    body = f'<w:p><w:hyperlink r:id="rId5"><w:r><w:t>{link}</w:t></w:r></w:hyperlink></w:p><w:p><w:r><w:t>See https://doi.org/10.1000/a_b_c and my_file_name.</w:t></w:r></w:p>'
    target, _ = import_docx(word_file(folder, body, {"word/_rels/document.xml.rels": rels}), folder / "back")
    made = compile_text(target)[2]
    check(re.findall(r'href="([^"]+)"', made) == [link, "https://doi.org/10.1000/a_b_c"], f"each address should be one whole link: {made}")
    check("my_file_name" in re.sub(r"<[^>]+>", "", made), f"other words keep their marks: {made}")


def test_running_heads_and_ruby_words_come_in(folder):
    ruby = "<w:r><w:ruby><w:rt><w:r><w:t>kan</w:t></w:r></w:rt><w:rubyBase><w:r><w:t>漢字</w:t></w:r></w:rubyBase></w:ruby></w:r>"
    text, _ = brought_in(word_file(folder, f"<w:p><w:r><w:t>Before </w:t></w:r>{ruby}<w:r><w:t> after.</w:t></w:r></w:p>"), folder)
    check("Before 漢字 after." in text, f"words under ruby should come in: {text}")
    essay = folder / "heads.txt"
    essay.write_text("title: Heads\ncover: no\ncontents: no\nheader: Ann Lee | | {page}\n---\n\n# One\n\nWords.\n", encoding="utf-8")
    docx_export.export(essay, folder / "heads.docx")
    check("doNotExpandShiftReturn" in part(folder / "heads.docx", "word/settings.xml"), "a line break in justified words should not stretch the line")
    rewrite(folder / "heads.docx", next(name for name in zipfile.ZipFile(folder / "heads.docx").namelist() if name.startswith("customXml/item") and "manicule" in part(folder / "heads.docx", name)), lambda xml: "<none/>")
    text = import_docx(folder / "heads.docx", folder / "again")[0].read_text(encoding="utf-8")
    check(re.search(r"header: Ann Lee \|\s*\| \{page\}", text), f"the parts of the header should stay apart: {text}")


TESTS = [
    test_notes_in_headings_captions_and_titles_come_in,
    test_web_addresses_come_in_whole,
    test_running_heads_and_ruby_words_come_in,
    test_every_formula_becomes_word_maths,
    test_page_total_counts_the_body_pages,
    test_watermark_reaches_word,
    test_wrapped_figures_float_with_text_around_them,
    test_code_cards_have_no_window_dots,
    test_cross_references_are_live_word_fields,
    test_round_trip_without_edits_gives_the_source_back,
    test_edits_in_word_come_back_as_just_those_edits,
    test_word_comments_become_manicule_comments,
    test_word_captions_references_and_equations_come_in_by_meaning,
    test_comments_reach_word_as_real_comments,
    test_comments_can_be_left_out,
    test_comments_survive_the_round_trip_and_follow_word_edits,
]


def main():
    shared = Path(tempfile.mkdtemp(prefix="manicule-word-roundtrip-"))
    failed = 0
    try:
        for test in TESTS:
            folder = shared / test.__name__
            folder.mkdir()
            try:
                test(shared if test.__name__ in SHARED else folder)
                print(f"ok: {test.__name__}")
            except AssertionError as error:
                failed += 1
                print(f"FAIL: {test.__name__}: {error}")
    finally:
        shutil.rmtree(shared, ignore_errors=True)
    if failed:
        raise SystemExit(1)


SHARED = {
    "test_comments_reach_word_as_real_comments",
    "test_comments_survive_the_round_trip_and_follow_word_edits",
    "test_every_formula_becomes_word_maths",
    "test_page_total_counts_the_body_pages",
    "test_watermark_reaches_word",
    "test_wrapped_figures_float_with_text_around_them",
    "test_code_cards_have_no_window_dots",
    "test_cross_references_are_live_word_fields",
    "test_round_trip_without_edits_gives_the_source_back",
    "test_edits_in_word_come_back_as_just_those_edits",
}


if __name__ == "__main__":
    main()
