import math
import re

from . import FIGURE_KEYS
from .diagrams2_draw import (
    GREY,
    INK,
    LINK,
    RULE,
    WHITE,
    Ink,
    Svg,
    contrast,
    items_of,
    ramp,
    read,
    show,
    split_head,
)
from .drawing import n, parse_number

PLAIN_KEYS = FIGURE_KEYS
CYCLE_KEYS = FIGURE_KEYS | {"centre", "center"}
LEVEL_KEYS = FIGURE_KEYS | {"shape"}
HUB_KEYS = FIGURE_KEYS | {"centre", "center", "arrows"}
QUAD_KEYS = FIGURE_KEYS | {"x-axis", "y-axis", "x-ends", "y-ends"}
SPECTRUM_KEYS = FIGURE_KEYS | {"left", "right", "middle", "range"}
ARC_KEYS = FIGURE_KEYS | {"peak"}
CHAIN_KEYS = FIGURE_KEYS | {"link"}
TEXT = "#2b2b28"
PEAKS = {"climax", "turning point", "peak", "crisis", "climax point", "high point"}
def entries(rest):
    found = []
    for ln in rest:
        name, detail = split_head(ln.text)
        if name:
            found.append((name, detail, ln))
    return found


def block(ink, title, detail, limit, size=11.0, small=9.8, bold=True):
    rows = ink.wrap(title, limit, size, bold)
    info = ink.wrap(detail, limit, small) if detail else []
    width = max(ink.widest(rows, size, bold), ink.widest(info, small))
    height = len(rows) * size * 1.24 + len(info) * small * 1.24 + (3 if info else 0)
    return rows, info, width, height


def write(svg, ink, x, top, rows, info, size=11.0, small=9.8, anchor="middle", fill=INK, soft=GREY, bold=True):
    y = top
    for row in rows:
        svg.text(x, y + size * 0.9, row, size, anchor, "bold" if bold else None, fill, ink=ink)
        y += size * 1.24
    if info:
        y += 3
    for row in info:
        svg.text(x, y + small * 0.9, row, small, anchor, None, soft, ink=ink)
        y += small * 1.24
    return y


def count_check(doc, line, found, low, high, name, example):
    if len(found) < low:
        doc.report.error(line.where, f"{name} needs at least {low} lines, like '{example}'")
        return False
    if len(found) > high:
        doc.report.error(line.where, f"{name} has {len(found)} lines; use {high} or fewer")
        return False
    return True


def overlap(a, b, margin=0.0):
    return not (a[2] + margin <= b[0] or b[2] + margin <= a[0] or a[3] + margin <= b[1] or b[3] + margin <= a[1])


def edge_point(cx, cy, w, h, dx, dy):
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    reach = min((w / 2) / abs(ux) if abs(ux) > 1e-9 else math.inf, (h / 2) / abs(uy) if abs(uy) > 1e-9 else math.inf)
    return cx - ux * reach, cy - uy * reach


def draw_process(doc, body, line):
    opts, rest = read(doc, body, line, PLAIN_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 2, 8, "process", "Plan: set goals"):
        return
    count = len(found)
    per_row = count if count <= 5 else math.ceil(count / 2)
    point, gap, total = 13.0, 4.0, 600.0
    cell = (total + (per_row - 1) * (point - gap)) / per_row
    titles = []
    for index, (name, _, _) in enumerate(found):
        room = cell - point - (point if index % per_row else 0) - 10
        titles.append(ink.wrap(name, room, 11, True))
    height = max(44.0, max(len(t) for t in titles) * 13.6 + 20)
    svg = Svg()
    top = 0.0
    for start in range(0, count, per_row):
        deepest = top + height
        for index in range(start, min(count, start + per_row)):
            title, (_, detail, _) = titles[index], found[index]
            x = (index - start) * (cell - point + gap)
            notch = point if index else 0.0
            fill = ramp(ink, index, count, 0.88, 0.5)
            shape = [(x, top), (x + cell - point, top), (x + cell, top + height / 2), (x + cell - point, top + height), (x, top + height), (x + notch, top + height / 2)]
            svg.polygon(shape, fill, ink.accent, 0.8)
            svg.lines(x + (notch + cell - point) / 2, top + height / 2, title, 11, 13.6, weight="bold", fill=contrast(fill), ink=ink)
            y = top + height + 12
            for item in items_of(detail):
                for row in ink.wrap(item, cell - notch - 6, 10):
                    svg.text(x + notch + 1, y + 9, row, 10, "start", None, TEXT, ink=ink)
                    y += 12.4
                y += 4
            deepest = max(deepest, y)
        top = deepest + 18
    show(doc, opts, line, svg, PLAIN_KEYS)


def draw_cycle(doc, body, line):
    opts, rest = read(doc, body, line, CYCLE_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 2, 10, "cycle", "Evaporation: water turns to vapour"):
        return
    count = len(found)
    nodes = []
    for name, detail, _ in found:
        rows, info, width, height = block(ink, name, detail, 108)
        nodes.append({"rows": rows, "info": info, "w": max(width + 18, 60), "h": height + 14})
    centre = opts.get("centre") or opts.get("center") or ""
    middle = ink.wrap(centre, 118, 12.5, True) if centre else []
    core = max(ink.widest(middle, 12.5, True) / 2, len(middle) * 8.0) + 12 if middle else 0.0
    angles = [-math.pi / 2 + 2 * math.pi * i / count for i in range(count)]

    def frame(i, r, pad=0.0):
        cx, cy = r * math.cos(angles[i]), r * math.sin(angles[i])
        w, h = nodes[i]["w"] / 2 + pad, nodes[i]["h"] / 2 + pad
        return (cx - w, cy - h, cx + w, cy + h)

    def inside(i, r, t):
        x0, y0, x1, y1 = frame(i, r, 5)
        x, y = r * math.cos(t), r * math.sin(t)
        return x0 <= x <= x1 and y0 <= y <= y1

    def arcs(r):
        found_arcs = []
        for i in range(count):
            j = (i + 1) % count
            start, end = angles[i], angles[j] if j else angles[j] + 2 * math.pi
            while start < end and inside(i, r, start):
                start += 0.004
            while end > start and inside(j, r, end if j else end - 2 * math.pi):
                end -= 0.004
            found_arcs.append((start, end))
        return found_arcs

    radius = 60.0
    while radius < 900:
        clear = all(not overlap(frame(i, radius), frame((i + 1) % count, radius), 14) for i in range(count)) if count > 2 else True
        if count == 2:
            clear = not overlap(frame(0, radius), frame(1, radius), 40)
        hollow = all(math.hypot(*nearest(frame(i, radius))) > core + 10 for i in range(count)) if middle else True
        long_enough = all((end - start) * radius >= 24 for start, end in arcs(radius))
        if clear and hollow and long_enough:
            break
        radius += 4
    svg = Svg()
    for start, end in arcs(radius):
        tip = end - 6.5 / radius
        sx, sy = radius * math.cos(start), radius * math.sin(start)
        ex, ey = radius * math.cos(tip), radius * math.sin(tip)
        large = 1 if tip - start > math.pi else 0
        svg.path(f"M{n(sx)},{n(sy)} A{n(radius)},{n(radius)} 0 {large} 1 {n(ex)},{n(ey)}", stroke=ink.accent, sw=1.4)
        svg.head(radius * math.cos(end), radius * math.sin(end), math.atan2(math.cos(end), -math.sin(end)), ink.accent, 7)
    for i, node in enumerate(nodes):
        x0, y0, x1, y1 = frame(i, radius)
        svg.rect(x0, y0, x1 - x0, y1 - y0, WHITE, ink.accent, 1.0, 2)
        write(svg, ink, (x0 + x1) / 2, y0 + 7, node["rows"], node["info"])
    if middle:
        svg.lines(0, 0, middle, 12.5, 15.5, weight="bold", fill=ink.deep, ink=ink)
    show(doc, opts, line, svg, CYCLE_KEYS)


def nearest(rect):
    x0, y0, x1, y1 = rect
    x = 0.0 if x0 <= 0 <= x1 else (x0 if abs(x0) < abs(x1) else x1)
    y = 0.0 if y0 <= 0 <= y1 else (y0 if abs(y0) < abs(y1) else y1)
    return x, y


def draw_chain(doc, body, line):
    opts, rest = read(doc, body, line, CHAIN_KEYS)
    ink = Ink(doc)
    common = opts.get("link") or ""
    steps, labels, pending = [], [], None
    for ln in rest:
        text = ln.text.strip()
        arrow = re.match(r"^(?:->|=>|→)\s*(.*)$", text)
        if arrow:
            pending = arrow.group(1).strip()
            continue
        if steps:
            labels.append(pending if pending is not None else common)
        pending = None
        steps.append(text)
    if len(steps) < 2:
        doc.report.error(line.where, "chain needs at least two steps, one per line")
        return
    if len(steps) > 16:
        doc.report.error(line.where, f"chain has {len(steps)} steps; use 16 or fewer")
        return
    boxes = []
    for text in steps:
        rows = ink.wrap(text, 116, 11)
        boxes.append({"rows": rows, "w": max(ink.widest(rows, 11) + 20, 64), "h": len(rows) * 13.6 + 16})
    spans = [max(30.0, ink.width(label, 9.5) + 16) if label else 30.0 for label in labels]
    rows_of, current, x = [], [], 0.0
    for index, box_ in enumerate(boxes):
        need = box_["w"] + (spans[index - 1] if current else 0)
        if current and x + need > 600:
            rows_of.append(current)
            current, x = [], 0.0
            need = box_["w"]
        current.append(index)
        x += need
    rows_of.append(current)
    svg = Svg()
    top = 0.0
    for row_index, row in enumerate(rows_of):
        tall = max(boxes[i]["h"] for i in row)
        x = 0.0
        for k, index in enumerate(row):
            if k:
                x += spans[index - 1]
            box_ = boxes[index]
            box_["x"], box_["y"] = x, top + (tall - box_["h"]) / 2
            box_["mid"] = top + tall / 2
            x += box_["w"]
        top += tall + 40
    for index, box_ in enumerate(boxes):
        fill = ink.tint(0.9) if index in (0, len(boxes) - 1) else WHITE
        svg.rect(box_["x"], box_["y"], box_["w"], box_["h"], fill, ink.accent, 0.9, 2)
        svg.lines(box_["x"] + box_["w"] / 2, box_["y"] + box_["h"] / 2, box_["rows"], 11, 13.6, ink=ink)
    for index, label in enumerate(labels):
        a, b = boxes[index], boxes[index + 1]
        if abs(a["mid"] - b["mid"]) < 1:
            x1, x2, y = a["x"] + a["w"], b["x"], a["mid"]
            svg.arrow(x1 + 3, y, x2 - 3, y, ink.accent, 1.2, 6.5)
            if label:
                svg.text((x1 + x2) / 2, y - 5, label, 9.5, "middle", None, GREY, True, ink)
        else:
            sx, sy = a["x"] + a["w"] / 2, a["y"] + a["h"] + 3
            ex, ey = b["x"] + b["w"] / 2, b["y"] - 3
            turn = a["y"] + a["h"] + (b["y"] - a["y"] - a["h"]) / 2
            low = max(box_["y"] + box_["h"] for box_ in boxes if abs(box_["mid"] - a["mid"]) < 1)
            turn = max(turn, low + 12)
            svg.path(f"M{n(sx)},{n(sy)} V{n(turn)} H{n(ex)} V{n(ey - 5)}", stroke=ink.accent, sw=1.2)
            svg.head(ex, ey, math.pi / 2, ink.accent, 6.5)
            if label:
                svg.text(sx - 6, turn - 4, label, 9.5, "end", None, GREY, True, ink)
    show(doc, opts, line, svg, CHAIN_KEYS)


def draw_levels(doc, body, line):
    opts, rest = read(doc, body, line, LEVEL_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 2, 8, "levels", "Self-actualisation: reaching potential"):
        return
    shape = (opts.get("shape") or "pyramid").strip().lower()
    if shape not in {"pyramid", "inverted", "stack"}:
        doc.report.error(line.where, f"shape must be pyramid, inverted or stack, not '{shape}'")
        shape = "pyramid"
    count = len(found)
    notes = any(detail for _, detail, _ in found)
    base = 330.0 if notes else 420.0
    infos = [ink.wrap(detail, 196, 10.2) if detail else [] for _, detail, _ in found]
    bands = [max(40.0, len(info) * 12.7 + 12) for info in infos]
    total = sum(bands)

    def across(y):
        if shape == "stack":
            return base
        share = y / total if shape == "pyramid" else 1 - y / total
        return base * share

    svg = Svg()
    y = 0.0
    column = base / 2 + 28
    for i, ((name, detail, _), height, info) in enumerate(zip(found, bands, infos)):
        top_w, low_w = across(y), across(y + height)
        fill = ramp(ink, i, count, 0.5, 0.9)
        svg.polygon([(-top_w / 2, y), (top_w / 2, y), (low_w / 2, y + height), (-low_w / 2, y + height)], fill, ink.accent, 0.8)
        room = across(y + height * (0.66 if shape == "pyramid" else 0.34)) - 16
        rows = ink.wrap(name, max(room, 20), 11, True)
        fits = room > 24 and ink.widest(rows, 11, True) <= room and len(rows) * 13.6 <= height - 6
        mid = y + height / 2
        if fits:
            centre = y + height * (0.6 if shape == "pyramid" and i == 0 else 0.5)
            svg.lines(0, centre, rows, 11, 13.6, weight="bold", fill=contrast(fill), ink=ink)
        else:
            outside = ink.wrap(name, 150, 11, True)
            left = -(top_w + low_w) / 4 - 10
            svg.lines(left, mid, outside, 11, 13.6, anchor="end", weight="bold", fill=INK, ink=ink)
        if info:
            side = (top_w + low_w) / 4
            svg.line(side + 4, mid, column - 6, mid, RULE, 0.6, "1.5 2")
            svg.lines(column, mid, info, 10.2, 12.7, anchor="start", fill=TEXT, ink=ink)
        y += height
    show(doc, opts, line, svg, LEVEL_KEYS)


def draw_concentric(doc, body, line):
    opts, rest = read(doc, body, line, PLAIN_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 2, 7, "concentric", "Individual"):
        return
    count = len(found)
    centre_rows = ink.wrap(found[0][0], 84, 11, True)
    radius = max(34.0, ink.widest(centre_rows, 11, True) / 2 + 10, len(centre_rows) * 8.5 + 8)
    radii, labels = [radius], [centre_rows]
    for name, _, _ in found[1:]:
        inner = radii[-1]
        step = 30.0
        while True:
            mid = inner + step / 2
            chord = 2 * math.sqrt(max(0.0, (inner + step) ** 2 - mid**2)) - 14
            rows = ink.wrap(name, max(chord, 60), 11, True)
            if ink.widest(rows, 11, True) <= chord and len(rows) * 13.4 + 10 <= step:
                break
            step += 4
            if step > 120:
                break
        radii.append(inner + step)
        labels.append(rows)
    svg = Svg()
    for i in range(count - 1, -1, -1):
        fill = ramp(ink, i, count, 0.5, 0.92)
        svg.circle(0, 0, radii[i], fill, ink.accent, 0.8)
    for i in range(count):
        fill = ramp(ink, i, count, 0.5, 0.92)
        if i == 0:
            svg.lines(0, 0, labels[0], 11, 13.4, weight="bold", fill=contrast(fill), ink=ink)
        else:
            mid = (radii[i - 1] + radii[i]) / 2
            svg.lines(0, -mid, labels[i], 11, 13.4, weight="bold", fill=contrast(fill), ink=ink)
    notes = [(i, ink.wrap(detail, 190, 10.2)) for i, (_, detail, _) in enumerate(found) if detail]
    if notes:
        outer = radii[-1]
        column = outer + 34
        heights = [len(rows) * 12.7 for _, rows in notes]
        total = sum(heights) + 12 * (len(notes) - 1)
        y = -total / 2
        for (i, rows), height in sorted(zip(notes, heights), key=lambda item: -item[0][0]):
            mid_y = y + height / 2
            ring = (radii[i - 1] + radii[i]) / 2 if i else radii[0] * 0.55
            reach = max(-0.95, min(0.95, mid_y / ring))
            px, py = ring * math.cos(math.asin(reach)), ring * reach
            svg.circle(px, py, 1.8, INK, INK, 0.5)
            svg.line(px, py, column - 6, mid_y, INK, 0.6)
            svg.lines(column, mid_y, rows, 10.2, 12.7, anchor="start", fill=TEXT, ink=ink)
            y += height + 12
    show(doc, opts, line, svg, PLAIN_KEYS)


def draw_hub(doc, body, line):
    opts, rest = read(doc, body, line, HUB_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    centre = opts.get("centre") or opts.get("center")
    if not centre and found and not found[0][2].text[:1].isspace() and any(ln.text[:1].isspace() for _, _, ln in found[1:]):
        centre = found[0][0]
        found = found[1:]
    if not centre:
        if len(found) < 3:
            doc.report.error(line.where, "hub needs a centre line, then the spokes indented under it")
            return
        centre, found = found[0][0], found[1:]
    if not count_check(doc, line, found, 2, 12, "hub", "  Customers"):
        return
    mode = (opts.get("arrows") or "none").strip().lower()
    if mode not in {"none", "in", "out", "both", "no"}:
        doc.report.error(line.where, f"arrows must be none, in, out or both, not '{mode}'")
        mode = "none"
    middle = ink.wrap(centre, 96, 12, True)
    core = max(38.0, ink.widest(middle, 12, True) / 2 + 12, len(middle) * 9 + 14)
    count = len(found)
    nodes = []
    for name, detail, _ in found:
        rows, info, width, height = block(ink, name, detail, 118)
        nodes.append({"rows": rows, "info": info, "w": max(width + 18, 56), "h": height + 14})
    angles = [-math.pi / 2 + 2 * math.pi * i / count for i in range(count)]
    widest = max(node["w"] for node in nodes)
    tallest = max(node["h"] for node in nodes)
    rx, ry = core + 40 + widest / 2, core + 30 + tallest / 2

    def frame(i, sx, sy):
        cx, cy = sx * math.cos(angles[i]), sy * math.sin(angles[i])
        return (cx - nodes[i]["w"] / 2, cy - nodes[i]["h"] / 2, cx + nodes[i]["w"] / 2, cy + nodes[i]["h"] / 2)

    for _ in range(300):
        frames = [frame(i, rx, ry) for i in range(count)]
        clash = any(overlap(frames[i], frames[j], 12) for i in range(count) for j in range(i + 1, count))
        near = any(math.hypot(*nearest(f)) < core + 22 for f in frames)
        if not clash and not near:
            break
        rx += 4
        ry += 3
    svg = Svg()
    color = ink.accent
    for i, node in enumerate(nodes):
        x0, y0, x1, y1 = frames[i]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        dist = math.hypot(cx, cy) or 1.0
        sx, sy = cx / dist * (core + 2), cy / dist * (core + 2)
        ex, ey = edge_point(cx, cy, node["w"] + 4, node["h"] + 4, cx, cy)
        if mode == "out":
            svg.arrow(sx, sy, ex, ey, color, 1.1)
        elif mode == "in":
            svg.arrow(ex, ey, sx, sy, color, 1.1)
        elif mode == "both":
            svg.arrow(sx, sy, ex, ey, color, 1.1, both=True)
        else:
            svg.line(sx, sy, ex, ey, color, 1.1)
    svg.circle(0, 0, core, ink.tint(0.86), color, 1.1)
    svg.lines(0, 0, middle, 12, 14.8, weight="bold", fill=ink.deep, ink=ink)
    for i, node in enumerate(nodes):
        x0, y0, x1, y1 = frames[i]
        svg.rect(x0, y0, x1 - x0, y1 - y0, WHITE, color, 0.9, 2)
        write(svg, ink, (x0 + x1) / 2, y0 + 7, node["rows"], node["info"])
    show(doc, opts, line, svg, HUB_KEYS)


def ends_of(value, default):
    parts = [part.strip() for part in re.split(r"\s*[,;|\u060c\u061b]\s*", value or "") if part.strip()]
    return parts if len(parts) == 2 else default


def draw_quadrants(doc, body, line):
    opts, rest = read(doc, body, line, QUAD_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 1, 4, "quadrants", "Do first: Exam revision; Tax return"):
        return
    x_axis, y_axis = opts.get("x-axis") or "", opts.get("y-axis") or ""
    x_ends = ends_of(opts.get("x-ends"), ["Low", "High"])
    y_ends = ends_of(opts.get("y-ends"), ["Low", "High"])
    for key in ("x-ends", "y-ends"):
        value = opts.get(key)
        if value and len(ends_of(value, [])) != 2:
            doc.report.error(line.where, f"{key} needs two words separated by a comma, like 'Low, High'")
    left = 40.0 if y_axis or opts.get("y-ends") else 6.0
    gap = 3.0
    cell = (600 - left - gap) / 2
    cells = []
    for name, detail, _ in found:
        title = ink.wrap(name, cell - 24, 12, True)
        points = [ink.wrap(item, cell - 38, 10.5) for item in items_of(detail)]
        need = 14 + len(title) * 15 + 6 + sum(len(p) * 13 + 3 for p in points) + 10
        cells.append((title, points, need))
    while len(cells) < 4:
        cells.append(([], [], 0))
    heights = [max(118.0, cells[0][2], cells[1][2]), max(118.0, cells[2][2], cells[3][2])]
    svg = Svg()
    for index, (title, points, _) in enumerate(cells):
        row, col = divmod(index, 2)
        x = left + col * (cell + gap)
        y = 0 if row == 0 else heights[0] + gap
        svg.rect(x, y, cell, heights[row], ink.tint(0.88 if (row + col) % 2 == 0 else 0.94), "none", 0)
        cursor = y + 14
        for text_row in title:
            svg.text(x + 12, cursor + 10.5, text_row, 12, "start", "bold", ink.deep, ink=ink)
            cursor += 15
        cursor += 6
        for point in points:
            svg.circle(x + 17, cursor + 6, 1.9, ink.accent, ink.accent, 0.3)
            for text_row in point:
                svg.text(x + 25, cursor + 9.5, text_row, 10.5, "start", None, TEXT, ink=ink)
                cursor += 13
            cursor += 3
    bottom = heights[0] + heights[1] + gap
    if left > 6:
        svg.arrow(22, bottom, 22, -4, INK, 1.0, 6.5)
        svg.add(rotated(ink, 12, bottom - 2, y_ends[0], 10, "start", GREY))
        svg.add(rotated(ink, 12, 2, y_ends[1], 10, "end", GREY))
        if y_axis:
            svg.add(rotated(ink, 12, bottom / 2, y_axis, 11.5, "middle", INK, "bold"))
        svg.grow(0, 0, 0, bottom)
    if x_axis or opts.get("x-ends"):
        svg.arrow(left, bottom + 12, 604, bottom + 12, INK, 1.0, 6.5)
        svg.text(left + 2, bottom + 27, x_ends[0], 10, "start", None, GREY, ink=ink)
        svg.text(598, bottom + 27, x_ends[1], 10, "end", None, GREY, ink=ink)
        if x_axis:
            svg.text(left + (600 - left) / 2, bottom + 28, x_axis, 11.5, "middle", "bold", INK, ink=ink)
    show(doc, opts, line, svg, QUAD_KEYS)


def rotated(ink, x, y, content, size, anchor, fill, weight=None):
    from html import escape

    bold = f' font-weight="{weight}"' if weight else ""
    shift = "" if anchor == "start" else f' text-anchor="{anchor}"'
    return (
        f'<text x="{n(x)}" y="{n(y)}" font-size="{n(size)}" fill="{fill}"{bold}{shift} '
        f'transform="rotate(-90 {n(x)} {n(y)})" dy="{n(size * 0.35)}">{escape(content, quote=False)}</text>'
    )


def draw_spectrum(doc, body, line):
    opts, rest = read(doc, body, line, SPECTRUM_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 1, 16, "continuum", "Libertarian: 20"):
        return
    low, high = 0.0, 100.0
    given = opts.get("range")
    if given:
        bounds = [parse_number(part) for part in re.split(r"\s*(?:,|to|\.\.)\s*", given) if part.strip()]
        if len(bounds) == 2 and None not in bounds and bounds[0] != bounds[1]:
            low, high = bounds
        else:
            doc.report.error(line.where, f"range needs two numbers like '0, 10', not '{given}'")
    values = [parse_number(detail.split()[0]) if detail else None for _, detail, _ in found]
    placed = [v for v in values if v is not None]
    if placed and len(placed) != len(values):
        doc.report.error(line.where, f"give every line a position from {low:g} to {high:g}, or none of them")
        return
    if placed:
        for (name, _, ln), value in zip(found, values):
            if not min(low, high) <= value <= max(low, high):
                doc.report.error(ln.where, f"'{name}' is at {value:g}, outside {low:g} to {high:g}")
                return
        shares = [(v - low) / (high - low) for v in values]
    else:
        count = len(found)
        shares = [(i + 1) / (count + 1) for i in range(count)]
    start, end, base = 20.0, 580.0, 0.0
    svg = Svg()
    svg.arrow(start + 14, base, start - 6, base, INK, 1.2, 7)
    svg.arrow(end - 14, base, end + 6, base, INK, 1.2, 7)
    svg.line(start + 4, base, end - 4, base, INK, 1.2)
    left_end, right_end = opts.get("left") or "", opts.get("right") or ""
    for value, anchor, x in ((left_end, "start", start - 6), (right_end, "end", end + 6)):
        if value:
            svg.lines(x, base + 24, ink.wrap(value, 170, 11, True), 11, 13.6, anchor=anchor, weight="bold", ink=ink)
    if opts.get("middle"):
        svg.line((start + end) / 2, base - 4, (start + end) / 2, base + 4, INK, 1)
        svg.lines((start + end) / 2, base + 24, ink.wrap(opts.get("middle"), 150, 10.5), 10.5, 13, fill=GREY, ink=ink)
    order = sorted(range(len(found)), key=lambda i: shares[i])
    taken, marks = [], []
    for i in order:
        x = start + 8 + shares[i] * (end - start - 16)
        rows = ink.wrap(found[i][0], 130, 10.5, True)
        w = ink.widest(rows, 10.5, True)
        tier = 0
        while any(t == tier and not (x + w / 2 + 6 < a or x - w / 2 - 6 > b) for t, a, b in taken):
            tier += 1
        taken.append((tier, x - w / 2, x + w / 2))
        marks.append((x, rows, tier))
    tiers = max(tier for _, _, tier in marks) + 1
    tall = [max([0.0] + [len(rows) * 13 for _, rows, tier in marks if tier == t]) for t in range(tiers)]
    floors = [base - 12 - sum(tall[:t]) - 8 * t for t in range(tiers)]
    for x, rows, tier in marks:
        if tier:
            svg.line(x, base - 5, x, floors[tier] + 2, RULE, 0.7)
    for x, rows, tier in marks:
        svg.lines(x, floors[tier] - len(rows) * 6.5, rows, 10.5, 13, weight="bold", fill=INK, ink=ink, halo=True)
        svg.circle(x, base, 4.4, ink.accent, WHITE, 1.2)
    show(doc, opts, line, svg, SPECTRUM_KEYS)


def draw_ladder(doc, body, line):
    opts, rest = read(doc, body, line, PLAIN_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 2, 8, "ladder", "Beginner: learns the basics"):
        return
    count = len(found)
    step = min(150.0, 600 / count)
    blocks = [block(ink, name, detail, step - 16) for name, detail, _ in found]
    rise = max(h for _, _, _, h in blocks) + 16
    svg = Svg()
    floor = rise * count
    for i, (rows, info, _, _) in enumerate(blocks):
        x, top = i * step, floor - rise * (i + 1)
        fill = ramp(ink, i, count, 0.9, 0.5)
        svg.rect(x, top, step, floor - top, fill, ink.accent, 0.8)
        write(svg, ink, x + 8, top + 9, rows, info, anchor="start", fill=contrast(fill), soft=contrast(fill) if contrast(fill) == WHITE else GREY)
    show(doc, opts, line, svg, PLAIN_KEYS)


def draw_arc(doc, body, line):
    opts, rest = read(doc, body, line, ARC_KEYS)
    ink = Ink(doc)
    found = entries(rest)
    if not count_check(doc, line, found, 3, 9, "storyarc", "Climax: the trial"):
        return
    count = len(found)
    names = [name.lower() for name, _, _ in found]
    peak = next((i for i, name in enumerate(names) if name in PEAKS), None)
    wanted = opts.get("peak")
    if wanted:
        lowered = wanted.strip().lower()
        if lowered in names:
            peak = names.index(lowered)
        else:
            doc.report.error(line.where, f"peak '{wanted}' is not one of the stages")
    if peak is None:
        peak = (count - 1) // 2
    peak = min(max(peak, 1), count - 2) if count > 2 else 1
    left, right, ground, lift = 70.0, 530.0, 150.0, 116.0
    gap = (right - left) / (count - 1)
    points = []
    for i in range(count):
        if i <= peak:
            y = ground - lift * i / peak
        else:
            y = ground - lift * (1 - 0.72 * (i - peak) / (count - 1 - peak))
        points.append((left + i * gap, y))
    svg = Svg()
    track = f"M{n(0)},{n(ground)} L" + " L".join(f"{n(x)},{n(y)}" for x, y in points) + f" L{n(600)},{n(points[-1][1])}"
    svg.path(track, stroke=ink.accent, sw=1.8)
    width = max(80.0, gap - 10)
    deepest = ground
    for i, ((x, y), (name, detail, _)) in enumerate(zip(points, found)):
        rows = ink.wrap(name, 120, 11, True)
        anchor = "middle" if i == peak else "end" if i < peak else "start"
        lx = x if i == peak else x - 8 if i < peak else x + 8
        svg.lines(lx, y - 10 - (len(rows) - 1) * 6.8, rows, 11, 13.6, anchor=anchor, weight="bold", fill=INK, ink=ink)
        if detail:
            info = ink.wrap(detail, width, 10)
            top = ground + 26
            svg.line(x, y + 6, x, top - 4, RULE, 0.7, "1.5 2.2")
            for k, row in enumerate(info):
                svg.text(x, top + 8 + k * 12.4, row, 10, "middle", None, TEXT, ink=ink)
            deepest = max(deepest, top + 8 + len(info) * 12.4)
        svg.circle(x, y, 4, WHITE, ink.accent, 1.6)
    show(doc, opts, line, svg, ARC_KEYS)


def draw_swimlane(doc, body, line):
    opts, rest = read(doc, body, line, PLAIN_KEYS)
    ink = Ink(doc)
    lanes, steps, links, keys = [], [], [], {}
    previous = asked = None
    for ln in rest:
        text = ln.text.strip()
        arrow = re.match(r"^(.+?)\s+-(?:([^>]*?)-)?>\s+(.+)$", text)
        if arrow:
            links.append((arrow.group(1).strip().lower(), arrow.group(3).strip().lower(), (arrow.group(2) or "").strip(), ln))
            continue
        lane, colon, step = text.partition(":")
        if not colon or not step.strip() or not lane.strip():
            doc.report.error(ln.where, f"cannot read '{text[:50]}' (write 'Customer: Place order')")
            continue
        lane, step = lane.strip(), step.strip()
        label = ""
        tag = re.match(r"^\[([^\]]*)\]\s*(.+)$", step)
        if tag:
            label, step = tag.group(1).strip(), tag.group(2).strip()
        if lane.lower() not in [name.lower() for name in lanes]:
            lanes.append(lane)
        row = [name.lower() for name in lanes].index(lane.lower())
        key = step.lower()
        if key in keys:
            if previous is not None:
                links.append((steps[previous]["text"].lower(), key, label, ln))
            previous = asked if asked is not None else previous
            continue
        keys[key] = len(steps)
        steps.append({"text": step, "lane": row, "label": label, "from": previous})
        previous = len(steps) - 1
        if step.endswith("?"):
            asked = previous
    if len(steps) < 2:
        doc.report.error(line.where, "swimlane needs steps such as 'Customer: Place order'")
        return
    used = {}
    for index, item in enumerate(steps):
        before = steps[item["from"]] if item["from"] is not None else None
        col = 0
        if before is not None:
            col = before["col"] + 1
            if before["lane"] != item["lane"] and (item["lane"], before["col"]) not in used:
                low, high = sorted((before["lane"], item["lane"]))
                if not any((lane, before["col"]) in used for lane in range(low + 1, high)):
                    col = before["col"]
        while (item["lane"], col) in used:
            col += 1
        used[(item["lane"], col)] = index
        item["col"] = col
    cols = max(item["col"] for item in steps) + 1
    label_w = min(96.0, max(ink.width(name, 11, True) for name in lanes) + 18)
    label_w = max(label_w, 60.0)
    cell = max(84.0, min(140.0, (600 - label_w) / cols))
    for item in steps:
        decision = item["text"].endswith("?")
        rows = ink.wrap(item["text"], cell - (40 if decision else 24), 10.5)
        item.update(rows=rows, decision=decision, w=min(cell - 14, max(ink.widest(rows, 10.5) + (34 if decision else 18), 56)), h=len(rows) * 13 + 14)
    lane_h = [max([28.0] + [item["h"] for item in steps if item["lane"] == lane]) + 26 for lane in range(len(lanes))]
    tops = [sum(lane_h[:lane]) for lane in range(len(lanes))]
    total_w = label_w + cell * cols
    svg = Svg()
    for lane, name in enumerate(lanes):
        y = tops[lane]
        svg.rect(0, y, total_w, lane_h[lane], ink.tint(0.95 if lane % 2 == 0 else 0.985), "none", 0)
        svg.rect(0, y, label_w, lane_h[lane], ink.tint(0.86), "none", 0)
        svg.lines(label_w / 2, y + lane_h[lane] / 2, ink.wrap(name, label_w - 12, 11, True), 11, 13.4, weight="bold", fill=ink.deep, ink=ink)
        svg.line(0, y, total_w, y, RULE, 0.7)
    svg.line(0, sum(lane_h), total_w, sum(lane_h), RULE, 0.7)
    for item in steps:
        cx = label_w + (item["col"] + 0.5) * cell
        cy = tops[item["lane"]] + lane_h[item["lane"]] / 2
        item["x"], item["y"] = cx - item["w"] / 2, cy - item["h"] / 2
        item["cx"], item["cy"] = cx, cy
    lookup = {item["text"].lower(): item for item in steps}
    routes = [(steps[item["from"]], item, item["label"], False) for item in steps if item["from"] is not None]
    for source, target, label, ln in links:
        if source not in lookup or target not in lookup:
            missing = source if source not in lookup else target
            doc.report.error(ln.where, f"'{missing}' is not a step in this swimlane")
            continue
        routes.append((lookup[source], lookup[target], label, True))
    for a, b, label, extra in routes:
        swimlane_link(svg, ink, a, b, label, tops, lane_h, extra)
    for item in steps:
        x, y, w, h = item["x"], item["y"], item["w"], item["h"]
        if item["decision"]:
            tip = 11.0
            svg.polygon([(x, y + h / 2), (x + tip, y), (x + w - tip, y), (x + w, y + h / 2), (x + w - tip, y + h), (x + tip, y + h)], WHITE, ink.accent, 0.9)
        else:
            svg.rect(x, y, w, h, WHITE, ink.accent, 0.9, 2)
        svg.lines(item["cx"], item["cy"], item["rows"], 10.5, 13, ink=ink)
    show(doc, opts, line, svg, PLAIN_KEYS)


def swimlane_link(svg, ink, a, b, label, tops, lane_h, extra=False):
    color = LINK
    if a["col"] == b["col"]:
        down = b["cy"] > a["cy"]
        x = a["cx"] + (14 if extra else 0)
        sy = a["y"] + a["h"] if down else a["y"]
        ey = b["y"] if down else b["y"] + b["h"]
        svg.arrow(x, sy, x, ey + (-1 if down else 1), color, 0.9, 6)
        if label:
            svg.text(x + 5, (sy + ey) / 2 + 3, label, 9.5, "start", None, GREY, True, ink)
        return
    if b["col"] > a["col"]:
        sx, sy = a["x"] + a["w"], a["cy"]
        ex, ey = b["x"], b["cy"]
        if abs(sy - ey) < 0.5:
            svg.arrow(sx, sy, ex - 1, ey, color, 0.9, 6)
        else:
            mid = sx + min(18.0, (ex - sx) / 2)
            svg.path(f"M{n(sx)},{n(sy)} H{n(mid)} V{n(ey)} H{n(ex - 5)}", stroke=color)
            svg.head(ex - 1, ey, 0, color, 6)
        if label:
            svg.text(sx + 4, sy - 4, label, 9.5, "start", None, GREY, True, ink)
        return
    if b["lane"] <= a["lane"]:
        floor = tops[a["lane"]] + lane_h[a["lane"]] - 7
        sx, sy = a["cx"] + min(a["w"] / 2 - 8, 22), a["y"] + a["h"]
        ex, ey = b["cx"] + min(b["w"] / 2 - 8, 22), b["y"] + b["h"]
        svg.path(f"M{n(sx)},{n(sy)} V{n(floor)} H{n(ex)} V{n(ey + 5)}", stroke=color, dash="3 2")
        svg.head(ex, ey + 1, -math.pi / 2, color, 6)
        if label:
            svg.text((sx + ex) / 2, floor - 3, label, 9.5, "middle", None, GREY, True, ink)
        return
    ceiling = tops[a["lane"]] + 7
    sx, sy = a["cx"] + min(a["w"] / 2 - 8, 22), a["y"]
    ex, ey = b["cx"] + min(b["w"] / 2 - 8, 22), b["y"]
    svg.path(f"M{n(sx)},{n(sy)} V{n(ceiling)} H{n(ex)} V{n(ey - 5)}", stroke=color, dash="3 2")
    svg.head(ex, ey - 1, math.pi / 2, color, 6)
    if label:
        svg.text((sx + ex) / 2, ceiling + 10, label, 9.5, "middle", None, GREY, True, ink)
