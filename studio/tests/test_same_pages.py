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


def main():
    failed = 0
    for name, test in [(name, value) for name, value in globals().items() if name.startswith("test_")]:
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
