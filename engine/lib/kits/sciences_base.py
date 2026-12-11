import math
import re

from ..util import Options
from .svgtools import Canvas, accent_of, begin, clean, number, shown

TABLE_PASS = {"caption", "id", "source", "width", "place", "wrap", "size", "style"}


def start(doc, body, line, keys):
    return begin(doc, body, line, keys)


def finish(doc, opts, line, canvas, keys, cap=86.0, full=480.0):
    width = f"{min(cap, cap * canvas.width / full):.1f}%"
    doc.emit_figure(opts, line, canvas.svg(), "draw", width)
    opts.finish(keys)


def new_canvas(doc, width, height):
    return Canvas(width, height, accent_of(doc))


def words(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def choice(doc, opts, key, allowed, default, line):
    value = (opts.get(key) or "").strip().lower()
    if not value:
        return default
    for item in allowed:
        if value == item or value.startswith(item):
            return item
    doc.report.error(
        line.where, f"{key} must be one of: {', '.join(allowed)} (not '{value}')"
    )
    return default


def quantity(text):
    if text is None:
        return None, ""
    value = number(text)
    if value is None:
        return None, ""
    rest = re.sub(r"^\s*[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*", "", clean(text))
    return value, rest.strip()


def table_out(doc, opts, line, rows, keys, align=None, note=None, extra=None):
    from ..parse import Line

    pairs = [[k, v] for k, v in opts.pairs if k in TABLE_PASS]
    if align:
        pairs.append(["align", align])
    if note:
        pairs.append(["note", note])
    pairs += extra or []
    opts.finish(keys)
    cells = [
        "| " + " | ".join(cell.replace("|", "/") for cell in row) + " |" for row in rows
    ]
    cells.insert(1, "|" + "---|" * len(rows[0]))
    body = [Line(line.file, line.no, text) for text in cells]
    doc.table(Options(pairs, doc.report, line.where), body, line)


def sig(value, figures=3):
    if value == 0 or not math.isfinite(value):
        return "0"
    places = max(0, figures - 1 - int(math.floor(math.log10(abs(value)))))
    return shown(round(value, places), places)
