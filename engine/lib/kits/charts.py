import math
import re

from . import FIGURE_KEYS
from .charts_draw import (
    FS,
    GREEN,
    GRID,
    HAIR,
    INK,
    MUTE,
    RED,
    TRACK,
    DASH,
    Numbers,
    Scale,
    Svg,
    axis_lines,
    colour_list,
    dark,
    keep_apart,
    legend,
    legend_height,
    marker,
    matched,
    mix,
    n,
    palette,
    sankey_layout,
    seats,
    squarify,
    thin,
    tick_width,
    tint,
    tw,
    value_axis,
    value_of,
    wrap_words,
    years,
)
from .drawing import Placer
from ..tables import parse_pipe, read_delimited, read_file
from ..util import Options, css_length, length_px, resolve, suggest

COMMENT = re.compile(r"^\s*(%%|//(\s|$))")
DATA = {"src", "file", "csv", "data", "path", "sheet"}
NUM = {"decimals", "prefix", "unit"}
BASE = FIGURE_KEYS | NUM | {"colors"}
AXES = {"xlabel", "ylabel", "legend", "ratio", "grid", "min", "max"}
YES = {"yes", "true", "on", "1", "y"}

STACKED_KEYS = BASE | DATA | AXES | {"direction", "percent", "labels", "total"}
AREA_KEYS = BASE | DATA | AXES | {"stacked", "percent", "mark", "band"}
COMBO_KEYS = (
    BASE
    | DATA
    | AXES
    | {"line", "right", "y2label", "right-unit", "labels", "mark", "band"}
)
RADAR_KEYS = BASE | DATA | {"max", "levels", "fill", "legend", "values"}
HEAT_KEYS = (
    BASE | DATA | {"values", "scheme", "min", "max", "mid", "key", "xlabel", "ylabel"}
)
SLOPE_KEYS = BASE | DATA | {"highlight", "values"}
DOT_KEYS = BASE | DATA | {"sort", "values", "xlabel", "legend", "min", "max"}
MULTI_KEYS = BASE | DATA | {"cols", "kind", "same-scale", "context", "ylabel", "ratio"}
CANDLE_KEYS = BASE | DATA | {"ylabel", "xlabel", "style", "ratio", "min", "max"}
PYRAMID_KEYS = BASE | DATA | {"percent", "xlabel", "legend"}
LIKERT_KEYS = BASE | DATA | {"sort", "values", "legend"}
TABLE_KEYS = (
    FIGURE_KEYS | NUM | DATA | {"total", "average", "shade", "best", "size", "note"}
)
BUBBLE_KEYS = BASE | DATA | AXES | {"size-label", "labels", "xlog", "ylog"}
SPARK_KEYS = FIGURE_KEYS | NUM | {"period", "change", "show", "note"}
FALL_KEYS = BASE | AXES | {"labels", "connectors"}
FUNNEL_KEYS = BASE | {"percent"}
PARETO_KEYS = BASE | AXES | {"cutoff", "labels"}
LOLLI_KEYS = BASE | {"sort", "values", "xlabel", "min", "max"}
WAFFLE_KEYS = BASE | {"total", "split", "legend"}
PROGRESS_KEYS = BASE | {"values", "total"}
BULLET_KEYS = BASE | {"same-scale"}
GAUGE_KEYS = BASE | {"value", "label", "min", "max", "bands", "target"}
TREE_KEYS = BASE | {"values", "percent", "ratio"}
SANKEY_KEYS = BASE | {"values", "ratio"}
STAT_KEYS = FIGURE_KEYS | {"cols"}
COMPARE_KEYS = FIGURE_KEYS | DATA | {"best", "key", "size"}
RATING_KEYS = FIGURE_KEYS | {"out-of", "shape", "values"}
SEAT_KEYS = BASE | {"majority", "legend"}
RANGE_KEYS = BASE | AXES | {"direction", "values"}

TICK = "M3 8.5l3.2 3.2L13 4.6"
CROSS = "M4.2 4.2l7.6 7.6M11.8 4.2l-7.6 7.6"
TRUE_WORDS = {"yes", "y", "true", "x", "✓", "✔", "tick", "included", "full", "1"}
FALSE_WORDS = {"no", "n", "false", "✗", "✘", "-", "–", "cross", "none", "0"}
PART_WORDS = {"partial", "partly", "some", "half", "limited", "~", "◐"}
HARVEY = {
    "empty": 0,
    "quarter": 0.25,
    "half": 0.5,
    "three-quarters": 0.75,
    "three quarters": 0.75,
    "full": 1,
}


class Ctx:
    def __init__(self, doc, opts, rest, line, keys, name, default_width=None):
        self.doc, self.opts, self.rest, self.line, self.keys, self.name = (
            doc,
            opts,
            rest,
            line,
            keys,
            name,
        )
        self.where = line.where
        wrap = (opts.get("wrap") or "").strip().lower() in {"left", "right"}
        self.default = (
            "40%" if wrap else default_width or doc.cfg.get("image-width", "86%")
        )
        css = css_length(opts.get("width") or self.default) or self.default
        self.width = max(160.0, round(length_px(css, doc.text_width_px())))
        self.accent = doc.cfg.get("accent") or "#1f4e79"
        decimals = opts.get("decimals")
        places = None
        if decimals is not None:
            if decimals.strip().isdigit() and int(decimals) <= 8:
                places = int(decimals)
            else:
                self.error(
                    f"decimals must be a whole number from 0 to 8, not '{decimals}'"
                )
        self.fmt = Numbers(places, opts.get("prefix") or "", opts.get("unit") or "")
        self.given = colour_list(opts.get("colors") or "")
        bad = [
            part
            for part in re.split(r"\s*,\s*", opts.get("colors") or "")
            if part and part not in self.given
        ]
        if bad:
            self.error(f"colors must be like #1f4e79 or red, not '{bad[0]}'")

    def error(self, message, where=None):
        self.doc.report.error(where or self.where, message)

    def warn(self, message, where=None):
        self.doc.report.warn(where or self.where, message)

    def colours(self, count):
        return palette(self.accent, self.given, count)

    def flag(self, key, default=False):
        return self.opts.flag(key, default)

    def text(self, key, default=""):
        value = self.opts.get(key)
        return default if value is None else value.strip()

    def number(self, key, default=None):
        raw = self.opts.get(key)
        if raw is None or not raw.strip():
            return default
        value = value_of(raw)
        if value is None:
            self.error(f"'{key}' must be a number, not '{raw}'")
            return default
        return value

    def choice(self, key, allowed, default):
        value = (self.opts.get(key) or default).strip().lower()
        if value not in allowed:
            self.error(f"{key} must be {' or '.join(sorted(allowed))}, not '{value}'")
            return default
        return value

    def ratio(self, default):
        raw = self.opts.get("ratio")
        if not raw:
            return default
        try:
            if ":" in raw:
                a, b = raw.split(":")
                value = float(a) / float(b)
            else:
                value = float(raw)
        except (ValueError, ZeroDivisionError):
            self.error(f"ratio must look like 16:9 or 1.6, not '{raw}'")
            return default
        return min(max(value, 0.5), 4.0)


class Absolute(Numbers):
    def short(self, value, step=None, unit=True):
        return super().short(abs(value), step, unit)


def parse_marks(c, key):
    found = []
    for raw in c.opts.all(key):
        spot, _, label = raw.partition("|")
        parts = [p for p in re.split(r"\s*(?:,|\bto\b|\.\.)\s*", spot.strip()) if p]
        values = [value_of(p) for p in parts]
        if len(values) != 2 or None in values:
            c.error(
                f"'{key}' must look like {key}: 2008, 340 | label"
                if key == "mark"
                else f"'{key}' must look like {key}: 2008 to 2009 | label"
            )
            continue
        found.append((values[0], values[1], label.strip()))
    return found


def series_of(c, rows, min_series=1):
    header, body = rows[0], rows[1:]
    labels = [r[0] for r in body]
    series = []
    for j in range(1, len(header)):
        cells = [r[j] for r in body]
        values = [value_of(t) if t.strip() else None for t in cells]
        if any(v is None and t.strip() for v, t in zip(values, cells)):
            c.warn(f"column '{header[j]}' has words in it, so it is left out")
            continue
        if any(v is not None for v in values):
            series.append({"name": header[j] or f"Series {j}", "values": values})
    if len(series) < min_series:
        c.error(
            f"{c.name} needs {'a column' if min_series == 1 else f'{min_series} columns'} of numbers after the first column"
        )
        return None, None
    return labels, series


def frame_up(
    svg,
    c,
    cats,
    low,
    high,
    items,
    xlabel=None,
    ylabel=None,
    right=None,
    fixed=(None, None),
    fmt=None,
    grid=True,
):
    fmt = fmt or c.fmt
    W, H = svg.width, svg.height
    leg_h = legend_height(items, W - 20) if items else 0
    probe = Scale(low, high, 200, 5, *fixed)
    left = 14 + (18 if ylabel else 0) + tick_width(probe, fmt) + 12
    right_pad = 16
    if right:
        right_pad = 14 + (18 if right.get("label") else 0) + right["width"] + 12
    pw = W - left - right_pad
    band = pw / max(len(cats), 1)
    wrapped = [wrap_words(t, band - 6) for t in cats]
    longest = max((tw(t) for t in cats), default=0)
    two = all(len(w) <= 2 for w in wrapped) and all(
        tw(x) <= band - 2 for w in wrapped for x in w
    )
    rotate = longest > band - 6 and not two
    every = thin(cats, band) if rotate and band < 16 else 1
    label_band = (
        min(90.0, longest * 0.7 + 6)
        if rotate
        else (14.0 if two and any(len(w) == 2 for w in wrapped) else 0.0)
    )
    top = 12
    bottom = 26 + label_band + (20 if xlabel else 0) + (leg_h + 8 if leg_h else 0)
    ph = max(H - top - bottom, 40)
    scale = Scale(low, high, ph, max(3, math.floor(ph / 42)), fixed[0], fixed[1], True)
    box = (left, top, pw, ph)
    value_axis(svg, scale, box, fmt, "left", grid)
    for i, cat in enumerate(cats):
        cx = left + band * (i + 0.5)
        svg.line(cx, top + ph, cx, top + ph + 4, INK, 1)
        if i % every:
            continue
        if rotate:
            svg.text(cx + 4, top + ph + 12, cat, "end", rotate=-40)
        else:
            for k, part in enumerate(wrapped[i]):
                svg.text(cx, top + ph + 18 + k * 14, part, "middle")
    if xlabel:
        svg.text(left + pw / 2, top + ph + 40 + label_band, xlabel, "middle", FS + 0.5)
    if ylabel:
        svg.text(12, top + ph / 2, ylabel, "middle", FS + 0.5, rotate=-90)
    if leg_h:
        legend(svg, items, 10, H - leg_h - 2, W - 20)
    return box, scale, band


def frame_across(
    c,
    cats,
    low,
    high,
    items,
    pitch=26,
    xlabel=None,
    fixed=(None, None),
    fmt=None,
    extra_top=0,
    target=None,
):
    fmt = fmt or c.fmt
    W = c.width
    leg_h = legend_height(items, W - 20) if items else 0
    room = max(110.0, W * 0.3)
    wrapped = [wrap_words(t, room) for t in cats]
    longest = min(room, max((tw(x) for w in wrapped for x in w), default=0))
    if any(len(w) > 1 for w in wrapped):
        pitch = max(pitch, 30)
    left = 14 + longest + 10
    top = 10 + extra_top
    if len(cats) > 30:
        pitch = max(14.0, min(pitch, 820 / len(cats)))
    ph = pitch * len(cats)
    bottom = 26 + (20 if xlabel else 0) + (leg_h + 8 if leg_h else 0)
    H = top + ph + bottom
    svg = Svg(W, H, c.opts.get("caption") or c.name)
    pw = W - left - 20
    scale = Scale(
        low, high, pw, target or max(3, math.floor(pw / 80)), fixed[0], fixed[1], False
    )
    box = (left, top, pw, ph)
    value_axis(svg, scale, box, fmt, "bottom", True)
    for i, lines in enumerate(wrapped):
        lines = lines[:2] if len(lines) <= 2 else [lines[0], lines[1] + "…"]
        for k, part in enumerate(lines):
            svg.text(
                left - 8,
                top + pitch * (i + 0.5) + 4 + (k - (len(lines) - 1) / 2) * 13,
                part,
                "end",
            )
    if xlabel:
        svg.text(left + pw / 2, top + ph + 40, xlabel, "middle", FS + 0.5)
    if leg_h:
        legend(svg, items, 10, H - leg_h - 2, W - 20)
    return svg, box, scale


def draw_stacked(c, cats, series):
    percent = c.flag("percent")
    across = c.choice("direction", {"up", "across"}, "up") == "across"
    labels_on = c.flag("labels")
    total_on = c.flag("total")
    colours = c.colours(len(series))
    values = [[(s["values"][i] or 0.0) for s in series] for i in range(len(cats))]
    if percent:
        fixed = []
        for row in values:
            whole = sum(abs(v) for v in row) or 1
            fixed.append([v / whole * 100 for v in row])
        values = fixed
    fmt = (
        Numbers(c.fmt.decimals if c.fmt.decimals is not None else 0, "", "%")
        if percent
        else c.fmt
    )
    high = max([sum(v for v in row if v > 0) for row in values] + [0])
    low = min([sum(v for v in row if v < 0) for row in values] + [0])
    if percent:
        high, low = 100.0, min(low, 0.0)
    items = (
        [{"name": s["name"], "color": colours[k]} for k, s in enumerate(series)]
        if c.opts.get("legend", "").lower() != "none"
        else []
    )
    fixed = (c.number("min"), c.number("max", 100.0 if percent else None))
    gap = 0.34
    if across:
        svg, box, scale = frame_across(
            c,
            cats,
            low,
            high,
            items,
            30,
            c.text("xlabel") or c.text("ylabel"),
            fixed,
            fmt,
        )
        left, top, pw, ph = box
        band = ph / len(cats)
    else:
        svg = Svg(
            c.width, c.width / c.ratio(1.6), c.opts.get("caption") or "Stacked bars"
        )
        box, scale, band = frame_up(
            svg,
            c,
            cats,
            low,
            high,
            items,
            c.text("xlabel"),
            c.text("ylabel"),
            fixed=fixed,
            fmt=fmt,
            grid=c.flag("grid", True),
        )
        left, top, pw, ph = box
    thick = band * (1 - gap)
    for i, row in enumerate(values):
        start = (top if across else left) + band * i + band * gap / 2
        up, down = 0.0, 0.0
        for k, v in enumerate(row):
            if not v:
                continue
            base = up if v > 0 else down
            a, b = scale(base), scale(base + v)
            if v > 0:
                up += v
            else:
                down += v
            if across:
                svg.rect(
                    left + min(a, b),
                    start,
                    abs(b - a),
                    thick,
                    colours[k],
                    "#ffffff",
                    0.8,
                )
                size = abs(b - a)
                mid = (left + (a + b) / 2, start + thick / 2 + 4)
            else:
                svg.rect(
                    start,
                    top + min(a, b),
                    thick,
                    abs(b - a),
                    colours[k],
                    "#ffffff",
                    0.8,
                )
                size = abs(b - a)
                mid = (start + thick / 2, top + (a + b) / 2 + 4)
            text = fmt(v)
            fits = (
                tw(text, FS - 1) + 6 < (size if across else thick)
                and (thick if across else size) > FS + 2
            )
            if labels_on and fits:
                svg.text(
                    mid[0],
                    mid[1],
                    text,
                    "middle",
                    FS - 1,
                    "#ffffff" if dark(colours[k]) else INK,
                )
        if total_on and not percent:
            whole = sum(row)
            if across:
                svg.text(
                    left + scale(up) + 5,
                    start + thick / 2 + 4,
                    c.fmt(whole),
                    "start",
                    FS - 1,
                    weight="600",
                )
            else:
                svg.text(
                    start + thick / 2,
                    top + scale(up) - 5,
                    c.fmt(whole),
                    "middle",
                    FS - 1,
                    weight="600",
                )
    if across:
        zero = scale(max(scale.min, 0))
        svg.line(left + zero, top, left + zero, top + ph, INK, 1.2)
        svg.line(left, top + ph, left + pw, top + ph, INK, 1.2)
    else:
        axis_lines(svg, box)
        if scale.min < 0:
            svg.line(left, top + scale(0), left + pw, top + scale(0), INK, 1)
    return svg.markup()


def x_axis_values(c, rows):
    labels = [r[0] for r in rows[1:]]
    numeric = [value_of(t) for t in labels]
    if all(v is not None for v in numeric) and len(numeric) > 1:
        return labels, numeric
    return labels, None


def draw_xy_frame(
    c, svg, labels, xs, low, high, items, ylabel, xlabel, right=None, fixed=(None, None)
):
    W, H = svg.width, svg.height
    fmt = c.fmt
    leg_h = legend_height(items, W - 20) if items else 0
    probe = Scale(low, high, 200, 5, *fixed)
    left = 14 + (18 if ylabel else 0) + tick_width(probe, fmt) + 12
    right_pad = (
        18
        if not right
        else 14 + (18 if right.get("label") else 0) + right["width"] + 12
    )
    top = 12
    bottom = 26 + (20 if xlabel else 0) + (leg_h + 8 if leg_h else 0)
    pw, ph = W - left - right_pad, max(H - top - bottom, 40)
    scale = Scale(low, high, ph, max(3, math.floor(ph / 42)), fixed[0], fixed[1], True)
    box = (left, top, pw, ph)
    value_axis(svg, scale, box, fmt, "left", c.flag("grid", True))
    if xs is not None:
        lo, hi = min(xs), max(xs)
        xscale = Scale(lo, hi, pw, max(3, math.floor(pw / 70)), lo, hi)
        if years(xs):
            ticks = [t for t in xscale.ticks if abs(t - round(t)) < 1e-9]
            xscale.ticks = ticks or [lo, hi]
            label = lambda t: str(int(round(t)))
        else:
            label = lambda t: c.fmt.short(t, xscale.step, False)
        for t in xscale.ticks:
            x = left + xscale(t)
            svg.line(x, top + ph, x, top + ph + 4, INK, 1)
            svg.text(x, top + ph + 18, label(t), "middle")

        def at(i):
            return left + xscale(xs[i])

        def where(value):
            return left + xscale(value)

    else:
        step_w = pw / max(len(labels) - 1, 1)
        every = thin(labels, step_w)
        for i, t in enumerate(labels):
            x = left + step_w * i
            svg.line(x, top + ph, x, top + ph + 4, INK, 1)
            if i % every == 0:
                svg.text(x, top + ph + 18, t, "middle")

        def at(i):
            return left + step_w * i

        def where(value):
            for i, t in enumerate(labels):
                if value_of(t) == value or t.strip().lower() == str(value).lower():
                    return left + step_w * i
            return None

    axis_lines(svg, box)
    if xlabel:
        svg.text(left + pw / 2, top + ph + 40, xlabel, "middle", FS + 0.5)
    if ylabel:
        svg.text(12, top + ph / 2, ylabel, "middle", FS + 0.5, rotate=-90)
    if leg_h:
        legend(svg, items, 10, H - leg_h - 2, W - 20)
    return box, scale, at, where


def draw_annotations(c, svg, box, scale, where):
    left, top, pw, ph = box
    for a, b, label in parse_marks(c, "band"):
        x1, x2 = where(a), where(b)
        if x1 is None or x2 is None:
            c.warn(f"band {a:g} to {b:g} is outside the chart")
            continue
        svg.rect(min(x1, x2), top, abs(x2 - x1), ph, "#efefe9")
        if label:
            svg.text(
                (x1 + x2) / 2, top + 13, label, "middle", FS - 1, MUTE, italic=True
            )
    for x, y, label in parse_marks(c, "mark"):
        px = where(x)
        if px is None or not scale.min <= y <= scale.max:
            c.warn(f"mark {x:g}, {y:g} is outside the chart")
            continue
        py = top + scale(y)
        svg.circle(px, py, 4.2, "#ffffff", INK, 1.4)
        if label:
            anchor = "end" if px > left + pw * 0.7 else "start"
            dx = -8 if anchor == "end" else 8
            svg.text(px + dx, py - 8, label, anchor, FS - 0.5, INK, halo=True)


def draw_area(c, rows, labels, series):
    _, xs = x_axis_values(c, rows)
    stacked = c.flag("stacked", len(series) > 1)
    percent = c.flag("percent")
    colours = c.colours(len(series))
    count = len(labels)
    values = [[s["values"][i] or 0.0 for i in range(count)] for s in series]
    if percent:
        for i in range(count):
            whole = sum(abs(v[i]) for v in values) or 1
            for v in values:
                v[i] = v[i] / whole * 100
        stacked = True
        c.fmt = Numbers(c.fmt.decimals if c.fmt.decimals is not None else 0, "", "%")
    if stacked:
        tops = []
        running = [0.0] * count
        for v in values:
            running = [running[i] + v[i] for i in range(count)]
            tops.append(list(running))
        high, low = max(max(t) for t in tops), min([0.0] + [min(v) for v in values])
    else:
        high = max(max(v) for v in values)
        low = min([0.0] + [min(v) for v in values])
    if percent:
        high = 100.0
    fills = [
        tint(colours[k], 0.3) if stacked else colours[k] for k in range(len(series))
    ]
    items = (
        [{"name": s["name"], "color": fills[k]} for k, s in enumerate(series)]
        if len(series) > 1 and c.opts.get("legend", "").lower() != "none"
        else []
    )
    svg = Svg(c.width, c.width / c.ratio(1.7), c.opts.get("caption") or "Area chart")
    box, scale, at, where = draw_xy_frame(
        c,
        svg,
        labels,
        xs,
        low,
        high,
        items,
        c.text("ylabel"),
        c.text("xlabel"),
        fixed=(c.number("min"), c.number("max")),
    )
    left, top, pw, ph = box
    draw_annotations(c, svg, box, scale, where)
    clip = svg.clip(left, top - 1, pw, ph + 2)
    svg.add(f'<g clip-path="url(#{clip})">')
    below = [0.0] * count
    for k, v in enumerate(values):
        upper = tops[k] if stacked else v
        floor = below if stacked else [max(scale.min, 0.0)] * count
        line = " ".join(
            f"{'M' if i == 0 else 'L'}{n(at(i))} {n(top + scale(upper[i]))}"
            for i in range(count)
        )
        back = " ".join(
            f"L{n(at(i))} {n(top + scale(floor[i]))}" for i in reversed(range(count))
        )
        fill = (
            tint(colours[k], 0.3)
            if stacked
            else tint(colours[k], 0.82 if len(series) == 1 else 0.7)
        )
        opacity = "" if stacked or len(series) == 1 else ' fill-opacity="0.55"'
        svg.path(f"{line} {back} Z", fill, extra=opacity)
        svg.path(line, "none", colours[k], 1.8 if not stacked else 1.2)
        if stacked:
            below = upper
    svg.add("</g>")
    return svg.markup()


def draw_combo(c, labels, series):
    names = [s["name"].lower() for s in series]
    chosen = [
        p.strip().lower() for p in re.split(r"\s*,\s*", c.text("line")) if p.strip()
    ]
    for name in chosen:
        if name not in names:
            c.warn(f"line column '{name}' is not in the data{suggest(name, names)}")
    lines = [s for s in series if s["name"].lower() in chosen] or (
        [series[-1]] if len(series) > 1 else []
    )
    bars = [s for s in series if s not in lines]
    if not bars:
        c.error("combo needs at least one column for bars and one for the line")
        return None
    colours = c.colours(len(series))
    style = {id(s): colours[k] for k, s in enumerate(series)}
    bar_values = [v for s in bars for v in s["values"] if v is not None]
    line_values = [v for s in lines for v in s["values"] if v is not None]
    bhi, blo = max(bar_values + [0.0]), min(bar_values + [0.0])
    lhi, llo = (max(line_values), min(line_values)) if line_values else (1.0, 0.0)
    far = line_values and (lhi > bhi * 3 or lhi < bhi / 3 or llo < blo)
    right_on = lines and c.flag("right", bool(far))
    runit = c.text("right-unit", c.fmt.unit)
    rfmt = Numbers(c.fmt.decimals, c.fmt.prefix if runit == c.fmt.unit else "", runit)
    low, high = (blo, bhi) if right_on else (min(blo, llo), max(bhi, lhi))
    items = [{"name": s["name"], "color": style[id(s)]} for s in bars] + [
        {"name": s["name"], "color": style[id(s)], "kind": "line", "mark": 0}
        for s in lines
    ]
    if c.opts.get("legend", "").lower() == "none":
        items = []
    svg = Svg(c.width, c.width / c.ratio(1.6), c.opts.get("caption") or "Combo chart")
    right = None
    if right_on:
        probe = matched(llo, lhi, 5, 100)
        right = {
            "label": c.text("y2label"),
            "width": max(tw(rfmt.short(t, probe.step)) for t in probe.ticks),
        }
    box, scale, band = frame_up(
        svg,
        c,
        labels,
        low,
        high,
        items,
        c.text("xlabel"),
        c.text("ylabel"),
        right,
        (c.number("min"), c.number("max")),
        grid=c.flag("grid", True),
    )
    left, top, pw, ph = box
    rscale = scale
    if right_on:
        rscale = matched(llo, lhi, len(scale.ticks) - 1, ph)
        value_axis(svg, rscale, box, rfmt, "right", False)
        if right["label"]:
            svg.text(
                svg.width - 12,
                top + ph / 2,
                right["label"],
                "middle",
                FS + 0.5,
                rotate=90,
            )
    gap = 0.3
    width = band * (1 - gap) / len(bars)
    zero = scale(max(scale.min, min(0.0, scale.max)))
    for k, s in enumerate(bars):
        for i, v in enumerate(s["values"]):
            if v is None:
                continue
            x = left + band * i + band * gap / 2 + width * k
            y = scale(v)
            svg.rect(x, top + min(y, zero), width, abs(zero - y), style[id(s)])
            if c.flag("labels"):
                svg.text(
                    x + width / 2, top + min(y, zero) - 4, c.fmt(v), "middle", FS - 1
                )
    for k, s in enumerate(lines):
        points = [
            (left + band * (i + 0.5), top + rscale(v))
            for i, v in enumerate(s["values"])
            if v is not None
        ]
        d = " ".join(
            f"{'M' if j == 0 else 'L'}{n(x)} {n(y)}" for j, (x, y) in enumerate(points)
        )
        svg.path(d, "none", style[id(s)], 2, DASH[k % len(DASH)] or None)
        for x, y in points:
            svg.circle(x, y, 3.6, style[id(s)], "#ffffff", 1)
    axis_lines(svg, box)

    def where(value):
        for i, t in enumerate(labels):
            if value_of(t) == value:
                return left + band * (i + 0.5)
        return None

    draw_annotations(c, svg, box, scale, where)
    return svg.markup()


def draw_radar(c, axes_names, series):
    count = len(axes_names)
    if count < 3:
        c.error("radar needs at least three rows (one per spoke)")
        return None
    values = [v for s in series for v in s["values"] if v is not None]
    top_value = c.number("max")
    if top_value is None:
        step = Scale(0, max(values + [1.0]), 100, 5).step
        top_value = math.ceil(max(values + [1.0]) / step - 1e-9) * step
    levels = int(c.number("levels", 5) or 5)
    levels = min(max(levels, 2), 10)
    colours = c.colours(len(series))
    items = [
        {
            "name": s["name"],
            "color": colours[k],
            "kind": "line",
            "dash": DASH[k % len(DASH)] or None,
            "mark": k % 4,
        }
        for k, s in enumerate(series)
    ]
    if len(series) < 2 or c.opts.get("legend", "").lower() == "none":
        items = []
    W = c.width
    longest = max(tw(t) for t in axes_names)
    leg_h = legend_height(items, W - 20) if items else 0
    radius = min(W / 2 - longest - 24, 140.0)
    radius = max(radius, 60.0)
    H = radius * 2 + 56 + (leg_h + 8 if leg_h else 0)
    svg = Svg(W, H, c.opts.get("caption") or "Radar chart")
    cx, cy = W / 2, 26 + radius

    def spot(i, value):
        angle = -math.pi / 2 + 2 * math.pi * i / count
        r = radius * max(0.0, min(value, top_value)) / top_value
        return cx + r * math.cos(angle), cy + r * math.sin(angle)

    for level in range(1, levels + 1):
        ring = [spot(i, top_value * level / levels) for i in range(count)]
        d = "M" + " L".join(f"{n(x)} {n(y)}" for x, y in ring) + " Z"
        svg.path(
            d, "none", HAIR if level == levels else GRID, 1 if level == levels else 0.8
        )
    for i, name in enumerate(axes_names):
        x, y = spot(i, top_value)
        svg.line(cx, cy, x, y, GRID, 0.8)
        angle = -math.pi / 2 + 2 * math.pi * i / count
        lx, ly = cx + (radius + 12) * math.cos(angle), cy + (radius + 12) * math.sin(
            angle
        )
        anchor = (
            "middle"
            if abs(math.cos(angle)) < 0.3
            else ("start" if math.cos(angle) > 0 else "end")
        )
        dy = 4 + (8 if math.sin(angle) > 0.7 else -6 if math.sin(angle) < -0.7 else 0)
        svg.text(lx, ly + dy, name, anchor)
    for level in range(1, levels + 1):
        value = top_value * level / levels
        svg.text(
            cx + 4,
            cy - radius * level / levels + 11,
            c.fmt.short(value, top_value / levels),
            "start",
            FS - 2.5,
            MUTE,
            halo=True,
        )
    fill = c.flag("fill", len(series) <= 2)
    for k, s in enumerate(series):
        ring = [spot(i, v or 0.0) for i, v in enumerate(s["values"])]
        d = "M" + " L".join(f"{n(x)} {n(y)}" for x, y in ring) + " Z"
        if fill:
            svg.path(d, colours[k], extra=' fill-opacity="0.16"')
        svg.path(d, "none", colours[k], 1.8, DASH[k % len(DASH)] or None)
        for i, (x, y) in enumerate(ring):
            marker(svg, k % 4, x, y, colours[k], 3)
            if c.flag("values") and s["values"][i] is not None:
                svg.text(
                    x,
                    y - 7,
                    c.fmt(s["values"][i]),
                    "middle",
                    FS - 2,
                    colours[k],
                    halo=True,
                )
    if leg_h:
        legend(svg, items, 10, H - leg_h - 2, W - 20)
    return svg.markup()


def heat_colour(c, value, low, high, mid, diverging):
    if diverging:
        if value >= mid:
            share = (value - mid) / ((high - mid) or 1)
            return mix("#ffffff", c.accent, 0.08 + 0.92 * share)
        share = (mid - value) / ((mid - low) or 1)
        negative = c.given[1] if len(c.given) > 1 else RED
        return mix("#ffffff", negative, 0.08 + 0.92 * share)
    share = (value - low) / ((high - low) or 1)
    start = c.given[0] if c.given else c.accent
    return mix("#ffffff", start, 0.06 + 0.94 * share)


def draw_heatmap(c, rows):
    header, body = rows[0], rows[1:]
    cols = header[1:]
    names = [r[0] for r in body]
    grid = [[value_of(t) if t.strip() else None for t in r[1:]] for r in body]
    every = [v for r in grid for v in r if v is not None]
    if not every:
        c.error("heatmap needs numbers in the table")
        return None
    low = c.number("min", min(every))
    high = c.number("max", max(every))
    scheme = c.choice("scheme", {"auto", "sequential", "diverging"}, "auto")
    diverging = scheme == "diverging" or (scheme == "auto" and low < 0 < high)
    mid = c.number("mid", 0.0 if diverging else (low + high) / 2)
    W = c.width
    longest = min(180.0, max(tw(t) for t in names) if names else 0)
    left = 10 + longest + 10 + (18 if c.text("ylabel") else 0)
    cell_w = (W - left - 10) / max(len(cols), 1)
    top_long = max((tw(t) for t in cols), default=0)
    rotate = top_long > cell_w - 6
    head = min(110.0, top_long * 0.72 + 14) if rotate else 22.0
    head += 18 if c.text("xlabel") else 0
    cell_h = min(max(22.0, cell_w * 0.62), 34.0)
    key_on = c.flag("key", True)
    H = head + cell_h * len(names) + (46 if key_on else 8)
    svg = Svg(W, H, c.opts.get("caption") or "Heatmap")
    top = head
    if c.text("xlabel"):
        svg.text(
            left + cell_w * len(cols) / 2, 13, c.text("xlabel"), "middle", FS + 0.5
        )
    for j, name in enumerate(cols):
        x = left + cell_w * (j + 0.5)
        if rotate:
            svg.text(x - 2, top - 7, name, "start", FS - 0.5, rotate=-45)
        else:
            svg.text(x, top - 7, name, "middle", FS - 0.5)
    if c.text("ylabel"):
        svg.text(
            12,
            top + cell_h * len(names) / 2,
            c.text("ylabel"),
            "middle",
            FS + 0.5,
            rotate=-90,
        )
    show = c.flag("values", True)
    for i, name in enumerate(names):
        y = top + cell_h * i
        svg.text(left - 8, y + cell_h / 2 + 4, name, "end")
        for j in range(len(cols)):
            value = grid[i][j] if j < len(grid[i]) else None
            x = left + cell_w * j
            if value is None:
                svg.rect(x, y, cell_w, cell_h, "#ffffff", GRID, 0.6)
                continue
            fill = heat_colour(c, max(low, min(high, value)), low, high, mid, diverging)
            svg.rect(x, y, cell_w, cell_h, fill, "#ffffff", 1.2)
            if show and tw(c.fmt(value), FS - 1) < cell_w - 4:
                svg.text(
                    x + cell_w / 2,
                    y + cell_h / 2 + 4,
                    c.fmt(value),
                    "middle",
                    FS - 1,
                    "#ffffff" if dark(fill) else INK,
                )
    if key_on:
        ky = top + cell_h * len(names) + 16
        steps = 5
        kw = min(48.0, (W - left - 10) / steps)
        kx = left + cell_w * len(cols) - kw * steps
        for k in range(steps):
            value = low + (high - low) * (k + 0.5) / steps
            svg.rect(
                kx + kw * k,
                ky,
                kw,
                10,
                heat_colour(c, value, low, high, mid, diverging),
                "#ffffff",
                1,
            )
        for k in range(steps + 1):
            value = low + (high - low) * k / steps
            svg.text(
                kx + kw * k,
                ky + 24,
                c.fmt.short(value, (high - low) / steps),
                "middle",
                FS - 2,
                MUTE,
            )
    return svg.markup()


def draw_slope(c, names, series):
    if len(series) < 2:
        c.error("slope needs two columns of numbers: before and after")
        return None
    stages = series
    highlight = {
        p.strip().lower()
        for p in re.split(r"\s*,\s*", c.text("highlight"))
        if p.strip()
    }
    known = {t.lower() for t in names}
    for name in highlight - known:
        c.warn(f"highlight '{name}' is not a row in the data{suggest(name, known)}")
    values = [v for s in stages for v in s["values"] if v is not None]
    low, high = min(values), max(values)
    W = c.width
    longest = (
        max(tw(f"{t}  {c.fmt(v)}") for t in names for v in values[:1]) if names else 40
    )
    side = min(longest + 16, W * 0.3)
    span = W - 2 * side
    H = max(220.0, min(420.0, 36 + 22 * len(names) * 1.2))
    svg = Svg(W, H, c.opts.get("caption") or "Slope chart")
    top, bottom = 34, H - 14
    scale = (
        Scale(low, high, bottom - top, 4, low, high, True)
        if high > low
        else Scale(low - 1, high + 1, bottom - top, 4, None, None, True)
    )
    xs = [side + span * k / (len(stages) - 1) for k in range(len(stages))]
    for k, s in enumerate(stages):
        svg.line(xs[k], top - 4, xs[k], bottom + 4, HAIR, 1)
        svg.text(xs[k], 16, s["name"], "middle", FS, weight="600")
    colours = c.colours(2)
    rise, fall = colours[0], colours[1]
    for side_k, anchor, shift in ((0, "end", -10), (len(stages) - 1, "start", 10)):
        spots = [
            top + scale(s) if s is not None else None for s in stages[side_k]["values"]
        ]
        real = [i for i, y in enumerate(spots) if y is not None]
        placed = keep_apart([spots[i] for i in real], 14, top, bottom)
        for i, y in zip(real, placed):
            v = stages[side_k]["values"][i]
            label = (
                f"{names[i]}  {c.fmt(v)}"
                if anchor == "end"
                else f"{c.fmt(v)}  {names[i]}"
            )
            on = not highlight or names[i].lower() in highlight
            svg.text(
                xs[side_k] + shift,
                y + 4,
                label,
                anchor,
                FS - 0.5,
                INK if on else MUTE,
                weight="600" if highlight and on else None,
            )
    order = sorted(
        range(len(names)),
        key=lambda i: (not highlight or names[i].lower() in highlight),
    )
    for i in order:
        pts = [
            (xs[k], top + scale(s["values"][i]))
            for k, s in enumerate(stages)
            if s["values"][i] is not None
        ]
        if len(pts) < 2:
            continue
        first, last = stages[0]["values"][i], stages[-1]["values"][i]
        on = not highlight or names[i].lower() in highlight
        colour = (rise if (last or 0) >= (first or 0) else fall) if on else HAIR
        d = " ".join(
            f"{'M' if j == 0 else 'L'}{n(x)} {n(y)}" for j, (x, y) in enumerate(pts)
        )
        svg.path(d, "none", colour, 2 if on else 1.2)
        for x, y in pts:
            svg.circle(x, y, 3.4 if on else 2.6, colour)
    return svg.markup()


def sort_rows(c, names, series, default="none"):
    order = c.choice("sort", {"none", "up", "down"}, default)
    index = list(range(len(names)))
    if order != "none":
        key = lambda i: (
            series[0]["values"][i] if series[0]["values"][i] is not None else -math.inf
        )
        index.sort(key=key, reverse=order == "down")
    return [names[i] for i in index], [
        {**s, "values": [s["values"][i] for i in index]} for s in series
    ]


def draw_dotplot(c, names, series):
    names, series = sort_rows(c, names, series)
    values = [v for s in series for v in s["values"] if v is not None]
    low, high = min(values), max(values)
    pad = (high - low) * 0.06 or 1
    colours = c.colours(len(series))
    items = (
        [
            {"name": s["name"], "color": colours[k], "kind": "dot"}
            for k, s in enumerate(series)
        ]
        if len(series) > 1 and c.opts.get("legend", "").lower() != "none"
        else []
    )
    fixed = (c.number("min"), c.number("max"))
    svg, box, scale = frame_across(
        c, names, low - pad, high + pad, items, 24, c.text("xlabel"), fixed
    )
    left, top, pw, ph = box
    pitch = ph / len(names)
    for i in range(len(names)):
        y = top + pitch * (i + 0.5)
        svg.line(left, y, left + pw, y, GRID, 0.6, "1 3")
        row = [s["values"][i] for s in series]
        real = [v for v in row if v is not None]
        if len(real) > 1:
            svg.line(
                left + scale(min(real)),
                y,
                left + scale(max(real)),
                y,
                HAIR,
                3,
                cap="round",
            )
        for k, v in enumerate(row):
            if v is None:
                continue
            svg.circle(left + scale(v), y, 5, colours[k], "#ffffff", 1)
        if c.flag("values") and real:
            svg.text(
                left + scale(max(real)) + 9,
                y + 4,
                c.fmt(max(real)),
                "start",
                FS - 1.5,
                MUTE,
            )
    axis_lines(svg, box)
    return svg.markup()


def draw_multiples(c, rows, labels, series):
    _, xs = x_axis_values(c, rows)
    count = len(series)
    cols = int(c.number("cols", 0) or 0) or (2 if count <= 4 else 3)
    cols = max(1, min(cols, 4, count))
    lines = math.ceil(count / cols)
    kind = c.choice("kind", {"line", "area", "bar"}, "line")
    same = c.flag("same-scale", True)
    context = c.flag("context", kind != "bar")
    W = c.width
    gap = 18
    cell_w = (W - gap * (cols - 1)) / cols
    cell_h = cell_w / c.ratio(1.5)
    H = lines * (cell_h + 26) + 4
    svg = Svg(W, H, c.opts.get("caption") or "Small multiples")
    every_value = [v for s in series for v in s["values"] if v is not None]
    accent = c.colours(1)[0]
    for k, s in enumerate(series):
        col, row = k % cols, k // cols
        x0, y0 = col * (cell_w + gap), row * (cell_h + 26)
        own = [v for v in s["values"] if v is not None] or [0.0]
        source = every_value if same else own
        low, high = min(source + [0.0]) if kind != "line" else min(source), max(source)
        probe = Scale(low, high, 100, 3)
        left = x0 + tick_width(probe, c.fmt) + 10
        top = y0 + 26
        pw, ph = x0 + cell_w - left - 4, cell_h - 28
        scale = Scale(low, high, ph, 3, None, None, True)
        svg.text(x0, y0 + 12, s["name"], "start", FS, weight="600")
        for t in scale.ticks:
            y = top + scale(t)
            svg.line(left, y, left + pw, y, GRID, 0.7)
            svg.text(left - 5, y + 4, c.fmt.short(t, scale.step), "end", FS - 2.5, MUTE)
        count_x = len(labels)

        def at(i):
            if xs is not None:
                lo, hi = min(xs), max(xs)
                return left + (xs[i] - lo) / ((hi - lo) or 1) * pw
            return left + (i + (0.5 if kind == "bar" else 0)) * pw / max(
                count_x - (0 if kind == "bar" else 1), 1
            )

        if context and kind != "bar":
            for other in series:
                if other is s:
                    continue
                pts = [
                    (at(i), top + scale(v))
                    for i, v in enumerate(other["values"])
                    if v is not None and scale.min <= v <= scale.max
                ]
                if len(pts) > 1:
                    svg.path(
                        " ".join(
                            f"{'M' if j == 0 else 'L'}{n(x)} {n(y)}"
                            for j, (x, y) in enumerate(pts)
                        ),
                        "none",
                        "#d6d6cf",
                        1,
                    )
        pts = [
            (at(i), top + scale(v)) for i, v in enumerate(s["values"]) if v is not None
        ]
        if kind == "bar":
            bw = pw / max(count_x, 1) * 0.7
            zero = scale(max(scale.min, 0.0))
            for x, y in pts:
                svg.rect(
                    x - bw / 2, min(y, top + zero), bw, abs(top + zero - y), accent
                )
        elif pts:
            d = " ".join(
                f"{'M' if j == 0 else 'L'}{n(x)} {n(y)}" for j, (x, y) in enumerate(pts)
            )
            if kind == "area":
                base = top + scale(max(scale.min, 0.0))
                svg.path(
                    f"{d} L{n(pts[-1][0])} {n(base)} L{n(pts[0][0])} {n(base)} Z",
                    tint(accent, 0.78),
                )
            svg.path(d, "none", accent, 1.8)
            svg.circle(pts[-1][0], pts[-1][1], 3, accent)
        svg.line(left, top + ph, left + pw, top + ph, INK, 1)
        first, last = labels[0], labels[-1]
        svg.text(left, top + ph + 13, first, "start", FS - 2.5, MUTE)
        svg.text(left + pw, top + ph + 13, last, "end", FS - 2.5, MUTE)
    return svg.markup()


def ohlc_columns(c, header):
    lookup = {h.strip().lower(): j for j, h in enumerate(header)}
    picks = []
    for word, other in (("open", "o"), ("high", "h"), ("low", "l"), ("close", "c")):
        j = lookup.get(word, lookup.get(other))
        picks.append(j)
    if None in picks:
        if len(header) >= 5:
            return [1, 2, 3, 4]
        c.error("candlestick needs columns Date, Open, High, Low, Close")
        return None
    return picks


def draw_candles(c, rows):
    header, body = rows[0], rows[1:]
    picks = ohlc_columns(c, header)
    if picks is None:
        return None
    labels, candles = [], []
    for r in body:
        values = [value_of(r[j]) if j < len(r) else None for j in picks]
        if None in values:
            c.warn(f"row '{r[0]}' is missing a price, so it is left out")
            continue
        labels.append(r[0])
        candles.append(values)
    if not candles:
        c.error("candlestick has no complete rows")
        return None
    low = min(v[2] for v in candles)
    high = max(v[1] for v in candles)
    pad = (high - low) * 0.05 or 1
    svg = Svg(
        c.width, c.width / c.ratio(1.8), c.opts.get("caption") or "Candlestick chart"
    )
    box, scale, band = frame_up(
        svg,
        c,
        [""] * len(labels),
        low - pad,
        high + pad,
        [],
        c.text("xlabel"),
        c.text("ylabel"),
        fixed=(c.number("min"), c.number("max")),
        grid=c.flag("grid", True),
    )
    left, top, pw, ph = box
    every = thin(labels, band)
    for i, t in enumerate(labels):
        if i % every == 0:
            svg.text(left + band * (i + 0.5), top + ph + 18, t, "middle", FS - 1)
    colour = c.choice("style", {"mono", "colour", "color"}, "mono") != "mono"
    width = max(2.0, min(band * 0.62, 16))
    for i, (o, h, l, cl) in enumerate(candles):
        x = left + band * (i + 0.5)
        up = cl >= o
        ink = (GREEN if up else RED) if colour else INK
        svg.line(x, top + scale(h), x, top + scale(l), ink, 1.1)
        y1, y2 = top + scale(max(o, cl)), top + scale(min(o, cl))
        body_h = max(y2 - y1, 1.2)
        if up:
            svg.rect(x - width / 2, y1, width, body_h, "#ffffff", ink, 1.1)
        else:
            svg.rect(x - width / 2, y1, width, body_h, ink, ink, 1.1)
    return svg.markup()


def age_start(text):
    found = re.match(r"\s*(\d+)", text)
    return int(found.group(1)) if found else None


def draw_pyramid(c, names, series):
    if len(series) < 2:
        c.error("poppyramid needs two columns of numbers, like Male and Female")
        return None
    left_s, right_s = series[0], series[1]
    rows = list(zip(names, left_s["values"], right_s["values"]))
    first, last = age_start(names[0]), age_start(names[-1])
    if first is not None and last is not None and first < last:
        rows.reverse()
    percent = c.flag("percent")
    total = sum((a or 0) + (b or 0) for _, a, b in rows) or 1
    if percent:
        rows = [(t, (a or 0) / total * 100, (b or 0) / total * 100) for t, a, b in rows]
    fmt = (
        Numbers(c.fmt.decimals if c.fmt.decimals is not None else 1, "", "%")
        if percent
        else c.fmt
    )
    top_value = max(max(a or 0, b or 0) for _, a, b in rows) or 1
    W = c.width
    gutter = max(tw(t) for t, _, _ in rows) + 18
    pitch = max(12.0, min(22.0, 360 / len(rows)))
    head = 22
    side = (W - gutter - 20) / 2
    probe = Scale(0, top_value, side, max(2, math.floor(side / 70)))
    colours = c.colours(2)
    H = head + pitch * len(rows) + 30 + (20 if c.text("xlabel") else 0)
    svg = Svg(W, H, c.opts.get("caption") or "Population pyramid")
    mid_left = 10 + side
    mid_right = mid_left + gutter
    svg.text(mid_left - 4, 14, left_s["name"], "end", FS, weight="600")
    svg.text(mid_right + 4, 14, right_s["name"], "start", FS, weight="600")
    base = head + pitch * len(rows)
    for t in probe.ticks:
        for x in (mid_left - probe(t), mid_right + probe(t)):
            svg.line(x, head, x, base, GRID, 0.8)
            svg.line(x, base, x, base + 4, INK, 1)
            svg.text(x, base + 17, fmt.short(t, probe.step), "middle", FS - 1)
    for i, (name, a, b) in enumerate(rows):
        y = head + pitch * i
        h = pitch * 0.82
        svg.rect(
            mid_left - probe(a or 0), y + (pitch - h) / 2, probe(a or 0), h, colours[0]
        )
        svg.rect(mid_right, y + (pitch - h) / 2, probe(b or 0), h, colours[1])
        svg.text(
            (mid_left + mid_right) / 2,
            y + pitch / 2 + 4,
            name,
            "middle",
            min(FS, pitch * 0.68 + 3),
        )
    svg.line(mid_left, head, mid_left, base, INK, 1.2)
    svg.line(mid_right, head, mid_right, base, INK, 1.2)
    svg.line(10, base, mid_left, base, INK, 1.2)
    svg.line(mid_right, base, W - 10, base, INK, 1.2)
    if c.text("xlabel"):
        svg.text(W / 2, base + 36, c.text("xlabel"), "middle", FS + 0.5)
    return svg.markup()


def draw_likert(c, names, series):
    levels = len(series)
    if levels < 2:
        c.error(
            "likert needs a column for each answer, from most negative to most positive"
        )
        return None
    rows = []
    for i in range(len(names)):
        counts = [max(s["values"][i] or 0.0, 0.0) for s in series]
        whole = sum(counts) or 1
        rows.append([v / whole * 100 for v in counts])
    half = levels / 2
    neutral = levels % 2 == 1

    def lean(row):
        return sum(row[k] for k in range(math.ceil(half), levels)) - sum(
            row[k] for k in range(int(half))
        )

    order = c.choice("sort", {"none", "up", "down"}, "none")
    index = list(range(len(names)))
    if order != "none":
        index.sort(key=lambda i: lean(rows[i]), reverse=order == "down")
    names = [names[i] for i in index]
    rows = [rows[i] for i in index]
    negative = c.given[1] if len(c.given) > 1 else RED
    positive = c.given[0] if c.given else c.accent
    colours = []
    side = int(half)
    for k in range(levels):
        if neutral and k == side:
            colours.append("#c4c4bc")
        elif k < half:
            depth = (side - k) / max(side, 1)
            colours.append(mix("#ffffff", negative, 0.35 + 0.65 * depth))
        else:
            depth = (k - math.ceil(half) + 1) / max(side, 1)
            colours.append(mix("#ffffff", positive, 0.35 + 0.65 * depth))
    lefts = [sum(r[:side]) + (r[side] / 2 if neutral else 0) for r in rows]
    rights = [sum(r[math.ceil(half) :]) + (r[side] / 2 if neutral else 0) for r in rows]
    reach = max(lefts + rights + [10])
    reach = math.ceil(reach / 10) * 10
    pct = Numbers(0, "", "%")
    items = (
        [{"name": s["name"], "color": colours[k]} for k, s in enumerate(series)]
        if c.opts.get("legend", "").lower() != "none"
        else []
    )
    svg, box, scale = frame_across(
        c,
        names,
        -reach,
        reach,
        items,
        28,
        None,
        (-reach, reach),
        Absolute(0, "", "%"),
        target=6,
    )
    left, top, pw, ph = box
    pitch = ph / len(names)
    zero = left + scale(0)
    for i, row in enumerate(rows):
        y = top + pitch * i + pitch * 0.16
        h = pitch * 0.68
        x = zero - scale(lefts[i]) + scale(0)
        for k, share in enumerate(row):
            w = scale(share) - scale(0)
            if w <= 0:
                continue
            svg.rect(x, y, w, h, colours[k], "#ffffff", 0.8)
            if c.flag("values", True) and w > tw(pct(share), FS - 2) + 4:
                svg.text(
                    x + w / 2,
                    y + h / 2 + 3.5,
                    pct(share),
                    "middle",
                    FS - 2,
                    "#ffffff" if dark(colours[k]) else INK,
                )
            x += w
    svg.line(zero, top - 4, zero, top + ph, INK, 1.2)
    svg.line(left, top + ph, left + pw, top + ph, INK, 1.2)
    return svg.markup()


def draw_bubble(c, rows):
    header, body = rows[0], rows[1:]
    if len(header) < 4:
        c.error(
            "bubble needs four columns: Name, x, y and size (and an optional group)"
        )
        return None
    groups = []
    points = []
    for r in body:
        x, y, size = (value_of(r[j]) for j in (1, 2, 3))
        if None in (x, y, size):
            c.warn(f"row '{r[0]}' is missing a number, so it is left out")
            continue
        group = r[4].strip() if len(r) > 4 else ""
        if group and group not in groups:
            groups.append(group)
        points.append({"name": r[0], "x": x, "y": y, "size": abs(size), "group": group})
    if not points:
        c.error("bubble has no complete rows")
        return None
    colours = c.colours(max(len(groups), 1))
    items = (
        [{"name": g, "color": colours[k], "kind": "dot"} for k, g in enumerate(groups)]
        if groups
        else []
    )
    W = c.width
    H = W / c.ratio(1.5)
    svg = Svg(W, H, c.opts.get("caption") or "Bubble chart")
    biggest = max(p["size"] for p in points) or 1
    reach = min(W, H) * 0.075
    xs = [p["x"] for p in points]
    ys = [p["y"] for p in points]
    xlog, ylog = c.flag("xlog"), c.flag("ylog")
    if (xlog and min(xs) <= 0) or (ylog and min(ys) <= 0):
        c.error("a log axis needs every value above 0")
        return None
    leg_h = legend_height(items, W - 20)
    ylabel, xlabel = c.text("ylabel"), c.text("xlabel")
    note = c.text("size-label")

    def tr(v, log):
        return math.log10(v) if log else v

    ylo, yhi = min(tr(v, ylog) for v in ys), max(tr(v, ylog) for v in ys)
    xlo, xhi = min(tr(v, xlog) for v in xs), max(tr(v, xlog) for v in xs)
    ypad, xpad = (yhi - ylo) * 0.12 or 1, (xhi - xlo) * 0.1 or 1
    fmt = c.fmt
    yfmt = (
        (lambda t, s: fmt.short(10**t, None))
        if ylog
        else (lambda t, s: fmt.short(t, s))
    )
    xfmt = (
        (lambda t, s: fmt.short(10**t, None))
        if xlog
        else (lambda t, s: fmt.short(t, s))
    )
    yscale0 = Scale(ylo - ypad, yhi + ypad, 100, 5, step=1.0 if ylog else None)
    left = (
        14
        + (18 if ylabel else 0)
        + max(tw(yfmt(t, yscale0.step)) for t in yscale0.ticks)
        + 12
    )
    top = 12
    bottom = (
        26 + (20 if xlabel else 0) + (leg_h + 8 if leg_h else 0) + (16 if note else 0)
    )
    pw, ph = W - left - 16, H - top - bottom
    yscale = Scale(
        ylo - ypad,
        yhi + ypad,
        ph,
        max(3, math.floor(ph / 42)),
        None,
        None,
        True,
        1.0 if ylog else None,
    )
    xscale = Scale(
        xlo - xpad,
        xhi + xpad,
        pw,
        max(3, math.floor(pw / 70)),
        None,
        None,
        False,
        1.0 if xlog else None,
    )
    for t in yscale.ticks:
        y = top + yscale(t)
        svg.line(left, y, left + pw, y, GRID, 0.8)
        svg.line(left - 4, y, left, y, INK, 1)
        svg.text(left - 8, y + 4, yfmt(t, yscale.step), "end")
    for t in xscale.ticks:
        x = left + xscale(t)
        svg.line(x, top, x, top + ph, GRID, 0.8)
        svg.line(x, top + ph, x, top + ph + 4, INK, 1)
        svg.text(x, top + ph + 18, xfmt(t, xscale.step), "middle")
    placer = Placer(left, top, left + pw, top + ph)
    drawn = []
    for p in sorted(points, key=lambda p: -p["size"]):
        r = max(3.0, reach * math.sqrt(p["size"] / biggest))
        x, y = left + xscale(tr(p["x"], xlog)), top + yscale(tr(p["y"], ylog))
        colour = colours[groups.index(p["group"])] if p["group"] else colours[0]
        svg.circle(x, y, r, colour, "#ffffff", 1, ' fill-opacity="0.78"')
        placer.block(x - r, y - r, x + r, y + r)
        drawn.append((p, x, y, r))
    if c.flag("labels", True):
        for p, x, y, r in drawn:
            svg.add(placer.put(x, y, r - 1, p["name"], FS - 1.5))
    axis_lines(svg, (left, top, pw, ph))
    if xlabel:
        svg.text(left + pw / 2, top + ph + 40, xlabel, "middle", FS + 0.5)
    if ylabel:
        svg.text(12, top + ph / 2, ylabel, "middle", FS + 0.5, rotate=-90)
    if note:
        svg.text(
            left + pw,
            H - (leg_h + 8 if leg_h else 0) - 6,
            f"Bubble area: {note}",
            "end",
            FS - 1,
            MUTE,
            italic=True,
        )
    if leg_h:
        legend(svg, items, 10, H - leg_h - 2, W - 20)
    return svg.markup()


def pairs(c, keep_blank=False):
    found = []
    for ln in c.rest:
        raw = ln.text.rstrip()
        text = raw.strip()
        name, colon, value = text.rpartition(":")
        if not colon or not name.strip():
            if keep_blank and text.endswith(":"):
                found.append((ln, text[:-1].strip(), "", raw))
                continue
            c.error(f"cannot read '{text[:50]}' (write 'Name: value')", ln.where)
            continue
        found.append((ln, name.strip(), value.strip(), raw))
    return found


def number_rows(c, allow_words=()):
    rows = []
    for ln, name, value, _ in pairs(c):
        number = value_of(value)
        if number is None and value.strip().lower() not in allow_words:
            c.error(f"'{name}' needs a number, not '{value}'", ln.where)
            continue
        rows.append((name, number, value.strip().lower(), ln))
    return rows


def draw_waterfall(c, rows):
    bars = []
    running = 0.0
    for k, (name, number, word, ln) in enumerate(rows):
        if word in {"total", "=", "subtotal", "net"} or number is None:
            bars.append((name, 0.0, running, "total"))
            continue
        if k == 0 and not word.startswith(("+", "-", "−")):
            running = number
            bars.append((name, 0.0, running, "total"))
            continue
        start = running
        running += number
        bars.append((name, start, running, "up" if number >= 0 else "down"))
    if not bars:
        return None
    colours = c.colours(1)
    up = c.given[1] if len(c.given) > 1 else GREEN
    down = c.given[2] if len(c.given) > 2 else RED
    fill = {"total": colours[0], "up": up, "down": down}
    values = [b[1] for b in bars] + [b[2] for b in bars]
    low, high = min(values + [0.0]), max(values + [0.0])
    names = [b[0] for b in bars]
    items = (
        [
            {"name": "Increase", "color": up},
            {"name": "Decrease", "color": down},
            {"name": "Total", "color": colours[0]},
        ]
        if c.opts.get("legend", "").lower() == "show"
        else []
    )
    svg = Svg(
        c.width, c.width / c.ratio(1.7), c.opts.get("caption") or "Waterfall chart"
    )
    box, scale, band = frame_up(
        svg,
        c,
        names,
        low,
        high,
        items,
        c.text("xlabel"),
        c.text("ylabel"),
        fixed=(c.number("min"), c.number("max")),
        grid=c.flag("grid", True),
    )
    left, top, pw, ph = box
    width = band * 0.64
    labels_on = c.flag("labels", True)
    connect = c.flag("connectors", True)
    for i, (name, start, end, kind) in enumerate(bars):
        x = left + band * i + (band - width) / 2
        a, b = scale(start), scale(end)
        svg.rect(x, top + min(a, b), width, max(abs(b - a), 1), fill[kind])
        if connect and i + 1 < len(bars):
            svg.line(x + width, top + b, x + band, top + b, MUTE, 0.8, "2 2")
        if labels_on:
            change = end - start
            text = (
                c.fmt(end)
                if kind == "total"
                else (("+" if change > 0 else "") + c.fmt(change))
            )
            above = top + min(a, b) - 5 if kind != "down" else top + max(a, b) + 13
            svg.text(
                x + width / 2,
                above,
                text,
                "middle",
                FS - 1,
                weight="600" if kind == "total" else None,
            )
    axis_lines(svg, box)
    if scale.min < 0:
        svg.line(left, top + scale(0), left + pw, top + scale(0), INK, 1)
    return svg.markup()


def draw_funnel(c, rows):
    rows = [r for r in rows if r[1] is not None]
    if not rows:
        return None
    first = rows[0][1] or 1
    mode = c.choice("percent", {"first", "previous", "no", "both"}, "both")
    W = c.width
    names_w = min(180.0, max(tw(r[0]) for r in rows)) + 14
    info_w = 128.0 if mode != "no" else 70.0
    span = W - names_w - info_w - 10
    pitch, h = 34.0, 26.0
    H = pitch * len(rows) + 6
    svg = Svg(W, H, c.opts.get("caption") or "Funnel")
    centre = names_w + span / 2
    top_value = max(r[1] for r in rows) or 1
    colour = c.colours(1)[0]
    prev = None
    for i, (name, value, _, _) in enumerate(rows):
        width = max(span * value / top_value, 2)
        y = i * pitch + 3
        if prev is not None:
            pw_, py = prev
            svg.path(
                f"M{n(centre - pw_ / 2)} {n(py + h)}L{n(centre + pw_ / 2)} {n(py + h)}L{n(centre + width / 2)} {n(y)}L{n(centre - width / 2)} {n(y)}Z",
                tint(colour, 0.86),
            )
        shade = mix(colour, "#ffffff", min(0.45, i * 0.09))
        svg.rect(centre - width / 2, y, width, h, shade)
        svg.text(names_w - 12, y + h / 2 + 4, name, "end")
        label = c.fmt(value)
        if tw(label) + 10 < width:
            svg.text(
                centre,
                y + h / 2 + 4,
                label,
                "middle",
                FS,
                "#ffffff" if dark(shade) else INK,
                weight="600",
            )
        else:
            svg.text(
                centre + width / 2 + 6, y + h / 2 + 4, label, "start", FS, weight="600"
            )
        notes = []
        if mode in {"first", "both"} and i:
            notes.append(f"{value / first * 100:.0f}% of first")
        if (
            mode in {"previous", "both"}
            and i > (1 if mode == "both" else 0)
            and rows[i - 1][1]
        ):
            notes.append(f"{value / rows[i - 1][1] * 100:.0f}% of previous")
        for k, note in enumerate(notes[:2]):
            svg.text(
                W - info_w + 4,
                y + h / 2 + 4 + (k - (len(notes) - 1) / 2) * 12,
                note,
                "start",
                FS - 2,
                MUTE,
            )
        prev = (width, y)
    return svg.markup()


def draw_pareto(c, rows):
    rows = sorted([r for r in rows if r[1] is not None], key=lambda r: -r[1])
    if not rows:
        return None
    total = sum(r[1] for r in rows) or 1
    names = [r[0] for r in rows]
    colours = c.colours(2)
    pct = Numbers(0, "", "%")
    items = [
        {"name": c.text("ylabel") or "Count", "color": colours[0]},
        {"name": "Cumulative %", "color": colours[1], "kind": "line", "mark": 0},
    ]
    svg = Svg(c.width, c.width / c.ratio(1.7), c.opts.get("caption") or "Pareto chart")
    right = {"label": "", "width": tw("100%")}
    box, scale, band = frame_up(
        svg,
        c,
        names,
        0.0,
        max(r[1] for r in rows),
        items,
        c.text("xlabel"),
        c.text("ylabel"),
        right,
        (c.number("min"), c.number("max")),
        grid=c.flag("grid", True),
    )
    left, top, pw, ph = box
    rscale = Scale(
        0,
        100,
        ph,
        4,
        0,
        100,
        True,
        step=100 / (len(scale.ticks) - 1) if len(scale.ticks) > 1 else 25,
    )
    value_axis(svg, rscale, box, pct, "right", False)
    width = band * 0.7
    running = 0.0
    points = []
    for i, (name, value, _, _) in enumerate(rows):
        x = left + band * i + (band - width) / 2
        y = scale(value)
        svg.rect(
            x,
            top + y,
            width,
            scale(scale.min) - y if scale.min <= 0 else ph - y,
            colours[0],
        )
        if c.flag("labels"):
            svg.text(x + width / 2, top + y - 4, c.fmt(value), "middle", FS - 1)
        running += value
        points.append((left + band * (i + 0.5), top + rscale(running / total * 100)))
    cutoff = c.number("cutoff", 80.0)
    if cutoff:
        y = top + rscale(cutoff)
        svg.line(left, y, left + pw, y, MUTE, 1, "5 4")
        svg.text(
            left + pw - 6,
            y - 5,
            f"{cutoff:g}%",
            "end",
            FS - 1,
            MUTE,
            italic=True,
            halo=True,
        )
    d = " ".join(
        f"{'M' if j == 0 else 'L'}{n(x)} {n(y)}" for j, (x, y) in enumerate(points)
    )
    svg.path(d, "none", colours[1], 2)
    for x, y in points:
        svg.circle(x, y, 3.4, colours[1], "#ffffff", 1)
    axis_lines(svg, box)
    return svg.markup()


def draw_lollipop(c, rows):
    names = [r[0] for r in rows if r[1] is not None]
    values = [r[1] for r in rows if r[1] is not None]
    names, series = sort_rows(c, names, [{"name": "", "values": values}], "down")
    values = series[0]["values"]
    low, high = min(values + [0.0]), max(values + [0.0])
    svg, box, scale = frame_across(
        c,
        names,
        low,
        high,
        [],
        24,
        c.text("xlabel"),
        (c.number("min"), c.number("max")),
    )
    left, top, pw, ph = box
    pitch = ph / len(names)
    colour = c.colours(1)[0]
    zero = left + scale(max(scale.min, min(0.0, scale.max)))
    for i, v in enumerate(values):
        y = top + pitch * (i + 0.5)
        x = left + scale(v)
        svg.line(zero, y, x, y, colour, 1.6)
        svg.circle(x, y, 5, colour)
        if c.flag("values", True):
            if v >= 0:
                svg.text(x + 9, y + 4, c.fmt(v), "start", FS - 1)
            else:
                svg.text(x - 9, y + 4, c.fmt(v), "end", FS - 1)
    svg.line(zero, top, zero, top + ph, INK, 1.2)
    svg.line(left, top + ph, left + pw, top + ph, INK, 1.2)
    return svg.markup()


def draw_waffle(c, rows):
    rows = [r for r in rows if r[1] is not None and r[1] >= 0]
    if not rows:
        return None
    total = c.number("total")
    whole = sum(r[1] for r in rows)
    if total is None:
        total = (
            100.0
            if abs(whole - 100) < 0.6 or whole < 100 and all("%" in r[2] for r in rows)
            else whole
        )
    colours = c.colours(len(rows))
    split = c.flag("split")
    W = c.width
    if split:
        per = min(5, len(rows))
        cell_w = W / per
        grid_w = min(cell_w - 20, 130.0)
        lines = math.ceil(len(rows) / per)
        H = lines * (grid_w + 46)
        svg = Svg(W, H, c.opts.get("caption") or "Waffle chart")
        for k, (name, value, _, _) in enumerate(rows):
            col, line_i = k % per, k // per
            x0 = col * cell_w + (cell_w - grid_w) / 2
            y0 = line_i * (grid_w + 46)
            filled = round(value / total * 100) if total else 0
            size = grid_w / 10
            for s in range(100):
                gx, gy = s % 10, 9 - s // 10
                svg.rect(
                    x0 + gx * size + 0.8,
                    y0 + gy * size + 0.8,
                    size - 1.6,
                    size - 1.6,
                    colours[0] if s < filled else TRACK,
                )
            svg.text(
                x0 + grid_w / 2,
                y0 + grid_w + 18,
                f"{value / total * 100:.0f}%",
                "middle",
                FS + 1,
                weight="600",
            )
            svg.text(x0 + grid_w / 2, y0 + grid_w + 33, name, "middle", FS - 1, MUTE)
        return svg.markup()
    grid_w = min(W * 0.46, 220.0)
    size = grid_w / 10
    counts = [r[1] / total * 100 for r in rows]
    cells = [math.floor(v) for v in counts]
    rest = sorted(range(len(rows)), key=lambda i: -(counts[i] - cells[i]))
    target = min(100, round(sum(counts)))
    for i in rest[: max(0, target - sum(cells))]:
        cells[i] += 1
    H = grid_w + 8
    svg = Svg(W, H, c.opts.get("caption") or "Waffle chart")
    x0 = (W - grid_w - 230) / 2 if W > grid_w + 230 else 4
    owner = []
    for k, count in enumerate(cells):
        owner += [k] * count
    for s in range(100):
        col, row = s // 10, s % 10
        fill = colours[owner[s]] if s < len(owner) else TRACK
        svg.rect(
            x0 + col * size + 0.8,
            4 + (9 - row) * size + 0.8,
            size - 1.6,
            size - 1.6,
            fill,
        )
    lx = x0 + grid_w + 24
    ly = 4 + grid_w / 2 - len(rows) * 22 / 2
    for k, (name, value, _, _) in enumerate(rows):
        y = ly + k * 22 + 11
        svg.rect(lx, y - 6, 12, 12, colours[k])
        svg.text(lx + 20, y + 4, name)
        svg.text(
            lx + 20 + tw(name) + 8,
            y + 4,
            f"{value / total * 100:.0f}%",
            "start",
            FS,
            MUTE,
        )
    return svg.markup()


def progress_rows(c):
    found = []
    for ln, name, value, _ in pairs(c):
        parts = re.split(r"\s*(?:/|\bof\b|\bout of\b)\s*", value)
        if len(parts) == 2 and value_of(parts[0]) is not None and value_of(parts[1]):
            found.append((name, value_of(parts[0]), value_of(parts[1]), False))
            continue
        number = value_of(value)
        if number is None:
            c.error(f"'{name}' needs a value like 75% or 7200 / 10000", ln.where)
            continue
        total = c.number("total")
        found.append((name, number, total or 100.0, "%" in value or total is None))
    return found


def draw_progress(c, rows):
    W = c.width
    names_w = min(200.0, max(tw(r[0]) for r in rows)) + 12
    info_w = (
        max(
            tw(c.fmt(r[1]) + " of " + c.fmt(r[2])) if not r[3] else tw("100%")
            for r in rows
        )
        + 14
    )
    pitch = 26.0
    H = pitch * len(rows) + 4
    svg = Svg(W, H, c.opts.get("caption") or "Progress")
    track = W - names_w - info_w
    colour = c.colours(1)[0]
    for i, (name, value, total, percent) in enumerate(rows):
        y = i * pitch + pitch / 2 + 2
        share = max(0.0, value / total) if total else 0.0
        svg.text(names_w - 10, y + 4, name, "end")
        svg.rect(names_w, y - 5, track, 10, TRACK)
        svg.rect(names_w, y - 5, track * min(share, 1.0), 10, colour)
        if share > 1:
            svg.line(names_w + track, y - 8, names_w + track, y + 8, INK, 1.2)
        text = f"{share * 100:.0f}%" if percent else f"{c.fmt(value)} of {c.fmt(total)}"
        if c.flag("values", True):
            svg.text(names_w + track + 10, y + 4, text, "start", FS - 0.5)
    return svg.markup()


def bullet_rows(c):
    found = []
    for ln, name, value, _ in pairs(c):
        target = re.search(r"\btarget\s*:?\s*([^,;|]+)", value, re.I)
        ranges = re.search(
            r"\b(?:ranges?|bands?)\s*:?\s*([^;|]+?)(?:\s*(?:,?\s*\btarget\b|,?\s*\bmax\b|$))",
            value,
            re.I,
        )
        top = re.search(r"\bmax\s*:?\s*([^,;|]+)", value, re.I)
        lead = re.split(
            r"\s*(?:,|;|\||\btarget\b|\branges?\b|\bbands?\b|\bmax\b)",
            value,
            maxsplit=1,
            flags=re.I,
        )[0]
        actual = value_of(lead)
        if actual is None:
            c.error(
                f"'{name}' needs a value first, like 270, target 250, ranges 150 225 300",
                ln.where,
            )
            continue
        bands = (
            [
                v
                for v in (
                    value_of(p)
                    for p in re.split(r"[\s,]+", ranges.group(1).strip())
                    if p
                )
                if v is not None
            ]
            if ranges
            else []
        )
        found.append(
            {
                "name": name,
                "value": actual,
                "target": value_of(target.group(1)) if target else None,
                "bands": sorted(bands),
                "max": value_of(top.group(1)) if top else None,
            }
        )
    return found


def draw_bullets(c, rows):
    W = c.width
    names_w = min(190.0, max(tw(r["name"]) for r in rows)) + 14
    pitch = 46.0
    H = pitch * len(rows) + 4
    svg = Svg(W, H, c.opts.get("caption") or "Bullet chart")
    track = W - names_w - 16
    colour = c.colours(1)[0]
    shades = ["#d9d9d2", "#e6e6e0", "#f1f1ec"]
    common = (
        max(
            max([r["value"], r["target"] or 0, r["max"] or 0] + r["bands"])
            for r in rows
        )
        if c.flag("same-scale")
        else None
    )
    for i, r in enumerate(rows):
        y = i * pitch + 6
        top_value = (
            common
            or r["max"]
            or max([r["value"], r["target"] or 0] + r["bands"])
            * (1.0 if r["bands"] else 1.1)
        )
        scale = Scale(0, top_value, track, max(3, math.floor(track / 70)), 0, None)
        svg.text(names_w - 10, y + 13, r["name"], "end", FS, weight="600")
        edges = (
            [0.0]
            + r["bands"]
            + ([scale.max] if not r["bands"] or r["bands"][-1] < scale.max else [])
        )
        for k in range(len(edges) - 1):
            svg.rect(
                names_w + scale(edges[k]),
                y,
                scale(edges[k + 1]) - scale(edges[k]),
                18,
                (
                    shades[min(k, 2)]
                    if len(edges) <= 4
                    else mix("#d4d4cc", "#ffffff", k / (len(edges) - 1))
                ),
            )
        svg.rect(names_w, y + 6, scale(min(r["value"], scale.max)), 6, colour)
        if r["target"] is not None:
            x = names_w + scale(min(r["target"], scale.max))
            svg.line(x, y + 2, x, y + 16, INK, 2.2)
        for t in scale.ticks:
            x = names_w + scale(t)
            svg.line(x, y + 18, x, y + 21, INK, 0.8)
            svg.text(x, y + 32, c.fmt.short(t, scale.step), "middle", FS - 2.5, MUTE)
    return svg.markup()


def gauge_rows(c):
    rows = []
    if c.rest:
        for ln, name, value, _ in pairs(c):
            number = value_of(value)
            if number is None:
                c.error(f"'{name}' needs a number", ln.where)
                continue
            rows.append((name, number))
    elif c.opts.get("value") is not None:
        value = c.number("value")
        if value is not None:
            rows.append((c.text("label"), value))
    return rows


def draw_gauges(c, rows):
    low = c.number("min", 0.0)
    high = c.number("max", 100.0)
    if high <= low:
        c.error("gauge max must be above min")
        return None
    bands = sorted(
        v
        for v in (value_of(p) for p in re.split(r"[\s,;]+", c.text("bands")) if p)
        if v is not None and low < v < high
    )
    target = c.number("target")
    per = min(len(rows), 4)
    W = c.width
    cell = W / per
    radius = min(cell / 2 - 16, 120.0)
    lines = math.ceil(len(rows) / per)
    H = lines * (radius + 56)
    svg = Svg(W, H, c.opts.get("caption") or "Gauge")
    colour = c.colours(1)[0]
    thick = max(10.0, radius * 0.2)

    def arc(cx, cy, r, a, b):
        x1, y1 = cx - r * math.cos(a), cy - r * math.sin(a)
        x2, y2 = cx - r * math.cos(b), cy - r * math.sin(b)
        return f"M{n(x1)} {n(y1)}A{n(r)} {n(r)} 0 0 1 {n(x2)} {n(y2)}"

    for k, (name, value) in enumerate(rows):
        col, line_i = k % per, k // per
        cx = cell * (col + 0.5)
        cy = line_i * (radius + 56) + radius + 10
        share = (max(low, min(high, value)) - low) / (high - low)
        r = radius - thick / 2
        svg.path(arc(cx, cy, r, 0, math.pi), "none", TRACK, thick)
        if share > 0:
            svg.path(arc(cx, cy, r, 0, math.pi * share), "none", colour, thick)
        for edge in bands:
            a = math.pi * (edge - low) / (high - low)
            svg.line(
                cx - (radius + 1) * math.cos(a),
                cy - (radius + 1) * math.sin(a),
                cx - (radius - thick - 1) * math.cos(a),
                cy - (radius - thick - 1) * math.sin(a),
                "#ffffff",
                2.2,
            )
        if target is not None and low <= target <= high:
            a = math.pi * (target - low) / (high - low)
            svg.line(
                cx - (radius + 4) * math.cos(a),
                cy - (radius + 4) * math.sin(a),
                cx - (radius - thick - 4) * math.cos(a),
                cy - (radius - thick - 4) * math.sin(a),
                INK,
                2.4,
            )
        size = max(16.0, min(radius * 0.42, 34.0))
        svg.text(cx, cy - 4, c.fmt(value), "middle", size, weight="600")
        svg.text(cx - r, cy + 16, c.fmt.short(low), "middle", FS - 2, MUTE)
        svg.text(cx + r, cy + 16, c.fmt.short(high), "middle", FS - 2, MUTE)
        if name:
            svg.text(cx, cy + 34, name, "middle", FS)
    return svg.markup()


def tree_items(c):
    groups, current = [], None
    base = None
    for ln, name, value, raw in pairs(c, keep_blank=True):
        indent = len(raw) - len(raw.lstrip())
        base = indent if base is None else min(base, indent)
        number = value_of(value) if value else None
        if indent > base and current is not None:
            if number is None:
                c.error(f"'{name}' needs a number", ln.where)
                continue
            current["children"].append({"name": name, "value": max(number, 0.0)})
            continue
        if number is None and value:
            c.error(f"'{name}' needs a number", ln.where)
            continue
        current = {"name": name, "value": max(number or 0.0, 0.0), "children": []}
        groups.append(current)
    for g in groups:
        if g["children"]:
            g["value"] = sum(ch["value"] for ch in g["children"])
    return [g for g in groups if g["value"] > 0]


def draw_treemap(c, groups):
    W = c.width
    H = W / c.ratio(1.6)
    svg = Svg(W, H, c.opts.get("caption") or "Treemap")
    total = sum(g["value"] for g in groups) or 1
    colours = c.colours(len(groups))
    nested = any(g["children"] for g in groups)
    show_values = c.flag("values", True)
    percent = c.flag("percent", False)

    def label(x, y, w, h, name, value, fill, head=False):
        ink = "#ffffff" if dark(fill) else INK
        lines = wrap_words(name, w - 10, FS - (0 if head else 0.5))
        size = FS if w > 70 else FS - 1.5
        need = len(lines) * (size + 2) + (size if show_values else 0) + 8
        if w < 34 or h < size + 8:
            return
        lines = lines[: max(1, int((h - 8) // (size + 2)) - (1 if show_values else 0))]
        for k, part in enumerate(lines):
            svg.text(
                x + 6,
                y + 6 + size + k * (size + 2),
                (
                    part
                    if tw(part, size) < w - 8
                    else part[: max(1, int((w - 14) / (size * 0.54)))] + "…"
                ),
                "start",
                size,
                ink,
                weight="600" if head else None,
            )
        if show_values and need <= h:
            text = f"{value / total * 100:.0f}%" if percent else c.fmt(value)
            svg.text(
                x + 6,
                y + 6 + size + len(lines) * (size + 2),
                text,
                "start",
                size - 1,
                ink,
            )

    cells = squarify([(g["value"], i) for i, g in enumerate(groups)], 0, 0, W, H)
    for i, x, y, w, h in cells:
        g = groups[i]
        base = colours[i]
        if nested and g["children"]:
            head = FS + 10
            svg.rect(x, y, w, h, base, "#ffffff", 2)
            label(x, y - 2, w, head + 4, g["name"], g["value"], base, True)
            inner = squarify(
                [(ch["value"], j) for j, ch in enumerate(g["children"])],
                x + 2,
                y + head,
                w - 4,
                h - head - 2,
            )
            for j, ix, iy, iw, ih in inner:
                fill = mix(base, "#ffffff", 0.18 + 0.5 * (j % 4) / 4)
                svg.rect(ix, iy, iw, ih, fill, "#ffffff", 1.2)
                label(
                    ix,
                    iy,
                    iw,
                    ih,
                    g["children"][j]["name"],
                    g["children"][j]["value"],
                    fill,
                )
        else:
            fill = (
                base
                if nested or len(groups) <= 8
                else mix(base, "#ffffff", 0.2 * (i // 8))
            )
            svg.rect(x, y, w, h, fill, "#ffffff", 2)
            label(x, y, w, h, g["name"], g["value"], fill)
    return svg.markup()


def sankey_links(c):
    links, nodes = [], []
    for ln in c.rest:
        text = ln.text.strip()
        match = re.match(r"^(.+?)\s*(?:->|→|=>|>)\s*(.+?)\s*[:,|]\s*([^:,|]+)$", text)
        if not match:
            c.error(
                f"cannot read '{text[:50]}' (write 'Coal -> Electricity: 40')", ln.where
            )
            continue
        source, target, amount = (
            match.group(1).strip(),
            match.group(2).strip(),
            value_of(match.group(3)),
        )
        if amount is None or amount <= 0:
            c.error(f"the flow '{text[:40]}' needs a number above 0", ln.where)
            continue
        if source == target:
            c.error(f"'{source}' cannot flow to itself", ln.where)
            continue
        for name in (source, target):
            if name not in nodes:
                nodes.append(name)
        links.append({"from": source, "to": target, "value": amount})
    return nodes, links


def loops(nodes, links):
    seen, stack = set(), set()
    nxt = {name: [l["to"] for l in links if l["from"] == name] for name in nodes}

    def visit(name):
        if name in stack:
            return True
        if name in seen:
            return False
        seen.add(name)
        stack.add(name)
        found = any(visit(m) for m in nxt[name])
        stack.discard(name)
        return found

    return any(visit(name) for name in nodes)


def draw_sankey(c, nodes, links):
    W = c.width
    longest_left = max(tw(f"{name}  {c.fmt(0)}") for name in nodes) + 30
    H = W / c.ratio(1.7)
    svg = Svg(W, H, c.opts.get("caption") or "Sankey diagram")
    inner_w = W - 2 * min(longest_left, W * 0.22)
    x_off = min(longest_left, W * 0.22)
    box, depth, last, value = sankey_layout(nodes, links, inner_w, H - 8)
    colours = c.colours(len(nodes))
    colour = {name: colours[i] for i, name in enumerate(nodes)}
    for link in links:
        a, b = box[link["from"]], box[link["to"]]
        x0, x1 = x_off + a[0] + a[2], x_off + b[0]
        y0, y1 = 4 + link["y0"], 4 + link["y1"]
        t = link["thick"]
        mid = (x0 + x1) / 2
        d = f"M{n(x0)} {n(y0 - t / 2)}C{n(mid)} {n(y0 - t / 2)} {n(mid)} {n(y1 - t / 2)} {n(x1)} {n(y1 - t / 2)}L{n(x1)} {n(y1 + t / 2)}C{n(mid)} {n(y1 + t / 2)} {n(mid)} {n(y0 + t / 2)} {n(x0)} {n(y0 + t / 2)}Z"
        svg.path(d, colour[link["from"]], extra=' fill-opacity="0.32"')
    for name in nodes:
        x, y, w, h = box[name]
        svg.rect(x_off + x, 4 + y, w, h, colour[name])
        label = f"{name}  {c.fmt(value[name])}" if c.flag("values", True) else name
        if depth[name] == last and last > 0:
            svg.text(
                x_off + x + w + 6,
                4 + y + h / 2 + 4,
                label,
                "start",
                FS - 0.5,
                halo=True,
            )
        else:
            svg.text(
                x_off + x - 6, 4 + y + h / 2 + 4, label, "end", FS - 0.5, halo=True
            )
    return svg.markup()


def stat_rows(c):
    found = []
    for ln, name, value, _ in pairs(c):
        main, _, change = value.partition("|")
        if not main.strip():
            c.error(
                f"'{name}' needs a figure, like {name}: 4.2m | +12% on last year",
                ln.where,
            )
            continue
        found.append((name, main.strip(), change.strip()))
    return found


def change_mark(text):
    clean = text.strip()
    if clean.startswith("+") or clean.lower().startswith("up"):
        return "up"
    if clean[:1] in "-−–" or clean.lower().startswith("down"):
        return "down"
    return ""


def arrow_svg(kind, colour):
    if kind == "up":
        d = "M5 1L9 8H1Z"
    else:
        d = "M5 9L9 2H1Z"
    return f'<svg class="ck-arrow" viewBox="0 0 10 10" width="0.62em" height="0.62em"><path d="{d}" fill="{colour}"/></svg>'


def mark_svg(kind, colour):
    if kind == "yes":
        return f'<svg class="ck-mark" viewBox="0 0 16 16" width="1.05em" height="1.05em" role="img" aria-label="yes"><path d="{TICK}" fill="none" stroke="{colour}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    if kind == "no":
        return f'<svg class="ck-mark" viewBox="0 0 16 16" width="1.05em" height="1.05em" role="img" aria-label="no"><path d="{CROSS}" fill="none" stroke="{MUTE}" stroke-width="1.6" stroke-linecap="round"/></svg>'
    share = kind
    body = f'<circle cx="8" cy="8" r="5.6" fill="none" stroke="{colour}" stroke-width="1.2"/>'
    if share >= 1:
        body += f'<circle cx="8" cy="8" r="5.6" fill="{colour}"/>'
    elif share > 0:
        angle = 2 * math.pi * share
        x, y = 8 + 5.6 * math.sin(angle), 8 - 5.6 * math.cos(angle)
        large = 1 if share > 0.5 else 0
        body += (
            f'<path d="M8 8V2.4A5.6 5.6 0 {large} 1 {n(x)} {n(y)}Z" fill="{colour}"/>'
        )
    return f'<svg class="ck-mark" viewBox="0 0 16 16" width="1.05em" height="1.05em" role="img" aria-label="{int(share * 100)}%">{body}</svg>'


def cell_mark(text):
    word = text.strip().lower()
    if word in TRUE_WORDS:
        return "yes"
    if word in FALSE_WORDS:
        return "no"
    if word in PART_WORDS:
        return 0.5
    if word in HARVEY:
        return HARVEY[word]
    return None


def rating_rows(c, out_of):
    found = []
    for ln, name, value, _ in pairs(c):
        main = re.split(r"\s*(?:/|\bout of\b|\bof\b)\s*", value)
        number = value_of(main[0])
        if number is None:
            c.error(f"'{name}' needs a score, like 4 or 4.5/5", ln.where)
            continue
        scale = value_of(main[1]) if len(main) > 1 else None
        if scale:
            number = number / scale * out_of
        if not 0 <= number <= out_of:
            c.error(
                f"the score for '{name}' must be between 0 and {out_of:g}", ln.where
            )
            continue
        found.append((name, number))
    return found


def draw_rating(c, rows, out_of):
    W = c.width
    names_w = min(220.0, max(tw(r[0]) for r in rows)) + 14
    shape = c.choice("shape", {"dots", "bar"}, "dots")
    pitch = 24.0
    H = pitch * len(rows) + 4
    svg = Svg(W, H, c.opts.get("caption") or "Ratings")
    colour = c.colours(1)[0]
    count = int(round(out_of))
    dot = 6.2
    for i, (name, score) in enumerate(rows):
        y = i * pitch + pitch / 2 + 2
        svg.text(names_w - 10, y + 4, name, "end")
        if shape == "bar":
            track = min(W - names_w - 60, 220.0)
            svg.rect(names_w, y - 4, track, 8, TRACK)
            svg.rect(names_w, y - 4, track * score / out_of, 8, colour)
            end = names_w + track
        else:
            for k in range(count):
                x = names_w + dot + k * (dot * 2 + 5)
                fill = max(0.0, min(1.0, score - k))
                svg.circle(x, y, dot - 0.6, "#ffffff", colour, 1.2)
                if fill >= 0.75:
                    svg.circle(x, y, dot - 0.6, colour)
                elif fill >= 0.25:
                    svg.path(
                        f"M{n(x)} {n(y - dot + 0.6)}A{n(dot - 0.6)} {n(dot - 0.6)} 0 0 0 {n(x)} {n(y + dot - 0.6)}Z",
                        colour,
                    )
            end = names_w + count * (dot * 2 + 5)
        if c.flag("values", True):
            svg.text(
                end + 8,
                y + 4,
                f"{score:.1f}".rstrip("0").rstrip(".") + f" / {out_of:g}",
                "start",
                FS - 1,
                MUTE,
            )
    return svg.markup()


def draw_parliament(c, rows):
    rows = [r for r in rows if r[1] is not None and r[1] > 0]
    total = int(sum(round(r[1]) for r in rows))
    if total < 1:
        return None
    if total > 2000:
        c.error("parliament draws up to 2000 seats")
        return None
    colours = c.colours(len(rows))
    W = c.width
    outer = min(W * 0.36, 210.0)
    H = (
        outer
        + 28
        + legend_height([{"name": f"{r[0]} {int(r[1])}"} for r in rows], W - 20)
        + 8
    )
    svg = Svg(W, H, c.opts.get("caption") or "Seats")
    cx, cy = W / 2, outer + 8
    spots, dot = seats(total)
    owner = []
    for k, r in enumerate(rows):
        owner += [k] * int(round(r[1]))
    for (angle, radius), k in zip(spots, owner):
        x, y = cx + outer * radius * math.cos(angle), cy - outer * radius * math.sin(
            angle
        )
        svg.circle(x, y, outer * dot, colours[k])
    svg.text(cx, cy - 6, str(total), "middle", FS + 10, weight="600")
    if c.flag("majority", True):
        need = total // 2 + 1
        svg.text(cx, cy + 12, f"{need} for a majority", "middle", FS - 1.5, MUTE)
        svg.line(cx, cy - outer - 4, cx, cy - outer * 0.38, MUTE, 0.9, "3 3")
    items = [
        {"name": f"{r[0]} {int(round(r[1]))}", "color": colours[k]}
        for k, r in enumerate(rows)
    ]
    legend(svg, items, 10, outer + 26, W - 20)
    return svg.markup()


def range_rows(c):
    found = []
    for ln, name, value, _ in pairs(c):
        parts = [
            p
            for p in re.split(r"\s*(?:\bto\b|,|;|\.\.|–|—)\s*|\s+-\s+", value)
            if p.strip()
        ]
        numbers = [value_of(p) for p in parts]
        if len(numbers) < 2 or None in numbers[:2]:
            c.error(
                f"'{name}' needs a low and a high value, like {name}: -3 to 8", ln.where
            )
            continue
        low, high = sorted(numbers[:2])
        middle = numbers[2] if len(numbers) > 2 else None
        found.append((name, low, high, middle))
    return found


def draw_ranges(c, rows):
    across = c.choice("direction", {"up", "across"}, "up") == "across"
    names = [r[0] for r in rows]
    low = min(r[1] for r in rows)
    high = max(r[2] for r in rows)
    pad = (high - low) * 0.08 or 1
    colour = c.colours(1)[0]
    fixed = (c.number("min"), c.number("max"))
    show = c.flag("values", True)
    if across:
        svg, box, scale = frame_across(
            c,
            names,
            low - pad,
            high + pad,
            [],
            26,
            c.text("xlabel") or c.text("ylabel"),
            fixed,
        )
        left, top, pw, ph = box
        pitch = ph / len(names)
        for i, (name, a, b, m) in enumerate(rows):
            y = top + pitch * (i + 0.5)
            svg.rect(
                left + scale(a),
                y - pitch * 0.3,
                max(scale(b) - scale(a), 2),
                pitch * 0.6,
                tint(colour, 0.25),
            )
            if m is not None:
                svg.line(
                    left + scale(m),
                    y - pitch * 0.34,
                    left + scale(m),
                    y + pitch * 0.34,
                    INK,
                    2,
                )
            if show:
                svg.text(left + scale(a) - 5, y + 4, c.fmt(a), "end", FS - 1.5, MUTE)
                svg.text(left + scale(b) + 5, y + 4, c.fmt(b), "start", FS - 1.5, MUTE)
        axis_lines(svg, box)
        return svg.markup()
    svg = Svg(c.width, c.width / c.ratio(1.7), c.opts.get("caption") or "Range chart")
    box, scale, band = frame_up(
        svg,
        c,
        names,
        low - pad,
        high + pad,
        [],
        c.text("xlabel"),
        c.text("ylabel"),
        fixed=fixed,
        grid=c.flag("grid", True),
    )
    left, top, pw, ph = box
    width = min(band * 0.56, 34)
    for i, (name, a, b, m) in enumerate(rows):
        x = left + band * (i + 0.5)
        svg.rect(
            x - width / 2,
            top + scale(b),
            width,
            max(scale(a) - scale(b), 2),
            tint(colour, 0.25),
        )
        if m is not None:
            svg.line(
                x - width / 2 - 3,
                top + scale(m),
                x + width / 2 + 3,
                top + scale(m),
                INK,
                2,
            )
        if show:
            svg.text(x, top + scale(b) - 5, c.fmt(b), "middle", FS - 1.5, MUTE)
            svg.text(x, top + scale(a) + 14, c.fmt(a), "middle", FS - 1.5, MUTE)
    axis_lines(svg, box)
    if scale.min < 0 < scale.max:
        svg.line(left, top + scale(0), left + pw, top + scale(0), INK, 0.8)
    return svg.markup()


def spark(values, accent, width=92, height=20):
    real = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(real) < 2:
        return ""
    low, high = min(v for _, v in real), max(v for _, v in real)
    span = (high - low) or 1
    count = len(values) - 1 or 1

    def at(i, v):
        return 2 + (width - 6) * i / count, height - 3 - (height - 6) * (v - low) / span

    d = " ".join(
        f"{'M' if k == 0 else 'L'}{n(x)} {n(y)}"
        for k, (x, y) in enumerate(at(i, v) for i, v in real)
    )
    lx, ly = at(*real[-1])
    return (
        f'<svg class="ck-spark" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img">'
        f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.1" stroke-linejoin="round"/>'
        f'<circle cx="{n(lx)}" cy="{n(ly)}" r="2.2" fill="{accent}"/></svg>'
    )


class Kit:
    DIRS = {
        "stackedbar",
        "stacked",
        "area",
        "combo",
        "radar",
        "spider",
        "heatmap",
        "slope",
        "dotplot",
        "dumbbell",
        "multiples",
        "candlestick",
        "poppyramid",
        "likert",
        "datatable",
        "bubble",
        "sparklines",
        "waterfall",
        "funnel",
        "pareto",
        "lollipop",
        "waffle",
        "progress",
        "bullet",
        "gauge",
        "treemap",
        "sankey",
        "keyfigures",
        "compare",
        "rating",
        "parliament",
        "rangebar",
    }

    def ck_open(self, body, line, keys, name, default_width=None):
        self.ensure_section(line)
        head, rest = self.split_options(body, known=keys)
        opts = Options.parse(head, self.report, line.where)
        rest = [ln for ln in rest if ln.text.strip() and not COMMENT.match(ln.text)]
        c = Ctx(self, opts, rest, line, keys, name, default_width)
        c.errors = len(self.report.errors)
        return c

    def ck_table(self, c):
        opts = c.opts
        src = (
            opts.get("src")
            or opts.get("file")
            or opts.get("csv")
            or opts.get("data")
            or opts.get("path")
        )
        if src:
            path = resolve(src, self.bases)
            if path is None:
                c.error(f"data file not found: {src}")
                self.missing_file(src)
                return None
            try:
                rows = read_file(path, opts.get("sheet"))
            except Exception as error:
                c.error(f"cannot read {path.name}: {error}")
                return None
        else:
            texts = [ln.text for ln in c.rest]
            rows = (
                parse_pipe(texts)[0]
                if any("|" in t for t in texts)
                else read_delimited("\n".join(texts), "inline.csv")
            )
        rows = [
            [str(cell).strip() for cell in row]
            for row in rows
            if any(str(cell).strip() for cell in row)
        ]
        if len(rows) < 2:
            c.error(f"{c.name} needs a table: a header row, then one row per item")
            return None
        width = max(len(r) for r in rows)
        return [r + [""] * (width - len(r)) for r in rows]

    def ck_show(self, c, markup):
        if not markup and len(self.report.errors) == c.errors:
            c.error(f"{c.name} has nothing to draw: every value is zero or missing")
        c.opts.finish(c.keys)
        if markup:
            self.emit_figure(c.opts, c.line, markup, "chart", c.default)

    def ck_series_block(self, body, line, keys, name, draw, min_series=1):
        c = self.ck_open(body, line, keys, name)
        rows = self.ck_table(c)
        if rows is None:
            c.opts.finish(keys)
            return
        labels, series = series_of(c, rows, min_series)
        if series is None:
            c.opts.finish(keys)
            return
        self.ck_show(c, draw(c, rows, labels, series))

    def dir_stackedbar(self, args, body, line):
        self.ck_series_block(
            body,
            line,
            STACKED_KEYS,
            "stackedbar",
            lambda c, rows, labels, series: draw_stacked(c, labels, series),
        )

    dir_stacked = dir_stackedbar

    def dir_area(self, args, body, line):
        self.ck_series_block(body, line, AREA_KEYS, "area", draw_area)

    def dir_combo(self, args, body, line):
        self.ck_series_block(
            body,
            line,
            COMBO_KEYS,
            "combo",
            lambda c, rows, labels, series: draw_combo(c, labels, series),
            2,
        )

    def dir_radar(self, args, body, line):
        self.ck_series_block(
            body,
            line,
            RADAR_KEYS,
            "radar",
            lambda c, rows, labels, series: draw_radar(c, labels, series),
        )

    dir_spider = dir_radar

    def dir_heatmap(self, args, body, line):
        c = self.ck_open(body, line, HEAT_KEYS, "heatmap")
        rows = self.ck_table(c)
        self.ck_show(c, draw_heatmap(c, rows) if rows else None)

    def dir_slope(self, args, body, line):
        self.ck_series_block(
            body,
            line,
            SLOPE_KEYS,
            "slope",
            lambda c, rows, labels, series: draw_slope(c, labels, series),
            2,
        )

    def dir_dotplot(self, args, body, line):
        self.ck_series_block(
            body,
            line,
            DOT_KEYS,
            "dotplot",
            lambda c, rows, labels, series: draw_dotplot(c, labels, series),
        )

    dir_dumbbell = dir_dotplot

    def dir_multiples(self, args, body, line):
        self.ck_series_block(body, line, MULTI_KEYS, "multiples", draw_multiples)

    def dir_candlestick(self, args, body, line):
        c = self.ck_open(body, line, CANDLE_KEYS, "candlestick")
        rows = self.ck_table(c)
        self.ck_show(c, draw_candles(c, rows) if rows else None)

    def dir_poppyramid(self, args, body, line):
        self.ck_series_block(
            body,
            line,
            PYRAMID_KEYS,
            "poppyramid",
            lambda c, rows, labels, series: draw_pyramid(c, labels, series),
            2,
        )

    def dir_likert(self, args, body, line):
        self.ck_series_block(
            body,
            line,
            LIKERT_KEYS,
            "likert",
            lambda c, rows, labels, series: draw_likert(c, labels, series),
            2,
        )

    def dir_bubble(self, args, body, line):
        c = self.ck_open(body, line, BUBBLE_KEYS, "bubble")
        rows = self.ck_table(c)
        self.ck_show(c, draw_bubble(c, rows) if rows else None)

    def ck_rows_block(
        self, body, line, keys, name, draw, example, words=(), default_width=None
    ):
        c = self.ck_open(body, line, keys, name, default_width)
        rows = number_rows(c, words)
        if not rows:
            c.error(f"{name} needs lines such as '{example}'")
            c.opts.finish(keys)
            return
        self.ck_show(c, draw(c, rows))

    def dir_waterfall(self, args, body, line):
        self.ck_rows_block(
            body,
            line,
            FALL_KEYS,
            "waterfall",
            draw_waterfall,
            "Sales: +40",
            {"total", "=", "subtotal", "net"},
        )

    def dir_funnel(self, args, body, line):
        self.ck_rows_block(
            body, line, FUNNEL_KEYS, "funnel", draw_funnel, "Visits: 12000"
        )

    def dir_pareto(self, args, body, line):
        self.ck_rows_block(
            body, line, PARETO_KEYS, "pareto", draw_pareto, "Late delivery: 42"
        )

    def dir_lollipop(self, args, body, line):
        self.ck_rows_block(
            body, line, LOLLI_KEYS, "lollipop", draw_lollipop, "Norway: 82"
        )

    def dir_waffle(self, args, body, line):
        self.ck_rows_block(body, line, WAFFLE_KEYS, "waffle", draw_waffle, "Yes: 62%")

    def dir_parliament(self, args, body, line):
        self.ck_rows_block(
            body, line, SEAT_KEYS, "parliament", draw_parliament, "Green: 42"
        )

    def dir_progress(self, args, body, line):
        c = self.ck_open(body, line, PROGRESS_KEYS, "progress")
        rows = progress_rows(c)
        if not rows:
            c.error(
                "progress needs lines such as 'Survey: 75%' or 'Raised: 7200 / 10000'"
            )
        self.ck_show(c, draw_progress(c, rows) if rows else None)

    def dir_bullet(self, args, body, line):
        c = self.ck_open(body, line, BULLET_KEYS, "bullet")
        rows = bullet_rows(c)
        if not rows:
            c.error(
                "bullet needs lines such as 'Revenue: 270, target 250, ranges 150 225 300'"
            )
        self.ck_show(c, draw_bullets(c, rows) if rows else None)

    def dir_gauge(self, args, body, line):
        c = self.ck_open(body, line, GAUGE_KEYS, "gauge", "50%")
        rows = gauge_rows(c)
        if (
            len(rows) > 1
            and not c.opts.get("width")
            and (c.opts.get("wrap") or "").strip().lower() not in {"left", "right"}
        ):
            c.default = f"{min(86, 30 * len(rows))}%"
            c.width = round(length_px(c.default, self.text_width_px()))
        if not rows:
            c.error("gauge needs 'value: 72', or lines such as 'Satisfaction: 72'")
        self.ck_show(c, draw_gauges(c, rows) if rows else None)

    def dir_treemap(self, args, body, line):
        c = self.ck_open(body, line, TREE_KEYS, "treemap")
        groups = tree_items(c)
        if not groups:
            c.error("treemap needs lines such as 'Housing: 1200'")
        self.ck_show(c, draw_treemap(c, groups) if groups else None)

    def dir_sankey(self, args, body, line):
        c = self.ck_open(body, line, SANKEY_KEYS, "sankey")
        nodes, links = sankey_links(c)
        markup = None
        if not links:
            c.error("sankey needs lines such as 'Coal -> Electricity: 40'")
        elif loops(nodes, links):
            c.error("sankey flows must not go round in a circle")
        else:
            markup = draw_sankey(c, nodes, links)
        self.ck_show(c, markup)

    def dir_rangebar(self, args, body, line):
        c = self.ck_open(body, line, RANGE_KEYS, "rangebar")
        rows = range_rows(c)
        if not rows:
            c.error("rangebar needs lines such as 'Jan: -3 to 8'")
        self.ck_show(c, draw_ranges(c, rows) if rows else None)

    def dir_rating(self, args, body, line):
        c = self.ck_open(body, line, RATING_KEYS, "rating", "60%")
        out_of = c.number("out-of", 5.0)
        if not out_of or out_of < 1 or out_of > 10:
            c.error("out-of must be from 1 to 10")
            out_of = 5.0
        rows = rating_rows(c, out_of)
        if not rows:
            c.error("rating needs lines such as 'Battery life: 4/5'")
        self.ck_show(c, draw_rating(c, rows, out_of) if rows else None)

    def ck_caption_html(self, c, kind):
        anchor, cap, _ = ("", "", None)
        if c.opts.get("caption") is not None:
            anchor, cap, _ = self.caption(kind, c.opts, c.line)
        return anchor, cap

    def dir_keyfigures(self, args, body, line):
        c = self.ck_open(body, line, STAT_KEYS, "keyfigures", "100%")
        rows = stat_rows(c)
        if not rows:
            c.error(
                "keyfigures needs lines such as 'Revenue: $4.2m | +12% on last year'"
            )
            c.opts.finish(STAT_KEYS)
            return
        cols = int(c.number("cols", 0) or 0) or min(len(rows), 4)
        cols = max(1, min(cols, 6))
        cells = []
        for index, (name, main, change) in enumerate(rows):
            kind = change_mark(change)
            mark = arrow_svg(kind, MUTE) + " " if kind else ""
            note = (
                f'<div class="ck-chg">{mark}{self.inline(change, c.line)}</div>'
                if change
                else ""
            )
            place = (" ck-start" if index % cols == 0 else "") + (
                " ck-under" if index >= cols else ""
            )
            cells.append(
                f'<div class="ck-kf{place}"><div class="ck-big">{self.inline(main, c.line)}</div><div class="ck-lab">{self.inline(name, c.line)}</div>{note}</div>'
            )
        anchor, cap = self.ck_caption_html(c, "fig")
        width = css_length(c.opts.get("width") or "100%") or "100%"
        source = self.source_line(c.opts, c.line)
        c.opts.finish(STAT_KEYS)
        ident = f' id="{anchor}"' if anchor else ""
        self.emit(
            f'<figure class="fig ck-figs"{ident} style="width:{width}"><div class="ck-kfs" style="--ck-cols:{cols};--ck-accent:{c.accent}">{"".join(cells)}</div>{cap}{source}</figure>'
        )

    def ck_table_figure(self, c, head, body_rows, foot="", after="", narrow=False):
        anchor, cap, _ = self.caption("tbl", c.opts, c.line)
        source = self.source_line(c.opts, c.line)
        note = (
            f'<div class="src">{self.inline(c.opts.get("note"), c.line)}</div>'
            if c.opts.get("note")
            else ""
        )
        size = (c.opts.get("size") or "").strip().lower()
        size_class = {"small": " sm", "tiny": " xs"}.get(size, "")
        if size and size not in {"small", "tiny", "normal"}:
            c.error(f"size must be normal, small or tiny, not '{size}'")
        width = c.opts.get("width")
        style = (
            f' style="width:{css_length(width) or "100%"};margin:0 auto"'
            if width
            else (' style="width:auto;min-width:62%;margin:0 auto"' if narrow else "")
        )
        c.opts.finish(c.keys)
        breakable = " breakable" if body_rows.count("<tr") > 24 else ""
        self.emit(
            f'<figure class="tbl ck-tbl{breakable}" id="{anchor}">{cap}<table class="data table-classic{size_class}"{style}><thead>{head}</thead><tbody>{body_rows}</tbody>{foot}</table>{after}{source}{note}</figure>'
        )

    def dir_datatable(self, args, body, line):
        c = self.ck_open(body, line, TABLE_KEYS, "datatable")
        rows = self.ck_table(c)
        if rows is None:
            c.opts.finish(TABLE_KEYS)
            return
        header, data = rows[0], rows[1:]
        width = len(header)
        numbers = [
            [value_of(cell) if cell.strip() else None for cell in r] for r in data
        ]
        numeric = []
        for j in range(width):
            cells = [r[j] for r in data if r[j].strip()]
            values = [numbers[i][j] for i in range(len(data)) if data[i][j].strip()]
            yearish = "year" in header[j].lower() or years(values) and j == 0
            numeric.append(
                j > 0
                and bool(cells)
                and all(v is not None for v in values)
                and not yearish
            )
        total = c.choice("total", {"no", "row", "column", "both"}, "no")
        average = c.choice("average", {"no", "row", "column", "both"}, "no")
        shade = c.choice("shade", {"no", "yes", "column", "row"}, "no")
        best = c.choice("best", {"no", "max", "min"}, "no")
        cols_num = [j for j in range(width) if numeric[j]]
        if (
            total != "no" or average != "no" or shade != "no" or best != "no"
        ) and not cols_num:
            c.error("datatable has no columns of numbers to add up or shade")
        extra_cols = []
        if total in {"column", "both"}:
            extra_cols.append(("Total", lambda vals: sum(vals)))
        if average in {"column", "both"}:
            extra_cols.append(("Average", lambda vals: sum(vals) / len(vals)))
        row_vals = [
            [numbers[i][j] for j in cols_num if numbers[i][j] is not None]
            for i in range(len(data))
        ]
        accent = c.accent
        every = [
            numbers[i][j]
            for i in range(len(data))
            for j in cols_num
            if numbers[i][j] is not None
        ]

        def shade_style(i, j, value):
            if shade == "no" or value is None:
                return ""
            if shade == "column":
                pool = [
                    numbers[k][j] for k in range(len(data)) if numbers[k][j] is not None
                ]
            elif shade == "row":
                pool = row_vals[i]
            else:
                pool = every
            low, high = min(pool), max(pool)
            share = (value - low) / ((high - low) or 1)
            return f' style="background:{mix("#ffffff", accent, 0.06 + 0.5 * share)}"'

        def bold(i, j, value):
            if best == "no" or value is None:
                return False
            pool = [
                numbers[k][j] for k in range(len(data)) if numbers[k][j] is not None
            ]
            return value == (max(pool) if best == "max" else min(pool))

        heads = "".join(
            f'<th class="{"r" if numeric[j] else ""}">{self.inline(h, c.line)}</th>'
            for j, h in enumerate(header)
        )
        heads += "".join(f'<th class="r">{name}</th>' for name, _ in extra_cols)
        body_html = []
        for i, r in enumerate(data):
            cells = []
            for j in range(width):
                value = numbers[i][j]
                if numeric[j] and value is not None:
                    text = c.fmt(value)
                    text = f"<b>{text}</b>" if bold(i, j, value) else text
                    cells.append(
                        f'<td class="r ck-num"{shade_style(i, j, value)}>{text}</td>'
                    )
                else:
                    cells.append(
                        f'<td class="{"r" if numeric[j] else ""}">{self.inline(r[j], c.line)}</td>'
                    )
            for _, make in extra_cols:
                vals = row_vals[i]
                cells.append(
                    f'<td class="r ck-num">{c.fmt(make(vals)) if vals else ""}</td>'
                )
            body_html.append(
                f'<tr class="{"first" if i == 0 else ""}">{"".join(cells)}</tr>'
            )
        foot_rows = []
        for label, wanted, make in (
            ("Total", total in {"row", "both"}, sum),
            ("Average", average in {"row", "both"}, lambda v: sum(v) / len(v)),
        ):
            if not wanted:
                continue
            cells = [f"<td>{label}</td>"]
            for j in range(1, width):
                vals = [
                    numbers[i][j] for i in range(len(data)) if numbers[i][j] is not None
                ]
                cells.append(
                    f'<td class="r ck-num">{c.fmt(make(vals)) if numeric[j] and vals else ""}</td>'
                )
            for _, make_col in extra_cols:
                vals = [make_col(v) for v in row_vals if v]
                cells.append(
                    f'<td class="r ck-num">{c.fmt(make(vals)) if vals else ""}</td>'
                )
            foot_rows.append(
                f'<tr class="{"total" if label == "Total" else "ck-avg"}">{"".join(cells)}</tr>'
            )
        foot = f"<tfoot>{''.join(foot_rows)}</tfoot>" if foot_rows else ""
        self.ck_table_figure(
            c,
            f"<tr>{heads}</tr>",
            "".join(body_html),
            foot,
            narrow=width + len(extra_cols) <= 4,
        )

    def dir_compare(self, args, body, line):
        c = self.ck_open(body, line, COMPARE_KEYS, "compare")
        rows = self.ck_table(c)
        if rows is None:
            c.opts.finish(COMPARE_KEYS)
            return
        header, data = rows[0], rows[1:]
        best = c.text("best").lower()
        names = [h.lower() for h in header[1:]]
        if best and best not in names:
            c.warn(f"best '{best}' is not a column{suggest(best, names)}")
        colour = c.accent
        star = [j for j, h in enumerate(header) if j and h.lower() == best]
        used = set()

        def cls(j, extra=""):
            classes = ("c" if j else "") + (" ck-best" if j in star else "") + extra
            return f' class="{classes.strip()}"' if classes.strip() else ""

        heads = "".join(
            f"<th{cls(j)}>{self.inline(h, c.line)}</th>" for j, h in enumerate(header)
        )
        body_html = []
        for i, r in enumerate(data):
            cells = [f"<td>{self.inline(r[0], c.line)}</td>"]
            for j in range(1, len(header)):
                mark = cell_mark(r[j])
                if mark is None:
                    cells.append(f"<td{cls(j)}>{self.inline(r[j], c.line)}</td>")
                    continue
                used.add(mark if isinstance(mark, str) else "part")
                cells.append(f"<td{cls(j)}>{mark_svg(mark, colour)}</td>")
            body_html.append(
                f'<tr class="{"first" if i == 0 else ""}">{"".join(cells)}</tr>'
            )
        if c.flag("key", False) and used:
            parts = []
            if "yes" in used:
                parts.append(f"{mark_svg('yes', colour)} yes")
            if "part" in used:
                parts.append(f"{mark_svg(0.5, colour)} partly")
            if "no" in used:
                parts.append(f"{mark_svg('no', colour)} no")
            note = '<div class="src ck-key">' + "&emsp;".join(parts) + "</div>"
        else:
            note = ""
        self.ck_table_figure(c, f"<tr>{heads}</tr>", "".join(body_html), after=note)

    def dir_sparklines(self, args, body, line):
        c = self.ck_open(body, line, SPARK_KEYS, "sparklines")
        rows = []
        for ln, name, value, _ in pairs(c):
            values = [
                value_of(p) for p in re.split(r"\s*[,;]\s*|\s+", value.strip()) if p
            ]
            if len([v for v in values if v is not None]) < 2 or any(
                v is None for v in values
            ):
                c.error(
                    f"'{name}' needs two or more numbers, like {name}: 3, 5, 4, 8",
                    ln.where,
                )
                continue
            rows.append((name, values))
        if not rows:
            c.error("sparklines needs lines such as 'Sales: 3, 5, 4, 8, 9'")
            c.opts.finish(SPARK_KEYS)
            return
        change = c.choice("change", {"percent", "value", "no"}, "percent")
        show = {
            p.strip().lower()
            for p in re.split(r"\s*,\s*", c.text("show", "latest"))
            if p.strip()
        }
        bad = show - {"latest", "first", "min", "max", "average", "none"}
        if bad:
            c.error(
                f"show can list latest, first, min, max and average, not '{sorted(bad)[0]}'"
            )
        extras = [k for k in ("first", "min", "max", "average", "latest") if k in show]
        heads = f'<th></th><th>{self.inline(c.text("period"), c.line) if c.text("period") else ""}</th>'
        heads += "".join(f'<th class="r">{k.capitalize()}</th>' for k in extras)
        heads += '<th class="r">Change</th>' if change != "no" else ""
        body_rows = []
        for i, (name, values) in enumerate(rows):
            picks = {
                "first": values[0],
                "latest": values[-1],
                "min": min(values),
                "max": max(values),
                "average": sum(values) / len(values),
            }
            cells = [
                f"<td>{self.inline(name, c.line)}</td>",
                f'<td class="ck-sp">{spark(values, c.accent)}</td>',
            ]
            cells += [f'<td class="r ck-num">{c.fmt(picks[k])}</td>' for k in extras]
            if change != "no":
                delta = values[-1] - values[0]
                if change == "percent" and values[0]:
                    text = f"{delta / abs(values[0]) * 100:+.0f}%".replace("-", "−")
                elif change == "percent":
                    text = "–"
                else:
                    text = ("+" if delta > 0 else "") + c.fmt(delta)
                kind = "up" if delta > 0 else "down" if delta < 0 else ""
                mark = arrow_svg(kind, MUTE) + " " if kind else ""
                cells.append(f'<td class="r ck-num">{mark}{text}</td>')
            body_rows.append(
                f'<tr class="{"first" if i == 0 else ""}">{"".join(cells)}</tr>'
            )
        self.ck_table_figure(c, f"<tr>{heads}</tr>", "".join(body_rows), narrow=True)
