import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DEMO = HERE / "demo" / "Demo Essay"
ESSAY = "Industrial Revolution Essay.txt"
sys.path.insert(0, str(ROOT / "engine"))

import pymupdf  # noqa: E402
import slides  # noqa: E402

PAGE = (960.0, 540.0)
JARGON = ("THESIS", "RESEARCH QUESTION", "CLAIM", "COUNTERPOINT", "SECTION", "SOURCES", "INTRODUCTION", "CONCLUSION")
FILLER = ("Visual from the document.", "Data from the board.")
BOARD = {
    "version": 1,
    "nodes": [
        {"id": "t", "kind": "thesis", "text": "Steam made the big industrial city possible, not certain", "x": 0, "y": 0},
        {"id": "c1", "kind": "claim", "text": "Water power kept early industry small and scattered", "x": 0, "y": 100, "parent": "t"},
        {"id": "c2", "kind": "claim", "text": "Steam let factories move to the towns", "x": 0, "y": 200, "parent": "t"},
        {"id": "q2", "kind": "quote", "text": "The city followed the engine.", "ref": "ashton1948", "x": 40, "y": 220, "parent": "c2"},
        {"id": "c3", "kind": "counter", "text": "Wages and markets mattered as much as the engine", "x": 0, "y": 300, "parent": "t"},
        {"id": "d3", "kind": "data", "text": "Mill hands in the town", "rows": [["1801", "75"], ["1851", "303"]], "unit": "thousand", "x": 0, "y": 360, "parent": "c3"},
    ],
}
MARKED = """title: [Iron Roads]{size=14}
author: Ada Lane
subject: [History]{font=Cambria}
question: [How far did **steam** shape the [city](https://example.org)?]{font=Cambria size=13}
---
# [Introduction]{font=Cambria}

Railways changed where people lived [@hale2019]. This opening paragraph has enough words to become a statement on the slide.

# [Water and *wool*]{font=Cambria size=13} {#water}

Mills stood by rivers before steam arrived, as @hale2019 shows. The rivers decided where work could happen for a long time.^[A note about rivers.]

# Conclusion

Steam mattered, but it was not the only cause of the growth of cities in this period.

# References {nonumber}

:::bibliography
:::

:::sources
@hale2019
type: book
author: Hale, Arthur
year: 2019
title: Iron Roads
publisher: Halden Press
:::
"""
LONG = " ".join(["Remarkably"] * 3)
STRESS = (
    f"""title: An Extremely Long Essay Title About the Many Causes, Consequences and Contested Interpretations of Urban Growth in Britain
subject: History
question: How far did a long list of overlapping economic, social, technological and political changes shape the growth of cities?
---
# Introduction

Short.

# The value $x^2 + y^2$ in a heading that keeps going and going far beyond anything a slide headline should reasonably try to hold on one line or even three

{LONG} long paragraph text that runs on and on with many clauses, qualifications, asides and further observations about the subject, which makes it far longer than a bullet should ever be on a slide; it continues still further. Another sentence follows here with enough words to count as a bullet point candidate in the deck. A third sentence closes the paragraph with yet more words to read.

> This is a very long block quotation that a historian might have written about the subject, going on at considerable length about railways, canals, factories, markets, wages, energy, coal, iron, cotton, labour, migration and the countless other forces that together made the modern city what it became over the century [@a1].

| Year | Value |
|---|---|
| 1801 | 1 |
| 1851 | 2 |

# Supercalifragilisticexpialidociousnessandsomemoreletterswithoutanyspaces

Words without spaces should still wrap safely inside the slide without spilling past the edge of the page at all.

# Conclusion

The conclusion sentence is long enough to be chosen as the statement for the closing slide of the deck.

# References

:::bibliography
all: yes
:::

:::sources
"""
    + "\n".join(
        f"@a{n}\ntype: book\nauthor: Author{n}, Alexandra\ntitle: A Considerably Long Book Title Number {n} About Industrial Cities and Their Growth\nyear: 19{n:02d}\npublisher: Press\n"
        for n in range(1, 16)
    )
    + ":::\n"
)


def page_sizes(pdf):
    with pymupdf.open(pdf) as doc:
        return [(round(page.rect.width, 1), round(page.rect.height, 1)) for page in doc], [" ".join(page.get_text().split()) for page in doc]


def squash(text):
    return "".join(text.split())


def deck(folder, theme="midnight", density="balanced", name=ESSAY):
    return slides.build_slides(folder / name, folder / "out" / f"deck-{theme}-{density}.pdf", theme, density)


def photo_seams(pdf):
    seams = []
    with pymupdf.open(pdf) as doc:
        for number, page in enumerate(doc, 1):
            width, height = page.rect.width, page.rect.height
            boxes = [pymupdf.Rect(info["bbox"]) for info in page.get_image_info()]
            edges = {round(box.x0, 1) for box in boxes if abs(box.x1 - width) < 1 and box.y0 < 1 and abs(box.y1 - height) < 1 and width / 3 < box.x0 < width - 1}
            for edge in sorted(edges):
                pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=pymupdf.Rect(edge - 4, height - 160, edge + 4, height))
                rows = [(pix.pixel(0, y), pix.pixel(pix.width - 1, y)) for y in range(pix.height)]
                seams.append((number, max(abs(a - b) for left, right in rows for a, b in zip(left, right))))
    return seams


def check_deck(done, failures, label, slides_expected=None):
    sizes, texts = page_sizes(done["path"])
    if slides_expected is not None and done["slides"] != slides_expected:
        failures.append(f"{label}: {done['slides']} slides, expected {slides_expected}")
    if len(sizes) != done["slides"]:
        failures.append(f"{label}: PDF has {len(sizes)} pages but {done['slides']} slides were planned")
    wrong = [size for size in sizes if size != PAGE]
    if wrong:
        failures.append(f"{label}: page size {wrong[0]} is not 13.333 x 7.5 in")
    if done["overflow"] is None:
        failures.append(f"{label}: the overflow check did not run in Chrome")
    elif done["overflow"]:
        failures.append(f"{label}: text overflows: {done['overflow'][:3]}")
    if any(chr(0x2014) in text for text in texts):
        failures.append(f"{label}: an em dash appears on a slide")
    for text in texts:
        for word in JARGON:
            if re.search(rf"\b{word}\b", text):
                failures.append(f"{label}: the label '{word}' appears on a slide")
    with pymupdf.open(done["path"]) as doc:
        outline = [entry[1] for entry in doc.get_toc()]
        for number, page in enumerate(doc, 1):
            lines = [line.strip() for line in page.get_text().splitlines() if line.strip()]
            doubled = [line for before, line in zip(lines, lines[1:]) if line == before]
            if doubled or lines.count(f"{number} / {len(doc)}") > 1:
                failures.append(f"{label}: slide {number} prints text twice: {doubled or lines[-2:]}")
    for number, step in photo_seams(done["path"]):
        if step > 6:
            failures.append(f"{label}: slide {number} shows a seam where the photo fades into the slide (step {step})")
    for word in ("Thesis", "Research question"):
        if word in outline:
            failures.append(f"{label}: the bookmark '{word}' names a slide by its role")
    return texts


def main():
    failures = []
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / "Demo Essay"
        shutil.copytree(DEMO, folder)

        done = deck(folder)
        texts = check_deck(done, failures, "demo", 10)
        if not photo_seams(done["path"]):
            failures.append("demo: the photo slide no longer fades into the slide")
        notes = done["notes"].read_text(encoding="utf-8")
        if notes.count("\nSlide ") + notes.startswith("Slide ") != done["slides"]:
            failures.append("demo: speaker notes do not have one block per slide")
        first = notes.split("\n\n")[0].splitlines()
        if sum("Steam Power and the Growth of British Industrial Cities" in line for line in first) != 1:
            failures.append(f"demo: the first notes block repeats the title: {first}")
        for filler in FILLER:
            if filler in notes:
                failures.append(f"demo: the notes carry the filler line '{filler}'")
        clipped = [text for text in texts if chr(0x2026) in text]
        if clipped:
            failures.append(f"demo: a slide ends text with an ellipsis: {clipped[0][:120]}")
        dangling = [text for text in texts if re.search(r"rate of growth was\b(?! \S)", text)]
        if dangling:
            failures.append("demo: a bullet ends where a display equation was cut away")
        if "Steam Power and the Growth of British Industrial Cities" not in texts[0]:
            failures.append("demo: the title slide does not show the essay title")
        if "References" not in texts[-1] or "Allen, R. C. (2009)" not in texts[-1]:
            failures.append("demo: the last slide is not the sources slide in the essay's citation style")
        if not any("Population of England and Wales" in text for text in texts):
            failures.append("demo: the chart caption is missing from the deck")
        plain_outline = done["outline"]
        print(f"demo: {done['slides']} slides, {', '.join(plain_outline)}")

        for theme in slides.THEMES:
            for density in slides.DENSITIES:
                built = deck(folder, theme, density)
                check_deck(built, failures, f"{theme}/{density}", 10)
        print(f"themes and densities: {len(slides.THEMES) * len(slides.DENSITIES)} decks built")

        (folder / f"{Path(ESSAY).stem}.board.json").write_text(json.dumps(BOARD), encoding="utf-8")
        boarded = deck(folder, "paper")
        board_texts = check_deck(boarded, failures, "board", 10)
        outline = boarded["outline"]
        for node in BOARD["nodes"]:
            if node["kind"] in {"claim", "counter"} and node["text"] not in outline:
                failures.append(f"board: the claim '{node['text']}' is not a slide headline")
        if outline == plain_outline:
            failures.append("board: the board file did not change the headlines")
        if not any("The city followed the engine." in text and "Thomas S. Ashton" in text for text in board_texts):
            failures.append("board: the attached quote and its source are not on the claim slide")
        if not any("Mill hands in the town" in text and "303" in text and "1851" in text for text in board_texts):
            failures.append("board: a data card should become a small table on its claim's slide")
        if not any("Wages and markets mattered as much as the engine" in text for text in board_texts):
            failures.append("board: the counter node did not become a slide headline")

        marked = Path(temp) / "Marked"
        marked.mkdir()
        (marked / "Marked.txt").write_text(MARKED, encoding="utf-8")
        compiler, title, planned = slides.plan_deck(marked / "Marked.txt", "balanced")
        thesis = next((slide for slide in planned if slide["kind"] == "thesis"), {})
        if "<strong>steam</strong>" not in thesis.get("text", "") or "font-size" in thesis.get("text", ""):
            failures.append(f"markup: the research question should keep bold and drop the size: {thesis.get('text')!r}")
        built = deck(marked, "paper", "balanced", "Marked.txt")
        marked_texts = check_deck(built, failures, "markup")
        joined = " ".join(marked_texts + list(built["outline"]) + [built["notes"].read_text(encoding="utf-8")])
        for leak in ("]{", "{size", "{font", "**", "](", "@hale", "^["):
            if leak in joined:
                failures.append(f"markup: '{leak}' leaks onto the slides or notes")
        for wanted in ("How far did steam shape the city?", "Water and wool", "Iron Roads"):
            if wanted not in joined.replace("\n", " "):
                failures.append(f"markup: '{wanted}' should read as clean text")
        with pymupdf.open(built["path"]) as doc:
            if doc.metadata.get("author") != "Ada Lane":
                failures.append(f"markup: the PDF author should be the document author, not {doc.metadata.get('author')!r}")

        stress = Path(temp) / "Stress"
        stress.mkdir()
        (stress / "Stress.txt").write_text(STRESS, encoding="utf-8")
        for density in slides.DENSITIES:
            hard = deck(stress, "midnight", density, "Stress.txt")
            stress_texts = check_deck(hard, failures, f"stress/{density}")
        if sum(bool(re.search(r"References \([12]/2\)", text)) for text in stress_texts) != 2:
            failures.append("stress: fifteen sources were not split over two slides")
        heading = next((text for text in stress_texts if "The value" in text), "")
        if "x^2" in heading or "x2x" in squash(heading) or "y2" not in squash(heading):
            failures.append(f"stress: a clipped headline lost or garbled its maths: {heading[:120]!r}")
        print(f"stress: {hard['slides']} slides, overflow {hard['overflow']}")

    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print("OK: decks build in every theme and density, pages are 16:9, nothing overflows")


if __name__ == "__main__":
    main()
