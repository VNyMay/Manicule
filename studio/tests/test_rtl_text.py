import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

ARABIC = "الكتلة تساوي الكثافة ضرب الحجم في هذه التجربة."
MARKED = "أُجريت التجربة على الماء المقطّر، ثم كُرِّرت ثلاث مرات."
NUMBERS = "في عام 2024 قسنا 15 عينة باستخدام جهاز PCR الحديث."
PERSIAN = "این یک متن فارسی است که می‌خواهیم استخراج کنیم."
URDU = "یہ اردو کا ایک جملہ ہے۔"
HEBREW = "זהו טקסט בעברית לבדיקה."
MIXED = "The term الكتلة means mass in Arabic, and שלום means peace in Hebrew."

DOCUMENTS = {
    "arabic": ("ar", "اختبار", [ARABIC, MARKED, NUMBERS]),
    "persian": ("fa", "آزمایش", [PERSIAN]),
    "urdu": ("ur", "جانچ", [URDU]),
    "hebrew": ("he", "בדיקה", [HEBREW]),
    "mixed": ("en", "Mixed", [MIXED]),
}


def build(name, language, title, paragraphs, head=()):
    folder = Path(tempfile.mkdtemp())
    essay = folder / f"{name}.txt"
    essay.write_text(f"title: {title}\nlanguage: {language}\n" + "".join(f"{line}\n" for line in head) + "\n" + "\n\n".join(paragraphs) + "\n", encoding="utf-8")
    pdf = folder / f"{name}.pdf"
    done = subprocess.run([sys.executable, str(ENGINE / "build.py"), str(essay), str(pdf)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0 and pdf.is_file(), done.stdout[-400:] + done.stderr[-400:]
    return pdf


def words(text):
    return re.findall(r"[^\s.,،؟?!:;()\[\]۔]+", text)


def readers(pdf):
    import pymupdf
    import pypdf

    found = {}
    with pymupdf.open(pdf) as doc:
        found["pymupdf"] = "\n".join(page.get_text() for page in doc)
    found["pypdf"] = "\n".join(page.extract_text() or "" for page in pypdf.PdfReader(pdf, strict=True).pages)
    try:
        from pdfminer.high_level import extract_text

        found["pdfminer"] = extract_text(str(pdf))
    except ImportError:
        pass
    return found


def check_words(name, text, expected):
    got = words(text)
    for paragraph in expected:
        wanted = words(paragraph)
        missing = [word for word in wanted if word not in got]
        assert not missing, f"{name}: these words came out broken or missing: {missing[:6]}"


def test_right_to_left_words_extract_whole_in_every_reader():
    for name, (language, title, paragraphs) in DOCUMENTS.items():
        pdf = build(name, language, title, paragraphs)
        for reader, text in readers(pdf).items():
            check_words(f"{name} with {reader}", text, [title, *paragraphs])


def test_right_to_left_lines_read_in_logical_order():
    pdf = build("order", "ar", "اختبار", [ARABIC, MARKED, NUMBERS])
    for reader, text in readers(pdf).items():
        flat = re.sub(r"\s+([.,،؛؟!])", r"\1", " ".join(text.split()))
        for paragraph in (ARABIC, MARKED):
            assert " ".join(paragraph.split()) in flat, f"{reader} should read the sentence in writing order: {flat[:300]}"
        if reader != "pdfminer":
            assert " ".join(NUMBERS.split()) in flat, f"{reader} should keep numbers and Latin words in place: {flat[:300]}"


def test_visible_page_is_unchanged_and_the_fix_runs_once():
    import pymupdf

    from lib import rtltext

    pdf = build("look", "ar", "اختبار", [ARABIC, NUMBERS])
    plain = Path(tempfile.mkdtemp()) / "plain.pdf"
    code = "import sys; sys.path.insert(0, sys.argv[1]); from lib import rtltext; rtltext.fix = lambda doc: 0; import build; build.build(sys.argv[2], sys.argv[3])"
    essay = pdf.with_suffix(".txt")
    done = subprocess.run([sys.executable, "-c", code, str(ENGINE), str(essay), str(plain)], capture_output=True, text=True, cwd=str(ENGINE))
    assert done.returncode == 0, done.stderr[-400:]
    with pymupdf.open(plain) as before, pymupdf.open(pdf) as after:
        assert len(before) == len(after)
        for index in range(len(before)):
            a = before[index].get_pixmap(dpi=72).samples
            b = after[index].get_pixmap(dpi=72).samples
            moved = sum(1 for x, y in zip(a[::3], b[::3]) if abs(x - y) > 90)
            assert moved < 400, f"page {index + 1} looks different after the fix: {moved} pixels"
    with pymupdf.open(pdf) as doc:
        assert rtltext.fix(doc) == 0, "a fixed PDF must not be fixed twice"


def test_left_to_right_documents_are_left_alone():
    import pymupdf

    from lib import rtltext

    pdf = build("english", "en", "English only", ["Plain English paragraph with no right-to-left text at all."])
    with pymupdf.open(pdf) as doc:
        streams = [doc.xref_stream(ref) for page in doc for ref in page.get_contents()]
        assert not any(b"MnRtl" in stream for stream in streams), "English pages should not be rewritten"
        assert rtltext.fix(doc) == 0


def test_dot_leaders_are_not_mistaken_for_right_to_left_text():
    import pymupdf

    body = ["# First section", "Plain text under the first section.", "## A subsection", "More plain text.", "# Second section", "The last plain paragraph."]
    pdf = build("leaders", "en", "Leaders", body, ("contents: yes", "cover: no"))
    with pymupdf.open(pdf) as doc:
        streams = [doc.xref_stream(ref) for page in doc for ref in page.get_contents()]
        assert not any(b"MnRtl" in stream for stream in streams), "contents leaders should not trigger the right-to-left rewrite"
        spans = [span for block in doc[0].get_text("dict")["blocks"] for line in block.get("lines", []) for span in line["spans"] if "section" in span["text"]]
        assert spans and all("Type3" not in span["font"] for span in spans), f"contents lines should keep their real font: {[span['font'] for span in spans]}"


def test_an_equation_in_arabic_text_reads_from_the_left():
    import pymupdf

    with pymupdf.open(build("equation", "ar", "اختبار", ["القيمة $7 + 9$ هنا في هذه التجربة."])) as doc:
        page = next(page for page in doc if page.search_for("7"))
        first, second = page.search_for("7")[0], page.search_for("9")[0]
    assert abs(first.y0 - second.y0) < 3 and first.x0 < second.x0, f"7 + 9 should not print as 9 + 7: {first} {second}"


def test_the_heads_of_an_arabic_table_stand_over_their_columns():
    import pymupdf

    rows = "| المدينة | الوصف |\n| --- | --- |\n| القاهرة | كبيرة |\n| دبي | حديثة |"
    with pymupdf.open(build("table", "ar", "اختبار", [ARABIC, f":::table\n{rows}\n:::"])) as doc:
        right = {word[4]: word[2] for page in doc for word in page.get_text("words")}
    for head, cell in (("المدينة", "القاهرة"), ("الوصف", "كبيرة")):
        assert abs(right[head] - right[cell]) < 3, f"{head} should end where {cell} ends: {right[head]:.1f} and {right[cell]:.1f}"


def test_an_arabic_page_has_its_section_on_top_and_its_note_on_the_right():
    import pymupdf

    head = ["cover: no", "contents: no", "header: | {section} |"]
    with pymupdf.open(build("heads", "ar", "اختبار", ["# المقدمة", ARABIC + "[^1]", "[^1]: ملاحظة قصيرة."], head)) as doc:
        found = doc[0].get_text("words")
        middle = doc[0].rect.width / 2
    assert any(word[4] == "المقدمة" and word[3] < 25 * 72 / 25.4 for word in found), "the header should name the section"
    note = [word for word in found if word[4] == "قصيرة"]
    assert note and note[0][0] > middle, f"an Arabic note should start on the right: {note}"


def test_arabic_starts_on_the_right_without_justified_lines():
    import pymupdf

    with pymupdf.open(build("ragged", "ar", "اختبار", ["نص قصير هنا.", "Short text here."], ("justify: no", "cover: no", "contents: no"))) as doc:
        page = doc[0]
        spots = {word[4]: word for word in page.get_text("words")}
        width = page.rect.width
    assert spots["نص"][2] > width * 0.8, f"Arabic should start on the right: {spots['نص']}"
    assert spots["Short"][0] < width * 0.2, f"English should start on the left: {spots['Short']}"


TESTS = [
    test_arabic_starts_on_the_right_without_justified_lines,
    test_an_arabic_page_has_its_section_on_top_and_its_note_on_the_right,
    test_right_to_left_words_extract_whole_in_every_reader,
    test_right_to_left_lines_read_in_logical_order,
    test_visible_page_is_unchanged_and_the_fix_runs_once,
    test_left_to_right_documents_are_left_alone,
    test_dot_leaders_are_not_mistaken_for_right_to_left_text,
    test_an_equation_in_arabic_text_reads_from_the_left,
    test_the_heads_of_an_arabic_table_stand_over_their_columns,
]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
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
