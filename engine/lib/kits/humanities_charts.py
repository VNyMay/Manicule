import math
import re
from datetime import date

from . import FIGURE_KEYS
from .drawing import Placer, accent_of, parse_number, tint
from .humanities_svg import (
    FS,
    GRID,
    HAIR,
    INK,
    MUTE,
    OCHRE,
    WARM,
    arrow,
    choice,
    circle,
    deep,
    el,
    esc,
    key_value,
    legend,
    line,
    lines_of,
    nice_range,
    numbers_in,
    num,
    options,
    path,
    poly,
    ramp,
    rect,
    svg,
    text,
    ticks_of,
    tw,
    wrap,
)

W = 520.0
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
TEMP_WORDS = {"temperature", "temp", "t", "mean temperature", "average temperature", "°c", "°f"}
RAIN_WORDS = {"rainfall", "rain", "precipitation", "p", "mm", "in"}
MAX_WORDS = {"max", "maximum", "max temperature", "maximum temperature", "high", "highs"}
MIN_WORDS = {"min", "minimum", "min temperature", "minimum temperature", "low", "lows"}
STEPS = sorted({m * 10**e for e in range(-2, 7) for m in (1, 2, 2.5, 5)})
DIRECTIONS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
DIRECTION_WORDS = {
    "north": "N", "north-east": "NE", "northeast": "NE", "east": "E", "south-east": "SE", "southeast": "SE",
    "south": "S", "south-west": "SW", "southwest": "SW", "west": "W", "north-west": "NW", "northwest": "NW",
}
STAGE_NAMES = ["High stationary", "Early expanding", "Late expanding", "Low stationary", "Declining"]
YEAR = r"(?:c\.?\s*|ca\.?\s*|AD\s*)?\d{1,4}(?:\s*(?:BCE|BC|CE|AD))?"
SPAN = re.compile(rf"^({YEAR}|-\d{{1,4}})(?:\s*(?:-|–|to)\s*({YEAR}|-\d{{1,4}}|now|present|today))?$", re.I)


def figure(doc, opts, line_, markup, keys, width="86%"):
    opts.finish(keys)
    doc.emit_figure(opts, line_, markup, "kit drawing hm-draw", width)


def find_step(raw, fits):
    for step in STEPS:
        if step >= raw * 0.999 and fits(step):
            return step
    return STEPS[-1]


def dual_axes(tlo_raw, thi_raw, rhi_raw):
    best = None
    for count in range(4, 9):
        tstep = find_step((thi_raw - tlo_raw) / count, lambda s: math.floor(tlo_raw / s + 1e-9) * s + count * s >= thi_raw - 1e-9)
        tlo = math.floor(tlo_raw / tstep + 1e-9) * tstep
        rstep = find_step(rhi_raw / count, lambda s: True)
        waste = (tlo + count * tstep - thi_raw) / (count * tstep) + (count * rstep - rhi_raw) / (count * rstep) + abs(count - 6) * 0.04
        if best is None or waste < best[0]:
            best = (waste, count, tlo, tstep, rstep)
    _, count, tlo, tstep, rstep = best
    return count, tlo, tstep, rstep


def month_label(name):
    key = name.strip().lower()[:3]
    return MONTHS.index(key) if key in MONTHS else None


def climate_data(doc, rows):
    series, months = {}, []
    for ln in rows:
        name, content = key_value(ln.text.strip())
        if name is None:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'Jan: 12.5, 48' or 'Rainfall: 48, 40, ...')")
            continue
        values = numbers_in(content)
        if values is None:
            doc.report.error(ln.where, f"'{content[:40]}' must be numbers separated by commas")
            continue
        key = name.lower()
        if len(values) > 3 or key in TEMP_WORDS | RAIN_WORDS | MAX_WORDS | MIN_WORDS:
            kind = "temp" if key in TEMP_WORDS else "rain" if key in RAIN_WORDS else "max" if key in MAX_WORDS else "min" if key in MIN_WORDS else None
            if kind is None:
                doc.report.error(ln.where, f"'{name}' is not temperature, rainfall, max or min")
                continue
            series[kind] = values
            continue
        if len(values) != 2:
            doc.report.error(ln.where, f"'{name}' needs a temperature and a rainfall, like '{name}: 12.5, 48'")
            continue
        months.append((name, values[0], values[1]))
    if months:
        labels = [name for name, _, _ in months]
        return labels, {"temp": [t for _, t, _ in months]}, [r for _, _, r in months]
    rain = series.get("rain")
    temps = {kind: series[kind] for kind in ("temp", "max", "min") if kind in series}
    if rain is None or not temps:
        return None
    count = len(rain)
    if any(len(values) != count for values in temps.values()):
        doc.report.error(rows[0].where if rows else "", "temperature and rainfall need the same number of values")
        return None
    labels = [m.capitalize() for m in MONTHS] if count == 12 else [str(i + 1) for i in range(count)]
    return labels, temps, rain


def climate(doc, body, line_):
    keys = FIGURE_KEYS | {"units", "totals", "place"}
    opts, rows = options(doc, body, line_, keys)
    units = choice(doc, opts, "units", ("metric", "imperial"), "metric", line_.where)
    totals = opts.flag("totals", True)
    place = (opts.get("place") or "").strip()
    found = climate_data(doc, rows)
    if found is None:
        doc.report.error(line_.where, "climate needs twelve lines like 'Jan: 12.5, 48' (temperature, rainfall)")
        return
    labels, temps, rain = found
    count = len(labels)
    if count < 2:
        doc.report.error(line_.where, "climate needs at least two months")
        return
    accent = accent_of(doc)
    tunit, runit = ("°C", "mm") if units == "metric" else ("°F", "in")
    every = [v for values in temps.values() for v in values]
    tmin, tmax = min(every), max(every)
    floor = min(0.0, tmin) if units == "metric" else min(tmin, 32.0 if tmin > 32 else tmin)
    divisions, tlo, tstep, rstep = dual_axes(floor, max(tmax, floor + 1), max(max(rain), 1.0))
    left, top = 54.0, 26.0 if place else 14.0
    right = W - 56.0
    plot_h = 236.0
    bottom = top + plot_h
    slot = (right - left) / count
    thi, rhi = tlo + divisions * tstep, divisions * rstep
    ty = lambda v: bottom - (v - tlo) / (thi - tlo) * plot_h
    ry = lambda v: bottom - v / rhi * plot_h
    parts = []
    if place:
        parts.append(text((left + right) / 2, 12, place, FS, "middle", "bold"))
    for k in range(divisions + 1):
        y = bottom - k * plot_h / divisions
        parts.append(line(left, y, right, y, GRID, 0.8))
        parts.append(line(left - 4, y, left, y, INK, 1))
        parts.append(line(right, y, right + 4, y, INK, 1))
        parts.append(text(left - 8, y + 4, num(tlo + k * tstep, 1), FS, "end"))
        parts.append(text(right + 8, y + 4, num(k * rstep, 2), FS))
    bar = slot * 0.66
    fill = tint(accent, 0.5)
    for index, value in enumerate(rain):
        x = left + index * slot + (slot - bar) / 2
        parts.append(rect(x, ry(max(value, 0)), bar, bottom - ry(max(value, 0)), fill))
    styles = {"temp": ("", 2.0), "max": ("", 2.0), "min": ("5 3", 2.0)}
    if "max" in temps and "min" in temps:
        upper = [(left + (i + 0.5) * slot, ty(v)) for i, v in enumerate(temps["max"])]
        lower = [(left + (i + 0.5) * slot, ty(v)) for i, v in enumerate(temps["min"])]
        parts.append(poly(upper + lower[::-1], tint(WARM, 0.88)))
    for kind, values in temps.items():
        dash, width = styles[kind]
        points = [(left + (i + 0.5) * slot, ty(v)) for i, v in enumerate(values)]
        parts.append(path("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in points), stroke=WARM, sw=width, dash=dash or None))
        for x, y in points:
            parts.append(circle(x, y, 3.1, WARM, "#ffffff", 1))
    for index, name in enumerate(labels):
        x = left + (index + 0.5) * slot
        parts.append(line(x, bottom, x, bottom + 4, INK, 1))
        shown = name[0].upper() if count == 12 and month_label(name) is not None and slot < 36 else name[:3] if month_label(name) is not None else name
        parts.append(text(x, bottom + 18, shown, FS, "middle"))
    parts.append(line(left, top, left, bottom, INK, 1.2))
    parts.append(line(right, top, right, bottom, INK, 1.2))
    parts.append(line(left, bottom, right, bottom, INK, 1.2))
    mid = (top + bottom) / 2
    parts.append(text(14, mid, f"Temperature ({tunit})", FS + 0.5, "middle", fill=WARM, transform=f"rotate(-90 14 {mid:.1f})"))
    parts.append(text(W - 10, mid, f"Rainfall ({runit})", FS + 0.5, "middle", fill=deep(accent), transform=f"rotate(90 {W - 10:.1f} {mid:.1f})"))
    items = [("bar", fill, f"Rainfall ({runit})")]
    names = {"temp": "Temperature", "max": "Maximum temperature", "min": "Minimum temperature"}
    for kind in temps:
        items.append(("dash" if kind == "min" else "dot", WARM, f"{names[kind]} ({tunit})"))
    shown, height = legend(items, W, bottom + 42)
    parts.append(shown)
    y = bottom + 42 + height
    if totals and count == 12:
        main = temps.get("temp") or [(a + b) / 2 for a, b in zip(temps.get("max", []), temps.get("min", []))] or next(iter(temps.values()))
        facts = [
            f"Total rainfall {num(sum(rain), 1)} {runit}",
            f"Mean temperature {num(sum(main) / len(main), 1)} {tunit}",
            f"Annual range {num(max(main) - min(main), 1)} {tunit}",
        ]
        for index, fact in enumerate(facts):
            parts.append(text(W / 2 + (index - 1) * 168, y + 6, fact, FS - 1, "middle", fill=MUTE))
        y += 18
    figure(doc, opts, line_, svg(W, y + 4, parts, "Climate graph"), keys)


def monotone(points):
    count = len(points)
    if count < 3:
        return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in points)
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    slopes = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) if xs[i + 1] != xs[i] else 0 for i in range(count - 1)]
    tangents = [slopes[0]] + [0 if slopes[i - 1] * slopes[i] <= 0 else (slopes[i - 1] + slopes[i]) / 2 for i in range(1, count - 1)] + [slopes[-1]]
    for i, slope in enumerate(slopes):
        if slope == 0:
            tangents[i] = tangents[i + 1] = 0
            continue
        a, b = tangents[i] / slope, tangents[i + 1] / slope
        size = a * a + b * b
        if size > 9:
            factor = 3 / math.sqrt(size)
            tangents[i], tangents[i + 1] = factor * a * slope, factor * b * slope
    out = f"M{xs[0]:.2f},{ys[0]:.2f}"
    for i in range(count - 1):
        h = (xs[i + 1] - xs[i]) / 3
        out += f" C{xs[i] + h:.2f},{ys[i] + h * tangents[i]:.2f} {xs[i + 1] - h:.2f},{ys[i + 1] - h * tangents[i + 1]:.2f} {xs[i + 1]:.2f},{ys[i + 1]:.2f}"
    return out


def unit_metres(label):
    found = re.search(r"\((km|m|mi|ft)\)", label or "")
    return {"km": 1000, "m": 1, "mi": 1609.344, "ft": 0.3048}.get(found.group(1)) if found else None


def transect(doc, body, line_, river=False):
    keys = FIGURE_KEYS | {"x", "y", "smooth", "exaggeration"}
    opts, rows = options(doc, body, line_, keys)
    xlabel = (opts.get("x") or ("Distance from source (km)" if river else "Distance (m)")).strip()
    ylabel = (opts.get("y") or ("Height above sea level (m)" if river else "Height (m)")).strip()
    smooth = opts.flag("smooth", True)
    show_ve = opts.flag("exaggeration", True)
    points = []
    for ln in rows:
        name, content = key_value(ln.text.strip())
        where_, _, label = (content or "").partition("|")
        x, y = parse_number(name or ""), parse_number(where_.strip())
        if x is None or y is None:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'distance: height', like '120: 45 | Village')")
            continue
        points.append((x, y, label.strip()))
    if len(points) < 2:
        doc.report.error(line_.where, f"{'longprofile' if river else 'transect'} needs at least two lines like '0: 120'")
        return
    points.sort(key=lambda p: p[0])
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, x1, xstep = nice_range(min(xs), max(xs), 6, zero=False)
    x0, x1 = min(xs), max(xs)
    ylo_raw = min(ys) - (max(ys) - min(ys)) * 0.15
    y0, y1, ystep = nice_range(0 if min(ys) >= 0 and min(ys) < (max(ys) - min(ys)) * 0.6 else ylo_raw, max(ys) + (max(ys) - min(ys)) * 0.08, 5, zero=False)
    labelled = [p for p in points if p[2]]
    band = 0.0
    left, right = 56.0, W - 14.0
    top = 14.0
    plot_h = 200.0
    rows_needed = 0
    if labelled:
        placed, ends = [], []
        for p in labelled:
            px = left + (p[0] - x0) / (x1 - x0) * (right - left)
            width = tw(p[2], FS - 1)
            start = min(max(px - width / 2, 2), W - 2 - width)
            row_index = 0
            while row_index < len(ends) and ends[row_index] > start - 6:
                row_index += 1
            if row_index == len(ends):
                ends.append(0)
            ends[row_index] = start + width
            placed.append((p, px, start, row_index))
        rows_needed = len(ends)
        band = rows_needed * 15 + 8
    top += band
    bottom = top + plot_h
    px = lambda v: left + (v - x0) / (x1 - x0) * (right - left)
    py = lambda v: bottom - (v - y0) / (y1 - y0) * plot_h
    parts = []
    for value in ticks_of(y0, y1, ystep):
        y = py(value)
        parts.append(line(left, y, right, y, GRID, 0.8))
        parts.append(line(left - 4, y, left, y, INK, 1))
        parts.append(text(left - 8, y + 4, num(value, 2), FS, "end"))
    for value in ticks_of(math.ceil(x0 / xstep - 1e-9) * xstep, x1, xstep):
        if value < x0 - 1e-9:
            continue
        x = px(value)
        parts.append(line(x, bottom, x, bottom + 4, INK, 1))
        parts.append(text(x, bottom + 18, num(value, 2), FS, "middle"))
    screen = [(px(x), py(y)) for x, y, _ in points]
    curve = monotone(screen) if smooth else "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in screen)
    ground = curve + f" L{screen[-1][0]:.2f},{bottom:.2f} L{screen[0][0]:.2f},{bottom:.2f} Z"
    parts.append(path(ground, fill=tint(OCHRE, 0.84), stroke="none", sw=0))
    parts.append(path(curve, stroke=INK, sw=1.8))
    if labelled:
        for p, x, start, row_index in placed:
            y_text = 14 + row_index * 15 + 10
            surface = py(p[1])
            parts.append(line(x, y_text + 4, x, surface - 3, MUTE, 0.7, "2 2"))
            parts.append(circle(x, surface, 2.4, INK))
            parts.append(text(start, y_text, p[2], FS - 1))
    parts.append(line(left, top, left, bottom, INK, 1.2))
    parts.append(line(left, bottom, right, bottom, INK, 1.2))
    parts.append(text((left + right) / 2, bottom + 38, xlabel, FS + 0.5, "middle"))
    mid = (top + bottom) / 2
    parts.append(text(13, mid, ylabel, FS + 0.5, "middle", transform=f"rotate(-90 13 {mid:.1f})"))
    xm, ym = unit_metres(xlabel), unit_metres(ylabel)
    if show_ve and xm and ym:
        ratio = (plot_h / ((y1 - y0) * ym)) / ((right - left) / ((x1 - x0) * xm))
        if ratio >= 1.5:
            shown = f"{ratio:.0f}" if ratio >= 10 else f"{ratio:.1f}".rstrip("0").rstrip(".")
            parts.append(text(right, bottom + 38, f"Vertical exaggeration ×{shown}", FS - 1, "end", fill=MUTE, italic=True))
    figure(doc, opts, line_, svg(W, bottom + 48, parts, "Cross-section"), keys)


def direction_of(name):
    key = name.strip().lower()
    if key in DIRECTION_WORDS:
        return DIRECTION_WORDS[key]
    upper = name.strip().upper()
    return upper if upper in DIRECTIONS else None


def windrose(doc, body, line_):
    keys = FIGURE_KEYS | {"bands", "calm", "unit"}
    opts, rows = options(doc, body, line_, keys)
    unit = (opts.get("unit") or "%").strip()
    bands = [part.strip() for part in re.split(r"\s*[|,\u060c]\s*", opts.get("bands") or "") if part.strip()]
    calm = parse_number(opts.get("calm") or "") if opts.get("calm") else None
    data = {}
    for ln in rows:
        name, content = key_value(ln.text.strip())
        found = direction_of(name or "")
        values = numbers_in(content or "")
        if found is None or not values:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'N: 12' or 'NE: 3, 5, 2' with a compass point)")
            continue
        data[found] = values
    if len(data) < 2:
        doc.report.error(line_.where, "windrose needs lines like 'N: 12', one per compass point")
        return
    count = max(len(v) for v in data.values())
    if bands and len(bands) != count:
        doc.report.error(line_.where, f"bands names {len(bands)} speeds but the lines have {count} numbers")
        bands = []
    sixteen = any(len(d) == 3 for d in data)
    eight = sixteen or any(len(d) == 2 for d in data)
    used = DIRECTIONS if sixteen else DIRECTIONS[::2] if eight else DIRECTIONS[::4]
    accent = accent_of(doc)
    colours = ramp(accent, count)
    peak = max(sum(v) for v in data.values())
    _, top_value, step = nice_range(0, peak, 4)
    cx, cy, radius = W / 2, 172.0, 138.0
    hole = 16.0 if calm is not None else 0.0
    scale = (radius - hole) / top_value
    parts = []
    for value in ticks_of(step, top_value, step):
        parts.append(circle(cx, cy, hole + value * scale, "none", GRID, 0.9))
    for index in range(len(used)):
        angle = math.radians(index * 360 / len(used))
        parts.append(line(cx + hole * math.sin(angle), cy - hole * math.cos(angle), cx + radius * math.sin(angle), cy - radius * math.cos(angle), GRID, 0.8))
    width = 360 / len(used) * (0.62 if len(used) >= 16 else 0.7)
    for name, values in data.items():
        centre = DIRECTIONS.index(name) * 22.5
        start = hole
        for band, value in enumerate(values):
            end = start + value * scale
            if value > 0:
                parts.append(path(wedge(cx, cy, start, end, centre - width / 2, centre + width / 2), fill=colours[band], stroke="#ffffff", sw=0.8))
            start = end
    for value in ticks_of(step, top_value, step):
        r = hole + value * scale
        angle = math.radians(180 / len(used))
        parts.append(text(cx + r * math.sin(angle), cy - r * math.cos(angle) + 3, f"{num(value, 1)}{unit}", FS - 2.5, "middle", fill=MUTE, halo=True))
    for index, name in enumerate(used):
        angle = math.radians(DIRECTIONS.index(name) * 22.5)
        x, y = cx + (radius + 14) * math.sin(angle), cy - (radius + 14) * math.cos(angle) + 4
        parts.append(text(x, y, name, FS if len(name) == 1 else FS - 1.5, "middle", "bold" if len(name) == 1 else None))
    if calm is not None:
        parts.append(circle(cx, cy, hole, "#ffffff", INK, 0.9))
        parts.append(text(cx, cy + 3.5, f"{num(calm, 1)}{unit}", FS - 2.5, "middle"))
    height = cy + radius + 30
    items = []
    if calm is not None:
        items.append(("outline", INK, f"Calm {num(calm, 1)}{unit}"))
    if count > 1:
        items += [("bar", colours[i], bands[i] if bands else f"Band {i + 1}") for i in range(count)]
    if items:
        shown, used_h = legend(items, W, height + 4)
        parts.append(shown)
        height += used_h + 4
    figure(doc, opts, line_, svg(W, height, parts, "Wind rose"), keys, "70%")


def wedge(cx, cy, r0, r1, a0, a1):
    def spot(r, a):
        t = math.radians(a)
        return cx + r * math.sin(t), cy - r * math.cos(t)

    p1, p2, p3 = spot(r1, a0), spot(r1, a1), spot(r0, a1)
    out = f"M{p1[0]:.2f},{p1[1]:.2f} A{r1:.2f},{r1:.2f} 0 0 1 {p2[0]:.2f},{p2[1]:.2f} L{p3[0]:.2f},{p3[1]:.2f}"
    if r0 > 0:
        p4 = spot(r0, a0)
        out += f" A{r0:.2f},{r0:.2f} 0 0 0 {p4[0]:.2f},{p4[1]:.2f}"
    return out + " Z"


def kite(doc, body, line_):
    keys = FIGURE_KEYS | {"at", "x", "unit", "scale"}
    opts, rows = options(doc, body, line_, keys)
    unit = (opts.get("unit") or "%").strip()
    xlabel = (opts.get("x") or "Distance along transect (m)").strip()
    species = []
    for ln in rows:
        name, content = key_value(ln.text.strip())
        values = numbers_in(content or "")
        if name is None or not values:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'Heather: 0, 20, 40, 10')")
            continue
        species.append((name, values))
    if not species:
        doc.report.error(line_.where, "kite needs lines like 'Heather: 0, 20, 40, 10'")
        return
    count = max(len(v) for _, v in species)
    stations = numbers_in(opts.get("at") or "") if opts.get("at") else list(range(count))
    if stations is None or len(stations) != count:
        doc.report.error(line_.where, f"at must list {count} distances, one for each number in a line")
        return
    accent = accent_of(doc)
    peak = max(max(v) for _, v in species)
    scale_value = parse_number(opts.get("scale") or "") or nice_range(0, peak / 2, 1)[1]
    label_w = min(150.0, max(tw(name, FS) for name, _ in species) + 14)
    left, right = label_w + 6, W - 12.0
    band = 42.0
    top = 8.0
    bottom = top + band * len(species)
    lo, hi = min(stations), max(stations)
    px = lambda v: left + 10 + (v - lo) / ((hi - lo) or 1) * (right - left - 20)
    half = (band - 8) / 2
    parts = []
    for index, (name, values) in enumerate(species):
        mid = top + band * (index + 0.5)
        parts.append(line(left, top + band * (index + 1), right, top + band * (index + 1), GRID, 0.8))
        parts.append(lines_of(label_w, mid + 4 - (len(wrap(name, label_w - 10)) - 1) * 7, wrap(name, label_w - 10), FS, 14, anchor="end"))
        parts.append(line(left + 10, mid, right - 10, mid, HAIR, 0.6))
        upper = [(px(stations[i]), mid - min(v, peak) / peak * half) for i, v in enumerate(values)]
        lower = [(px(stations[i]), mid + min(v, peak) / peak * half) for i, v in enumerate(values)]
        if any(v > 0 for v in values):
            parts.append(poly(upper + lower[::-1], tint(accent, 0.35), accent, 0.9))
    for value in stations:
        x = px(value)
        parts.append(line(x, bottom, x, bottom + 4, INK, 1))
        parts.append(text(x, bottom + 17, num(value, 2), FS - 1, "middle"))
    parts.append(line(left, top, left, bottom, INK, 1.2))
    parts.append(line(left, bottom, right, bottom, INK, 1.2))
    parts.append(text((left + right) / 2, bottom + 36, xlabel, FS + 0.5, "middle"))
    key_h = scale_value / peak * half * 2
    kx, ky = right - 4, bottom + 36 - key_h / 2
    parts.append(line(kx, ky, kx, ky + key_h, INK, 1.2))
    parts.append(line(kx - 3, ky, kx + 3, ky, INK, 1.2))
    parts.append(line(kx - 3, ky + key_h, kx + 3, ky + key_h, INK, 1.2))
    parts.append(text(kx - 8, ky + key_h / 2 + 4, f"Scale: {num(scale_value, 1)}{unit}", FS - 1, "end", fill=MUTE))
    figure(doc, opts, line_, svg(W, max(bottom + 48, ky + key_h + 8), parts, "Kite diagram"), keys)


def ternary(doc, body, line_):
    keys = FIGURE_KEYS | {"a", "b", "c", "grid"}
    opts, rows = options(doc, body, line_, keys)
    names = [(opts.get(k) or k.upper()).strip() for k in ("a", "b", "c")]
    grid_step = parse_number(opts.get("grid") or "10") or 10
    points = []
    for ln in rows:
        name, content = key_value(ln.text.strip())
        values = numbers_in(content or "")
        if name is None or values is None or len(values) != 3 or min(values) < 0:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'Sample 1: 40, 40, 20')")
            continue
        total = sum(values)
        if total <= 0:
            doc.report.error(ln.where, f"the three numbers for '{name}' add up to zero")
            continue
        if abs(total - 100) > 1.5:
            doc.report.warn(ln.where, f"'{name}' adds up to {num(total, 1)}, so it is shown as shares of 100")
        points.append((name, [v / total for v in values]))
    if not points:
        doc.report.error(line_.where, "ternary needs lines like 'Sample 1: 40, 40, 20' (three parts that make 100)")
        return
    accent = accent_of(doc)
    side = 340.0
    height = side * math.sqrt(3) / 2
    bx, by = (W - side) / 2, 30 + height
    A, B, C = (bx + side / 2, by - height), (bx, by), (bx + side, by)

    def at(a, b, c):
        return a * A[0] + b * B[0] + c * C[0], a * A[1] + b * B[1] + c * C[1]

    parts = []
    k = grid_step
    while k < 100 - 1e-9:
        f = k / 100
        for p, q in ((at(f, 1 - f, 0), at(f, 0, 1 - f)), (at(1 - f, f, 0), at(0, f, 1 - f)), (at(1 - f, 0, f), at(0, 1 - f, f))):
            parts.append(line(p[0], p[1], q[0], q[1], GRID, 0.8))
        k += grid_step
    parts.append(poly([A, B, C], "none", INK, 1.3))
    for value in range(20 if grid_step <= 10 else int(grid_step), 101, 20 if grid_step <= 10 else int(grid_step)):
        f = value / 100
        p = at(f, 1 - f, 0)
        parts.append(line(p[0], p[1], p[0] - 5, p[1], INK, 1))
        parts.append(text(p[0] - 8, p[1] + 4, str(value), FS - 1.5, "end"))
        p = at(0, f, 1 - f)
        parts.append(line(p[0], p[1], p[0] - 2.5, p[1] + 4.3, INK, 1))
        parts.append(text(p[0] - 3, p[1] + 16, str(value), FS - 1.5, "middle"))
        p = at(1 - f, 0, f)
        parts.append(line(p[0], p[1], p[0] + 2.5, p[1] - 4.3, INK, 1))
        parts.append(text(p[0] + 6, p[1] - 4, str(value), FS - 1.5))
    parts.append(text(A[0], A[1] - 10, f"{names[0]} (%)", FS + 0.5, "middle", "bold"))
    parts.append(text(B[0] - 4, B[1] + 34, f"{names[1]} (%)", FS + 0.5, "start", "bold"))
    parts.append(text(C[0] + 4, C[1] + 34, f"{names[2]} (%)", FS + 0.5, "end", "bold"))
    placer = Placer(0, 0, W, by + 44)
    spots = []
    for name, (a, b, c) in points:
        x, y = at(a, b, c)
        placer.block(x - 4, y - 4, x + 4, y + 4)
        spots.append((name, x, y))
    for name, x, y in spots:
        parts.append(circle(x, y, 4, accent, "#ffffff", 1.2))
        parts.append(placer.put(x, y, 4, name, FS - 1))
    figure(doc, opts, line_, svg(W, by + 44, parts, "Triangular graph"), keys, "76%")


def hydrograph(doc, body, line_):
    keys = FIGURE_KEYS | {"time", "rain", "flow", "labels"}
    opts, rows = options(doc, body, line_, keys)
    xlabel = (opts.get("time") or "Time from start of storm (hours)").strip()
    rlabel = (opts.get("rain") or "Rainfall (mm)").strip()
    flabel = (opts.get("flow") or "Discharge (cumecs)").strip()
    marks = opts.flag("labels", True)
    data = []
    for ln in rows:
        name, content = key_value(ln.text.strip())
        when = parse_number(name or "")
        values = numbers_in(content or "")
        if when is None or values is None or len(values) != 2:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'time: rainfall, discharge', like '6: 4.5, 12')")
            continue
        data.append((when, values[0], values[1]))
    if len(data) < 3:
        doc.report.error(line_.where, "hydrograph needs at least three lines like '0: 2, 5' (time: rainfall, discharge)")
        return
    data.sort()
    accent = accent_of(doc)
    times = [d[0] for d in data]
    t0, t1 = times[0], times[-1]
    pitch = min(b - a for a, b in zip(times, times[1:])) or 1
    _, fhi, fstep = nice_range(0, max(d[2] for d in data) * 1.12, 5)
    count = round(fhi / fstep)
    rstep = nice_range(0, max(max(d[1] for d in data) * 2.0 / count, 0.1), 1)[2]
    rhi = rstep * count
    left, right, top = 54.0, W - 56.0, 18.0
    plot_h = 230.0
    bottom = top + plot_h
    span = (t1 - t0) + pitch
    px = lambda t: left + (t - t0 + pitch / 2) / span * (right - left)
    fy = lambda v: bottom - v / fhi * plot_h
    ry = lambda v: bottom - v / rhi * plot_h
    parts = []
    for k in range(count + 1):
        y = bottom - k * plot_h / count
        parts.append(line(left, y, right, y, GRID, 0.8))
        parts.append(line(left - 4, y, left, y, INK, 1))
        parts.append(line(right, y, right + 4, y, INK, 1))
        parts.append(text(left - 8, y + 4, num(k * fstep, 2), FS, "end"))
        parts.append(text(right + 8, y + 4, num(k * rstep, 2), FS))
    bar_w = (right - left) / span * pitch * 0.8
    bars = tint(accent, 0.55)
    for when, rain, _ in data:
        if rain > 0:
            parts.append(rect(px(when) - bar_w / 2, ry(rain), bar_w, bottom - ry(rain), bars))
    flow = [(px(when), fy(q)) for when, _, q in data]
    parts.append(path(monotone(flow), stroke=accent, sw=2.2))
    xstep = nice_range(0, t1 - t0, 8)[2]
    value = math.ceil(t0 / xstep - 1e-9) * xstep
    while value <= t1 + 1e-9:
        x = px(value)
        parts.append(line(x, bottom, x, bottom + 4, INK, 1))
        parts.append(text(x, bottom + 18, num(value, 2), FS, "middle"))
        value += xstep
    parts.append(line(left, top, left, bottom, INK, 1.2))
    parts.append(line(right, top, right, bottom, INK, 1.2))
    parts.append(line(left, bottom, right, bottom, INK, 1.2))
    if marks:
        rain_peak = max(data, key=lambda d: d[1])
        flow_peak = max(data, key=lambda d: d[2])
        xr, xf = px(rain_peak[0]), px(flow_peak[0])
        level = top + 14
        parts.append(line(xr, level - 4, xr, ry(rain_peak[1]) - 2, MUTE, 0.8, "3 2"))
        parts.append(line(xf, level - 4, xf, fy(flow_peak[2]) - 4, MUTE, 0.8, "3 2"))
        lag = flow_peak[0] - rain_peak[0]
        if xf - xr > 18:
            parts.append(arrow(xr, level, xf, level, INK, 0.9, 5, both=True))
            unit = "h" if "hour" in xlabel.lower() or "(h)" in xlabel.lower() else "min" if "min" in xlabel.lower() else "days" if "day" in xlabel.lower() else ""
            parts.append(text((xr + xf) / 2, level - 6, f"Lag time {num(lag, 2)} {unit}".strip(), FS - 1, "middle", halo=True))
        parts.append(text(xf + 6, fy(flow_peak[2]) - 2, "Peak discharge", FS - 1.5, fill=MUTE, italic=True, halo=True))
        peak_index = data.index(flow_peak)
        if 0 < peak_index:
            mid = data[max(0, peak_index // 2 + (1 if peak_index > 1 else 0))]
            rise = (px(mid[0]), fy(mid[2]))
            parts.append(text(rise[0] + 9, rise[1] + 6, "Rising limb", FS - 1.5, fill=MUTE, italic=True, halo=True))
        if peak_index < len(data) - 2:
            mid = data[(peak_index + len(data)) // 2]
            parts.append(text(px(mid[0]) + 8, fy(mid[2]) - 6, "Falling limb", FS - 1.5, fill=MUTE, italic=True, halo=True))
    mid_y = (top + bottom) / 2
    parts.append(text(14, mid_y, flabel, FS + 0.5, "middle", fill=deep(accent), transform=f"rotate(-90 14 {mid_y:.1f})"))
    parts.append(text(W - 10, mid_y, rlabel, FS + 0.5, "middle", fill=MUTE, transform=f"rotate(90 {W - 10:.1f} {mid_y:.1f})"))
    parts.append(text((left + right) / 2, bottom + 38, xlabel, FS + 0.5, "middle"))
    shown, used = legend([("line", accent, flabel), ("bar", bars, rlabel)], W, bottom + 58)
    parts.append(shown)
    figure(doc, opts, line_, svg(W, bottom + 58 + used, parts, "Storm hydrograph"), keys)


BIRTH = [(0, 37), (0.5, 39), (1, 37.5), (1.5, 38.5), (2, 38), (2.4, 35), (2.8, 26), (3.2, 18), (3.6, 15), (4, 13.5), (4.5, 12), (5, 9.5)]
DEATH = [(0, 35), (0.3, 38), (0.65, 33), (1, 36.5), (1.25, 33), (1.6, 24), (2, 17), (2.5, 13.5), (3, 12), (3.5, 11), (4, 10.5), (4.5, 11.5), (5, 13)]
TOTAL = [(0, 4), (1, 5), (1.5, 7), (2, 11), (2.5, 18), (3, 28), (3.5, 36), (4, 40.5), (4.5, 42), (5, 40.5)]


def smooth(points):
    out = f"M{points[0][0]:.2f},{points[0][1]:.2f}"
    for i in range(len(points) - 1):
        p0 = points[i - 1] if i else points[i]
        p1, p2 = points[i], points[i + 1]
        p3 = points[i + 2] if i + 2 < len(points) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out += f" C{c1[0]:.2f},{c1[1]:.2f} {c2[0]:.2f},{c2[1]:.2f} {p2[0]:.2f},{p2[1]:.2f}"
    return out


def curve_at(points, x):
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        if xa <= x <= xb:
            return ya + (yb - ya) * (x - xa) / ((xb - xa) or 1)
    return points[-1][1]


def dtm(doc, body, line_):
    keys = FIGURE_KEYS | {"stages", "mark", "names", "population"}
    opts, rows = options(doc, body, line_, keys)
    stages = int(opts.number("stages", 5) or 5)
    if stages not in (4, 5):
        doc.report.error(line_.where, "stages must be 4 or 5")
        stages = 5
    mark = int(opts.number("mark", 0) or 0)
    titled = opts.flag("names", True)
    total_line = opts.flag("population", True)
    places = {}
    for ln in rows:
        name, content = key_value(ln.text.strip())
        stage = parse_number(content or "")
        if name is None or stage is None or not 1 <= stage <= stages:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'Niger: 2', a place and its stage 1 to {stages})")
            continue
        places.setdefault(int(stage), []).append(name)
    accent = accent_of(doc)
    left, right = 52.0, W - 30.0
    top = 44.0 if titled else 26.0
    plot_h = 220.0
    bottom = top + plot_h
    unit = (right - left) / stages
    px = lambda s: left + s * unit
    py = lambda v: bottom - v / 50 * plot_h
    cut = lambda pts: [(x, y) for x, y in pts if x <= stages + 1e-9]
    birth, death, total = cut(BIRTH), cut(DEATH), cut(TOTAL)
    parts = []
    if 1 <= mark <= stages:
        parts.append(rect(px(mark - 1), top, unit, plot_h, tint(accent, 0.9)))
    for value in range(0, 51, 10):
        y = py(value)
        parts.append(line(left, y, right, y, GRID, 0.8))
        parts.append(line(left - 4, y, left, y, INK, 1))
        parts.append(text(left - 8, y + 4, str(value), FS, "end"))
    xs = [i / 20 for i in range(stages * 20 + 1)]
    upper = [(px(x), py(curve_at(birth, x))) for x in xs]
    lower = [(px(x), py(curve_at(death, x))) for x in xs]
    region = [i for i, x in enumerate(xs) if 1.3 <= x <= 3.9]
    if region:
        shape = [upper[i] for i in region] + [lower[i] for i in region][::-1]
        parts.append(poly(shape, tint(accent, 0.84)))
        parts.append(text(px(2.05), py((curve_at(birth, 2.05) + curve_at(death, 2.05)) / 2) + 4, "Natural increase", FS - 1.5, "middle", fill=deep(accent), italic=True))
    for stage in range(1, stages):
        x = px(stage)
        parts.append(line(x, top - (24 if titled else 6), x, bottom, HAIR, 0.9, "4 3"))
    for stage in range(1, stages + 1):
        x = px(stage - 0.5)
        parts.append(text(x, top - (26 if titled else 8), f"Stage {stage}", FS, "middle", "bold"))
        if titled:
            parts.append(text(x, top - 10, STAGE_NAMES[stage - 1] if stage <= 4 or stages == 5 else STAGE_NAMES[3], FS - 2, "middle", fill=MUTE, italic=True))
    if total_line:
        parts.append(path(smooth([(px(x), py(y)) for x, y in total]), stroke=INK, sw=2.4, dash="1 0"))
    parts.append(path(smooth([(px(x), py(y)) for x, y in birth]), stroke=accent, sw=2.0))
    parts.append(path(smooth([(px(x), py(y)) for x, y in death]), stroke=WARM, sw=2.0, dash="6 3"))
    parts.append(line(left, top, left, bottom, INK, 1.2))
    parts.append(line(left, bottom, right, bottom, INK, 1.2))
    mid = (top + bottom) / 2
    parts.append(text(13, mid, "Rate per 1,000 people per year", FS + 0.5, "middle", transform=f"rotate(-90 13 {mid:.1f})"))
    if total_line:
        parts.append(line(right, top, right, bottom, INK, 1.2))
        parts.append(text(W - 12, mid, "Total population", FS + 0.5, "middle", transform=f"rotate(90 {W - 12:.1f} {mid:.1f})"))
    y = bottom + 16
    deepest = 0
    for stage, names in places.items():
        for k, name in enumerate(names):
            parts.append(text(px(stage - 0.5), y + k * 14, name, FS - 1, "middle"))
        deepest = max(deepest, len(names))
    y += deepest * 14 + 10
    items = [("line", accent, "Birth rate"), ("dash", WARM, "Death rate")]
    if total_line:
        items.append(("line", INK, "Total population"))
    shown, used = legend(items, W, y)
    parts.append(shown)
    figure(doc, opts, line_, svg(W, y + used, parts, "Demographic transition model"), keys)


def place_events(events):
    spans, leaders, placed, crossings = [], [], [], 0
    for x, when, label, width in events:
        starts = [s for s in (x - 4, x + 4 - width) if 2 <= s and s + width <= W - 2] or [min(max(x - 4, 2), W - 2 - width)]
        found, fallback = None, None
        for row in range(len(spans) + 1):
            crossed = any(a - 3 <= x <= b + 3 for above in spans[:row] for a, b in above)
            for start in starts:
                busy = row < len(spans) and any(not (start + width + 8 <= a or start - 8 >= b) for a, b in spans[row])
                blocked = any(start - 3 <= lx <= start + width + 3 and deep_row > row for lx, deep_row in leaders)
                if busy or blocked:
                    continue
                fallback = fallback or (row, start)
                if not crossed:
                    found = (row, start)
                    break
            if found:
                break
        row, start = found or fallback or (len(spans), starts[0])
        if not found:
            crossings += 1 + sum(max(0.0, min(x - a, b - x)) for above in spans[:row] for a, b in above)
        while len(spans) <= row:
            spans.append([])
        spans[row].append((start, start + width))
        leaders.append((x, row))
        placed.append((x, when, label, row, start))
    return crossings, spans, placed


def year_of(token):
    token = token.strip()
    if token.lower() in {"now", "present", "today"}:
        return None, False
    bce = bool(re.search(r"\bBCE?\b", token, re.I))
    digits = re.search(r"-?\d+", token)
    value = int(digits.group())
    return (-abs(value) if bce or value < 0 else value), bce


def year_label(value, era):
    if value < 0:
        return f"{-value} {era}"
    if value == 0:
        return "0"
    return str(value)


def timescale(doc, body, line_):
    keys = FIGURE_KEYS | {"from", "to", "step"}
    opts, rows = options(doc, body, line_, keys)
    periods, events, era, group = [], [], "BC", ""
    for ln in rows:
        heading = re.match(r"^#+\s*(.*)$", ln.text.strip())
        if heading:
            group = heading.group(1).strip()
            continue
        name, content = key_value(ln.text.strip())
        found = SPAN.match((name or "").strip())
        if found is None or not content:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write '1588: Spanish Armada' or '1485-1603: Tudors')")
            continue
        start, bce = year_of(found.group(1))
        if re.search(r"BCE", name, re.I):
            era = "BCE"
        if found.group(2):
            end, _ = year_of(found.group(2))
            if end is None:
                end = date.today().year
            if end < start:
                doc.report.error(ln.where, f"'{name}' ends before it starts")
                continue
            periods.append((start, end, content, group))
        else:
            events.append((start, content, name))
    if not periods and not events:
        doc.report.error(line_.where, "timescale needs lines like '1485-1603: Tudors' or '1588: Spanish Armada'")
        return
    years = [p[0] for p in periods] + [p[1] for p in periods] + [e[0] for e in events]
    low = parse_number(opts.get("from") or "") if opts.get("from") else min(years)
    high = parse_number(opts.get("to") or "") if opts.get("to") else max(years)
    if low is None or high is None or high <= low:
        low, high = min(years), max(years) + (1 if max(years) == min(years) else 0)
    pad = (high - low) * 0.03
    step = parse_number(opts.get("step") or "") if opts.get("step") else None
    _, _, auto = nice_range(low, high, 7, zero=False)
    step = step or auto
    low, high = low - pad, high + pad
    accent = accent_of(doc)
    left, right = 16.0, W - 16.0
    px = lambda v: left + (v - low) / (high - low) * (right - left)
    band = 22.0
    blocks, order = {}, []
    for start, end, label, group in periods:
        if group not in blocks:
            blocks[group] = []
            order.append(group)
        blocks[group].append((start, end, label))
    stacked, lanes_used = [], 0
    for group in reversed(order):
        lanes = []
        for start, end, label in sorted(blocks[group], key=lambda p: (p[0], -p[1])):
            x1, x2 = px(start), px(end)
            width = tw(label, FS - 1)
            if width + 10 <= x2 - x1:
                where, span = "inside", (x1, x2)
            elif x2 + width + 8 <= right:
                where, span = "right", (x1, x2 + width + 8)
            else:
                where, span = "left", (x1 - width - 8, x2)
            lane = 0
            while lane < len(lanes) and any(not (span[1] + 3 <= a or span[0] - 3 >= b) for a, b in lanes[lane]):
                lane += 1
            if lane == len(lanes):
                lanes.append([])
            lanes[lane].append(span)
            stacked.append((x1, x2, label, lanes_used + lane, where))
        top_lane = lanes_used + len(lanes)
        if group:
            stacked.append((None, None, group, top_lane, "title"))
            top_lane += 0.75
        lanes_used = top_lane
    axis = 10 + lanes_used * band + 8
    parts = []
    shade_ = tint(accent, 0.7)
    for x1, x2, label, lane, where in stacked:
        y = axis - 8 - (lane + 1) * band + 4
        if where == "title":
            parts.append(text(left, y + band - 8, label, FS - 1.5, weight="bold", fill=MUTE))
            continue
        parts.append(rect(x1, y, max(x2 - x1, 2), band - 6, shade_, accent, 0.8))
        if where == "inside":
            parts.append(text((x1 + x2) / 2, y + (band - 6) / 2 + 4, label, FS - 1, "middle"))
        elif where == "right":
            parts.append(text(x2 + 5, y + (band - 6) / 2 + 4, label, FS - 1))
        else:
            parts.append(text(x1 - 5, y + (band - 6) / 2 + 4, label, FS - 1, "end"))
    parts.append(line(left, axis, right, axis, INK, 1.3))
    value = math.ceil(low / step - 1e-9) * step
    while value <= high + 1e-9:
        x = px(value)
        parts.append(line(x, axis, x, axis + 5, INK, 1))
        parts.append(text(x, axis + 18, year_label(int(round(value)), era), FS - 1, "middle", fill=MUTE))
        value += step
    row_y = axis + 40
    sized = [(px(when), when, label, tw(label, FS - 1) + tw(year_label(when, era), FS - 1, True) + 8) for when, label, _ in events]
    tries = [place_events(sorted(sized, key=lambda e: e[1] * sign)) for sign in (1, -1)]
    _, spans, placed = min(tries, key=lambda t: (t[0], len(t[1])))
    for x, when, label, row, start in placed:
        y = row_y + row * 17
        parts.append(line(x, axis, x, y - 10, MUTE, 0.7))
        parts.append(circle(x, axis, 3.2, accent, "#ffffff", 1))
        parts.append(el("text", f'<tspan font-weight="bold">{year_label(when, era)}</tspan> {esc(label)}', x=start, y=y, font_size=FS - 1, fill=INK))
    height = row_y + len(spans) * 17 if events else axis + 26
    figure(doc, opts, line_, svg(W, height, parts, "Timeline"), keys, "100%")
