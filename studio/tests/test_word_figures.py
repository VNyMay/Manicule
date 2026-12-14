import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent.parent / "engine"
sys.path.insert(0, str(ENGINE))

from lib import docx_export  # noqa: E402

DOC = """title: Figures in Word
cover: no
contents: no
---

# Figures

Some text before the figures.

:::chart
type: function
f: sin(x) | sin x ; cos(x) | cos x
domain: -2pi..2pi
caption: A plotted function with two series.
:::

:::flow
direction: LR
caption: A tiny algorithm, drawn from plain lines.
---
Start -> Pick r -> Iterate map -> End
:::

:::timeline
title: History
caption: Key dates.
---
1976: May publishes his survey
1982: Experiments confirm the scaling
:::

:::swot
caption: A SWOT grid.
---
Strengths:
- Simple model
Weaknesses:
- Limited realism
:::
"""


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    import pymupdf

    exporter = next(value for value in vars(docx_export).values() if isinstance(value, type) and hasattr(value, "cut_bottom"))
    original = exporter.cut_bottom
    seen = []

    def watch(self, page, rect, cut):
        bottom = original(self, page, rect, cut)
        if cut:
            words = cut[1] if isinstance(cut, list) and len(cut) > 1 else cut if isinstance(cut, str) else cut[0]
            kept = page.get_text("text", clip=pymupdf.Rect(rect.x0, rect.y0, rect.x1, bottom))
            seen.append((words, bottom < rect.y1, " ".join(kept.split())))
        return bottom

    exporter.cut_bottom = watch
    folder = Path(tempfile.mkdtemp(prefix="manicule-word-figures-"))
    for style in ("", "numbers: latex\n"):
        seen.clear()
        source = folder / "Figures.txt"
        source.write_text(DOC.replace("contents: no\n", f"contents: no\n{style}"), encoding="utf-8")
        docx_export.export(source, folder / "Figures.docx")
        check(len(seen) >= 4, f"only {len(seen)} figures were drawn as pictures")
        for words, cut, kept in seen:
            check(cut and words not in kept, f"the Word picture for '{words}' still holds its caption ({style.strip() or 'default'})")
    print("ok: figure pictures stop above their captions in both numbering styles")


if __name__ == "__main__":
    main()
