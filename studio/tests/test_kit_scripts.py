import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))

from e2e import check

ARABIC_LETTER = re.compile(r"[\u0621-\u064a]")
LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def build(text, folder, name="doc"):
    essay = folder / f"{name}.txt"
    essay.write_text(text, encoding="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(folder / f"{name}.pdf"), "--keep-html"], capture_output=True, text=True, encoding="utf-8")
    check(run.returncode == 0, f"{name} should build: {run.stdout[-800:]}{run.stderr[-800:]}")
    return next(folder.glob(f"{name}*.html")).read_text(encoding="utf-8")


def block(html, cls):
    found = re.search(rf'<div class="fm {cls}\b[\s\S]*?(?=<!--/WC-SKIP-->)', html) or re.search(rf'<div class="{cls}\b[\s\S]*?</div>\s*(?=<|$)', html)
    check(found, f"the {cls} block should be in the page")
    return found.group(0)


def texts(html):
    return [t.strip() for t in re.findall(r">([^<>]+)<", html) if t.strip()]


ARABIC = """title: ألغاز
cover: no
contents: no
page-numbers: no
language: arabic
---

# مقدمة

نكتب الأرقام هكذا: ١، ٢، ٣، ٤، ٥.

:::wordsearch
message: نجم
---
كوكب، مذنّب، مدار، مجرّة، قمر، شمس
:::

:::crossword
---
قمر: يدور حول الأرض
مدار: مسار جسم حول آخر
مجرة: مجموعة ضخمة من النجوم
شمس: نجم مجموعتنا
:::

:::scramble
---
كوكب
مجرة
:::

:::cryptogram
---
أفضل طريقة للتنبؤ بالمستقبل هي أن تصنعه.
:::

:::sudoku
size: 4
:::

:::maze
size: 6
:::

:::bingo
size: 3
count: 1
---
تفاح، موز، كرز، عنب، كيوي، ليمون، مانجو، بطيخ، برتقال
:::

:::quiz
---
1. ما أكبر كوكب؟ [1]
( ) المريخ
(x) المشتري
:::

:::matching
---
القاهرة = مصر
عمّان = الأردن
:::

:::truefalse
---
[T] الشمس نجم.
[F] الخفافيش طيور.
:::

:::selfcheck
---
أشرح السلسلة الغذائية
:::

:::markgrid
---
1: 6
2: 8
:::

:::tickboxes
كيف سمعت عنا؟ صديق؛ الإنترنت؛ أخرى...
:::

:::cornell
:::

:::figure
src: pic.svg
caption: صورة
:::
"""

ENGLISH = """title: Puzzles
cover: no
contents: no
page-numbers: no
---

# Intro

:::wordsearch
---
planet, comet, orbit, moon
:::

:::crossword
---
moon: Goes round the Earth
orbit: A path around another body
comet: Ice with a tail
:::

:::quiz
---
1. Biggest planet? [1]
( ) Mars
(x) Jupiter
:::

:::matching
---
Paris = France
Rome = Italy
:::
"""

PIC = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="#ccc"/></svg>'


def test_arabic_puzzles_use_arabic_letters_digits_and_direction():
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "pic.svg").write_text(PIC, encoding="utf-8")
        html = build(ARABIC, folder, "arabic")
        search = block(html, "fm-ws")
        glyphs = re.findall(r"<text[^>]*>([^<]+)</text>", search)
        check(glyphs and all(ARABIC_LETTER.fullmatch(g) for g in glyphs), f"every word search square should hold an Arabic letter: {sorted(set(g for g in glyphs if not ARABIC_LETTER.fullmatch(g)))[:10]}")
        check('dir="rtl"' in search.split(">", 1)[0], "the word search should read right to left")
        check("كلمات" in search and "٦" in search, "the word count should be Arabic, with the document's digits")
        cross = block(html, "fm-cw")
        check("أفقيًا" in cross and "عموديًا" in cross and "Across" not in cross, "crossword clue groups should be named in Arabic")
        cells = re.findall(r"<text[^>]*>([^<]+)</text>", cross)
        check(cells and not any(re.search(r"[0-9]", c) for c in cells), f"crossword numbers should use the document's digits: {cells[:6]}")
        crypt = block(html, "fm-cg")
        check(not LATIN_WORD.search(" ".join(texts(crypt))) and not re.search(r"<i>[A-Z]</i>", crypt), "the cryptogram code should be Arabic letters")
        sudoku = block(html, "fm-sd")
        check(not re.search(r">[0-9]<", sudoku) and re.search(r">[\u0661-\u0664]<", sudoku), "sudoku digits should follow the document's Arabic-Indic digits")
        maze = re.search(r'<div class="fm fm-mz[\s\S]*?</svg>', html).group(0)
        check("البداية" in maze and "النهاية" in maze and "Start" not in maze, "maze labels should be Arabic")
        bingo = block(html, "fm-bingo")
        check("مجاني" in bingo and "Free" not in bingo and bingo.count("<td") == 9, "a bingo card from an Arabic comma list should fill with an Arabic free square")
        quiz = re.search(r'<div class="qa\b[\s\S]*?</ul>', html).group(0)
        check('dir="rtl"' in quiz.split(">", 1)[0] and "أ." in quiz and "A." not in quiz and "١." in quiz, "quiz options and numbers should be Arabic")
        match = block(html, "fm-mt")
        check("أ." in match and "A." not in match, "matching letters should be Arabic")
        tf = re.search(r'<table class="fm-lk[\s\S]*?</table>', html).group(0)
        check("صح" in tf and "True" not in tf, "true or false columns should be Arabic")
        check("ليس بعد" in html and "Not yet" not in html, "self check levels should be Arabic")
        check("السؤال" in html and "Out of" not in html, "the mark grid should be Arabic")
        ticks = re.search(r'<div class="fm[^"]*"[^>]*>(?:(?!<!--/WC-SKIP-->)[\s\S])*?الإنترنت[\s\S]*?(?=<!--/WC-SKIP-->)', html).group(0)
        check(ticks.count("fm-mark") >= 3, "tick box options should split on the Arabic semicolon after an Arabic question mark")
        check("الملخص" in html and "Summary" not in html, "Cornell notes labels should be Arabic")
        check("الشكل" in html and "Figure" not in html, "captions in an Arabic document should say الشكل")
        check("[dir=auto],[dir=rtl]{font-family:'EB Arabic'" in html, "right to left blocks should get the Arabic face")


def test_english_puzzles_are_unchanged():
    with tempfile.TemporaryDirectory() as folder:
        html = build(ENGLISH, Path(folder), "english")
        search = block(html, "fm-ws")
        glyphs = re.findall(r"<text[^>]*>([^<]+)</text>", search)
        check(glyphs and all(re.fullmatch(r"[A-Z]", g) for g in glyphs), "English word searches should keep A to Z")
        check('dir="rtl"' not in html, "an English document should have no right to left blocks")
        check("Across" in html and "Down" in html, "English crosswords keep Across and Down")
        check("A." in html and "B." in html, "English quizzes and matching keep A, B")


def test_english_puzzle_in_an_arabic_document_reads_left_to_right():
    text = ARABIC.split("---", 1)[0] + "---\n\n# مقدمة\n\nنص عربي.\n\n:::wordsearch\n---\nplanet, comet, orbit\n:::\n"
    with tempfile.TemporaryDirectory() as folder:
        html = build(text, Path(folder), "mixed")
        search = block(html, "fm-ws")
        glyphs = re.findall(r"<text[^>]*>([^<]+)</text>", search)
        check(all(re.fullmatch(r"[A-Z]", g) for g in glyphs), "English words should be hidden among English letters even in an Arabic document")
        check('dir="rtl"' not in search.split(">", 1)[0], "an English puzzle should read left to right")


def test_every_kit_list_splits_on_arabic_punctuation():
    from lib.kits.forms import split_list
    from lib.kits.forms_puzzles import word_parts

    check(split_list("أ، ب؛ ج") == ["أ", "ب", "ج"], "split_list should accept the Arabic comma and semicolon")
    check(word_parts("كوكب، قمر، شمس") == ["كوكب", "قمر", "شمس"], "word lists should accept the Arabic comma")
    bare = []
    for path in sorted((ROOT / "engine" / "lib" / "kits").glob("*.py")):
        for number, row in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r'(?<!replace\("\\u060c", ","\))\.split\(","\)', row):
                bare.append(f"{path.name}:{number}")
            if re.search(r'\[,;\]|\[;,\]|\[,;\|\]', row):
                bare.append(f"{path.name}:{number}")
    check(not bare, f"list splitters should also accept the Arabic comma: {bare[:10]}")


def test_arabic_captions_keep_word_fields():
    import zipfile

    text = "title: تجربة\ncover: no\ncontents: no\nlanguage: arabic\n---\n\n# مقدمة\n\nانظر @fig:pic.\n\n:::figure\nsrc: pic.svg\ncaption: صورة\nid: pic\n:::\n"
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "pic.svg").write_text(PIC, encoding="utf-8")
        essay = folder / "a.txt"
        essay.write_text(text, encoding="utf-8")
        run = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(folder / "a.docx")], capture_output=True, text=True, encoding="utf-8")
        check(run.returncode == 0, f"the Arabic document should export to Word: {run.stdout[-500:]}{run.stderr[-500:]}")
        xml = zipfile.ZipFile(folder / "a.docx").read("word/document.xml").decode("utf-8")
        fields = re.findall(r"instrText[^>]*>([^<]*)<", xml)
        check("الشكل" in xml, "the Word caption should say الشكل")
        check(any("SEQ Figure" in f for f in fields) and any(f.strip().startswith("REF ") for f in fields), f"Arabic captions and references should stay live Word fields: {fields}")


TESTS = [
    test_arabic_captions_keep_word_fields,
    test_arabic_puzzles_use_arabic_letters_digits_and_direction,
    test_english_puzzles_are_unchanged,
    test_english_puzzle_in_an_arabic_document_reads_left_to_right,
    test_every_kit_list_splits_on_arabic_punctuation,
]


def main():
    failed = 0
    for test in TESTS:
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
        except Exception as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {error}", flush=True)
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
