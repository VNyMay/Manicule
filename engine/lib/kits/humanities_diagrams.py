from . import FIGURE_KEYS
from .drawing import accent_of, groups
from .humanities_charts import figure
from .humanities_svg import FS, HAIR, INK, MUTE, arrow, circle, deep, line, lines_of, options, rect, svg, text, wrap

W = 520.0
LEFT_WORDS = ("cause", "long", "short", "trigger", "immediate", "background", "spark", "root")
RIGHT_WORDS = ("consequence", "effect", "result", "impact", "outcome", "aftermath")


def side_of(name):
    low = name.lower()
    if any(word in low for word in RIGHT_WORDS):
        return "right"
    if any(word in low for word in LEFT_WORDS):
        return "left"
    return None


def box_height(items, width, size):
    lines_ = sum(len(wrap(item, width - 22, size)) for item in items)
    return 26 + lines_ * size * 1.3 + max(len(items) - 1, 0) * 3 + 6


def draw_group(parts, x, y, width, name, items, size, accent):
    height = box_height(items, width, size)
    parts.append(rect(x, y, width, height, "#ffffff", HAIR, 0.9))
    parts.append(line(x, y, x + width, y, deep(accent), 1.6))
    parts.append(text(x + 9, y + 16, name, size, weight="bold", fill=deep(accent)))
    cursor = y + 32
    for item in items:
        rows = wrap(item, width - 22, size)
        parts.append(circle(x + 11, cursor - size * 0.32, 1.7, INK))
        parts.append(lines_of(x + 18, cursor, rows, size, size * 1.3))
        cursor += len(rows) * size * 1.3 + 3
    return height


def causechain(doc, body, line_):
    keys = FIGURE_KEYS | {"event"}
    opts, rest = options(doc, body, line_, keys)
    event = (opts.get("event") or "").strip()
    if not event:
        doc.report.error(line_.where, "causechain needs 'event: ...', the event in the middle")
        return
    left, right = [], []
    for entry in groups(rest, doc.report):
        side = side_of(entry["name"])
        if side is None:
            doc.report.error(entry["ln"].where, f"'{entry['name']}' should say whether it is a cause or a consequence, like 'Long-term causes' or 'Consequences'")
            continue
        (left if side == "left" else right).append(entry)
    if not left and not right:
        doc.report.error(line_.where, "causechain needs lines like 'Long-term causes: debt; bad harvests'")
        return
    accent = accent_of(doc)
    size = FS - 1
    column, middle, gap = 168.0, 120.0, 32.0
    x_left, x_mid = 0.0, column + gap
    x_right = x_mid + middle + gap
    heights_left = [box_height(e["items"], column, size) for e in left]
    heights_right = [box_height(e["items"], column, size) for e in right]
    stack = lambda hs: sum(hs) + max(len(hs) - 1, 0) * 12
    rows_ = wrap(event, middle - 20, FS, True)
    event_h = 24 + len(rows_) * FS * 1.3
    total = max(stack(heights_left), stack(heights_right), event_h) + 4
    parts = []
    ey = (total - event_h) / 2
    parts.append(rect(x_mid, ey, middle, event_h, "#ffffff", accent, 1.6))
    parts.append(lines_of(x_mid + middle / 2, ey + 16 + FS * 0.35 + 2, rows_, FS, FS * 1.3, anchor="middle", weight="bold"))
    cy = total / 2

    def column_of(entries, heights, x, into):
        y = (total - stack(heights)) / 2
        for entry, height in zip(entries, heights):
            draw_group(parts, x, y, column, entry["name"], entry["items"], size, accent)
            mid = y + height / 2
            if into:
                parts.append(arrow(x + column + 4, mid, x_mid - 3, cy + (mid - cy) * 0.18, MUTE, 1.1, 6))
            else:
                parts.append(arrow(x_mid + middle + 3, cy + (mid - cy) * 0.18, x - 4, mid, MUTE, 1.1, 6))
            y += height + 12

    column_of(left, heights_left, x_left, True)
    column_of(right, heights_right, x_right, False)
    figure(doc, opts, line_, svg(W, total + 2, parts, "Causes and consequences"), keys, "100%")

