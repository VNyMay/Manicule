import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

from lib.parse import compile_text

HEAD = "title: Captions\ncover: no\ncontents: no\n---\n\n# One\n\n"
GRID = "---\n| a | b |\n|---|---|\n| 1 | 2 |\n| 2 | 3 |\n"

MIXED = HEAD + (
    "See @tbl:last.\n\n"
    ":::table\ncaption: First table.\n" + GRID + ":::\n\n"
    ":::table\n" + GRID + ":::\n\n"
    ":::table\ncaption: none\n" + GRID + ":::\n\n"
    ":::table\ncaption: Off\n" + GRID + ":::\n\n"
    ":::chart\ntype: bar\nx: a\n" + GRID + ":::\n\n"
    ":::chart\ntype: bar\nx: a\ncaption: NO\n" + GRID + ":::\n\n"
    ":::chart\ntype: bar\nx: a\ncaption: Only chart.\n" + GRID + ":::\n\n"
    "| c | d |\n|---|---|\n| 5 | 6 |\n\n"
    "Table: none\n\n| e | f |\n|---|---|\n| 7 | 8 |\n\n"
    ":::table\ncaption: Last table.\nid: last\n" + GRID + ":::\n"
)

KINDS = {
    "table": ":::table\n{cap}" + GRID + ":::",
    "chart": ":::chart\ntype: line\nx: a\n{cap}" + GRID + ":::",
    "flow": ":::flow\n{cap}---\nStart -> Step -> End\n:::",
    "timeline": ":::timeline\n{cap}---\n2000: First event\n2010: Second event\n:::",
    "tree": ":::tree\n{cap}---\nAnimals\n  Birds\n  Fish\n:::",
    "mindmap": ":::mindmap\n{cap}---\nCentre\n  Idea\n  Idea\n:::",
    "swot": ":::swot\n{cap}---\nStrengths:\n- First\nWeaknesses:\n- First\nOpportunities:\n- First\nThreats:\n- First\n:::",
    "music": ":::music\n{cap}---\nX:1\nM:4/4\nL:1/4\nK:C\nCDEF|GABc|\n:::",
    "code": ":::code python\n{cap}---\nprint(1)\n:::",
    "keyfigures": ":::keyfigures\n{cap}---\nRevenue: $4.2m | +12%\nStaff: 40\n:::",
}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def build(text, studio=False):
    folder = Path(tempfile.mkdtemp(prefix="manicule-captions-"))
    doc = folder / "doc.txt"
    doc.write_text(text, encoding="utf-8")
    compiler, _, body, _, report = compile_text(doc, text, studio)
    return compiler, body, report, doc


def captions(body):
    return [re.sub(r"<[^>]+>", "", cap).strip() for cap in re.findall(r'<(?:figcaption|div) class="cap">.*?</(?:figcaption|div)>', body)]


def test_no_caption_is_the_default_and_numbers_stay_consecutive():
    compiler, body, report, _ = build(MIXED)
    shown = captions(body)
    check(shown == ["Table 1: First table.", "Figure 1: Only chart.", "Table 2: Last table."], f"only captioned blocks are numbered, in order: {shown}")
    check([label for label, _, _ in compiler.lists["tbl"]] == ["Table 1", "Table 2"], f"the list of tables holds only captioned tables: {compiler.lists['tbl']}")
    check([label for label, _, _ in compiler.lists["fig"]] == ["Figure 1"], f"the list of figures holds only captioned figures: {compiler.lists['fig']}")
    check('href="#tbl-last">Table 2</a>' in body, "a reference to a captioned table keeps its number")
    noisy = [text for text in report.warnings + report.errors if "caption" in text or "never mentioned" in text]
    check(not noisy, f"blocks without a caption raise no caption warnings: {noisy}")
    check(">none<" not in body.lower() and "aria-label=\"none\"" not in body.lower(), "the word none never prints")


def test_studio_shows_no_placeholder_without_a_caption():
    _, body, _, _ = build(MIXED, studio=True)
    check('class="ph"' not in body, "the app shows no caption placeholder when there is no caption")
    _, body, report, _ = build(HEAD + ":::table\ncaption:\n" + GRID + ":::\n", studio=True)
    check(body.count('class="ph">Caption<') == 1, "an empty caption still shows the faint placeholder in the app")
    check(any("has no caption" in text for text in report.warnings), f"an empty caption still asks for one: {report.warnings}")


def test_empty_caption_still_numbers_and_warns():
    compiler, body, report, _ = build(HEAD + ":::table\ncaption: \n" + GRID + ":::\n\n:::table\ncaption: Second.\n" + GRID + ":::\n")
    check(captions(body) == ["Table 1", "Table 2: Second."], f"an empty caption keeps its label and number: {captions(body)}")
    check(any("table 1 has no caption" in text for text in report.warnings), f"an empty caption warns: {report.warnings}")
    check(len(compiler.lists["tbl"]) == 2, "an empty caption stays in the list of tables")


def test_an_id_keeps_the_label_and_number_only_when_referenced():
    text = HEAD + (
        "As @tbl:data shows.\n\n"
        ":::table\n" + GRID + ":::\n\n"
        ":::table\nid: data\n" + GRID + ":::\n\n"
        ":::table\nid: table\n" + GRID + ":::\n\n"
        ":::table\ncaption: Compare @tbl:later.\n" + GRID + ":::\n\n"
        "A note.[^n]\n\n[^n]: See @fig:last.\n\n"
        ":::table\nid: later\n" + GRID + ":::\n\n"
        ":::chart\ntype: bar\nx: a\nid: last\n" + GRID + ":::\n"
    )
    compiler, body, report, _ = build(text)
    check(captions(body) == ["Table 1", "Table 2: Compare Table 3.", "Table 3", "Figure 1"], f"only referenced ids keep a label and number, forward references included: {captions(body)}")
    check('href="#tbl-data">Table 1</a>' in body and 'href="#tbl-later">Table 3</a>' in body and 'href="#fig-last">Figure 1</a>' in body, "references read the right numbers")
    check([label for label, _, _ in compiler.lists["tbl"]] == ["Table 1", "Table 2", "Table 3"], f"an unreferenced id leaves the list of tables: {compiler.lists['tbl']}")
    check(not [text for text in report.warnings + report.errors if "caption" in text or "never mentioned" in text], f"no caption warnings: {report.warnings + report.errors}")


def test_references_to_a_block_without_a_caption_say_why():
    _, body, report, _ = build(HEAD + "See @tbl:quiet and @fig:pic.\n\n:::table\ncaption: none\nid: quiet\n" + GRID + ":::\n\n:::chart\ntype: bar\nx: a\nid: pic\ncaption: off\n" + GRID + ":::\n")
    errors = [text for text in report.errors if "has no caption" in text]
    check(len(errors) == 2, f"each reference to an uncaptioned block is reported: {report.errors}")
    check("@tbl:quiet" in errors[0] and "table has no caption" in errors[0] and "caption: none" in errors[0], errors[0])
    check("@fig:pic" in errors[1] and "figure has no caption" in errors[1], errors[1])
    check(not any("does not exist" in text for text in report.errors), f"the reason is the missing caption, not a missing id: {report.errors}")
    check(captions(body) == [], f"caption: none wins over an id: {captions(body)}")


def test_every_captioned_kind_takes_none():
    for kind, block in KINDS.items():
        for cap in ("caption: none\n", "caption: Off\n", "caption: no\n", ""):
            compiler, body, report, _ = build(HEAD + block.format(cap=cap) + "\n")
            check(not captions(body), f"{kind} with {cap.strip() or 'no caption key'} prints a caption: {captions(body)}")
            check(not any(compiler.counters.values()), f"{kind} with {cap.strip() or 'no caption key'} advances a counter: {dict(compiler.counters)}")
            check(not [text for text in report.warnings if "has no caption" in text], f"{kind} warns about a caption: {report.warnings}")
        compiler, body, _, _ = build(HEAD + block.format(cap="caption: Named.\n") + "\n")
        check(len(captions(body)) == 1 and captions(body)[0].endswith("Named."), f"{kind} with a caption keeps it: {captions(body)}")


def test_old_sample_captions_still_ask_for_a_caption():
    compiler, body, report, _ = build(HEAD + ":::table\ncaption: Table caption.\n" + GRID + ":::\n", studio=True)
    check(body.count('class="ph">Caption<') == 1, "a sample caption is a caption still to write")
    check("Table caption." not in re.sub(r"<[^>]+>", " ", body), "the sample caption never prints")


def test_check_skips_blocks_without_a_caption():
    from lib import checks

    _, _, _, doc = build(MIXED)
    texts = [item["text"] for item in checks.run(doc, doc.read_text(encoding="utf-8"))["findings"]]
    noisy = [text for text in texts if "has no caption" in text or "is never mentioned" in text]
    check(not any(text.startswith(("Table 3", "Table 4", "Figure 2", "Figure 3", "Image")) for text in noisy), f"uncaptioned blocks are not checked for captions or mentions: {texts}")
    check(not [text for text in noisy if "has no caption" in text], f"Check does not ask uncaptioned blocks for a caption: {noisy}")
    _, _, _, doc = build(HEAD + "Text.\n\n:::table\ncaption:\n" + GRID + ":::\n\n![](gone.png)\n\n:::figure\nsrc: gone.png\ncaption:\n:::\n")
    texts = [item["text"] for item in checks.run(doc, doc.read_text(encoding="utf-8"))["findings"]]
    check("Table 1 has no caption" in texts, f"Check still asks an empty caption to be written: {texts}")
    check(texts.count("Image has no caption") == 1, f"only the image with an empty caption is asked for one: {texts}")


def test_word_prints_no_caption_and_keeps_its_numbers():
    from lib import docx_export

    _, _, _, doc = build(MIXED)
    out = doc.with_suffix(".docx")
    docx_export.export(doc, out)
    xml = zipfile.ZipFile(out).read("word/document.xml").decode("utf-8")
    fields = re.findall(r"SEQ (Table|Figure) \\\* ARABIC", xml)
    check(fields == ["Table", "Figure", "Table"], f"Word numbers only the captioned blocks: {fields}")
    paragraphs = [re.sub(r"<[^>]+>", "", part) for part in re.findall(r'<w:p\b(?:(?!</w:p>).)*?<w:pStyle w:val="Caption"/>.*?</w:p>', xml, re.S)]
    check(len(paragraphs) == 3, f"Word has one caption per captioned block: {paragraphs}")
    check(all("none" not in text.lower() for text in paragraphs), f"Word never prints none: {paragraphs}")


TESTS = [
    test_no_caption_is_the_default_and_numbers_stay_consecutive,
    test_studio_shows_no_placeholder_without_a_caption,
    test_empty_caption_still_numbers_and_warns,
    test_an_id_keeps_the_label_and_number_only_when_referenced,
    test_references_to_a_block_without_a_caption_say_why,
    test_every_captioned_kind_takes_none,
    test_old_sample_captions_still_ask_for_a_caption,
    test_check_skips_blocks_without_a_caption,
    test_word_prints_no_caption_and_keeps_its_numbers,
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
