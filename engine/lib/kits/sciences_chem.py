import json
import math
import re

from . import FIGURE_KEYS
from .sciences_base import (
    choice,
    finish,
    new_canvas,
    quantity,
    sig,
    start,
    table_out,
    words,
)
from .sciences_data import (
    CONFIG_LIMIT,
    ELEMENTS,
    LETTERS,
    ORDER,
    block_of,
    config_text,
    configuration,
    find_element,
    kind_of,
    shells,
)
from .svgtools import (
    GREY,
    INK,
    WHITE,
    Plane,
    clean,
    fmt,
    mix,
    nice_ticks,
    number,
    numbers,
    shown,
    split_items,
    text_width,
)

CELL_W, CELL_H = 40.0, 46.0
TABLE_KEYS = FIGURE_KEYS | {"show", "shade", "highlight", "decimals", "key"}
SHOW_WORDS = {"number", "symbol", "name", "mass", "en", "electronegativity", "config"}


def element_place(element):
    z = element["z"]
    if 57 <= z <= 71:
        return z - 57 + 2, 7.4
    if 89 <= z <= 103:
        return z - 89 + 2, 8.4
    return element["group"] - 1, element["period"] - 1


def mass_text(element, decimals):
    mass = element["mass"]
    if decimals is None or mass.startswith("["):
        return mass
    return f"{float(mass):.{decimals}f}"


def show_set(doc, opts, line, default):
    given = opts.get("show")
    if not given:
        return set(default)
    found = set()
    for word in words(given):
        word = "en" if word == "electronegativity" else word
        if word in SHOW_WORDS:
            found.add(word)
        elif word not in {"and"}:
            doc.report.error(
                line.where,
                f"show can list: number, symbol, name, mass, en (not '{word}')",
            )
    return found or set(default)


def pick_elements(doc, text, line):
    chosen = set()
    for piece in split_items(text or "", ",;"):
        low = piece.lower().strip()
        group = re.match(r"^group\s+(\d+)$", low)
        period = re.match(r"^period\s+(\d+)$", low)
        block = re.match(r"^([spdf])[\s-]*block$", low)
        span = re.match(r"^(\d+)\s*(?:-|to|–)\s*(\d+)$", low)
        if group:
            chosen |= {e["z"] for e in ELEMENTS if e["group"] == int(group.group(1))}
        elif period:
            chosen |= {e["z"] for e in ELEMENTS if e["period"] == int(period.group(1))}
        elif block:
            chosen |= {e["z"] for e in ELEMENTS if block_of(e) == block.group(1)}
        elif span:
            chosen |= set(range(int(span.group(1)), int(span.group(2)) + 1))
        elif low in {"metals", "metalloids", "non-metals", "nonmetals"}:
            want = {"nonmetals": "non-metal"}.get(low, low.rstrip("s"))
            chosen |= {e["z"] for e in ELEMENTS if kind_of(e) == want}
        else:
            found = find_element(piece)
            if found:
                chosen.add(found["z"])
            else:
                doc.report.error(line.where, f"'{piece}' is not an element")
    return chosen


def tile(canvas, x, y, w, h, element, show, fill, decimals, scale=1.0, bold_edge=False):
    canvas.rect(x, y, w, h, fill, INK, 1.4 if bold_edge else 0.7)
    cx = x + w / 2
    rows = []
    if "name" in show:
        rows.append("name")
    if "mass" in show:
        rows.append("mass")
    symbol_y = y + h * (0.46 if rows else 0.55)
    if len(rows) == 2:
        symbol_y = y + h * 0.42
    if "number" in show:
        canvas.text(
            x + 3 * scale, y + 7.5 * scale, str(element["z"]), 7.4 * scale, "start"
        )
    if "en" in show and element["en"]:
        canvas.text(
            x + w - 3 * scale,
            y + 7.5 * scale,
            element["en"],
            6.6 * scale,
            "end",
            fill="#555",
        )
    if "symbol" in show:
        canvas.text(cx, symbol_y, element["symbol"], 15 * scale, weight="bold")
    under = symbol_y + 11 * scale
    if "name" in show:
        name = element["name"]
        size = min(6.0 * scale, (w - 3) / max(text_width(name, 1), 1))
        canvas.text(cx, under, name, size)
        under += 8 * scale
    if "mass" in show:
        canvas.text(cx, y + h - 6 * scale, mass_text(element, decimals), 6.8 * scale)


def shade_of(canvas, element, mode):
    if mode == "metals":
        return {
            "metal": WHITE,
            "metalloid": mix(canvas.accent, 0.18),
            "non-metal": mix(canvas.accent, 0.4),
        }[kind_of(element)]
    if mode == "blocks":
        return {
            "s": mix(canvas.accent, 0.42),
            "p": mix(canvas.accent, 0.22),
            "d": WHITE,
            "f": mix(canvas.accent, 0.1),
        }[block_of(element)]
    return WHITE


def legend_items(canvas, mode):
    if mode == "metals":
        return [
            ("metal", WHITE),
            ("metalloid", mix(canvas.accent, 0.18)),
            ("non-metal", mix(canvas.accent, 0.4)),
        ]
    if mode == "blocks":
        return [
            ("s-block", mix(canvas.accent, 0.42)),
            ("p-block", mix(canvas.accent, 0.22)),
            ("d-block", WHITE),
            ("f-block", mix(canvas.accent, 0.1)),
        ]
    return []


def decimals_of(doc, opts, line):
    text = (opts.get("decimals") or "").strip()
    if not text:
        return None
    value = number(text)
    if value is None or not 0 <= value <= 4:
        doc.report.error(line.where, "decimals must be a number from 0 to 4")
        return None
    return int(value)


def draw_periodictable(doc, body, line):
    opts, _ = start(doc, body, line, TABLE_KEYS)
    show = show_set(doc, opts, line, {"number", "symbol", "mass"})
    picked = pick_elements(doc, opts.get("highlight"), line)
    mode = choice(
        doc,
        opts,
        "shade",
        ["metals", "blocks", "none"],
        "none" if picked else "metals",
        line,
    )
    decimals = decimals_of(doc, opts, line)
    left, top = 24.0, 18.0
    canvas = new_canvas(doc, left + 18 * CELL_W + 4, top + 9.4 * CELL_H + 4)
    for group in range(18):
        lift = (
            0
            if group in (0, 17)
            else (CELL_H if group in (1, 12, 13, 14, 15, 16) else 3 * CELL_H)
        )
        canvas.text(
            left + (group + 0.5) * CELL_W,
            top - 7 + lift,
            str(group + 1),
            8.5,
            fill=GREY,
            weight="bold",
        )
    for period in range(7):
        canvas.text(
            left - 9,
            top + (period + 0.5) * CELL_H,
            str(period + 1),
            8.5,
            fill=GREY,
            weight="bold",
        )
    for element in ELEMENTS:
        col, row = element_place(element)
        x, y = left + col * CELL_W, top + row * CELL_H
        hit = element["z"] in picked
        fill = mix(canvas.accent, 0.5) if hit else shade_of(canvas, element, mode)
        tile(canvas, x, y, CELL_W, CELL_H, element, show, fill, decimals, bold_edge=hit)
    for row, text, spread, frow in (
        (5, "57–71", "Lanthanoids", 7.4),
        (6, "89–103", "Actinoids", 8.4),
    ):
        x, y = left + 2 * CELL_W, top + row * CELL_H
        canvas.rect(x, y, CELL_W, CELL_H, WHITE, INK, 0.7)
        canvas.text(x + CELL_W / 2, y + CELL_H / 2, text, 7.4, fill="#555")
        canvas.text(
            left + 2 * CELL_W - 6,
            top + (frow + 0.5) * CELL_H,
            spread,
            7.6,
            "end",
            fill="#555",
            italic=True,
        )
    if opts.flag("key", True):
        sample = ELEMENTS[25]
        kx, ky = left + 3.3 * CELL_W, top + 0.15 * CELL_H
        tile(
            canvas,
            kx,
            ky,
            CELL_W * 1.5,
            CELL_H * 1.5,
            sample,
            show,
            WHITE,
            decimals,
            scale=1.5,
        )
        notes = []
        if "number" in show:
            notes.append((ky + 11, "atomic number"))
        if "symbol" in show:
            notes.append(
                (
                    ky
                    + CELL_H
                    * 1.5
                    * (
                        0.42
                        if "name" in show and "mass" in show
                        else 0.46 if "name" in show or "mass" in show else 0.55
                    ),
                    "symbol",
                )
            )
        if "name" in show:
            notes.append((ky + CELL_H * 1.5 * 0.62, "name"))
        if "mass" in show:
            notes.append((ky + CELL_H * 1.5 - 9, "relative atomic mass"))
        if "en" in show:
            notes.insert(1, (ky + 20, "electronegativity"))
        gap = 0
        for index, (ny, label) in enumerate(notes):
            ty = (
                ky + 6 + index * (CELL_H * 1.5 - 6) / max(len(notes) - 1, 1)
                if len(notes) > 1
                else ny
            )
            canvas.line(
                kx + CELL_W * 1.5 + 2, ny, kx + CELL_W * 1.5 + 12, ty, GREY, 0.6
            )
            canvas.text(kx + CELL_W * 1.5 + 15, ty, label, 7.6, "start")
            gap = max(gap, text_width(label, 7.6))
        legend = legend_items(canvas, mode)
        lx = kx + CELL_W * 1.5 + 30 + gap
        for index, (label, fill) in enumerate(legend):
            ly = ky + 4 + index * 14
            canvas.rect(lx, ly, 12, 10, fill, INK, 0.7)
            canvas.text(lx + 17, ly + 5, label, 7.6, "start")
    opts.finish(TABLE_KEYS)
    canvas_width = 100.0
    doc.emit_figure(opts, line, canvas.svg(), "draw", f"{canvas_width:.0f}%")


ELEMENT_KEYS = FIGURE_KEYS | {"element", "elements", "show", "decimals"}


def elements_from(doc, opts, rows, line, args):
    text = opts.get("element") or opts.get("elements") or args.strip()
    if not text:
        text = ", ".join(ln.text.strip() for ln in rows)
    found = []
    for piece in split_items(text, ",;"):
        element = find_element(piece)
        if element:
            found.append(element)
        else:
            doc.report.error(
                line.where,
                f"'{piece}' is not an element (write a symbol, name or atomic number)",
            )
    return found


def draw_element(doc, args, body, line):
    opts, rows = start(doc, body, line, ELEMENT_KEYS)
    found = elements_from(doc, opts, rows, line, args)
    if not found:
        doc.report.error(line.where, "element needs an element, like 'element: Fe'")
        return
    if len(found) > 8:
        doc.report.error(
            line.where, "element shows up to 8 tiles; use periodictable for more"
        )
        found = found[:8]
    show = show_set(doc, opts, line, {"number", "symbol", "name", "mass"})
    decimals = decimals_of(doc, opts, line)
    w, h, gap = 96.0, 112.0, 14.0
    canvas = new_canvas(doc, len(found) * (w + gap) - gap + 8, h + 8)
    for index, element in enumerate(found):
        x = 4 + index * (w + gap)
        tile(
            canvas,
            x,
            4,
            w,
            h,
            element,
            show,
            WHITE,
            decimals,
            scale=2.3,
            bold_edge=True,
        )
    opts.finish(ELEMENT_KEYS)
    share = min(86.0, 14.0 + 16.0 * len(found))
    doc.emit_figure(opts, line, canvas.svg(), "draw", f"{share:.0f}%")


ELECTRON_KEYS = FIGURE_KEYS | {"element", "charge", "show", "mark", "order", "core"}


def charge_of(doc, text, line):
    text = clean(text or "").replace(" ", "")
    if not text:
        return 0
    match = re.fullmatch(r"([+-]?)(\d*)([+-]?)", text)
    if not match or (match.group(1) and match.group(3)):
        doc.report.error(line.where, f"charge must look like +2 or 3- (not '{text}')")
        return 0
    sign = -1 if "-" in (match.group(1) + match.group(3)) else 1
    return sign * int(match.group(2) or 1)


def ion_label(element, charge):
    if not charge:
        return element["symbol"]
    size = "" if abs(charge) == 1 else str(abs(charge))
    return f"{element['symbol']}^{{{size}{'+' if charge > 0 else '−'}}}"


SLOTS = [90, 0, 270, 180]


def shell_points(count, radius):
    if count <= 8:
        spots, out = [0] * 4, []
        for index in range(count):
            spots[index % 4] += 1
        for slot, used in zip(SLOTS, spots):
            if used == 1:
                out.append(slot)
            elif used == 2:
                out += [slot - 11, slot + 11]
        return out
    return [90 - 360 * i / count for i in range(count)]


def draw_shells(canvas, cx, cy, counts, label, mark, charge):
    ring = 23.0
    for index, count in enumerate(counts):
        radius = 26 + ring * (index + 1)
        canvas.circle(cx, cy, radius, "none", INK, 1.1)
        if count > 18:
            canvas.text(
                cx + radius * 0.707,
                cy - radius * 0.707,
                str(count),
                9,
                weight="bold",
                halo=True,
            )
            continue
        for angle in shell_points(count, radius):
            ex = cx + radius * math.cos(math.radians(angle))
            ey = cy - radius * math.sin(math.radians(angle))
            if mark == "cross":
                canvas.line(ex - 3.4, ey - 3.4, ex + 3.4, ey + 3.4, INK, 1.4)
                canvas.line(ex - 3.4, ey + 3.4, ex + 3.4, ey - 3.4, INK, 1.4)
            else:
                canvas.circle(ex, ey, 3.6, canvas.accent, canvas.accent, 0.8)
    canvas.circle(cx, cy, 22, canvas.tint, INK, 1.3)
    canvas.text(cx, cy, label, 12 if len(label) < 8 else 10, weight="bold")
    outer = 26 + ring * len(counts)
    if charge:
        top, bottom = cy - outer - 8, cy + outer + 8
        for side in (-1, 1):
            x = cx + side * (outer + 10)
            canvas.line(x, top, x, bottom, INK, 1.4)
            canvas.line(x, top, x - side * 7, top, INK, 1.4)
            canvas.line(x, bottom, x - side * 7, bottom, INK, 1.4)
        size = "" if abs(charge) == 1 else str(abs(charge))
        canvas.text(
            cx + outer + 14,
            top + 4,
            f"{size}{'+' if charge > 0 else '−'}",
            12,
            "start",
            weight="bold",
        )
    return outer


def box_rows(filled, short):
    last = max(ORDER.index(k) for k in filled)
    keys = ORDER[: last + 1]
    core = ""
    if short:
        total = sum(filled.values())
        for size, symbol, upto in (
            (86, "Rn", 15),
            (54, "Xe", 11),
            (36, "Kr", 8),
            (18, "Ar", 5),
            (10, "Ne", 3),
            (2, "He", 1),
        ):
            if size < total and all(
                filled.get(k, 0) == 4 * k[1] + 2 for k in ORDER[:upto]
            ):
                core = f"[{symbol}]"
                keys = keys[upto:]
                break
    return core, keys


def box_layout(keys, core, available):
    box, gap = 17.0, 10.0
    lead = text_width(core, 12) + 10 if core else 0
    rows, x = [[]], lead
    for key in keys:
        width = (2 * key[1] + 1) * box
        if x + width > available and rows[-1]:
            rows.append([])
            x = lead
        rows[-1].append((key, x))
        x += width + gap
    return rows, lead


def draw_boxes(canvas, centre, y, filled, keys, core, available):
    box = 17.0
    rows, lead = box_layout(keys, core, available)
    spans = [items[-1][1] + (2 * items[-1][0][1] + 1) * box for items in rows if items]
    left = centre - max(spans + [lead]) / 2
    if core:
        canvas.text(left, y + box / 2, core, 12, "start", weight="bold")
    for row, items in enumerate(rows):
        top = y + row * (box + 30)
        for (n, l), offset in items:
            x = left + offset
            count = filled.get((n, l), 0)
            boxes = 2 * l + 1
            arrows = [0] * boxes
            for index in range(count):
                arrows[index % boxes] += 1
            for index in range(boxes):
                bx = x + index * box
                canvas.rect(bx, top, box, box, "none", INK, 1.1)
                for k in range(arrows[index]):
                    ax = (
                        bx
                        + box / 2
                        + ((-3.4 if k == 0 else 3.4) if arrows[index] == 2 else 0)
                    )
                    if k == 0:
                        canvas.arrow(ax, top + box - 2.5, ax, top + 2.5, INK, 1.1, 4.2)
                    else:
                        canvas.arrow(ax, top + 2.5, ax, top + box - 2.5, INK, 1.1, 4.2)
            canvas.text(x + boxes * box / 2, top + box + 11, f"{n}{LETTERS[l]}", 10.5)
    return len(rows) - 1


def draw_electrons(doc, args, body, line):
    opts, rows = start(doc, body, line, ELECTRON_KEYS)
    text = (
        opts.get("element") or args.strip() or " ".join(ln.text.strip() for ln in rows)
    )
    element = find_element(text)
    if not element:
        doc.report.error(
            line.where,
            (
                "electrons needs an element, like 'element: Na'"
                if not text
                else f"'{text}' is not an element"
            ),
        )
        return
    if element["z"] > CONFIG_LIMIT:
        doc.report.error(
            line.where,
            f"electron arrangements are given for elements 1 to {CONFIG_LIMIT}",
        )
        return
    charge = charge_of(doc, opts.get("charge"), line)
    if charge >= element["z"]:
        doc.report.error(line.where, "the charge removes every electron")
        return
    show = set(words(opts.get("show") or "shells config"))
    unknown = show - {"shells", "config", "boxes", "configuration", "orbitals"}
    if unknown:
        doc.report.error(
            line.where,
            f"show can list: shells, config, boxes (not '{sorted(unknown)[0]}')",
        )
    if "configuration" in show:
        show.add("config")
    if "orbitals" in show:
        show.add("boxes")
    mark = choice(doc, opts, "mark", ["dot", "cross"], "dot", line)
    energy = choice(doc, opts, "order", ["shell", "energy"], "shell", line) == "energy"
    short = opts.flag("core", element["z"] > 20)
    filled = configuration(element["z"], charge)
    counts = shells(filled)
    label = ion_label(element, charge)
    parts_h = 0.0
    outer = 26 + 23 * len(counts) if "shells" in show else 0
    width = max(300.0, 2 * outer + 90)
    core, keys = box_rows(filled, short)
    if "boxes" in show:
        width = max(width, 440.0)
    height = 16.0
    if "shells" in show:
        height += 2 * outer + (24 if charge else 8)
    if "config" in show:
        height += 44
    if "boxes" in show:
        height += 80
    canvas = new_canvas(doc, width, height)
    y = 10.0
    if "shells" in show:
        draw_shells(
            canvas,
            width / 2,
            y + outer + (10 if charge else 2),
            counts,
            element["symbol"],
            mark,
            charge,
        )
        y += 2 * outer + (26 if charge else 12)
    if "config" in show:
        canvas.text(
            width / 2,
            y + 8,
            f"{label}:  {config_text(filled, short=short, energy=energy)}",
            12.5,
        )
        canvas.text(
            width / 2,
            y + 28,
            "(" + ", ".join(str(c) for c in counts) + ")",
            11,
            fill="#555",
        )
        y += 44
    if "boxes" in show:
        rows_used = draw_boxes(canvas, width / 2, y + 6, filled, keys, core, width - 40)
        parts_h = rows_used * 47
    if parts_h:
        canvas.height += parts_h
    finish(doc, opts, line, canvas, ELECTRON_KEYS, cap=70.0)


PH_COLOURS = [
    "#e2231a",
    "#e8442a",
    "#ee6a2c",
    "#f3922d",
    "#f7b52c",
    "#f4d92f",
    "#c7d63a",
    "#73bf45",
    "#33a86c",
    "#1f9690",
    "#2a7dbd",
    "#3458a7",
    "#4b3f98",
    "#5c2f8c",
    "#6a2679",
]
PH_KEYS = FIGURE_KEYS | {"colours", "colors", "labels"}


def draw_phscale(doc, body, line):
    opts, rows = start(doc, body, line, PH_KEYS)
    marks = []
    for ln in rows:
        name, colon, value = ln.text.rpartition(":")
        ph = number(value) if colon else None
        if ph is None or not name.strip():
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write 'Lemon juice: 2.2')",
            )
            continue
        if not -1 <= ph <= 15:
            doc.report.error(ln.where, f"pH {shown(ph)} is outside the scale")
            continue
        marks.append((name.strip(), ph))
    coloured = opts.flag("colours", opts.flag("colors", True))
    labels = opts.flag("labels", True)
    marks.sort(key=lambda item: item[1])
    left, cell = 22.0, 29.0
    canvas_w = left * 2 + 15 * cell
    lanes = []
    placed = []
    for name, ph in marks:
        x = left + (ph + 0.5) * cell
        width = text_width(name, 10) + 8
        lane = 0
        while any(lane == l and abs(px - x) < (pw + width) / 2 for px, pw, l in placed):
            lane += 1
        placed.append((x, width, lane))
        lanes.append(lane)
    depth = (max(lanes) + 1) * 16 if lanes else 0
    strip_top = 14 + depth + (10 if marks else 0)
    canvas = new_canvas(doc, canvas_w, strip_top + 30 + (46 if labels else 22))
    for ph in range(15):
        x = left + ph * cell
        fill = PH_COLOURS[ph] if coloured else WHITE
        canvas.rect(x, strip_top, cell, 30, fill, INK, 0.8)
        ink = WHITE if coloured and (ph <= 2 or ph >= 10) else INK
        canvas.text(x + cell / 2, strip_top + 15, str(ph), 11, fill=ink, weight="bold")
    canvas.rect(left, strip_top, 15 * cell, 30, "none", INK, 1.3)
    tops = [strip_top - 10 - (max(lanes) - lane) * 16 - 4 for _, _, lane in placed]
    for (x, _, _), y in zip(placed, tops):
        canvas.line(x, y + 5, x, strip_top - 1, INK, 0.9)
        canvas.head(x, strip_top - 0.5, 0, 1, 5, INK)
    for (name, ph), (x, _, _), y in zip(marks, placed, tops):
        canvas.text(x, y, f"{name} ({shown(ph, 1)})", 10, halo=True)
    if labels:
        y = strip_top + 44
        canvas.arrow(left + 6.6 * cell, y, left + 0.2 * cell, y, INK, 1.1, 6)
        canvas.arrow(left + 8.4 * cell, y, left + 14.8 * cell, y, INK, 1.1, 6)
        canvas.text(left + 7.5 * cell, y, "neutral", 10, weight="bold")
        canvas.text(
            left + 3.4 * cell, y + 13, "more acidic", 10, fill="#555", italic=True
        )
        canvas.text(
            left + 11.6 * cell, y + 13, "more alkaline", 10, fill="#555", italic=True
        )
    finish(doc, opts, line, canvas, PH_KEYS)


SPECTRUM_KEYS = FIGURE_KEYS | {"type", "kind", "average", "tms", "labels", "range"}
MULTIPLETS = {
    "s": 1,
    "singlet": 1,
    "d": 2,
    "doublet": 2,
    "t": 3,
    "triplet": 3,
    "q": 4,
    "quartet": 4,
    "quintet": 5,
    "pentet": 5,
    "sextet": 6,
    "septet": 7,
    "heptet": 7,
    "m": 0,
    "multiplet": 0,
}


def pascal(n):
    row = [1]
    for _ in range(n - 1):
        row = [a + b for a, b in zip([0] + row, row + [0])]
    return row


def spectrum_rows(doc, rows, kind):
    out = []
    for ln in rows:
        text = clean(ln.text)
        match = re.match(
            r"^\s*(?:m/z\s*)?(-?\d+(?:\.\d+)?)\s*(?::|,|\s)\s*(.*)$", text, re.I
        )
        if not match:
            doc.report.error(ln.where, f"cannot read '{text[:40]}'")
            continue
        position, rest = float(match.group(1)), match.group(2).strip()
        out.append((position, rest, ln))
    return out


def mass_peaks(doc, rows):
    peaks = []
    for position, rest, ln in rows:
        value = number(rest)
        if value is None or value < 0:
            doc.report.error(
                ln.where, "a mass spectrum line is 'm/z: abundance', like '43: 100'"
            )
            continue
        label = re.sub(r"^\s*-?\d+(?:\.\d+)?\s*%?\s*,?\s*", "", rest).strip()
        peaks.append((position, value, label))
    return peaks


def draw_mass(doc, canvas, opts, rows, line):
    peaks = mass_peaks(doc, rows)
    if not peaks:
        return False
    top = max(v for _, v, _ in peaks)
    scaled = top > 100
    if scaled:
        peaks = [(m, v * 100 / top, label) for m, v, label in peaks]
    low = min(m for m, _, _ in peaks)
    high = max(m for m, _, _ in peaks)
    pad = max(2.0, (high - low) * 0.08)
    x0 = max(0.0, math.floor((low - pad) / 5) * 5)
    x1 = math.ceil((high + pad) / 5) * 5
    plane = Plane(canvas, (62, 26, 452, 222), (x0, x1), (0, 105))
    plane.axes(
        "", "", False, False, nice_ticks(x0, x1, 8), [0, 20, 40, 60, 80, 100], size=10
    )
    canvas.text(257, 252, "m/z", 11.5, italic=True)
    canvas.text(22, 124, "Relative abundance / %", 11, italic=True, angle=-90)
    labelled = sorted(peaks, key=lambda p: -p[1])[
        : (len(peaks) if len(peaks) <= 12 else 8)
    ]
    for m, v, label in peaks:
        canvas.line(plane.px(m), plane.py(0), plane.px(m), plane.py(v), INK, 2.2)
    for m, v, label in labelled:
        text = shown(m, 1) + (f"  {formula_rich(label)}" if label else "")
        canvas.text(plane.px(m), plane.py(v) - 8, text, 9.5, halo=True)
    if opts.flag("average", False):
        total = sum(v for _, v, _ in peaks)
        mean = sum(m * v for m, v, _ in peaks) / total
        canvas.text(
            448,
            34,
            f"weighted mean = {shown(mean, 2)}",
            11,
            "end",
            fill=canvas.accent,
            weight="bold",
            halo=True,
        )
    return True


IR_DEPTH = {"strong": 0.72, "s": 0.72, "medium": 0.45, "m": 0.45, "weak": 0.2, "w": 0.2}
IR_WIDTH = {"broad": 110.0, "sharp": 14.0}


def draw_ir(doc, canvas, opts, rows, line):
    bands = []
    for position, rest, ln in rows:
        if not 400 <= position <= 4000:
            doc.report.error(
                ln.where, f"{shown(position)} is outside 400 to 4000 cm^-1"
            )
            continue
        tokens = rest.split()
        depth, width, used = 0.6, 26.0, 0
        for token in tokens:
            key = token.lower().strip(",;")
            if key in IR_DEPTH:
                depth = IR_DEPTH[key]
                used += 1
            elif key in IR_WIDTH:
                width = IR_WIDTH[key]
                used += 1
            else:
                break
        label = " ".join(tokens[used:]).strip(" ,;")
        bands.append((position, depth, width, label))
    if not bands:
        return False
    plane = Plane(canvas, (62, 26, 452, 222), (4000, 400), (0, 100))
    plane.axes(
        "",
        "",
        False,
        False,
        [4000, 3500, 3000, 2500, 2000, 1500, 1000, 500],
        [0, 20, 40, 60, 80, 100],
        size=10,
    )
    canvas.text(257, 252, "Wavenumber / cm^{-1}", 11, italic=True)
    canvas.text(22, 124, "Transmittance / %", 11, italic=True, angle=-90)

    def level(nu):
        value = 96.0
        for centre, depth, width, _ in bands:
            value *= 1 - depth * (width**2) / ((nu - centre) ** 2 + width**2)
        return value

    xs = [4000 - i * 3600 / 900 for i in range(901)]
    data = "M" + " L".join(f"{fmt(plane.px(x))},{fmt(plane.py(level(x)))}" for x in xs)
    canvas.path(data, "none", INK, 1.4)
    for centre, depth, width, label in bands:
        bottom = level(centre)
        text = shown(centre, 0) + (f" {label}" if label else "")
        canvas.text(plane.px(centre), plane.py(bottom) + 12, text, 9, halo=True)
    return True


def draw_nmr(doc, canvas, opts, rows, line):
    groups = []
    for position, rest, ln in rows:
        hydrogens = number(rest)
        if hydrogens is None or hydrogens <= 0:
            doc.report.error(
                ln.where,
                "an NMR line is 'shift: hydrogens multiplicity', like '1.2: 3 triplet'",
            )
            continue
        found = [MULTIPLETS[w] for w in words(rest) if w in MULTIPLETS]
        lines_n = found[0] if found else 1
        label = re.sub(r"^\s*\d+(?:\.\d+)?\s*h?\b", "", rest, flags=re.I).strip(" ,")
        groups.append((position, hydrogens, lines_n, label))
    if not groups:
        return False
    high = max(10.0, math.ceil(max(g[0] for g in groups) + 1))
    plane = Plane(
        canvas,
        (40, 26, 452, 222),
        (high, -0.5 if opts.flag("tms", False) else 0),
        (0, 1.12),
    )
    ticks = list(range(0, int(high) + 1))
    left, top_, right, bottom = plane.box
    canvas.line(left, bottom, right, bottom, INK, 1.2)
    for value in ticks:
        x = plane.px(value)
        canvas.line(x, bottom, x, bottom + 4, INK, 1)
        canvas.text(x, bottom + 13, str(value), 10)
    canvas.text(246, 252, "Chemical shift, δ / ppm", 11, italic=True)
    most = max(g[1] for g in groups)
    spacing = 0.11 * high / 12
    for shift, hydrogens, count, label in groups:
        height = 0.92 * hydrogens / most
        if count == 0:
            pattern = [0.55, 0.8, 1.0, 0.75, 0.9, 0.6]
            offsets = [(i - 2.5) * spacing * 0.6 for i in range(6)]
        else:
            row = pascal(count)
            pattern = [v / max(row) for v in row]
            offsets = [(i - (count - 1) / 2) * spacing for i in range(count)]
        for value, offset in zip(pattern, offsets):
            x = plane.px(shift + offset)
            canvas.line(x, plane.py(0), x, plane.py(height * value), INK, 1.5)
        tag = f"{shown(hydrogens)}H"
        canvas.text(
            plane.px(shift), plane.py(height) - 18, tag, 10, weight="bold", halo=True
        )
        if label:
            canvas.text(
                plane.px(shift), plane.py(height) - 7, label, 9, fill="#555", halo=True
            )
    if opts.flag("tms", False):
        canvas.line(plane.px(0), plane.py(0), plane.px(0), plane.py(0.35), INK, 1.5)
        canvas.text(plane.px(0), plane.py(0.35) - 8, "TMS", 9, fill="#555")
    return True


def draw_spectrum(doc, body, line):
    opts, rows = start(doc, body, line, SPECTRUM_KEYS)
    kind = choice(doc, opts, "type", ["mass", "ir", "nmr"], "", line) or choice(
        doc, opts, "kind", ["mass", "ir", "nmr"], "mass", line
    )
    if not rows:
        doc.report.error(
            line.where,
            "spectrum needs peaks, one per line (mass: '43: 100'; ir: '1715: strong C=O'; nmr: '2.1: 3 singlet')",
        )
        return
    parsed = spectrum_rows(doc, rows, kind)
    canvas = new_canvas(doc, 480, 262)
    drawn = {"mass": draw_mass, "ir": draw_ir, "nmr": draw_nmr}[kind](
        doc, canvas, opts, parsed, line
    )
    if not drawn:
        doc.report.error(line.where, "no peaks could be read")
        return
    finish(doc, opts, line, canvas, SPECTRUM_KEYS)


BOLTZMANN_KEYS = FIGURE_KEYS | {
    "temperatures",
    "temperature",
    "ea",
    "catalyst",
    "catalysed",
    "shade",
    "y",
}


def draw_boltzmann(doc, body, line):
    opts, _ = start(doc, body, line, BOLTZMANN_KEYS)
    given = opts.get("temperatures") or opts.get("temperature") or ""
    names = split_items(given, ",;") if given else []
    if len(names) > 3:
        doc.report.error(line.where, "boltzmann draws one to three temperatures")
        names = names[:3]
    values = [number(n) for n in names]
    if names and all(v is not None and v > 0 for v in values):
        ratios = [v / values[0] for v in values]
        labels = names
    elif names:
        doc.report.error(
            line.where, "temperatures must be numbers, like '300 K, 400 K'"
        )
        return
    else:
        ratios, labels = [1.0, 1.6], ["T_{1}", "T_{2}"]
    if any(r <= 0 for r in ratios):
        return
    ea_text = opts.get("ea")
    show_ea = ea_text is None or ea_text.lower() not in {"no", "off", "false"}
    catalysed = opts.flag("catalyst", opts.flag("catalysed", False))
    canvas = new_canvas(doc, 480, 270)
    top_ratio = max(ratios)
    xmax = max(7.0, 4.6 * top_ratio)
    peak = max(math.sqrt(0.5 * r) * math.exp(-0.5) / r**1.5 for r in ratios)
    plane = Plane(canvas, (56, 22, 448, 222), (0, xmax), (0, peak * 1.18))
    left, top, right, bottom = plane.box
    canvas.arrow(left, bottom, left, top - 8, INK, 1.4, 7)
    canvas.arrow(left, bottom, right + 10, bottom, INK, 1.4, 7)
    canvas.text(right + 8, bottom + 16, "Kinetic energy", 11, "end", italic=True)
    ylabel = (opts.get("y") or "Number of particles").strip()
    canvas.text(30, (top + bottom) / 2, ylabel, 11, italic=True, angle=-90)
    ea = 3.4
    order = sorted(range(len(ratios)), key=lambda i: ratios[i])
    styles = [(INK, None), (canvas.accent, None), ("#555", "6 4")]
    for rank, index in enumerate(order):
        r = ratios[index]
        xs = [xmax * i / 300 for i in range(301)]
        ys = [math.sqrt(x) * math.exp(-x / r) / r**1.5 for x in xs]
        colour, dash = styles[rank]
        if show_ea:
            tail = [(x, y) for x, y in zip(xs, ys) if x >= ea]
            area = f"M{fmt(plane.px(ea))},{fmt(plane.py(0))} " + " ".join(
                f"L{fmt(plane.px(x))},{fmt(plane.py(y))}" for x, y in tail
            )
            area += f" L{fmt(plane.px(xmax))},{fmt(plane.py(0))} Z"
            canvas.path(area, colour, "none", 0, opacity=0.16 if rank else 0.12)
        data = "M" + " L".join(
            f"{fmt(plane.px(x))},{fmt(plane.py(y))}" for x, y in zip(xs, ys)
        )
        canvas.path(data, "none", colour, 2.2, dash)
        ky = top + 8 + rank * 17
        canvas.line(right - 96, ky, right - 70, ky, colour, 2.2, dash)
        canvas.text(
            right - 64, ky, labels[index], 11, "start", fill=colour, weight="bold"
        )
    if show_ea:
        x = plane.px(ea)
        canvas.line(x, bottom, x, top + 26, INK, 1.2, "5 3")
        canvas.text(x, top + 16, "E_{a}", 11.5, weight="bold")
        if catalysed:
            x2 = plane.px(2.1)
            canvas.line(x2, bottom, x2, top + 46, canvas.accent, 1.2, "5 3")
            canvas.text(
                x2,
                top + 36,
                "E_{a} (catalysed)",
                10.5,
                fill=canvas.accent,
                weight="bold",
                halo=True,
            )
    finish(doc, opts, line, canvas, BOLTZMANN_KEYS)


HEATING_KEYS = FIGURE_KEYS | {
    "substance",
    "start",
    "end",
    "mass",
    "power",
    "melting",
    "boiling",
    "cooling",
    "labels",
}
WATER = {"melt": 0.0, "boil": 100.0, "c": (2.09, 4.18, 2.01), "latent": (334.0, 2260.0)}


def heating_segments(low, high, melt, boil, c, latent, mass):
    points = [(0.0, low)]
    energy = 0.0
    stages = []
    temp = low

    def go(to, heat, kind, plateau=False):
        nonlocal energy, temp
        energy += heat
        stages.append((kind, points[-1][0], energy, temp, to, plateau))
        temp = to
        points.append((energy, to))

    if temp < melt:
        go(min(high, melt), mass * c[0] * (min(high, melt) - temp), "solid")
    if temp == melt and high > melt and low <= melt:
        go(melt, mass * latent[0], "melting", True)
    if temp < boil and high > melt:
        go(min(high, boil), mass * c[1] * (min(high, boil) - max(temp, melt)), "liquid")
    if temp == boil and high > boil and low <= boil:
        go(boil, mass * latent[1], "boiling", True)
    if temp < high and high > boil:
        go(high, mass * c[2] * (high - max(temp, boil)), "gas")
    return points, stages


def draw_heatingcurve(doc, body, line):
    opts, _ = start(doc, body, line, HEATING_KEYS)
    substance = (opts.get("substance") or "water").strip()
    water = substance.lower() in {"water", "ice", "h2o"}
    melt = (
        number(opts.get("melting") or "")
        if opts.get("melting")
        else (0.0 if water else None)
    )
    boil = (
        number(opts.get("boiling") or "")
        if opts.get("boiling")
        else (100.0 if water else None)
    )
    if melt is None or boil is None or boil <= melt:
        doc.report.error(
            line.where,
            "give the melting and boiling points, like 'melting: 80' and 'boiling: 218' (only water is built in)",
        )
        return
    span = boil - melt
    low = number(opts.get("start") or "") if opts.get("start") else melt - 0.25 * span
    high = number(opts.get("end") or "") if opts.get("end") else boil + 0.25 * span
    if low is None or high is None or high <= low:
        doc.report.error(line.where, "start must be below end")
        return
    mass_v, _ = quantity(opts.get("mass"))
    power_v, _ = quantity(opts.get("power"))
    real = water and melt == 0 and boil == 100
    if real:
        c, latent = WATER["c"], WATER["latent"]
    else:
        c, latent = (2.0, 2.0, 2.0), (0.6 * span, 1.6 * span)
    mass = mass_v if (mass_v and real) else 1.0
    points, stages = heating_segments(low, high, melt, boil, c, latent, mass)
    cooling = opts.flag("cooling", False)
    total = points[-1][0]
    if real and mass_v and power_v:
        scale, xlabel = 1 / power_v, "Time / s"
    elif real and mass_v:
        scale, xlabel = 1 / 1000, "Energy supplied / kJ"
    else:
        scale, xlabel = None, "Time"
    canvas = new_canvas(doc, 480, 280)
    tmin = min(low, melt) - 0.08 * (high - low)
    tmax = high + 0.08 * (high - low)
    xend = total * (scale or 1)
    plane = Plane(canvas, (62, 24, 446, 226), (0, xend * 1.04), (tmin, tmax))
    left, top, right, bottom = plane.box
    yt = nice_ticks(tmin, tmax, 6)
    xt = nice_ticks(0, xend * 1.04, 6) if scale else []
    plane.axes("", "", False, False, xt, yt, xlabels=None if scale else False, size=10)
    canvas.text((left + right) / 2, 256, xlabel, 11, italic=True)
    canvas.text(24, (top + bottom) / 2, "Temperature / °C", 11, italic=True, angle=-90)

    def at(e, t):
        e = total - e if cooling else e
        return plane.px(e * (scale or 1)), plane.py(t)

    data = "M" + " L".join(
        "{},{}".format(*(fmt(v) for v in at(e, t))) for e, t in points
    )
    canvas.path(data, "none", INK, 2.4)
    for temp, name in (
        (melt, "melting point" if not cooling else "freezing point"),
        (boil, "boiling point" if not cooling else "condensation point"),
    ):
        if tmin < temp < tmax:
            canvas.line(left, plane.py(temp), right, plane.py(temp), GREY, 0.8, "4 3")
            canvas.text(
                right - 2,
                plane.py(temp) + 9,
                f"{name} {shown(temp)} °C",
                9.5,
                "end",
                fill="#555",
                halo=True,
            )
    if opts.flag("labels", True):
        names = {
            "solid": "solid",
            "liquid": "liquid",
            "gas": "gas",
            "melting": "solid + liquid",
            "boiling": "liquid + gas",
        }
        for kind, e1, e2, t1, t2, plateau in stages:
            (x1, y1), (x2, y2) = at(e1, t1), at(e2, t2)
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            if plateau and abs(x2 - x1) < 90:
                canvas.line(mx, my - 3, mx + 14, my - 26, canvas.accent, 0.8)
                canvas.text(
                    mx + 16,
                    my - 30,
                    names[kind],
                    10,
                    "start",
                    fill=canvas.accent,
                    weight="bold",
                    halo=True,
                )
            elif plateau:
                canvas.text(
                    mx,
                    my - 10,
                    names[kind],
                    10,
                    fill=canvas.accent,
                    weight="bold",
                    halo=True,
                )
            elif abs(x2 - x1) > 4:
                canvas.text(
                    mx + 8,
                    my,
                    names[kind],
                    10,
                    "start",
                    fill=canvas.accent,
                    weight="bold",
                    halo=True,
                )
    finish(doc, opts, line, canvas, HEATING_KEYS)


CHROMA_KEYS = FIGURE_KEYS | {"front", "unit", "rf"}


def draw_chromatogram(doc, body, line):
    opts, rows = start(doc, body, line, CHROMA_KEYS)
    front_v, front_unit = quantity(opts.get("front"))
    unit = (opts.get("unit") or front_unit or "cm").strip()
    lanes = []
    for ln in rows:
        name, colon, rest = ln.text.partition(":")
        spots = numbers(rest) if colon else []
        if not colon or not name.strip():
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write 'Ink A: 2.1, 4.5')",
            )
            continue
        lanes.append((name.strip(), spots, ln))
    if not lanes:
        doc.report.error(
            line.where,
            "chromatogram needs lanes, like 'Ink A: 2.1, 4.5' (distances from the baseline)",
        )
        return
    furthest = max([s for _, spots, _ in lanes for s in spots] + [0])
    if front_v is None:
        doc.report.error(
            line.where,
            "chromatogram needs 'front:', how far the solvent moved, like 'front: 8 cm'",
        )
        return
    if furthest > front_v:
        doc.report.error(
            line.where, "a spot cannot move further than the solvent front"
        )
        return
    show_rf = opts.flag("rf", True)
    pitch = max(78.0, max(text_width(n, 10.5) for n, _, _ in lanes) + 24)
    paper_w = pitch * len(lanes) + 30
    margin_r = 96.0
    canvas = new_canvas(doc, paper_w + margin_r + 44, 300)
    x0, base, front_y = 44.0, 246.0, 40.0
    canvas.rect(x0, 16, paper_w, 260, "#fbfbfa", INK, 1.2)
    scale = (base - front_y) / front_v
    canvas.line(x0, base, x0 + paper_w, base, "#777", 0.9)
    canvas.line(x0, front_y, x0 + paper_w, front_y, canvas.accent, 1.1, "6 3")
    canvas.text(
        x0 + paper_w + 8, front_y, "solvent front", 10, "start", fill=canvas.accent
    )
    canvas.text(x0 + paper_w + 8, base, "baseline", 10, "start", fill="#555")
    for index, (name, spots, _) in enumerate(lanes):
        x = x0 + 15 + pitch * (index + 0.5)
        canvas.line(x - 4, base - 4, x + 4, base + 4, INK, 1.1)
        canvas.line(x - 4, base + 4, x + 4, base - 4, INK, 1.1)
        canvas.text(x, base + 16, name, 10.5)
        for spot in spots:
            y = base - spot * scale
            canvas.add(
                f'<ellipse cx="{fmt(x)}" cy="{fmt(y)}" rx="10" ry="7" fill="{mix(canvas.accent, 0.55)}" stroke="{canvas.accent}" stroke-width="0.8"/>'
            )
            if show_rf:
                canvas.text(
                    x + 14,
                    y,
                    f"{spot / front_v:.2f}",
                    9.5,
                    "start",
                    fill="#333",
                    halo=True,
                )
    arrow_x = x0 - 14
    canvas.arrow(arrow_x, base, arrow_x, front_y, INK, 1, 6, both=True)
    canvas.text(
        arrow_x - 6, (base + front_y) / 2, f"{shown(front_v)} {unit}", 10, angle=-90
    )
    finish(doc, opts, line, canvas, CHROMA_KEYS)


SCHEME_KEYS = FIGURE_KEYS | {"color", "colour", "size"}
ARROW_LINE = re.compile(r"^\s*(?:->|→|=>)\s*(.*)$")


def scheme_steps(doc, rows):
    items = []
    for ln in rows:
        text = ln.text.strip()
        arrow = ARROW_LINE.match(text)
        if arrow:
            above, _, below = arrow.group(1).partition("|")
            items.append(("arrow", above.strip(), below.strip(), ln))
            continue
        pieces = re.split(r"\s+(?:->|→)\s+", text)
        for index, piece in enumerate(pieces):
            if index:
                items.append(("arrow", "", "", ln))
            label = ""
            smiles = piece.strip()
            named = re.match(r"^(\S+)\s+\((.+)\)\s*$", smiles)
            if named:
                smiles, label = named.group(1), named.group(2)
            items.append(("species", smiles, label, ln))
    return items


def draw_reactionscheme(doc, body, line):
    opts, rows = start(doc, body, line, SCHEME_KEYS)
    items = scheme_steps(doc, rows)
    species = [i for i in items if i[0] == "species"]
    if not species:
        doc.report.error(
            line.where,
            "reactionscheme needs molecules as SMILES, one per line, with '-> reagents | conditions' lines between them",
        )
        return
    cleaned = []
    for item in items:
        if cleaned and cleaned[-1][0] == item[0] == "arrow":
            doc.report.error(
                item[3].where, "two arrows in a row; put a molecule between them"
            )
            return
        if cleaned and cleaned[-1][0] == item[0] == "species":
            cleaned.append(("arrow", "", "", item[3]))
        cleaned.append(item)
    if cleaned[0][0] == "arrow":
        doc.report.error(cleaned[0][3].where, "a scheme starts with a molecule")
        return
    if cleaned[-1][0] == "arrow":
        doc.report.error(cleaned[-1][3].where, "a scheme ends with a molecule")
        return
    color = (opts.get("color") or opts.get("colour") or "no").lower() not in {
        "no",
        "off",
        "false",
    }
    per_row = 3 if len(species) != 4 else 2
    per_row = max(1, min(per_row, int(opts.number("size", per_row))))
    mol_w = {1: 46.0, 2: 36.0, 3: 25.0}[per_row]
    arrow_w = (100.0 - per_row * mol_w) / max(per_row - 1, 1) if per_row > 1 else 0
    atoms = max(heavy_atoms(item[1]) for item in species)
    box_w = min(760, max(230, 80 + 56 * atoms))
    drawing = {
        "color": color,
        "stereo": False,
        "width": box_w,
        "height": round(box_w * 0.6),
        "bond": 50,
    }
    parts, count = [], 0
    for kind, first, second, ln in cleaned:
        if kind == "species":
            index = len(doc.jobs)
            doc.jobs.append(
                {
                    "kind": "molecule",
                    "source": json.dumps({"smiles": first, **drawing}),
                    "width": "100%",
                    "line": ln.where,
                }
            )
            name = (
                f'<div class="sc-name">{doc.inline(second, ln)}</div>' if second else ""
            )
            parts.append(
                f'<div class="sc-mol" style="width:{mol_w:.1f}%"><!--@SVG:{index}@-->{name}</div>'
            )
            count += 1
        else:
            if count % per_row == 0:
                parts.append('<div class="sc-break"></div>')
                width = 14.0
            else:
                width = arrow_w
            above = doc.inline(chem_text(first), ln) if first else ""
            below = doc.inline(chem_text(second), ln) if second else ""
            parts.append(
                f'<div class="sc-arrow" style="width:{width:.1f}%"><div class="sc-up">{above}</div>'
                '<svg viewBox="0 0 100 10" preserveAspectRatio="none"><line x1="2" y1="5" x2="90" y2="5" stroke="#141414" stroke-width="1.2" vector-effect="non-scaling-stroke"/>'
                '<path d="M86,1.2 L99,5 L86,8.8 Z" fill="#141414"/></svg>'
                f'<div class="sc-down">{below}</div></div>'
            )
    opts.finish(SCHEME_KEYS)
    doc.emit_figure(
        opts, line, f'<div class="sc-row">{"".join(parts)}</div>', "draw scheme", "100%"
    )


def heavy_atoms(smiles):
    return (
        len(re.findall(r"Cl|Br|[A-Z]|[cnops]", re.sub(r"\[[^\]]*\]", "X", smiles))) or 1
    )


def formula_rich(text):
    if not text or " " in text.strip() or not re.search(r"[A-Z]", text):
        return text
    text = re.sub(r"(?<=[A-Za-z)\]])(\d+)", r"_{\1}", text)
    return re.sub(
        r"(\d*[+−-])$", lambda m: "^{" + m.group(1).replace("-", "−") + "}", text
    )


def chem_text(text):
    if "$" in text:
        return text
    pieces = []
    for word in re.split(r"(\s*[,/;]\s*)", text):
        if re.fullmatch(r"\s*[,/;]\s*", word) or not word.strip():
            pieces.append(word)
        elif re.search(
            r"[A-Z][a-z]?\d|\d[+-]|[A-Z][a-z]?[+-]$|^\(?[A-Z][a-z]?\)?\d?[A-Z]", word
        ) and not re.search(r"\s", word.strip()):
            pieces.append(f"$\\ce{{{word.strip()}}}$")
        else:
            pieces.append(word)
    return "".join(pieces)


DILUTION_KEYS = FIGURE_KEYS | {
    "stock",
    "factor",
    "steps",
    "volume",
    "unit",
    "place",
    "size",
    "style",
}


def conc_text(value):
    return sig(value, 3)


def draw_dilution(doc, body, line):
    opts, rows = start(doc, body, line, DILUTION_KEYS)
    stock, stock_unit = quantity(opts.get("stock"))
    if stock is None or stock <= 0:
        doc.report.error(
            line.where,
            "dilution needs the stock concentration, like 'stock: 1.0 mol dm^-3'",
        )
        return
    stock_unit = stock_unit or "mol dm^-3"
    volume, volume_unit = quantity(opts.get("volume") or "10 cm^3")
    volume_unit = volume_unit or "cm^3"
    if volume is None or volume <= 0:
        doc.report.error(
            line.where, "volume must be a positive number, like 'volume: 10 cm^3'"
        )
        return
    targets = [v for ln in rows for v in numbers(ln.text)]
    if targets:
        out = [
            [
                f"Concentration / {stock_unit}",
                f"Stock solution / {volume_unit}",
                f"Water / {volume_unit}",
            ]
        ]
        for target in targets:
            if target > stock or target < 0:
                doc.report.error(
                    line.where, f"{shown(target)} is more than the stock concentration"
                )
                continue
            used = target * volume / stock
            out.append([conc_text(target), sig(used, 3), sig(volume - used, 3)])
        if len(out) < 2:
            return
        table_out(doc, opts, line, out, DILUTION_KEYS, align="r r r")
        return
    factor = opts.number("factor", 10.0)
    steps = int(opts.number("steps", 5))
    if not factor or factor <= 1 or not 1 <= steps <= 20:
        doc.report.error(
            line.where, "factor must be more than 1 and steps from 1 to 20"
        )
        return
    transfer = volume / factor
    out = [
        [
            "Tube",
            f"Concentration / {stock_unit}",
            f"Solution moved in / {volume_unit}",
            f"Water / {volume_unit}",
            "Dilution",
        ]
    ]
    for step in range(1, steps + 1):
        source = "stock" if step == 1 else f"tube {step - 1}"
        out.append(
            [
                str(step),
                conc_text(stock / factor**step),
                f"{sig(transfer, 3)} of {source}",
                sig(volume - transfer, 3),
                f"1 in {shown(factor**step, 0) if factor**step < 1e6 else sig(factor**step, 3)}",
            ]
        )
    table_out(doc, opts, line, out, DILUTION_KEYS, align="c r r r r")
