import re

from ..tables import split_row
from .svgcs import INK, Bad, esc, fit, rect, svg, text, tint
from .techbase import keys

CONFUSION_KEYS = keys("labels", "percent", "metrics")
METRICS_KEYS = keys("lower", "best")
LOWER = re.compile(r"loss|error|rmse|mse|mae|mape|time|latency|seconds|ms\b|size|memory|params|perplexity|wer|cer|fpr|fnr", re.I)
NUMBER = re.compile(r"^\s*[-+−]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*%?\s*$")


def cells_of(job):
    rows = []
    for ln in job.lines:
        raw = ln.text.strip()
        cells = split_row(raw) if "|" in raw else [c for c in re.split(r"\s*,\s*|\s+", raw) if c]
        if cells and all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        rows.append(cells)
    return rows


def as_number(cell):
    if not NUMBER.match(cell or ""):
        return None
    return float(cell.replace("−", "-").replace("%", "").strip())


def build_confusion(job, args):
    rows = cells_of(job)
    if not rows:
        raise Bad("confusion needs rows of counts, like 50 3 / 4 45", job.where)
    labels = [l.strip() for l in re.split(r"\s*,\s*", job.get("labels") or "") if l.strip()]
    if any(as_number(c) is None for c in rows[0]):
        head = [c for c in rows[0] if c.strip()]
        rows = rows[1:]
        if len(head) == len(rows) + 1:
            head = head[1:]
        labels = labels or head
    row_labels = []
    numbers = []
    for cells in rows:
        if cells and as_number(cells[0]) is None:
            row_labels.append(cells[0])
            cells = cells[1:]
        values = [as_number(c) for c in cells]
        if any(v is None for v in values):
            raise Bad(f"cannot read the counts '{' '.join(cells)[:40]}'", job.where)
        numbers.append(values)
    size = len(numbers)
    if size < 2 or any(len(r) != size for r in numbers):
        raise Bad("a confusion matrix must be square, with one row and one column per class", job.where)
    if size > 10:
        raise Bad("a confusion matrix shows up to 10 classes", job.where)
    labels = labels or row_labels or [f"Class {i + 1}" for i in range(size)]
    if len(labels) != size:
        raise Bad(f"labels lists {len(labels)} names but the matrix has {size} classes", job.where)
    percent = job.flag("percent")
    cell = 62 if size <= 4 else 50 if size <= 6 else 40
    longest = max(len(l) for l in labels)
    left = 44 + min(longest, 16) * 7.4 + 10
    top = 46 + (min(longest, 16) * 6.6 if size > 4 and longest > 6 else 18)
    parts = [text(left + size * cell / 2, 14, "Predicted", 13.5, italic=True)]
    cx, cy = 16, top + size * cell / 2
    parts.append(f'<text x="{cx}" y="{cy:.1f}" font-size="13.5" font-style="italic" text-anchor="middle" dominant-baseline="central" transform="rotate(-90 {cx} {cy:.1f})" fill="{INK}">Actual</text>')
    for k, label in enumerate(labels):
        x = left + k * cell + cell / 2
        if size > 4 and longest > 6:
            parts.append(f'<text x="{x:.1f}" y="{top - 8:.1f}" font-size="12" text-anchor="start" dominant-baseline="central" transform="rotate(-50 {x:.1f} {top - 8:.1f})" fill="{INK}">{esc(label)}</text>')
        else:
            parts.append(text(x, top - 12, label, fit(label, cell - 2, 12.5)))
        parts.append(text(left - 10, top + k * cell + cell / 2, label, 12.5, "end"))
    for r, row in enumerate(numbers):
        total = sum(row) or 1
        for c, value in enumerate(row):
            share = value / total
            fill = tint(job.accent, 0.06 + 0.86 * share)
            dark = share > 0.5
            x, y = left + c * cell, top + r * cell
            parts.append(rect(x, y, cell, cell, fill, "#ffffff", 1.2))
            shown = f"{value:g}"
            colour = "#ffffff" if dark else INK
            parts.append(text(x + cell / 2, y + cell / 2 - (6 if percent else 0), shown, fit(shown, cell - 6, 15 if size <= 6 else 12.5), fill=colour, weight=700 if r == c else None))
            if percent:
                parts.append(text(x + cell / 2, y + cell / 2 + 10, f"{share * 100:.0f}%", 10.5, fill=colour))
    parts.append(rect(left, top, size * cell, size * cell, "none", INK, 1))
    width = left + size * cell + 16
    height = top + size * cell + 12
    after = ""
    if job.flag("metrics", default=True):
        after = metrics_table(numbers, labels)
    job.figure(svg(width, height, parts), width, after)


def metrics_table(numbers, labels):
    size = len(numbers)
    total = sum(sum(r) for r in numbers)
    correct = sum(numbers[i][i] for i in range(size))
    body = []
    scores = []
    for k, label in enumerate(labels):
        tp = numbers[k][k]
        predicted = sum(numbers[r][k] for r in range(size))
        actual = sum(numbers[k])
        precision = tp / predicted if predicted else 0.0
        recall = tp / actual if actual else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        scores.append((precision, recall, f1))
        body.append(f'<tr><td>{esc(label)}</td><td class="r">{precision:.2f}</td><td class="r">{recall:.2f}</td><td class="r">{f1:.2f}</td><td class="r">{actual:g}</td></tr>')
    macro = [sum(s[i] for s in scores) / size for i in range(3)]
    body.append(f'<tr class="total"><td>Macro average</td><td class="r">{macro[0]:.2f}</td><td class="r">{macro[1]:.2f}</td><td class="r">{macro[2]:.2f}</td><td class="r">{total:g}</td></tr>')
    accuracy = correct / total if total else 0.0
    return (
        '<table class="data table-classic tconf"><thead><tr><th>Class</th><th class="r">Precision</th><th class="r">Recall</th><th class="r">F1</th><th class="r">Support</th></tr></thead>'
        f'<tbody>{"".join(body)}</tbody></table><div class="src">Accuracy {accuracy:.2f} ({correct:g} of {total:g} correct)</div>'
    )


def build_metrics(job, args):
    rows = [r for r in cells_of_pipes(job)]
    if len(rows) < 2:
        raise Bad("metrics needs a header row and one row per model, like Model | Accuracy | F1", job.where)
    head, body = rows[0], rows[1:]
    size = max(len(r) for r in rows)
    head = head + [""] * (size - len(head))
    body = [r + [""] * (size - len(r)) for r in body]
    lower = {w.strip().lower() for w in re.split(r"\s*,\s*", job.get("lower") or "") if w.strip()}
    directions = [w.strip().lower() for w in re.split(r"\s*,\s*", job.get("best") or "") if w.strip()]
    numeric = [c for c in range(1, size) if all(as_number(r[c]) is not None for r in body if r[c].strip()) and any(r[c].strip() for r in body)]
    if directions and len(directions) != len(numeric):
        raise Bad(f"best lists {len(directions)} directions but there are {len(numeric)} number columns", job.where)
    best, falling = {}, set()
    for index, column in enumerate(numeric):
        if directions:
            if directions[index] not in {"max", "min", "high", "low", "higher", "lower", "none"}:
                raise Bad("best takes max or min for each number column", job.where)
            way = directions[index]
        else:
            way = "min" if head[column].strip().lower() in lower or LOWER.search(head[column]) else "max"
        if way == "none":
            continue
        values = [as_number(r[column]) for r in body if r[column].strip()]
        if not values:
            continue
        if way in {"min", "low", "lower"}:
            falling.add(column)
        best[column] = min(values) if column in falling else max(values)
    table_rows = []
    for row in body:
        cells = []
        for column, cell in enumerate(row):
            value = as_number(cell)
            if column in best and value is not None and value == best[column]:
                cells.append((f"<b>{job.inline(cell)}</b>", "r tbest"))
            elif column in numeric:
                cells.append((job.inline(cell), "r"))
            else:
                cells.append(job.inline(cell))
        table_rows.append(cells)
    heads = [(job.inline(h), "r" if c in numeric else "") for c, h in enumerate(head)]
    heads = [(f"{h} \u2193" if c in falling else h, cls) for c, (h, cls) in enumerate(heads)]
    note = "Best value in each column in bold" + ("; ↓ lower is better" if falling else "")
    job.table(heads, table_rows, cls="tmetrics", note=note, wide=size > 3)


def cells_of_pipes(job):
    rows = []
    for ln in job.lines:
        cells = split_row(ln.text) if "|" in ln.text else [c.strip() for c in ln.text.replace("\u060c", ",").split(",")]
        if cells and all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        rows.append(cells)
    return rows
