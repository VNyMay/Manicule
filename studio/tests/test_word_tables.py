import re
import shutil
import sys
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

from lib.docx_import import import_docx  # noqa: E402
from lib.parse import compile_text  # noqa: E402

SPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "v": "urn:schemas-microsoft-com:vml",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
}
STYLES = '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
WHITE = '<w:b/><w:color w:val="FFFFFF"/>'
NAVY = '<w:shd w:val="clear" w:color="auto" w:fill="17365D"/>'
LEADERS = '<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="4000"/></w:tabs>'
VISIBLE = 1.5


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def part(tag, inner):
    names = " ".join(f'xmlns:{key}="{value}"' for key, value in SPACES.items())
    return f"<w:{tag} {names}>{inner}</w:{tag}>"


def run(text, props=""):
    return f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def para(content="", props=""):
    inner = content if content.startswith("<") else run(content) if content else ""
    return f"<w:p><w:pPr>{props}</w:pPr>{inner}</w:p>"


def cell(content, props=""):
    inner = content if content.startswith(("<w:p>", "<w:tbl>", "<w:sdt>", "<w:customXml")) else para(content)
    return f"<w:tc><w:tcPr>{props}</w:tcPr>{inner}</w:tc>"


def row(*cells):
    return "<w:tr>" + "".join(cells) + "</w:tr>"


def table(*rows):
    return "<w:tbl><w:tblPr><w:tblStyle w:val=\"TableGrid\"/></w:tblPr>" + "".join(rows) + "</w:tbl>"


def field(code, shown):
    mark = '<w:r><w:fldChar w:fldCharType="{}"/></w:r>'
    return mark.format("begin") + f'<w:r><w:instrText xml:space="preserve"> {code} </w:instrText></w:r>' + mark.format("separate") + shown + mark.format("end")


def textbox(words):
    box = "<w:txbxContent>" + para(words) + "</w:txbxContent>"
    return (
        '<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wp:anchor><wp:extent cx="900000" cy="300000"/><a:graphic>'
        '<a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp><wps:txbx>'
        + box
        + "</wps:txbx></wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></mc:Choice><mc:Fallback><w:pict><v:shape><v:textbox>"
        + box
        + "</v:textbox></v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r>"
    )


def word_file(folder, body, parts=None, links=""):
    source = folder / "in.docx"
    files = {
        "word/document.xml": part("document", f"<w:body>{body}</w:body>"),
        "word/styles.xml": part("styles", STYLES),
        "word/_rels/document.xml.rels": f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{links}</Relationships>',
        **(parts or {}),
    }
    with zipfile.ZipFile(source, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return source


def brought_in(source, folder):
    target, _ = import_docx(source, folder / "essay")
    text = target.read_text(encoding="utf-8")
    _, _, html, _, report = compile_text(target, text)
    return text, html, report.errors


def light(color):
    digits = color.lstrip("#").lower()
    digits = "".join(c * 2 for c in digits) if len(digits) == 3 else digits
    if not re.fullmatch(r"[0-9a-f]{6}", digits):
        return None
    channels = []
    for spot in (0, 2, 4):
        level = int(digits[spot : spot + 2], 16) / 255
        channels.append(level / 12.92 if level <= 0.03928 else ((level + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


class Ink(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = [("#000000", "#ffffff", "")]
        self.seen = []

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "img", "hr", "col", "meta", "link", "input", "wbr"}:
            return
        ink, ground, _ = self.stack[-1]
        style = dict(attrs).get("style") or ""
        found = re.search(r"(?:^|;)\s*color:\s*(#[0-9a-fA-F]{3,6})", style)
        fill = re.search(r"background:\s*(#[0-9a-fA-F]{3,6})", style)
        self.stack.append((found.group(1) if found else ink, fill.group(1) if fill else ground, tag))

    def handle_endtag(self, tag):
        for spot in range(len(self.stack) - 1, 0, -1):
            if self.stack[spot][2] == tag:
                del self.stack[spot:]
                return

    def handle_data(self, data):
        if data.strip():
            ink, ground, _ = self.stack[-1]
            self.seen.append((" ".join(data.split()), ink, ground))


def unreadable(html):
    reader = Ink()
    reader.feed(html)
    out = []
    for words, ink, ground in reader.seen:
        top, bottom = sorted((light(ink), light(ground)), reverse=True)
        if top is not None and bottom is not None and (top + 0.05) / (bottom + 0.05) < VISIBLE:
            out.append(f"{words!r} in {ink} on {ground}")
    return out


def cells_of(html):
    return [" ".join(re.sub(r"<[^>]+>", " ", inner).split()) for inner in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", html, re.S)]


def test_shaded_header_text_stays_readable(folder):
    body = (
        para(run("Compréhension écrite • Production écrite | IB French ab initio", "<w:i/>"), '<w:jc w:val="center"/>')
        + table(
            row(cell(para(run("Nom et prénom", WHITE)), NAVY), cell(para(run("Classe", WHITE)), NAVY), cell(para(run("Date", WHITE)), NAVY)),
            row(cell("........................................"), cell("........................"), cell("........................")),
            row(cell(para(run("Dark body", WHITE)), NAVY), cell(para(run("Lost fill", WHITE))), cell(para(run("Pale ink", '<w:color w:val="FAFAFA"/>')))),
        )
    )
    text, html, errors = brought_in(word_file(folder, body), folder)
    check(not errors, f"the shaded table should build cleanly: {errors}")
    found = cells_of(html)
    for words in ("Nom et prénom", "Classe", "Date", "Dark body", "Lost fill", "Pale ink"):
        check(words in found, f"the cell '{words}' is missing from the table: {found}")
    check(text.count("fill=#17365d") == 4, f"each navy cell should keep its fill: {text}")
    hidden = unreadable(html)
    check(not hidden, f"imported cell text must never be drawn invisibly: {hidden}")


def test_cell_text_survives_every_wrapper(folder):
    links = '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.org/" TargetMode="External"/>'
    inner = table(row(cell("Nested one"), cell("Nested two")), row(cell("Nested three"), cell("Nested four")))
    sdt_inline = '<w:sdt><w:sdtPr><w:alias w:val="Name"/></w:sdtPr><w:sdtContent>' + run("Inline control") + "</w:sdtContent></w:sdt>"
    sdt_block = '<w:sdt><w:sdtPr><w:alias w:val="Answer"/></w:sdtPr><w:sdtContent>' + para("Block control") + "</w:sdtContent></w:sdt>"
    sdt_cell = '<w:sdt><w:sdtPr/><w:sdtContent>' + cell("Cell control") + "</w:sdtContent></w:sdt>"
    sdt_row = '<w:sdt><w:sdtPr/><w:sdtContent>' + row(cell("Row control"), cell("Row partner")) + "</w:sdtContent></w:sdt>"
    choice = '<mc:AlternateContent><mc:Choice Requires="w14">' + run("Chosen words") + "</mc:Choice><mc:Fallback>" + run("Fallback words") + "</mc:Fallback></mc:AlternateContent>"
    body = table(
        row(cell("Kind"), cell("Content")),
        row(cell("Paragraphs"), cell(para("First paragraph") + para("Second paragraph"))),
        row(cell("Link"), cell(para('<w:hyperlink r:id="rId5">' + run("Linked words") + '</w:hyperlink><w:hyperlink w:anchor="spot">' + run("Anchor words") + "</w:hyperlink>"))),
        row(cell("Controls"), cell(para(sdt_inline) + sdt_block)),
        sdt_row,
        row(sdt_cell, cell("Beside control")),
        row(cell("Wrappers"), cell(para('<w:smartTag w:uri="u" w:element="place">' + run("Smart words") + '</w:smartTag><w:customXml w:element="x">' + run(" Custom words") + "</w:customXml>"))),
        row(cell("Block custom"), cell('<w:customXml w:element="y">' + para("Custom block") + "</w:customXml>")),
        row(cell("Simple field"), cell(para('<w:fldSimple w:instr=" MERGEFIELD Name ">' + run("Merged name") + "</w:fldSimple>"))),
        row(cell("Field"), cell(para(field("FORMTEXT", run("Form answer")) + run(" ") + field("DATE \\@ \"d MMMM\"", run("5 March"))))),
        row(cell("Tracked"), cell(para('<w:ins w:id="1" w:author="a">' + run("Inserted words") + '</w:ins><w:del w:id="2" w:author="a"><w:r><w:delText>Deleted words</w:delText></w:r></w:del><w:moveTo w:id="3" w:author="a">' + run(" Moved words") + "</w:moveTo>"))),
        row(cell("Leaders"), cell(para(run("Name:") + "<w:r><w:tab/></w:r>" + run("Signed"), LEADERS))),
        row(cell("Text box"), cell(para(run("Holder") + textbox("Boxed in cell")))),
        row(cell("Alternate"), cell(para(choice))),
        row(cell("Spanned across", '<w:gridSpan w:val="2"/>')),
        row(cell("Merged down", '<w:vMerge w:val="restart"/>'), cell("Merge right one")),
        row(cell("", "<w:vMerge/>"), cell("Merge right two")),
        row(cell("Nested"), cell(para("Holder of nested") + inner)),
    )
    body = '<w:sdt><w:sdtPr/><w:sdtContent>' + body + "</w:sdtContent></w:sdt>"
    text, html, errors = brought_in(word_file(folder, body, links=links), folder)
    check(not errors, f"the table should build cleanly: {errors}")
    found = " | ".join(cells_of(html))
    for words in (
        "First paragraph",
        "Second paragraph",
        "Linked words",
        "Anchor words",
        "Inline control",
        "Block control",
        "Cell control",
        "Beside control",
        "Row control",
        "Row partner",
        "Smart words",
        "Custom words",
        "Custom block",
        "Merged name",
        "Form answer",
        "5 March",
        "Inserted words",
        "Moved words",
        "Name:",
        "Signed",
        "Holder",
        "Chosen words",
        "Spanned across",
        "Merged down",
        "Merge right one",
        "Merge right two",
        "Holder of nested",
        "Nested one",
        "Nested four",
    ):
        check(words in found, f"'{words}' was lost from the table cells: {found}")
    check("Boxed in cell" in html and text.count("Boxed in cell") == 1, f"a text box in a cell should come in once: {text}")
    check("Deleted words" not in text and "Fallback words" not in text, f"deleted and fallback words must stay out: {text}")
    check('colspan="2"' in html and 'rowspan="2"' in html, "merged cells should keep their spans")
    check(not unreadable(html), f"imported text must be readable: {unreadable(html)}")


def test_header_tables_keep_their_text(folder):
    head = part("hdr", table(row(cell("School name"), cell(para("Worksheet 3", '<w:jc w:val="right"/>')))))
    first = part("hdr", table(row(cell("Front page name"), cell("Front page class"))))
    links = (
        '<Relationship Id="rId8" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>'
        '<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header2.xml"/>'
    )
    body = para("Body words") + '<w:sectPr><w:headerReference w:type="default" r:id="rId8"/></w:sectPr>'
    text, _, errors = brought_in(word_file(folder, body, {"word/header1.xml": head}, links), folder)
    check(not errors and "School name" in text and "Worksheet 3" in text, f"a table in the header should keep its words: {text}")
    body = para("Body words") + '<w:sectPr><w:headerReference w:type="first" r:id="rId9"/><w:titlePg/></w:sectPr>'
    text, _, errors = brought_in(word_file(folder, body, {"word/header2.xml": first}, links), folder)
    check(not errors and "Front page name" in text and "Front page class" in text, f"a first-page header table should keep its words: {text}")


def main():
    tests = [test_shaded_header_text_stays_readable, test_cell_text_survives_every_wrapper, test_header_tables_keep_their_text]
    failed = 0
    for test in tests:
        folder = Path(tempfile.mkdtemp(prefix="manicule-word-tables-"))
        try:
            test(folder)
            print(f"ok: {test.__name__}")
        except AssertionError as error:
            failed += 1
            print(f"FAIL: {test.__name__}: {error}")
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
