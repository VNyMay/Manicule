import base64
import ctypes
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.request
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import docx  # noqa: E402
import pymupdf  # noqa: E402
from lxml import etree  # noqa: E402
from lxml import html as lhtml  # noqa: E402
from PIL import Image  # noqa: E402

from lib import docx_export, docx_import  # noqa: E402

M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
HEAD = "title: Hunt\ncover: no\ncontents: no\n---\n\n"
FORMULAS = {
    r"\frac{a+1}{b}": "f[num[a+1]den[b]]",
    r"\sqrt[3]{x+1}": "rad[deg[3]e[x+1]]",
    r"\sqrt{x}": "rad[deg[]e[x]]",
    r"x_i^2": "sSubSup[e[x]sub[i]sup[2]]",
    r"{}^{14}_{6}\mathrm{C}": "sPre[sub[6]sup[14]e[C]]",
    r"\sum_{i=1}^{n} i^2 = 5": "nary[sub[i=1]sup[n]e[sSup[e[i]sup[2]]]]=5",
    r"\int_0^1 x + 1\,dx = 2": "nary[sub[0]sup[1]e[x+1\u2009dx]]=2",
    r"\lim_{x\to 0} \frac{1}{x}": "func[fName[limLow[e[lim]lim[x→0]]]e[f[num[1]den[x]]]]",
    r"\sin^2 x + 1": "func[fName[sSup[e[sin]sup[2]]]e[x]]+1",
    r"\left(\frac{a}{b}\right)^2": "sSup[e[d[e[f[num[a]den[b]]]]]sup[2]]",
    r"\left.\frac{y}{x}\right|_{x=0}": "sSub[e[d[e[f[num[y]den[x]]]]]sub[x=0]]",
    r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}": "d[e[m[mr[e[a]e[b]]mr[e[c]e[d]]]]]",
    r"\left[\begin{array}{c|c} 1 & 3 \\ 4 & 6 \end{array}\right]": "d[e[m[mr[e[1]]mr[e[4]]]]e[m[mr[e[3]]mr[e[6]]]]]",
    r"\begin{aligned} a &= b \\ &= c \end{aligned}": "eqArr[e[a&=b]e[&=c]]",
    r"\hat{x}": "acc[e[x]]",
    r"\overline{AB}": "bar[e[AB]]",
    r"\underbrace{x+y}_{n}": "limLow[e[groupChr[e[x+y]]]lim[n]]",
    r"A \xrightarrow{\text{heat}} B": "Abox[e[groupChr[e[heat]]]]B",
    r"\boxed{a}": "borderBox[e[a]]",
    r"\ce{SO4^2-}": "SsSup[e[sSub[e[O]sub[4]]]sup[2−]]",
    r"\alpha\Gamma\mathbb{R}": "αΓR",
}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def shape(node):
    tag = node.tag.rpartition("}")[2]
    if tag.endswith("Pr"):
        return ""
    if tag == "r":
        return "".join(part.text or "" for part in node.findall(f"{M}t"))
    inner = "".join(shape(child) for child in node)
    return inner if tag == "oMath" else f"{tag}[{inner}]"


def written(folder, body, name="essay", head=HEAD, comments=True):
    essay = folder / f"{name}.txt"
    essay.write_text(head + body, encoding="utf-8")
    target = folder / f"{name}.docx"
    return essay, target, docx_export.export(essay, target, comments=comments)


def tree(path, part="word/document.xml"):
    with zipfile.ZipFile(path) as bundle:
        return etree.fromstring(bundle.read(part))


def test_formulas_become_editable_word_equations(folder):
    found = docx_export.convert_math([[tex, True] for tex in FORMULAS], folder)
    for tex, wanted in FORMULAS.items():
        made = found.get((docx_export.math_key(tex), True))
        check(made is not None, f"{tex} should become a Word equation")
        check(shape(made) == wanted, f"{tex} should be built as {wanted}, not {shape(made)}")
        check(not made.xpath(".//m:nary/m:e[not(*)] | .//m:sSup/m:e[not(*)] | .//m:sSub/m:e[not(*)] | .//m:func/m:e[not(*)]", namespaces={"m": M[1:-1]}), f"{tex} should leave no empty box for Word to draw")


def test_equations_need_no_office_on_the_computer(folder):
    names = {name for name in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")}
    held = {name: docx_export.os.environ.pop(name, None) for name in names}
    try:
        found = docx_export.convert_math([["\\frac{a}{b}", True]], folder)
    finally:
        docx_export.os.environ.update({name: value for name, value in held.items() if value})
    check(found and shape(next(iter(found.values()))) == "f[num[a]den[b]]", "a fraction should be a Word fraction without Office")
    _, target, done = written(folder, "The area is $\\pi r^2$ here.\n\n$$ \\frac{a}{b} = \\sqrt{c} $$\n")
    root = tree(target)
    check(not done["math_missed"] and len(list(root.iter(f"{M}oMath"))) == 2, f"both equations should be Word equations: {done}")
    fonts = {item.get(f"{W}ascii") for item in root.iter(f"{W}rFonts") if item.getparent().getparent().tag == f"{M}r"}
    check(fonts == {"Cambria Math"}, f"equations should name the maths font: {fonts}")


def test_word_equations_come_back_as_the_same_formula(folder):
    first = docx_export.convert_math([[tex, True] for tex in FORMULAS], folder)
    again = {tex: docx_import.latex(ET.fromstring(etree.tostring(first[docx_export.math_key(tex), True]))) for tex in FORMULAS}
    second = docx_export.convert_math([[text, True] for text in again.values()], folder)
    for tex, text in again.items():
        made = second.get((docx_export.math_key(text), True))
        check(made is not None and shape(made) == FORMULAS[tex], f"{tex} came back from Word as {text}, which is not the same formula")


def tokens(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).lower())


def page_words(el, out):
    if el.tag == "span" and el.get("class") == "num" and el.getparent().tag in {"h1", "h2"}:
        return
    if not isinstance(el.tag, str) or el.tag in {"svg", "template", "style", "script"} or {"mk", "ph", "pn", "fnb"} & set((el.get("class") or "").split()):
        return
    out.append(el.text or "")
    for child in el:
        page_words(child, out)
        out.append(child.tail or "")


def word_sections(path):
    found, name = {}, None
    for item in tree(path).find(f"{W}body"):
        text = "".join(
            f" {part.text} " if part.tag == f"{W}t" and part.getparent().find(f"{W}rPr/{W}vertAlign") is not None else part.text or " "
            for part in item.iter(f"{W}t", f"{W}tab", f"{W}br", f"{W}p", f"{M}t")
        )
        marker = re.fullmatch(r"\s*(Before|After)(\w+)marker\s*", text)
        if marker:
            name = marker.group(2) if marker.group(1) == "Before" else None
            if name:
                found[name] = ["", False]
        elif name:
            found[name][0] += f" {text}"
            found[name][1] |= next(item.iter(f"{W}drawing"), None) is not None
    return found


def test_every_written_block_keeps_its_words_in_word(folder):
    import build
    import make_previews
    from lib.parse import compile_text

    essay = folder / "kinds.txt"
    shutil.copytree(ENGINE / "data" / "previews" / "pics", folder / "pics")
    kinds = {}
    for kind, lines in make_previews.templates().items():
        html = compile_text(essay, HEAD + "# Kinds\n\n" + "\n".join(lines) + "\n", True)[2]
        if kind != "chapter" and not re.search(r"<svg|<img|section class=\"(?:cover|lists)|class=\"(?:fig|pb|draw)\b", html):
            kinds[re.sub(r"\W", "", kind)] = "\n".join(lines)
    body = "# Kinds\n\n" + "\n\n".join(f"Before{kind}marker\n\n{text}\n\nAfter{kind}marker" for kind, text in kinds.items())
    essay, target, _ = written(folder, body, "kinds")
    build.build(essay, folder / "kinds.pdf")
    with pymupdf.open(folder / "kinds.pdf") as pdf:
        paper = "\n".join(page.get_text() for page in pdf).lower()
    printed = set(tokens(re.sub(r"-\n", "", paper) + " " + paper))
    html = compile_text(essay, HEAD + body, True)[2]
    sections = word_sections(target)
    lost, glued = {}, {}
    for kind in kinds:
        words, drawn = sections[kind]
        if drawn:
            continue
        source = re.search(rf"Before{kind}marker(.*?)After{kind}marker", html, re.S).group(1)
        pieces = []
        page_words(lhtml.fromstring(f"<div>{source}</div>"), pieces)
        text = re.sub(r"\$\$?[^$]*\$\$?|@PG:[\w-]+@", " ", " ".join(pieces)).replace("\u00ad", "").replace("\u200b", "")
        whole = "".join(tokens(words))
        missing = [word for word in tokens(text) if word not in whole]
        if missing:
            lost[kind] = missing[:6]
        if "$" not in source:
            joined = [word for word in tokens(words) if word not in printed and len(word) > 2 and not word.isdigit() and " ".join(word) not in paper]
            if joined:
                glued[kind] = joined[:6]
    check(len(kinds) > 80, f"most written blocks should be tried: {len(kinds)}")
    check(not lost, f"words of these blocks never reached Word: {lost}")
    check(not glued, f"words of these blocks run together in Word: {glued}")


def said(node):
    return "".join(part.text or "" for part in node.iter(f"{W}t"))


def test_written_blocks_keep_their_look_in_word(folder):
    body = """# Blocks

:::invoice
seller: Ada Studio
buyer: Northwind Ltd
number: INV-1042
date: 15 March 2027
due: 14 April 2027
currency: GBP
---
Brand workshop | 2 | 450
:::

:::cloze
Plants make food by [photosynthesis] in their [leaves].
:::

| Name | Formula |
| --- | --- |
| Area | $r$ |

:::experience
Senior editor | Northern Press | 2019 - now
- Led a team
:::

:::chapter The Storm
:::

Rain.
"""
    _, target, _ = written(folder, body)
    root = tree(target)
    paragraphs = {said(item).strip(): item for item in root.iter(f"{W}p")}
    name = paragraphs["Ada Studio"]
    check(name.find(f".//{W}rPr/{W}b") is not None, "the sender of an invoice should be bold")
    heading = paragraphs["Invoice"]
    size = int(heading.find(f".//{W}rPr/{W}sz").get(f"{W}val")) / 2
    check(heading.find(f"{W}pPr/{W}jc").get(f"{W}val") == "right" and size > 16, f"the word Invoice should be large and on the right, it has {size} pt")
    check(name.getparent().getparent() is heading.getparent().getparent() or name.getparent().tag == heading.getparent().tag == f"{W}tc", "the sender and the word Invoice should share one row")
    gaps = [run for run in root.iter(f"{W}r") if "\u00a0\u00a0\u00a0" in said(run) and run.find(f"{W}rPr/{W}u") is not None]
    check(len(gaps) == 2, f"a gap to fill in should be a line to write on: {len(gaps)}")
    alone = next(item for item in root.iter(f"{M}oMath") if shape(item) == "r").getparent()
    check(said(alone) == " ", "a formula alone in a cell should stay beside the other cells, not jump to the middle")
    bullet = paragraphs["Led a team"]
    check(bullet.find(f"{W}pPr/{W}numPr") is not None, "points under a job should be a real list")
    chapter = paragraphs["The Storm"]
    check(chapter.find(f"{W}pPr/{W}jc").get(f"{W}val") == "center" and chapter.find(f"{W}pPr/{W}numPr/{W}numId").get(f"{W}val") == "0", "a chapter title should be centred and show its number once")


def source_map(path):
    with zipfile.ZipFile(path) as bundle:
        for name in bundle.namelist():
            text = bundle.read(name).decode("utf-8", "replace") if name.startswith("customXml/item") else ""
            packed = re.search(r"<data>([^<]+)</data>", text)
            if packed:
                return name, json.loads(zlib.decompress(base64.b64decode(packed.group(1))))
    return None, None


def repacked(path, target, changes, renamed=None):
    with zipfile.ZipFile(path) as old, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new:
        for name in old.namelist():
            data = old.read(name)
            new.writestr((renamed or {}).get(name, name), changes(name, data))
    return target


def test_a_word_file_carries_its_pictures_and_nothing_private(folder):
    home = folder / "private place"
    (home / "pics").mkdir(parents=True)
    Image.effect_noise((300, 200), 60).convert("RGB").save(home / "pics" / "one.png")
    (home / "marks.csv").write_text("name,mark\nAda,9\nBen,7\n", encoding="utf-8")
    note = {"id": "a1", "text": "Private remark", "quote": "Hello", "prefix": "", "suffix": ""}
    body = f"%% comment: {json.dumps(note)}\n\n# One\n\nHello there.\n\n:::figure\nsrc: pics/one.png\ncaption: A picture.\n:::\n\n:::datatable\ndata: marks.csv\ncaption: Marks.\n:::\n"
    essay, target, _ = written(home, body, "carry", comments=False)
    with zipfile.ZipFile(target) as bundle:
        inside = "\n".join(bundle.read(name).decode("utf-8", "replace") for name in bundle.namelist() if name.endswith((".xml", ".rels")))
    _, held = source_map(target)
    whole = inside + json.dumps(held)
    check("private place" not in whole and "Users" not in whole, "a Word file should not say where the document lives on this computer")
    check("Private remark" not in whole, "comments that are left out should not hide inside the file")
    source = essay.read_text(encoding="utf-8")
    picture, table = (home / "pics" / "one.png").read_bytes(), (home / "marks.csv").read_bytes()
    moved = folder / "elsewhere"
    moved.mkdir()
    shutil.copy(target, moved / "carry.docx")
    shutil.rmtree(home)
    made, warnings = docx_import.import_docx(moved / "carry.docx", moved / "back")
    check((moved / "back" / "pics" / "one.png").read_bytes() == picture and (moved / "back" / "marks.csv").read_bytes() == table, f"pictures and data should come back on another computer: {warnings}")
    kept = "\n".join(line for line in source.splitlines() if not line.startswith("%% comment:"))
    check(made.read_text(encoding="utf-8").strip() == kept.strip(), "the document should come back word for word")
    home.mkdir()
    _, target, _ = written(home, "# One\n\nHello.\n", "bare", "title: Bare\ncover: no\nembed-project: no\n---\n\n")
    check(source_map(target)[1] is None, "a document that keeps its project out of the PDF keeps it out of Word too")


def test_a_word_file_cannot_write_outside_its_folder(folder):
    _, target, _ = written(folder, "# One\n\nHello.\n")
    spot, held = source_map(target)
    evil = base64.b64encode(zlib.compress(b"evil")).decode()
    held.update(assets=["../evil.txt", str(folder / "evil2.txt"), "fine.csv"], files={"../evil.txt": evil, str(folder / "evil2.txt"): evil, "fine.csv": evil})
    packed = base64.b64encode(zlib.compress(json.dumps(held).encode("utf-8"))).decode().encode()
    bad = repacked(target, folder / "bad.docx", lambda name, data: re.sub(rb"<data>[^<]+</data>", b"<data>" + packed + b"</data>", data) if name == spot else data)
    docx_import.import_docx(bad, folder / "in" / "side")
    check((folder / "in" / "side" / "fine.csv").is_file(), "files inside the folder should come back")
    check(not (folder / "in" / "evil.txt").exists() and not (folder / "evil2.txt").exists(), "a file must never be written outside the folder")


def test_a_turned_photo_stands_up_in_word(folder):
    photo = Image.new("RGB", (400, 200), "white")
    photo.paste("red", (0, 0, 100, 200))
    turn = Image.Exif()
    turn[0x0112] = 6
    photo.save(folder / "photo.jpg", exif=turn, quality=95)
    _, target, _ = written(folder, "# One\n\n:::figure\nsrc: photo.jpg\ncaption: A photo.\n:::\n")
    drawing = next(tree(target).iter(f"{W}drawing"))
    extent = next(item for item in drawing.iter() if item.tag.endswith("}extent"))
    check(int(extent.get("cy")) > int(extent.get("cx")), "a photo taken upright should be upright in Word")
    with zipfile.ZipFile(target) as bundle:
        stored = next(name for name in bundle.namelist() if name.startswith("word/media/"))
        with Image.open(io.BytesIO(bundle.read(stored))) as picture:
            check(picture.height > picture.width and picture.convert("RGB").getpixel((picture.width // 2, 5))[1] < 90, "Word does not turn photos itself, so the picture has to be turned before")


def test_page_numbers_follow_the_document_in_word(folder):
    body = "# Front\n\nOne.\n\n:::numbering restart 3 roman\n\n# Middle\n\nTwo.\n\n:::numbering hide\n\n# Plate\n\nThree.\n\n:::numbering restart numbers\n\n# Last\n\nFour.\n"
    _, target, _ = written(folder, body, head="title: Numbers\ncover: no\ncontents: no\npage-number-start: 5\n---\n\n")
    found = [(section.find(f"{W}pgNumType"), section.find(f"{W}titlePg") is not None) for section in tree(target).iter(f"{W}sectPr")]
    shown = [(rule.get(f"{W}fmt"), rule.get(f"{W}start"), hidden) if rule is not None else (None, None, hidden) for rule, hidden in found]
    wanted = [("decimal", "5", False), ("lowerRoman", "3", False), ("lowerRoman", None, True), ("decimal", "1", False)]
    check(shown == wanted, f"restarts, styles and hidden numbers should reach Word: {shown}")


def test_table_columns_fit_their_words_in_word(folder):
    line = "A sentence that is long enough to wrap in its cell, row 23"
    many = " | ".join(f"Column {number}" for number in range(1, 13))
    _, target, _ = written(folder, f"# One\n\n| No | Name | Text | Score |\n| --- | --- | --- | --- |\n| 23 | Name number 23 | {line} | 37 |\n\nMore.\n\n| {many} |\n|{' --- |' * 12}\n| {many} |\n")
    ruler = pymupdf.Font("tiro")
    tables = list(tree(target).iter(f"{W}tbl"))
    widths = [[int(column.get(f"{W}w")) / 20 for column in table.iter(f"{W}gridCol")] for table in tables]
    check(widths[0][2] > ruler.text_length(line, 10) + 12, f"a sentence with room beside it should stay on one line: {widths[0]}")
    check(max(widths[1]) - min(widths[1]) < 8, f"columns with the same words should be about as wide: {widths[1]}")
    sizes = [min(int(size.get(f"{W}val")) / 2 for size in table.iter(f"{W}sz") if size.getparent().tag == f"{W}rPr") for table in tables]
    check(sizes[1] < sizes[0], f"a table that is too wide should get smaller letters, not broken words: {sizes}")


def test_every_kind_of_picture_prints(folder):
    names = [f"p{number}.{kind}" for number, kind in enumerate(("png", "jpg", "gif", "bmp", "webp", "tif", "tiff"))]
    for name in names:
        Image.new("RGB", (120, 80), "teal").save(folder / name)
    with pymupdf.open(built(folder, "title: Pictures\ncover: no\ncontents: no\n---\n\n# One\n\n" + "\n\n".join(f":::figure\nsrc: {name}\ncaption: The {name}.\nwidth: 20%\n:::" for name in names) + "\n")) as pdf:
        shown = sum(info["width"] == 120 for page in pdf for info in page.get_image_info())
    check(shown == len(names), f"every picture should print: {shown} of {len(names)}")


def test_every_kind_of_picture_reaches_word(folder):
    kinds = {"a.png": "RGBA", "b.jpg": "RGB", "c.jpg": "CMYK", "d.gif": "P", "e.bmp": "RGB", "f.webp": "RGB"}
    for name, mode in kinds.items():
        Image.new("RGB", (120, 80), "teal").convert(mode).save(folder / name)
    plain = (folder / "b.jpg").read_bytes()
    (folder / "g.jpg").write_bytes(plain[:2] + plain[20:])
    names = [*kinds, "g.jpg"]
    _, target, _ = written(folder, "# One\n\n" + "\n\n".join(f":::figure\nsrc: {name}\ncaption: The {name}.\n:::" for name in names) + "\n")
    pictures = [part.image.blob for part in docx.Document(target).part.package.image_parts]
    check(len(list(tree(target).iter(f"{{{docx_import.A}}}blip"))) == len(names) == len(pictures), f"every picture should reach Word: {len(pictures)} of {len(names)}")
    for data in pictures:
        with Image.open(io.BytesIO(data)) as picture:
            picture.load()
            check(picture.size == (120, 80) and picture.mode != "CMYK", f"a picture changed its shape or keeps print colours that Word shows wrongly: {picture.size} {picture.mode}")


def test_word_files_from_other_apps_open(folder):
    document = docx.Document()
    document.add_heading("Results", 1)
    document.add_paragraph("We saw this.").add_run("Kept from view").font.hidden = True
    scan = Image.new("RGB", (200, 100), "white")
    scan.paste("blue", (0, 0, 100, 100))
    scan.save(folder / "scan.tif")
    scan.save(folder / "scan.png")
    document.add_picture(str(folder / "scan.tif"))
    document.add_picture(str(folder / "scan.png"))
    crop = etree.SubElement(document.element.body.findall(f".//{{{docx_import.A}}}blip")[1].getparent(), f"{{{docx_import.A}}}srcRect")
    crop.set("l", "50000")
    crop.getparent().insert(1, crop)
    document.inline_shapes[1]._inline.docPr.set("descr", "Half of a scan")
    plain = folder / "plain.docx"
    document.save(plain)

    def strict(name, data):
        data = data.replace(b"http://schemas.openxmlformats.org/officeDocument/2006/", b"http://purl.oclc.org/ooxml/officeDocument/").replace(b"http://schemas.openxmlformats.org/wordprocessingml/2006/main", b"http://purl.oclc.org/ooxml/wordprocessingml/main").replace(b"http://schemas.openxmlformats.org/drawingml/2006/", b"http://purl.oclc.org/ooxml/drawingml/")
        return data.replace(b"word/document.xml", b"word/document2.xml")

    renamed = {"word/document.xml": "word/document2.xml", "word/_rels/document.xml.rels": "word/_rels/document2.xml.rels"}
    for name, source in (("plain", plain), ("strict", repacked(plain, folder / "strict.docx", strict, renamed))):
        made, warnings = docx_import.import_docx(source, folder / name)
        text = made.read_text(encoding="utf-8")
        check("# Results" in text and "We saw this." in text, f"the {name} file should keep its heading and words: {text!r}")
        pictures = re.findall(r"^src: (\S+)", text, re.M)
        check(len(pictures) == 2, f"the {name} file should keep both pictures: {pictures} {warnings}")
        with Image.open(folder / name / pictures[0]) as picture:
            check(picture.format == "PNG" and picture.size == (200, 100), f"a scan in the {name} file should become a picture the app can show")
        with Image.open(folder / name / pictures[1]) as picture:
            check(picture.size == (100, 100) and picture.convert("RGB").getpixel((50, 50)) == (255, 255, 255), f"a cropped picture in the {name} file should come in cropped")
        check("alt: Half of a scan" in text, "the description of a picture should come along")
        check("Kept from view" not in text and "hidden text was left out" in warnings, f"hidden text should be named, not lost in silence: {warnings}")


class Desk:
    def __init__(self, folder):
        from test_requests import post

        self.post, self.essays = post, folder / "essays"
        self.port = 0
        import socket

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        env = dict(os.environ, ESSAY_BUILDER_DATA=str(folder / "data"), ESSAY_BUILDER_ESSAYS=str(self.essays), MANICULE_HOME=str(folder / "home"), MANICULE_TRASH=str(folder / "trash"), MANICULE_STAMPS="off", ESSAY_BUILDER_SKIP_SETUP="1")
        self.server = subprocess.Popen([sys.executable, str(ROOT / "studio" / "serve.py"), "--port", str(self.port), "--no-window", "--keep-running"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            try:
                urllib.request.urlopen(self.url, timeout=1)
                break
            except OSError:
                time.sleep(0.25)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.server.terminate()
        self.server.wait(20)

    def ask(self, route, **body):
        return self.post(self.url + route, json.dumps(body).encode("utf-8"))[1]


def test_odd_files_open_or_say_why(folder):
    words = "title: Odd\n---\n\n# One\n\nCafé and naïve\n"
    odd = folder / "odd"
    odd.mkdir()
    (odd / "wide.txt").write_text(words, encoding="utf-16")
    (odd / "bare.txt").write_bytes(words.encode("utf-16-le"))
    (odd / "old.txt").write_bytes(words.encode("cp1252"))
    (odd / "sound.txt").write_bytes(bytes(range(256)) * 20)
    (odd / "letter.doc").write_bytes(b"\xd0\xcf\x11\xe0" + b"\0" * 600)
    (odd / "broken.pdf").write_bytes(b"%PDF-1.7 broken")
    (odd / "broken.docx").write_bytes(b"PK\x03\x04 broken")
    (odd / "secret.docx").write_bytes(b"\xd0\xcf\x11\xe0" + b"\0" * 600 + "EncryptedPackage".encode("utf-16-le"))
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(odd / "locked.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="b")
        pdf.embfile_add("essay-project.zip", b"not a zip")
        pdf.save(odd / "half.pdf")
    refused = {
        "sound.txt": "This file is not a document Manicule can open",
        "letter.doc": "Save this as a Word document (.docx) first, then open it",
        "broken.pdf": "This PDF is damaged and could not be opened",
        "locked.pdf": "This PDF has a password, so it could not be opened",
        "half.pdf": "This PDF is damaged and could not be opened",
        "broken.docx": "This Word file could not be read",
        "secret.docx": "This Word file has a password, so it could not be opened",
    }
    with Desk(folder) as desk:
        for name, wanted in refused.items():
            before = sorted(desk.essays.rglob("*")) if desk.essays.is_dir() else []
            answer = desk.ask("/api/open", path=str(odd / name))
            check(str(answer.get("error")).endswith(wanted), f"{name} should be refused with a plain sentence: {answer}")
            check("Error" not in answer["error"] and "Traceback" not in answer["error"], f"{name} showed the inside of the app: {answer}")
            check((sorted(desk.essays.rglob("*")) if desk.essays.is_dir() else []) == before, f"{name} left something half made behind")
            answer = desk.ask("/api/import", name=name, data=base64.b64encode((odd / name).read_bytes()).decode())
            check(answer.get("error"), f"{name} dropped on the window should be refused as well: {answer}")
            check((sorted(desk.essays.rglob("*")) if desk.essays.is_dir() else []) == before, f"{name} dropped on the window left something behind")
        for name in ("wide.txt", "bare.txt", "old.txt"):
            original = (odd / name).read_bytes()
            answer = desk.ask("/api/open", path=str(odd / name))
            check("Café and naïve" in str(answer.get("source")), f"{name} should open with its letters right: {answer}")
            check(Path(answer["path"]).parent == odd.resolve() and "Café and naïve" in Path(answer["path"]).read_text(encoding="utf-8"), f"{name} should open where it is, no surprise copies: {answer['path']}")
            check(any(item.read_bytes() == original for item in (folder / "data" / "originals").iterdir()), f"{name} should be kept as it was before it is converted")
        scan = io.BytesIO()
        Image.new("RGB", (60, 40), "teal").save(scan, "TIFF")
        placed = desk.ask("/api/upload", name="scan.tif", data=base64.b64encode(scan.getvalue()).decode()).get("path")
        with Image.open(Path(answer["path"]).parent / placed) as picture:
            check(picture.format == "PNG" and picture.size == (60, 40), f"a scan should be kept as a picture that shows and prints: {placed}")


def test_exports_land_safely(folder):
    name = "تقرير 报告"
    with Desk(folder) as desk:
        essay = desk.essays / name / f"{name}.txt"
        essay.parent.mkdir(parents=True)
        essay.write_text(HEAD + "# One\n\nHello.\n", encoding="utf-8")
        desk.ask("/api/open", path=str(essay))
        made = desk.ask("/api/export_docx", comments=True)
        check(made.get("name") == f"{name}.docx" and Path(made.get("essay") or "x") == essay.resolve(), f"the answer should name the file and its document: {made}")
        with urllib.request.urlopen(f"{desk.url}/export/{made['job']}/{urllib.request.quote(made['name'])}", timeout=20) as answer:
            shown = answer.headers["Content-Disposition"]
            check(urllib.request.unquote(shown).endswith(made["name"]) and shown.isascii() and answer.read(2) == b"PK", f"a download should keep an Arabic or Chinese name: {shown}")
        place = folder / "place"
        place.mkdir()
        target = place / "Report.docx"
        target.write_bytes(b"the old one")
        kernel = ctypes.windll.kernel32 if sys.platform == "win32" else None
        if kernel:
            kernel.CreateFileW.restype = ctypes.c_void_p
            handle = kernel.CreateFileW(str(target), 0x80000000, 1, None, 3, 0, None)
            try:
                answer = desk.ask("/api/copy_export", name=made["name"], job=made["job"], essay=made["essay"], path=str(target), kind="docx")
            finally:
                kernel.CloseHandle(ctypes.c_void_p(handle))
            check(answer.get("error") == "Report.docx is open in another app. Close it there, then try again", f"a file open in Word should say so: {answer}")
            check(target.read_bytes() == b"the old one" and [item.name for item in place.iterdir()] == ["Report.docx"], "a failed save should leave the old file whole and nothing beside it")
        answer = desk.ask("/api/copy_export", name=made["name"], job=made["job"], essay=made["essay"], path=str(folder / "gone" / "Report.docx"), kind="docx")
        check(answer.get("error") == "Choose a folder that exists", f"a folder that is gone should be named: {answer}")
        answer = desk.ask("/api/copy_export", name=made["name"], job=made["job"], essay=made["essay"], path=str(target), kind="docx")
        check(answer.get("ok") and zipfile.is_zipfile(target), f"the export should land when the file is free: {answer}")
        essay.write_text(HEAD + "# One\n\n:::figure\nwidth: zebra\n:::\n\nHello [[nothing]] :::table\n\n:::unknownblock\nx\n:::\n", encoding="utf-8")
        for route in ("/api/export", "/api/export_docx"):
            answer = desk.ask(route)
            check(answer.get("problems") and str(answer.get("error")).startswith("Fix "), f"{route} should count the problems so the app can show them: {answer}")


def test_one_press_makes_one_export(folder):
    from e2e import App

    app = App()
    try:
        app.fresh()
        app.settled(60)
        app.js("""(() => {
            window.__asked = []; window.__fail = true;
            const real = api;
            nativeApi = () => ({ choose_save: true });
            chooseFiles = async () => { await new Promise((done) => setTimeout(done, 300)); return [{ path: 'C:\\\\place\\\\Report.pdf' }]; };
            api = async (path, body) => {
                if (path === '/api/export_target') return {};
                if (path === '/api/export') { __asked.push('make'); return { name: 'Report.pdf', essay: 'one' }; }
                if (path === '/api/copy_export') { __asked.push(`save ${body.essay}`); return __fail ? { error: 'Report.pdf is open in another app. Close it there, then try again' } : { ok: true }; }
                return real(path, body);
            };
            exportAs('pdf'); exportAs('pdf'); exportAs('pdf');
        })()""")
        app.wait("__asked.length >= 2", 10, "the export")
        time.sleep(0.6)
        check(app.js("__asked") == ["make", "save one"], f"three quick presses should make one export: {app.js('__asked')}")
        labels = app.js("[...document.querySelectorAll('#toast button')].map((item) => item.textContent)")
        check(labels[:2] == ["Try again", "Save elsewhere"], f"a file that is open elsewhere should leave a way on: {labels}")
        app.js("__fail = false; document.querySelector('#toast button').click()")
        app.wait("__asked.length === 3 && document.querySelector('#toast').textContent.includes('Saved Report.pdf')", 5, "the second try")
        check(app.js("__asked")[2] == "save one", "trying again should save the same export, not make it once more")
        check(app.js("!S.busyExport"), "the next export should be free to start")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.close()


def built(folder, text, name="essay"):
    import build

    essay = folder / f"{name}.txt"
    essay.write_text(text, encoding="utf-8")
    build.build(essay, folder / f"{name}.pdf")
    return folder / f"{name}.pdf"


def test_headers_and_watermarks_print_in_any_script(folder):
    settings = "title: تقرير 报告\nauthor: سارة\ncover: no\ncontents: no\nheader: {title} | {section} | {author}\nfooter: 第{page}页 | | Plain\nwatermark: مسودة\n---\n\n"
    with pymupdf.open(built(folder, settings + "# One\n\nHello.\n\n# Two\n\nHello again.\n")) as pdf:
        check(len(pdf) == 2, f"two sections make two pages: {len(pdf)}")
        for number, page in enumerate(pdf, 1):
            text = page.get_text()
            check("\0" not in text and "\ufffd" not in text, f"page {number} prints empty boxes: {text!r}")
            check(any(sorted(line) == sorted("مسودة") for line in text.split("\n")), f"page {number} should carry the watermark: {text!r}")
            for word in ("تقرير", "报告", "سارة", f"第{number}页", "Plain", ("One", "Two")[number - 1]):
                check(word in text, f"page {number} should show {word}: {text!r}")
            margin = 25 * 72 / 25.4
            spans = [span for block in page.get_text("dict")["blocks"] for line in block.get("lines", []) for span in line["spans"]]
            name = [span for span in spans if "س" in span["text"] and span["bbox"][3] < margin]
            check(name and abs(max(span["bbox"][2] for span in name) - (page.rect.width - margin)) < 3, f"the name should end at the right margin: {name}")
            place = next(span for span in spans if "报" in span["text"])
            check(place["bbox"][3] < margin and place["bbox"][0] < page.rect.width / 2, "the title should stay in the header on the left")


def test_one_wide_thing_never_shrinks_the_whole_pdf(folder):
    long = " + ".join(f"a_{{{number}}}x^{{{number}}}" for number in range(40))
    grid = r"\begin{pmatrix}" + "&".join(f"a_{{{number}}}+b_{{{number}}}" for number in range(16)) + r"\end{pmatrix}"
    cells = " | ".join(f"Column {number}" for number in range(20))
    table = f"| {cells} |\n|{' --- |' * 20}\n| {cells} |"
    wide = {
        "equation": f"$${long}$$",
        "matrix": f"$${grid}$$",
        "sentence": f"Say ${grid}$ now.",
        "table": table,
        "word": "A" * 200,
        "right to left word": "كلمة " + "ب" * 260 + " نهاية",
        "heading": "## " + "B" * 120,
        "list": "- " + "C" * 200,
        "note": "Word.[^1]\n\n[^1]: " + "D" * 200,
        "turned": f":::landscape-start\n\nTurned.\n\n{table}\n\n:::landscape-end\n\nBack.",
        "turned part": f":::landscape\nTurned.\n\n{table}\n:::\n\nBack.",
    }
    text = "title: Wide\ncover: no\ncontents: no\n---\n\n# One\n\nPlain words to measure.\n\n{}\n\nMore plain words.\n"
    for name, body in {**wide, "all": "\n\n".join(wide.values())}.items():
        with pymupdf.open(built(folder, text.format(body), name)) as pdf:
            spans = [span for page in pdf for block in page.get_text("dict")["blocks"] for line in block.get("lines", []) for span in line["spans"]]
            sizes = {round(span["size"], 1) for span in spans if "lain words" in span["text"]}
            over = [word[4][:20] for page in pdf for word in page.get_text("words") if word[2] > page.rect.width - 68 or word[0] < 68]
        check(sizes == {11.0}, f"a wide {name} should leave the other words at 11 pt: {sizes}")
        check(not over, f"a wide {name} should stay inside the margins: {over[:5]}")


def test_words_in_narrow_columns_stay_whole(folder):
    rubric = ":::rubric\nlevels: Beginning (1), Developing (2), Secure (3)\nscore: yes\n---\nResearch: Few sources; Some relevant sources; A wide, well chosen range\n:::"
    with pymupdf.open(built(folder, f"title: Whole\ncover: no\ncontents: no\n---\n\n# One\n\n{rubric}\n")) as pdf:
        words = [word[4] for page in pdf for word in page.get_text("words")]
    check("Score" in words, f"a short word in a narrow column should not be broken: {words}")


def tag_faults(pdf):
    root = pdf.xref_get_key(pdf.pdf_catalog(), "StructTreeRoot")
    if root[0] != "xref":
        return ["no tags at all"]
    pages, owned, faults = {page.xref: page for page in pdf}, {}, []
    for item in range(1, pdf.xref_length()):
        if pdf.xref_get_key(item, "Type")[1] != "/StructElem":
            continue
        home = pdf.xref_get_key(item, "Pg")[1].split()[0]
        kids = pdf.xref_get_key(item, "K")[1]
        for piece in re.findall(r"<<.*?>>", kids, re.S):
            target, number = re.search(r"/Pg (\d+)", piece), re.search(r"/MCID (\d+)", piece)
            if target and number:
                owned.setdefault(int(target.group(1)), set()).add(int(number.group(1)))
        plain = re.sub(r"<<.*?>>|\d+ 0 R", " ", kids, flags=re.S)
        for number in re.findall(r"\d+", plain):
            owned.setdefault(int(home), set()).add(int(number))
        for target in re.findall(r"/Pg (\d+) 0 R", kids):
            if int(target) not in pages:
                faults.append(f"tag {item} points at a page that is not there")
    for xref, page in pages.items():
        content = page.read_contents()
        shown = {int(number) for number, inside in re.findall(rb"/MCID (\d+)\s*>>\s*BDC(.*?)EMC", content, re.S) if re.search(rb"T[jJ]\b", inside)}
        loose = shown - owned.get(xref, set())
        if loose:
            faults.append(f"page {page.number + 1} has text no tag knows: {sorted(loose)[:5]}")
    return faults


def serving(folder):
    for name, place in (("ESSAY_BUILDER_DATA", "data"), ("ESSAY_BUILDER_ESSAYS", "essays"), ("MANICULE_HOME", "home"), ("MANICULE_TRASH", "trash")):
        os.environ[name] = str(folder / place)
    sys.path.insert(0, str(ROOT / "studio"))
    import serve

    return serve


def test_some_pages_make_a_whole_pdf(folder):
    text = "title: Parts\ncover: yes\ncontents: yes\nlanguage: British English\n---\n\n" + "\n\n".join(f"# Part {number}\n\nWords of part {number}, see [here](https://example.com/{number})." for number in range(1, 5))
    target = built(folder, text)
    with pymupdf.open(target) as pdf:
        check(pdf.xref_get_key(pdf.pdf_catalog(), "PageMode")[1] not in {"/UseAttachments"}, "a reader should not open with the attachments panel in the way")
        check([page.get_label() for page in pdf] == ["i", "ii", "1", "2", "3", "4"], f"page names: {[page.get_label() for page in pdf]}")
    export_pages = serving(folder).export_pages
    for wanted, shown, labels in (("3-4, 6", [1, 2, 4], ["1", "2", "4"]), ("5, 3", [3, 1], ["3", "1"])):
        shutil.copy(target, folder / "part.pdf")
        check(export_pages(folder / "part.pdf", wanted) is True, f"pages {wanted} should come out")
        with pymupdf.open(folder / "part.pdf") as pdf:
            found = [int(re.search(r"Words of part (\d)", page.get_text()).group(1)) for page in pdf]
            check(found == shown and [page.get_label() for page in pdf] == labels, f"pages {wanted} should keep their order and their numbers: {found} {[page.get_label() for page in pdf]}")
            check(pdf.xref_get_key(pdf.pdf_catalog(), "Lang")[1].startswith("en") and not tag_faults(pdf), f"pages {wanted} should stay tagged: {tag_faults(pdf)[:3]}")
            check([[link["uri"] for link in page.get_links()] for page in pdf] == [[f"https://example.com/{number}"] for number in shown], "links should work on the pages that are left")
            check([title for _, title, page in pdf.get_toc() if page > 0] == [f"{number} Part {number}" for number in sorted(shown)] and len(pdf.get_toc()) == len(shown), f"bookmarks should name the pages that are left: {pdf.get_toc()}")
            check("essay-project.zip" in pdf.embfile_names(), "some pages still open in Manicule")


def test_bookmarks_read_like_the_headings(folder):
    text = """title: Marks
cover: no
---

# Growth of $x^2$ in `code`

Words.

## A [link](https://example.com) here[^a]

Words.

:::numbering roman

# عنوان عربي

Words.

[^a]: A note.
"""
    with pymupdf.open(built(folder, text)) as pdf:
        found = [title for _, title, _ in pdf.get_toc()]
    check(found == ["Contents", "1 Growth of x² in code", "1.1 A link here", "2 عنوان عربي"], f"bookmarks should read like the headings: {found}")


def test_signs_can_be_escaped_in_formulas(folder):
    body = "# One\n\n$$\\$5 + 3$$\n\nPay $\\$7 + x$ or $a \\& b$ or $n \\# m$ or $k\\_j$ now.\n"
    with pymupdf.open(built(folder, HEAD + body)) as pdf:
        shown = "".join(pdf[0].get_text().split())
    for piece in ("$5+3", "$7+x", "a&b", "n#m", "k_j"):
        check(piece in shown, f"{piece} should print in a formula: {shown!r}")
    _, target, done = written(folder, body)
    check(not done["math_missed"], f"every formula should reach Word: {done['math_missed']}")


def test_footnotes_keep_tags_links_and_language(folder):
    filler = "Words that fill the line and then some more of them. " * 6
    body = "\n\n".join(f"Claim {number}.[^n{number}] {filler}" for number in range(1, 15))
    defs = "\n".join(f"[^n{number}]: Found on [page{number}](https://example.com/{number})." for number in range(1, 15))
    Image.new("RGB", (120, 80), "teal").save(folder / "photo.png")
    text = f"title: Notes\ncover: no\ncontents: yes\nlanguage: British English\n---\n\n# One\n\nSee [site](https://example.com/site).\n\n{body}\n\n## Later part\n\n:::figure\nsrc: photo.png\nwidth: 20%\n:::\n\nMore.[^last]\n\n{defs}\n[^last]: The last one.\n"
    with pymupdf.open(built(folder, text)) as pdf:
        check(pdf.xref_get_key(pdf.pdf_catalog(), "Lang")[1].startswith("en"), "the language should stay in the file")
        check(not tag_faults(pdf), f"a document with footnotes should stay tagged: {tag_faults(pdf)[:4]}")
        homes = [page for page in pdf if any(tuple(item["bbox"][:2]) != (0, 0) and item["width"] == 120 for item in page.get_image_info())]
        check(len(homes) == 1 and "The last one." in homes[0].get_text(), f"a picture on a page with footnotes should print: {[page.number for page in homes]}")
        for number in range(1, 15):
            homes = [page for page in pdf if any(link.get("uri") == f"https://example.com/{number}" for link in page.get_links())]
            check(len(homes) == 1 and f"Claim {number}." in homes[0].get_text(), f"the link in note {number} should work on the page of its claim")
            link = next(link for link in homes[0].get_links() if link.get("uri") == f"https://example.com/{number}")
            word = homes[0].get_textbox(link["from"] + (-1, -1, 1, 1)).strip()
            check(f"page{number}" in word, f"the link of note {number} should lie on its word, not on {word!r}")
        for level, title, page, where in pdf.get_toc(simple=False):
            if title.endswith("Later part"):
                spot = pdf[page - 1].search_for("Later part")[0]
                check(-4 < spot.y0 - where["to"].y < 40, f"the bookmark should land on its heading: {where['to']} {spot}")


def test_making_a_pdf_leaves_the_document_folder_alone(folder):
    import build

    essay = folder / "cloud" / "essay.txt"
    essay.parent.mkdir()
    essay.write_text(HEAD + "# One\n\nHello.[^1]\n\n[^1]: A note.\n", encoding="utf-8")
    seen, real = [], build.print_pdf

    def watched(page, pdf, light=False):
        seen.append(sorted(item.name for item in essay.parent.iterdir()))
        real(page, pdf, light)

    build.print_pdf = watched
    try:
        build.build(essay, folder / "out.pdf")
    finally:
        build.print_pdf = real
    check(seen and all(names == ["essay.txt"] for names in seen), f"a synced or locked folder should see no helper files come and go: {seen}")


def test_an_empty_document_has_no_words(folder):
    with pymupdf.open(built(folder, "title: Nothing yet\n---\n")) as pdf:
        check("Word count: 0" in pdf[0].get_text(), f"nothing written should count as 0 words: {pdf[0].get_text()!r}")


def picture(folder, name="one.png", color="teal"):
    Image.new("RGB", (300, 200), color).save(folder / name)


def figure(caption, *options, src="one.png"):
    return "\n".join([":::figure", f"src: {src}", f"caption: {caption}", *options, ":::"]) + "\n\n"


def test_every_wrapped_picture_reaches_word(folder):
    picture(folder)
    side = ["wrap: right", "width: 40%"]
    body = "# One\n\n" + figure("First.", *side) + figure("Second.", *side) + "Words beside them.\n\n" + figure("Last.", *side)
    essay, target, _ = written(folder, body)
    root = tree(target)
    check(len(root.findall(f".//{A}blip")) == 3, "two wrapped pictures in a row and one at the end should all be in Word")
    check(all(word in said(root) for word in ("First.", "Second.", "Last.")), f"every caption should be in Word: {said(root)}")
    made, _ = docx_import.import_docx(target, folder / "back")
    check(made.read_text(encoding="utf-8") == essay.read_text(encoding="utf-8"), "the document should come back word for word")


def test_a_note_in_a_wrapped_caption_stays_a_footnote_in_word(folder):
    picture(folder)
    _, target, _ = written(folder, "# One\n\n" + figure("Side.[^1]", "wrap: right", "width: 40%") + "Words.\n\n[^1]: The caption note.\n")
    notes = list(tree(target).iter(f"{W}footnoteReference"))
    check(len(notes) == 1 and not any(box.tag == f"{W}txbxContent" for box in notes[0].iterancestors()), "Word loses a footnote that sits in a text box")


def test_equation_numbers_reach_word_and_come_back(folder):
    body = "# One\n\n$$\n\\begin{align} a &= b \\\\ d &= e \\tag{K} \\end{align}\n$$\n\n$$\n\\begin{equation} x = y \\end{equation}\n$$\n\nBy (K).\n"
    _, target, done = written(folder, body)
    maths = [shape(node) for node in tree(target).iter(f"{M}oMath")]
    check(not done["math_missed"] and maths == ["eqArr[e[a&=b#(1)]e[d&=e#(K)]]", "eqArr[e[x=y#(2)]]"], f"every line should keep its number: {maths}")
    spot, _ = source_map(target)
    bare = repacked(target, folder / "bare.docx", lambda name, data: b"<none/>" if name == spot else data)
    text = docx_import.import_docx(bare, folder / "back")[0].read_text(encoding="utf-8")
    check("\\tag{1}" in text and "\\tag{K}" in text and "{#eq-2}" in text, f"the numbers should come back from Word: {text}")


def test_arabic_reads_from_the_right_in_word(folder):
    body = "# شركة Microsoft (MSFT) كبيرة\n\nنص عربي.[^1]\n\nPlain English words.\n\nEnglish with كلمة عربية inside.\n\n[^1]: ملاحظة عربية.\n"
    _, target, _ = written(folder, body, head=HEAD.replace("---", "language: ar\n---"))
    found = {}
    for part in ("word/document.xml", "word/footnotes.xml"):
        for paragraph in tree(target, part).iter(f"{W}p"):
            runs = [("".join(text.text or "" for text in run.iter(f"{W}t")), run.find(f"{W}rPr/{W}rtl") is not None) for run in paragraph.iter(f"{W}r")]
            words = "".join(text for text, _ in runs).strip()
            found[words] = (paragraph.find(f"{W}pPr/{W}bidi") is not None, [text.strip() for text, right in runs if text.strip() and not right], [text.strip() for text, right in runs if text.strip() and right])
    check(found["شركة Microsoft (MSFT) كبيرة"] == (True, ["Microsoft (MSFT)"], ["شركة", "كبيرة"]), f"an Arabic heading should run from the right with its English part from the left: {found}")
    check(found["نص عربي."][0] and found["ملاحظة عربية."][0], f"Arabic words and notes should run from the right: {found}")
    check(found["Plain English words."] == (False, ["Plain English words."], []), f"English words should stay as they are: {found}")
    check(found["English with كلمة عربية inside."] == (False, ["English with", "inside."], ["كلمة عربية"]), f"only the Arabic part should turn: {found}")


def test_the_space_beside_a_formula_stays_in_word(folder):
    _, target, _ = written(folder, "# One\n\nThe answer is $x$\n\n$y$ starts here.\n\n- Value of $z$\n\nWord.[^1]\n\n[^1]: See $k$\n")
    shown = ["".join(node.text or "" for node in paragraph.iter(f"{W}t", f"{M}t")) for part in ("word/document.xml", "word/footnotes.xml") for paragraph in tree(target, part).iter(f"{W}p")]
    for wanted in ("The answer is x", "y starts here.", "Value of z", "See k"):
        check(any(line.strip() == wanted for line in shown), f"{wanted!r} should keep its space: {shown}")


def test_lists_send_appendix_items_to_their_own_page(folder):
    table = "Table: {}\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n"
    body = "# One\n\n" + table.format("In the text") + "# Appendix A: Extra\n\n" + table.format("At the end")
    head = HEAD.replace("contents: no", "contents: yes\nlist-of-tables: yes")
    with pymupdf.open(built(folder, head + body)) as pdf:
        lines = [line for line in pdf[0].get_links() if line.get("page", -1) >= 0]
        pages = {name: next(page.number for page in pdf if page.number and name in page.get_text()) for name in ("In the text", "At the end")}
        aims = {name: {link["page"] for link in lines if link["from"].intersects(pdf[0].search_for(name)[0])} for name in pages}
    check(aims == {name: {page} for name, page in pages.items()}, f"each table should open its own page: {aims} and not {pages}")
    _, target, _ = written(folder, body, head=head)
    names = [mark.get(f"{W}name") for mark in tree(target).iter(f"{W}bookmarkStart")]
    check(len(names) == len(set(names)), f"no two places in Word should share a name: {names}")


def test_a_huge_photo_and_odd_comments_still_reach_word(folder):
    Image.new("RGB", (3000, 2000), "teal").save(folder / "one.png")
    note = json.dumps({"id": "n1", "q": "Hello", "p": "", "s": " there", "t": "why \x07 this?\x01"})
    held = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = 2_000_000
    try:
        _, target, _ = written(folder, "# One\n\nHello there.\n\n" + figure("Huge."), head=HEAD.replace("---", f"%% comment: {note}\n---"))
    finally:
        Image.MAX_IMAGE_PIXELS = held
    check("why  this?" in said(tree(target, "word/comments.xml")), "a comment with a control character should still be written")
    check("Huge." in said(tree(target)), "a huge photo should not stop the export")


def test_a_word_file_cannot_take_files_or_memory(folder):
    _, target, _ = written(folder, "# One\n\nHello.\n")
    spot, held = source_map(target)
    (folder / "diary.txt").write_text("private", encoding="utf-8")
    held.update(folder=str(folder), assets=["diary.txt", "big.csv"], files={"big.csv": base64.b64encode(zlib.compress(b"0" * 3000)).decode()})
    packed = base64.b64encode(zlib.compress(json.dumps(held).encode("utf-8")))
    bad = repacked(target, folder / "bad.docx", lambda name, data: re.sub(rb"<data>[^<]+</data>", b"<data>" + packed + b"</data>", data) if name == spot else data)
    limits = docx_import.MAP_LIMIT, docx_import.XML_LIMIT
    try:
        docx_import.MAP_LIMIT = 2000
        _, warnings = docx_import.import_docx(bad, folder / "in")
        check(not (folder / "in" / "diary.txt").exists() and "diary.txt" in str(warnings), f"a Word file should never fetch files from this computer: {warnings}")
        check(not (folder / "in" / "big.csv").exists(), "a file that grows past the limit should stay out")
        docx_import.MAP_LIMIT, docx_import.XML_LIMIT = limits[0], 500
        try:
            docx_import.import_docx(bad, folder / "again")
            raise AssertionError("a Word file that grows past the limit should be refused")
        except ValueError as error:
            check("too large" in str(error), f"it should say why: {error}")
    finally:
        docx_import.MAP_LIMIT, docx_import.XML_LIMIT = limits


def test_every_picture_has_its_own_number_in_word(folder):
    picture(folder)
    _, target, _ = written(folder, "# One\n\n" + "".join(figure(f"Picture {number}.", *side) + "Words.\n\n" for number, side in enumerate((["wrap: right"], [], ["wrap: left"], []))))
    numbers = [item.get("id") for item in tree(target).iter() if etree.QName(item).localname == "docPr"]
    check(len(numbers) >= 4 and len(numbers) == len(set(numbers)), f"no two pictures should share a number: {numbers}")


def test_an_export_holds_only_the_files_of_its_own_text(folder):
    import build

    (folder / "images").mkdir()
    for name, colour in (("mine", "green"), ("other", "red")):
        Image.new("RGB", (900, 500), colour).save(folder / "images" / f"{name}.png")
        (folder / f"{name}.txt").write_text(f"{HEAD}# One\n\nWords.\n\n:::figure\nsrc: images/{name}.png\ncaption: A picture.\nid: p\n:::\n\nSee @fig:p.\n", encoding="utf-8")
    (folder / "chapter.txt").write_text("Mine to share.\n", encoding="utf-8")
    (folder / "private.txt").write_text("Nobody else should read this.\n", encoding="utf-8")
    mine = folder / "mine.txt"
    text = mine.read_text(encoding="utf-8") + "\n:::include chapter.txt\n"
    mine.write_text(text, encoding="utf-8")
    earlier = lambda: (build.studio_build(folder / "other.txt", (folder / "other.txt").read_text(encoding="utf-8"), folder / "other.pdf"), build.studio_build(mine, f"{text}\n:::include private.txt\n", folder / "old.pdf"))
    earlier()
    docx_export.export(mine, folder / "mine.docx")
    with zipfile.ZipFile(folder / "mine.docx") as word:
        packed = next(found.group(1) for name in word.namelist() if name.startswith("customXml/item") for found in [re.search(rb"<data>(.*?)</data>", word.read(name))] if found)
    carried = json.loads(zlib.decompress(base64.b64decode(packed)))
    assert sorted(carried["assets"]) == ["chapter.txt", "images/mine.png"], f"a Word file should carry the files of its own text only: {carried['assets']}"
    assert "private.txt" not in carried["files"] and "images/other.png" not in carried["files"], "and never what is in the files of another essay or an older version"
    real = build.number_pages
    build.number_pages = lambda *args, **kwargs: (real(*args, **kwargs), setattr(build, "number_pages", real), earlier())[0]
    try:
        build.build(mine, folder / "mine.pdf")
    finally:
        build.number_pages = real
    with pymupdf.open(folder / "mine.pdf") as doc:
        data = doc.embfile_get("essay-project.zip")
    with zipfile.ZipFile(io.BytesIO(data)) as project:
        names = sorted(project.namelist())
    assert names == ["chapter.txt", "images/mine.png", "mine.txt"], f"a PDF should carry the files of its own text only: {names}"


def main():
    tests = [
        test_an_export_holds_only_the_files_of_its_own_text,
        test_every_wrapped_picture_reaches_word,
        test_a_note_in_a_wrapped_caption_stays_a_footnote_in_word,
        test_equation_numbers_reach_word_and_come_back,
        test_arabic_reads_from_the_right_in_word,
        test_the_space_beside_a_formula_stays_in_word,
        test_lists_send_appendix_items_to_their_own_page,
        test_a_huge_photo_and_odd_comments_still_reach_word,
        test_a_word_file_cannot_take_files_or_memory,
        test_every_picture_has_its_own_number_in_word,
        test_headers_and_watermarks_print_in_any_script,
        test_bookmarks_read_like_the_headings,
        test_one_wide_thing_never_shrinks_the_whole_pdf,
        test_words_in_narrow_columns_stay_whole,
        test_signs_can_be_escaped_in_formulas,
        test_footnotes_keep_tags_links_and_language,
        test_some_pages_make_a_whole_pdf,
        test_an_empty_document_has_no_words,
        test_making_a_pdf_leaves_the_document_folder_alone,
        test_written_blocks_keep_their_look_in_word,
        test_a_word_file_carries_its_pictures_and_nothing_private,
        test_a_word_file_cannot_write_outside_its_folder,
        test_a_turned_photo_stands_up_in_word,
        test_page_numbers_follow_the_document_in_word,
        test_table_columns_fit_their_words_in_word,
        test_every_kind_of_picture_prints,
        test_every_kind_of_picture_reaches_word,
        test_word_files_from_other_apps_open,
        test_odd_files_open_or_say_why,
        test_exports_land_safely,
        test_one_press_makes_one_export,
        test_every_written_block_keeps_its_words_in_word,
        test_formulas_become_editable_word_equations,
        test_equations_need_no_office_on_the_computer,
        test_word_equations_come_back_as_the_same_formula,
    ]
    wanted = sys.argv[1:]
    failed = 0
    for test in tests:
        if wanted and not any(word in test.__name__ for word in wanted):
            continue
        folder = Path(tempfile.mkdtemp(prefix="mc-hunt-"))
        began = time.time()
        try:
            test(folder)
            print(f"ok   {test.__name__} ({time.time() - began:.1f}s)", flush=True)
        except Exception as error:
            failed += 1
            print(f"FAIL {test.__name__}: {type(error).__name__}: {error}", flush=True)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
