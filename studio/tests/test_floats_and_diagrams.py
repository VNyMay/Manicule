import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(ENGINE))

import build  # noqa: E402
from lib import diagrams  # noqa: E402
from lib.kits import software  # noqa: E402


def figure(ident, text="x"):
    return f'<figure class="fig" id="{ident}"><img src="a.png"><figcaption>{text}</figcaption></figure>'


def order(src, *needles):
    spots = [src.index(needle) for needle in needles]
    return spots == sorted(spots)


def test_text_after_following_figures_rises_and_figures_keep_their_order():
    src = "<p>Before.</p>" + figure("fig-a") + figure("fig-b") + "<p>After both figures.</p><p>Later.</p>"
    lifted, moves = build.lift_text(src, [("fig-a", 300, 2000)])
    assert moves.get("fig-a"), f"nothing moved: {lifted}"
    assert order(lifted, "Before.", "After both figures.", 'id="fig-a"', 'id="fig-b"'), lifted
    assert lifted.count("<figure") == 2 and lifted.count("</figure>") == 2


def test_a_heading_rises_with_its_paragraph_inside_a_flowing_section():
    src = (
        '<section class="sec flow"><h1 id="one">One</h1><p>Intro.</p>'
        + figure("fig-a")
        + '</section>\n<section class="sec flow"><h1 id="two">Two</h1><p>Start of two.</p><p>More.</p></section>'
    )
    lifted, moves = build.lift_text(src, [("fig-a", 300, 2000)])
    assert moves.get("fig-a"), lifted
    assert order(lifted, "Intro.", 'id="two"', "Start of two.", 'id="fig-a"'), lifted
    assert lifted.count("<section") == lifted.count("</section>") == 2, lifted
    replay, _ = build.lift_text(src, [], counts=moves)
    assert replay == lifted, "replaying the remembered moves should give the same document"


def test_a_page_breaking_section_is_never_crossed():
    src = '<section class="sec"><h1>One</h1>' + figure("fig-a") + '</section>\n<section class="sec"><h1>Two</h1><p>Text.</p></section>'
    lifted, moves = build.lift_text(src, [("fig-a", 300, 2000)])
    assert lifted == src and not moves, lifted


def test_a_heading_never_rises_alone():
    src = figure("fig-a") + "<h2>Lonely</h2>" + figure("fig-b")
    lifted, _ = build.lift_text(src, [("fig-a", 300, 2000)])
    assert lifted == src, lifted


def test_essay_wrapping_rules_stop_at_diagram_labels():
    css = (ENGINE / "essay.css").read_text(encoding="utf-8")
    rule = re.search(r"figure svg p, figure svg li \{([^}]*)\}", css)
    assert rule, "the reset for paragraphs inside figures is missing"
    for part in ("margin: 0", "text-indent: 0", "text-wrap: inherit", "hyphens: inherit"):
        assert part in rule.group(1), f"diagram labels need '{part}' so body text rules never wrap them"


def crossings(sources):
    seen = []
    real = subprocess.run

    def spy(*args, **kwargs):
        done = real(*args, **kwargs)
        seen.extend(int(n) for n in re.findall(r'data-cross="(\d+)"', done.stdout.decode("utf-8", "replace")))
        return done

    subprocess.run = spy
    try:
        results = diagrams.draw_mermaid(sources, "Cambria")
    finally:
        subprocess.run = real
    assert all(ok for ok, _ in results), [svg[:120] for ok, svg in results if not ok]
    return seen


class Line:
    def __init__(self, text):
        self.text, self.where = text, ""


class Quiet:
    def error(self, *args):
        raise AssertionError(args)

    warn = error


def test_no_diagram_edge_runs_through_a_box():
    kit = (EXAMPLES / "Kits" / "software" / "software.txt").read_text(encoding="utf-8")
    body = kit.split(":::uml", 1)[1].split("---", 1)[1].split("\n:::", 1)[0].strip("\n").split("\n")
    sources = [
        software.class_source([Line(text) for text in body], Quiet()),
        diagrams.flow_source(
            ["Start -> Pick r -> Iterate map -> Converged?", "Converged? -yes-> Record value -> End", "Converged? -no-> Iterate map"], "LR", Quiet(), ""
        ),
    ]
    found = crossings(sources)
    assert len(found) == len(sources), f"every diagram should report its crossings: {found}"
    assert not any(found), f"an arrow runs through a box in diagram(s) {[i for i, n in enumerate(found) if n]}"


def test_flow_labels_stay_on_one_line_in_the_pdf():
    import pymupdf

    work = Path(tempfile.mkdtemp())
    try:
        essay = work / "flow.txt"
        essay.write_text(
            "title: Flow\ncover: no\ncontents: no\n---\n\n# One\n\n:::flow\ncaption: Steps.\n---\n"
            "Start -> Pick r -> Iterate map -> Converged?\nConverged? -yes-> Record value -> End\nConverged? -no-> Iterate map\n:::\n",
            encoding="utf-8",
        )
        out = work / "flow.pdf"
        subprocess.run([sys.executable, "-I", str(ENGINE / "build.py"), str(essay), str(out)], check=True, capture_output=True, timeout=600)
        with pymupdf.open(out) as doc:
            words = [w for page in doc for w in page.get_text("words")]
        for first, second in (("Pick", "r"), ("Iterate", "map"), ("Record", "value")):
            left = next(w for w in words if w[4] == first)
            right = min((w for w in words if w[4] == second and w[0] > left[0]), key=lambda w: abs(w[1] - left[1]))
            assert abs(left[1] - right[1]) < 2, f"'{first} {second}' wraps inside its box"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def test_diagram_labels_sit_in_the_middle_of_their_boxes():
    import pymupdf

    work = Path(tempfile.mkdtemp())
    try:
        for size in ("10", "11", "14"):
            essay = work / f"middle{size}.txt"
            essay.write_text(
                f"title: Flow\ncover: no\ncontents: no\nfont-size: {size}\n---\n\n# One\n\n:::flow\ndirection: LR\n---\n"
                "Steam engine -> Factories in towns -> Migration to cities\n:::\n\n:::tree\n---\nIndustrial change\n"
                "  A long label that needs more than one line of text to fit in its own box\n:::\n",
                encoding="utf-8",
            )
            out = work / f"middle{size}.pdf"
            subprocess.run([sys.executable, "-I", str(ENGINE / "build.py"), str(essay), str(out)], check=True, capture_output=True, timeout=600)
            seen = 0
            with pymupdf.open(out) as doc:
                for page in doc:
                    boxes = [item["rect"] for item in page.get_drawings() if item.get("fill") and 20 < item["rect"].width < 400 and item["rect"].height > 10]
                    for block in page.get_text("dict")["blocks"]:
                        for line in block.get("lines", []):
                            text = pymupdf.Rect(line["bbox"])
                            home = [box for box in boxes if box.x0 < text.x0 and box.y0 - 1 < text.y0 and box.y1 + 1 > text.y1 and text.x0 < box.x1]
                            if not home:
                                continue
                            box = min(home, key=lambda item: item.width)
                            seen += 1
                            words = "".join(span["text"] for span in line["spans"])
                            assert text.x1 < box.x1, f"'{words}' runs out of its box at {size} pt"
                            assert abs(text.x0 - box.x0 - (box.x1 - text.x1)) < 1.5, f"'{words}' is off centre at {size} pt"
            assert seen >= 6, f"only {seen} labels were found in boxes at {size} pt"
    finally:
        shutil.rmtree(work, ignore_errors=True)


TESTS = [
    test_text_after_following_figures_rises_and_figures_keep_their_order,
    test_a_heading_rises_with_its_paragraph_inside_a_flowing_section,
    test_a_page_breaking_section_is_never_crossed,
    test_a_heading_never_rises_alone,
    test_essay_wrapping_rules_stop_at_diagram_labels,
    test_no_diagram_edge_runs_through_a_box,
    test_flow_labels_stay_on_one_line_in_the_pdf,
    test_diagram_labels_sit_in_the_middle_of_their_boxes,
]


def main():
    failed = 0
    for test in TESTS:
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
