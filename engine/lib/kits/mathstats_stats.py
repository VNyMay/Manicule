import html
import math
import re
from fractions import Fraction

from . import FIGURE_KEYS
from .mathstats_dist import (
    binomial_pmf,
    chi2_cdf,
    chi2_inv,
    chi2_pdf,
    linear_fit,
    mean,
    median,
    normal_cdf,
    normal_inv,
    normal_pdf,
    pearson,
    poisson_pmf,
    poly_fit,
    quartiles,
    r_squared,
    ranks,
    t_cdf,
    t_inv,
    t_pdf,
    variance,
)
from .mathstats_draw import (
    GRID,
    SOFT,
    Frame,
    html_math,
    mtext,
    mwidth,
    new_canvas,
    pair_text,
    pair_width,
    pick_step,
    polyline,
    span_of,
)
from .mathstats_expr import MathError, Formula, constant, exact, frac_text, normal_text, num
from .mathstats_draw import finish
from .svgtools import GREY, INK, WHITE, begin, fmt, mix

TABLE_FIGURE = {"caption", "id", "source"}
NUMBER = re.compile(r"[-+−]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def values_of(text):
    return [float(v.replace("−", "-")) for v in NUMBER.findall(text)]


def cell(compiler, line, text, math_=False):
    if math_:
        return compiler.inline(f"${text}$", line)
    return html.escape(text)


def emit_table(compiler, opts, line, head, rows, align=None, total=False, note="", heads=1, small=False):
    compiler.ensure_section(line)
    anchor, cap, _ = compiler.caption("tbl", opts, line)
    source = compiler.source_line(opts, line)
    align = align or ["" for _ in head[0]]
    out = ["<thead>"]
    for row in head[:heads]:
        out.append("<tr>" + "".join(f'<th class="{align[i]}">{c}</th>' if align[i] else f"<th>{c}</th>" for i, c in enumerate(row)) + "</tr>")
    out.append("</thead><tbody>")
    for index, row in enumerate(rows):
        klass = ' class="total"' if total and index == len(rows) - 1 else ""
        out.append(f"<tr{klass}>" + "".join(f'<td class="{align[i]}">{c}</td>' if align[i] else f"<td>{c}</td>" for i, c in enumerate(row)) + "</tr>")
    out.append("</tbody>")
    style = "width:auto;min-width:62%;margin:0 auto" if len(head[0]) <= 3 else "width:auto;margin:0 auto"
    size = " sm" if small else ""
    note_html = f'<div class="ms-note">{note}</div>' if note else ""
    compiler.emit(f'<figure class="tbl ms-tbl" id="{anchor}">{cap}<table class="data{size} table-classic" style="{style}">{"".join(out)}</table>{note_html}{source}</figure>')


def tally(count):
    width = 0
    parts = []
    full, rest = divmod(int(count), 5)
    x = 2
    for _ in range(full):
        for k in range(4):
            parts.append(f'<line x1="{x + k * 4}" y1="2" x2="{x + k * 4}" y2="14"/>')
        parts.append(f'<line x1="{x - 2}" y1="12" x2="{x + 14}" y2="4"/>')
        x += 22
    for k in range(rest):
        parts.append(f'<line x1="{x + k * 4}" y1="2" x2="{x + k * 4}" y2="14"/>')
    width = x + rest * 4 + 2
    return f'<svg class="ms-tally" viewBox="0 0 {width} 16" style="height:0.95em;width:{width / 16 * 0.95:.2f}em;vertical-align:-0.12em" stroke="currentColor" stroke-width="1.1" stroke-linecap="round">{"".join(parts)}</svg>'


CLASS_ROW = re.compile(r"^\s*(?:\[|\()?\s*(?P<a>[-+−]?\d*\.?\d+)\s*(?:-|–|to|,|<=?\s*\w+\s*<|≤\s*\w+\s*<)\s*(?P<b>[-+−]?\d*\.?\d+)\s*(?:\)|\])?\s*[:|]\s*(?P<f>[-+−]?\d*\.?\d+)\s*$", re.I)


def read_classes(rows, opts, report, line, keyname="histogram"):
    classes, raw = [], []
    for ln in rows:
        text = normal_text(ln.text)
        match = CLASS_ROW.match(text.replace("≤", "<=").replace("<=", "<=").replace(" x ", " x "))
        if match:
            a, b, f = float(match.group("a")), float(match.group("b")), float(match.group("f"))
            if b <= a or f < 0:
                report.error(ln.where, f"the class '{text.strip()[:30]}' needs a lower bound below the upper bound and a frequency of 0 or more")
                continue
            classes.append([a, b, f])
            continue
        found = values_of(text)
        if found and not re.search(r"[A-Za-z]", text):
            raw += found
            continue
        report.error(ln.where, f"cannot read '{text.strip()[:40]}' (write '0-10: 5' for a class, or the raw numbers)")
    if raw and not classes:
        width = constant(opts.get("classwidth") or opts.get("class-width") or "") if (opts.get("classwidth") or opts.get("class-width")) else None
        low, high = min(raw), max(raw)
        if width is None:
            target = max(4, min(12, round(1 + math.log2(len(raw)))))
            width = pick_step(low, high, target) if high > low else 1.0
        start = constant(opts.get("start")) if opts.get("start") else math.floor(low / width) * width
        count = int(math.floor((high - start) / width)) + 1
        classes = [[start + k * width, start + (k + 1) * width, 0.0] for k in range(count)]
        for value in raw:
            k = min(int((value - start) // width), count - 1)
            if k >= 0:
                classes[k][2] += 1
    classes.sort()
    for (a, b, _), (c, d, _) in zip(classes, classes[1:]):
        if c < b - 1e-9:
            report.error(line.where, f"classes {num(a)}-{num(b)} and {num(c)}-{num(d)} overlap")
            return []
    return classes


HIST_KEYS = FIGURE_KEYS | {"density", "xlabel", "ylabel", "classwidth", "class-width", "start", "polygon", "values", "grid", "height"}


def draw_histogram(compiler, body, line):
    opts, rows = begin(compiler, body, line, HIST_KEYS)
    report = compiler.report
    classes = read_classes(rows, opts, report, line)
    if not classes:
        report.error(line.where, "histogram needs classes such as '0-10: 5' or a list of numbers")
        return
    widths = {round(b - a, 9) for a, b, _ in classes}
    density = opts.flag("density", len(widths) > 1)
    heights = [f / (b - a) if density else f for a, b, f in classes]
    top = max(heights) or 1
    step = pick_step(0, top, 6)
    yr = (0.0, math.ceil(top / step + 0.15) * step)
    low, high = classes[0][0], classes[-1][1]
    pad = (high - low) * 0.04
    xr = (low - pad, high + pad)
    canvas = new_canvas(compiler, 470, 320)
    frame = Frame(canvas, (62, 20, 450, 270), xr, yr)
    left, top_, right, bottom = frame.box
    if opts.flag("grid", True):
        for value in axis_ticks(yr, step):
            canvas.line(left, frame.py(value), right, frame.py(value), GRID, 0.55)
    for (a, b, f), h in zip(classes, heights):
        x1, x2, y = frame.px(a), frame.px(b), frame.py(h)
        canvas.rect(x1, y, x2 - x1, bottom - y, canvas.accent, INK, 0.9, opacity=0.24)
        if opts.flag("values", False):
            mtext(canvas, (x1 + x2) / 2, y - 7, num(f), 9.5)
    if opts.flag("polygon", False):
        pts = [(frame.px((a + b) / 2), frame.py(h)) for (a, b, _), h in zip(classes, heights)]
        canvas.path(polyline(pts), "none", INK, 1.3)
        for x, y in pts:
            canvas.circle(x, y, 2.4, INK, INK, 0.5)
    canvas.line(left - 4, bottom, right + 4, bottom, INK, 0.9)
    canvas.line(left, bottom + 4, left, top_ - 6, INK, 0.9)
    edges = sorted({a for a, _, _ in classes} | {b for _, b, _ in classes})
    every = max(1, math.ceil(len(edges) / 12))
    for k, value in enumerate(edges):
        x = frame.px(value)
        canvas.line(x, bottom, x, bottom + 3, INK, 0.8)
        if k % every == 0 or k == len(edges) - 1:
            mtext(canvas, x, bottom + 11, num(value), 9.5)
    for value in axis_ticks(yr, step):
        y = frame.py(value)
        canvas.line(left - 3, y, left, y, INK, 0.8)
        mtext(canvas, left - 6, y, num(value), 9.5, "end")
    ylabel = opts.get("ylabel") or ("Frequency density" if density else "Frequency")
    mtext(canvas, 16, (top_ + bottom) / 2, ylabel, 10.5, "middle", INK, angle=-90, plain=True)
    if opts.get("xlabel"):
        mtext(canvas, (left + right) / 2, bottom + 30, opts.get("xlabel"), 10.5, plain=True)
    finish(compiler, opts, line, canvas, HIST_KEYS)


def axis_ticks(yr, step):
    return [k * step for k in range(int(math.floor(yr[0] / step)), int(math.floor(yr[1] / step + 1e-9)) + 1)]


def monotone(xs, ys):
    n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [0.0 if d[i - 1] * d[i] <= 0 else (d[i - 1] + d[i]) / 2 for i in range(1, n - 1)] + [d[-1]]
    for i in range(n - 1):
        if d[i] == 0:
            m[i] = m[i + 1] = 0.0
            continue
        a, b = m[i] / d[i], m[i + 1] / d[i]
        s = a * a + b * b
        if s > 9:
            t = 3 / math.sqrt(s)
            m[i], m[i + 1] = t * a * d[i], t * b * d[i]

    def at(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(k for k in range(n - 1) if xs[k] <= x)
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
        return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1]

    return at


def inverse(fn, target, low, high):
    for _ in range(100):
        mid = (low + high) / 2
        if fn(mid) < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2


CUM_KEYS = HIST_KEYS | {"show", "curve", "read", "at", "places"}


def draw_cumfreq(compiler, body, line):
    opts, rows = begin(compiler, body, line, CUM_KEYS)
    report = compiler.report
    classes = read_classes(rows, opts, report, line)
    if not classes:
        report.error(line.where, "cumfreq needs classes such as '0-10: 5' or a list of numbers")
        return
    xs, ys, total = [classes[0][0]], [0.0], 0.0
    for a, b, f in classes:
        total += f
        xs.append(b)
        ys.append(total)
    if total <= 0:
        report.error(line.where, "the frequencies add up to 0")
        return
    smooth = (opts.get("curve") or "smooth").lower() != "straight"
    fn = monotone(xs, ys) if smooth else (lambda x: piecewise_linear(xs, ys, x))
    places = int(opts.number("places", 1))
    step = pick_step(0, total, 6)
    yr = (0.0, math.ceil(total / step) * step)
    pad = (xs[-1] - xs[0]) * 0.04
    canvas = new_canvas(compiler, 470, 340)
    frame = Frame(canvas, (62, 40, 450, 290), (xs[0] - pad, xs[-1] + pad), yr)
    left, top, right, bottom = frame.box
    if opts.flag("grid", True):
        for value in axis_ticks(yr, step):
            canvas.line(left, frame.py(value), right, frame.py(value), GRID, 0.55)
        xstep = pick_step(xs[0], xs[-1], 10)
        for value in axis_ticks((xs[0], xs[-1]), xstep):
            if value >= xs[0] - 1e-9:
                canvas.line(frame.px(value), top, frame.px(value), bottom, GRID, 0.55)
    reads = []
    show = (opts.get("show") or "median, quartiles").lower()
    if "median" in show:
        reads.append(("Median", total / 2))
    if "quartile" in show or "iqr" in show:
        reads += [("Q₁", total / 4), ("Q₃", 3 * total / 4)]
    for found in re.findall(r"(?:percentile|p)\s*(\d+(?:\.\d+)?)", show):
        reads.append((f"P{num(float(found))}", total * float(found) / 100))
    for part in re.split(r"\s*[,;\u060c\u061b]\s*", opts.get("read") or ""):
        if part.strip():
            value = constant(part)
            if value is None or not 0 <= value <= total:
                report.error(line.where, f"'read: {part}' must be a cumulative frequency between 0 and {num(total)}")
            else:
                reads.append((f"cf {num(value)}", value))
    found_values = []
    for name, target in reads:
        x = inverse(fn, target, xs[0], xs[-1])
        found_values.append((name, x))
        canvas.line(left, frame.py(target), frame.px(x), frame.py(target), canvas.accent, 1, "4 3")
        canvas.line(frame.px(x), frame.py(target), frame.px(x), bottom, canvas.accent, 1, "4 3")
        mtext(canvas, frame.px(x) + 3, bottom - 8, num(x, places), 9, "start", canvas.accent, halo=True)
    for part in re.split(r"\s*[,;\u060c\u061b]\s*", opts.get("at") or ""):
        if part.strip():
            value = constant(part)
            if value is None or not xs[0] <= value <= xs[-1]:
                report.error(line.where, f"'at: {part}' must be a value between {num(xs[0])} and {num(xs[-1])}")
                continue
            y = fn(value)
            canvas.line(frame.px(value), bottom, frame.px(value), frame.py(y), canvas.accent, 1, "4 3")
            canvas.line(frame.px(value), frame.py(y), left, frame.py(y), canvas.accent, 1, "4 3")
            mtext(canvas, left + 4, frame.py(y) - 7, num(y, places), 9, "start", canvas.accent, halo=True)
            found_values.append((f"cf at {num(value)}", y))
    pts = [(frame.px(xs[0] + (xs[-1] - xs[0]) * i / 300), frame.py(fn(xs[0] + (xs[-1] - xs[0]) * i / 300))) for i in range(301)]
    canvas.path(polyline(pts), "none", INK, 1.6)
    for x, y in zip(xs, ys):
        canvas.circle(frame.px(x), frame.py(y), 2.6, INK, INK, 0.5)
    canvas.line(left - 4, bottom, right + 4, bottom, INK, 0.9)
    canvas.line(left, bottom + 4, left, top - 6, INK, 0.9)
    every = max(1, math.ceil(len(xs) / 12))
    for k, value in enumerate(xs):
        x = frame.px(value)
        canvas.line(x, bottom, x, bottom + 3, INK, 0.8)
        if k % every == 0 or k == len(xs) - 1:
            mtext(canvas, x, bottom + 11, num(value), 9.5)
    for value in axis_ticks(yr, step):
        y = frame.py(value)
        canvas.line(left - 3, y, left, y, INK, 0.8)
        mtext(canvas, left - 6, y, num(value), 9.5, "end")
    mtext(canvas, 16, (top + bottom) / 2, opts.get("ylabel") or "Cumulative frequency", 10.5, "middle", INK, angle=-90, plain=True)
    if opts.get("xlabel"):
        mtext(canvas, (left + right) / 2, bottom + 30, opts.get("xlabel"), 10.5, plain=True)
    summary = []
    named = dict(found_values)
    for name, value in found_values:
        if name in {"Q₁", "Q₃"}:
            continue
        summary.append(f"{name} ≈ {num(value, places)}")
    if "Q₁" in named:
        summary.append(f"Q₁ ≈ {num(named['Q₁'], places)}")
        summary.append(f"Q₃ ≈ {num(named['Q₃'], places)}")
        if "iqr" in show or "quartile" in show:
            summary.append(f"IQR ≈ {num(named['Q₃'] - named['Q₁'], places)}")
    mtext(canvas, left, 16, ",   ".join(summary), 10.5, "start", INK)
    finish(compiler, opts, line, canvas, CUM_KEYS)


def piecewise_linear(xs, ys, x):
    if x <= xs[0]:
        return ys[0]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])
    return ys[-1]


FREQ_KEYS = TABLE_FIGURE | {"show", "group", "classwidth", "start", "label", "sort", "mean"}


def draw_freqtable(compiler, body, line):
    head, rest = compiler.split_options(body, known=FREQ_KEYS)
    from ..util import Options

    opts = Options.parse(head, compiler.report, line.where)
    report = compiler.report
    items = []
    for ln in rest:
        text = ln.text.strip()
        if not text or text.startswith(("%%", "//")):
            continue
        items += [part.strip() for part in re.split(r"\s*[,;\u060c\u061b]\s*|\s+(?=[-+]?\d)", text) if part.strip()]
    if not items:
        report.error(line.where, "freqtable needs data such as '3, 4, 4, 5, 6'")
        return
    numeric = all(NUMBER.fullmatch(item.replace("−", "-")) for item in items)
    show = (opts.get("show") or "tally").lower()
    group = opts.get("group") or opts.get("classwidth")
    label = opts.get("label") or ("Value" if numeric else "Category")
    rows, keys = [], []
    if numeric and group:
        width = constant(group)
        if width is None or width <= 0:
            report.error(line.where, "'group' needs a class width such as 10")
            return
        data = [float(i.replace("−", "-")) for i in items]
        start = constant(opts.get("start")) if opts.get("start") else math.floor(min(data) / width) * width
        count = int((max(data) - start) // width) + 1
        counts = [0] * count
        for value in data:
            counts[min(int((value - start) // width), count - 1)] += 1
        for k in range(count):
            a, b = start + k * width, start + (k + 1) * width
            keys.append((f"{num(a)} ≤ x < {num(b)}", (a + b) / 2))
        freq = counts
    elif numeric:
        data = [float(i.replace("−", "-")) for i in items]
        values = sorted(set(data))
        keys = [(num(v), v) for v in values]
        freq = [data.count(v) for v in values]
    else:
        seen = []
        for item in items:
            if item not in seen:
                seen.append(item)
        if (opts.get("sort") or "").lower() in {"yes", "frequency", "count"}:
            seen.sort(key=lambda k: -items.count(k))
        keys = [(k, None) for k in seen]
        freq = [items.count(k) for k in seen]
    total = sum(freq)
    columns = [label]
    if "tally" in show:
        columns.append("Tally")
    columns.append("Frequency")
    if "relative" in show:
        columns.append("Relative frequency")
    if "percent" in show:
        columns.append("Percentage")
    if "cumulative" in show:
        columns.append("Cumulative frequency")
    running = 0
    for (name, _), f in zip(keys, freq):
        running += f
        row = [cell(compiler, line, name, numeric and group)]
        if "tally" in show:
            row.append(tally(f))
        row.append(num(f))
        if "relative" in show:
            row.append(num(f / total, 3))
        if "percent" in show:
            row.append(num(100 * f / total, 1) + "%")
        if "cumulative" in show:
            row.append(num(running))
        rows.append(row)
    totals = ["Total"] + ([""] if "tally" in show else []) + [num(total)]
    if "relative" in show:
        totals.append("1")
    if "percent" in show:
        totals.append("100%")
    if "cumulative" in show:
        totals.append("")
    rows.append(totals)
    align = [""] + (["" if "tally" in show else "r"] if "tally" in show else []) + ["r"] * (len(columns) - 1 - (1 if "tally" in show else 0))
    note = ""
    if numeric and opts.flag("mean", False):
        mids = [v for _, v in keys]
        average = sum(m * f for m, f in zip(mids, freq)) / total
        note = html_math(f"Mean {'≈' if group else '='} {num(average, 3)}")
    emit_table(compiler, opts, line, [columns], rows, align, True, note)
    opts.finish(FREQ_KEYS)


TWO_KEYS = TABLE_FIGURE | {"columns", "show", "totals", "places"}


def draw_twoway(compiler, body, line):
    head, rest = compiler.split_options(body, known=TWO_KEYS)
    from ..util import Options

    opts = Options.parse(head, compiler.report, line.where)
    report = compiler.report
    names = [n.strip() for n in (opts.get("columns") or "").replace("\u060c", ",").split(",") if n.strip()]
    data = []
    for ln in rest:
        text = ln.text.strip()
        if not text or text.startswith(("%%", "//")):
            continue
        name, colon, values = text.partition(":")
        if not colon:
            report.error(ln.where, f"cannot read '{text[:40]}' (write 'Male: 12, 8')")
            continue
        numbers = values_of(values)
        if not numbers:
            report.error(ln.where, f"'{name.strip()}' needs counts such as '12, 8'")
            continue
        data.append((name.strip(), numbers))
    if not data:
        report.error(line.where, "twoway needs rows such as 'Male: 12, 8'")
        return
    width = max(len(v) for _, v in data)
    if any(len(v) != width for _, v in data):
        report.error(line.where, "every row needs the same number of counts")
        return
    names = names or [chr(65 + k) for k in range(width)]
    if len(names) != width:
        report.error(line.where, f"'columns' lists {len(names)} names but the rows have {width} counts")
        names = (names + [chr(65 + k) for k in range(width)])[:width]
    show = (opts.get("show") or "counts").lower()
    places = int(opts.number("places", 1 if "percent" in show else 3))
    totals = opts.flag("totals", True)
    grand = sum(sum(v) for _, v in data)
    col_totals = [sum(v[k] for _, v in data) for k in range(width)]

    def shown(value, row_total, col_total):
        if "row" in show:
            return num(100 * value / row_total, places) + "%" if row_total else "–"
        if "column" in show or "col" in show:
            return num(100 * value / col_total, places) + "%" if col_total else "–"
        if "percent" in show:
            return num(100 * value / grand, places) + "%"
        if "prob" in show:
            fraction = Fraction(int(value), int(grand)) if float(value).is_integer() and float(grand).is_integer() else None
            return frac_text(fraction) if fraction is not None and fraction.denominator <= 1000 and "dec" not in show else num(value / grand, places)
        return num(value)

    rows = []
    for name, values in data:
        row_total = sum(values)
        row = [html.escape(name)] + [shown(v, row_total, col_totals[k]) for k, v in enumerate(values)]
        if totals:
            row.append(f"<b>{shown(row_total, row_total, grand)}</b>")
        rows.append(row)
    if totals:
        rows.append(["Total"] + [shown(c, grand, c) for c in col_totals] + [shown(grand, grand, grand)])
    head_row = [""] + [html.escape(n) for n in names] + (["Total"] if totals else [])
    align = [""] + ["r"] * (len(head_row) - 1)
    emit_table(compiler, opts, line, [head_row], rows, align, totals)
    opts.finish(TWO_KEYS)


REG_KEYS = FIGURE_KEYS | {"xlabel", "ylabel", "model", "show", "predict", "residuals", "method", "places", "x", "y", "grid", "height", "line"}
MODELS = {"linear", "quadratic", "cubic", "exponential", "power", "logarithmic"}


def read_pairs(rows, report):
    xs, ys = [], []
    for ln in rows:
        text = ln.text.strip()
        found = values_of(text.replace(":", " "))
        if len(found) != 2 or re.search(r"[A-Za-z]", text):
            report.error(ln.where, f"cannot read '{text[:40]}' (write one pair per line, like '2, 5.1')")
            continue
        xs.append(found[0])
        ys.append(found[1])
    return xs, ys


def coef(value, places):
    return num(value, 6, places)


def model_fit(model, xs, ys, places):
    if model == "linear":
        fit = linear_fit(xs, ys)
        if not fit:
            return None
        m, c = fit
        sign = "−" if c < 0 else "+"
        return (lambda x: m * x + c), f"y = {coef(m, places)}x {sign} {coef(abs(c), places)}"
    if model in {"quadratic", "cubic"}:
        degree = 2 if model == "quadratic" else 3
        if len(xs) <= degree:
            return None
        found = poly_fit(xs, ys, degree)
        if not found:
            return None
        text = "y = "
        for power in range(degree, -1, -1):
            value = found[power]
            term = coef(abs(value), places) + ("x^" + str(power) if power > 1 else "x" if power == 1 else "")
            if power == degree:
                text += ("−" if value < 0 else "") + term
            else:
                text += f" {'−' if value < 0 else '+'} {term}"
        return (lambda x: sum(found[p] * x**p for p in range(degree + 1))), text
    if model == "exponential":
        if any(y <= 0 for y in ys):
            return None
        fit = linear_fit(xs, [math.log(y) for y in ys])
        if not fit:
            return None
        k, c = fit
        a, b = math.exp(c), math.exp(k)
        return (lambda x: a * b**x), f"y = {coef(a, places)} × {coef(b, places)}^x"
    if model == "power":
        if any(x <= 0 for x in xs) or any(y <= 0 for y in ys):
            return None
        fit = linear_fit([math.log(x) for x in xs], [math.log(y) for y in ys])
        if not fit:
            return None
        b, c = fit
        a = math.exp(c)
        return (lambda x: a * x**b if x > 0 else None), f"y = {coef(a, places)}x^{{{coef(b, places)}}}"
    if any(x <= 0 for x in xs):
        return None
    fit = linear_fit([math.log(x) for x in xs], ys)
    if not fit:
        return None
    b, a = fit
    sign = "−" if b < 0 else "+"
    return (lambda x: a + b * math.log(x) if x > 0 else None), f"y = {coef(a, places)} {sign} {coef(abs(b), places)} ln x"


def draw_regression(compiler, body, line):
    opts, rows = begin(compiler, body, line, REG_KEYS)
    report = compiler.report
    xs, ys = read_pairs(rows, report)
    if len(xs) < 3:
        report.error(line.where, "regression needs at least three pairs such as '2, 5.1'")
        return
    places = int(opts.number("places", 3))
    method = (opts.get("method") or "pearson").lower()
    model = (opts.get("model") or "linear").lower()
    if model not in MODELS:
        report.error(line.where, f"'model' must be one of: {', '.join(sorted(MODELS))}")
        model = "linear"
    show = (opts.get("show") or ("rs" if method.startswith("spear") else "equation, r")).lower()
    fit = None
    if not method.startswith("spear") and opts.flag("line", True):
        found = model_fit(model, xs, ys, places)
        if found is None:
            report.error(line.where, f"a {model} model cannot be fitted to these values")
        else:
            fit = found
    lines = []
    if fit and "equation" in show:
        lines.append(fit[1])
    if method.startswith("spear"):
        rs = pearson(ranks(xs), ranks(ys))
        if rs is not None:
            lines.append(f"r_s = {num(rs, places)}")
    elif model == "linear" and re.search(r"\br\b", show.replace("r2", "").replace("r²", "")):
        r = pearson(xs, ys)
        if r is not None:
            lines.append(f"r = {num(r, places)}")
    if fit and ("r2" in show or "r²" in show or (model != "linear" and "r" in show.split(", ") and not method.startswith("spear"))):
        value = r_squared(xs, ys, fit[0]) if model == "linear" else r_squared(xs, ys, fit[0])
        if value is not None:
            lines.append(f"R^2 = {num(value, places)}")
    predictions = []
    for part in re.split(r"\s*[,;\u060c\u061b]\s*", opts.get("predict") or ""):
        if part.strip() and fit:
            value = constant(part)
            if value is None or fit[0](value) is None:
                report.error(line.where, f"cannot predict at '{part}'")
                continue
            predictions.append((value, fit[0](value)))
    allx = xs + [p[0] for p in predictions]
    ally = ys + [p[1] for p in predictions]
    xr = span_of(opts.get("x")) or padded(min(allx), max(allx))
    yr = span_of(opts.get("y")) or padded(min(ally), max(ally))
    top_room = 15 * len(lines)
    canvas = new_canvas(compiler, 470, 300 + top_room)
    frame = Frame(canvas, (62, 16 + top_room, 450, 252 + top_room), xr, yr)
    left, top, right, bottom = frame.box
    xstep, ystep = pick_step(*xr, 8), pick_step(*yr, 6)
    if opts.flag("grid", True):
        for value in axis_ticks(xr, xstep):
            if xr[0] <= value <= xr[1]:
                canvas.line(frame.px(value), top, frame.px(value), bottom, GRID, 0.55)
        for value in axis_ticks(yr, ystep):
            if yr[0] <= value <= yr[1]:
                canvas.line(left, frame.py(value), right, frame.py(value), GRID, 0.55)
    clip = frame.clip()
    if fit:
        pts = []
        for i in range(301):
            x = xr[0] + (xr[1] - xr[0]) * i / 300
            y = fit[0](x)
            if y is not None and abs(y) < 1e9:
                pts.append((frame.px(x), frame.py(y)))
        if len(pts) > 1:
            canvas.path(polyline(pts), "none", canvas.accent, 1.6, extra=clip)
        if opts.flag("residuals", False):
            for x, y in zip(xs, ys):
                fy = fit[0](x)
                if fy is not None:
                    canvas.line(frame.px(x), frame.py(y), frame.px(x), frame.py(fy), GREY, 0.8, "2 2")
    for x, y in zip(xs, ys):
        canvas.circle(frame.px(x), frame.py(y), 3, WHITE, INK, 1.2)
    for x, y in predictions:
        px, py = frame.px(x), frame.py(y)
        canvas.line(px, bottom, px, py, canvas.accent, 0.9, "4 3")
        canvas.line(left, py, px, py, canvas.accent, 0.9, "4 3")
        canvas.circle(px, py, 3.4, canvas.accent, WHITE, 1)
        a, b = num(x, 6, places), num(y, 6, places)
        frame.labels.taken += [(px - 4, py - 4, px + 4, py + 4)]
        rect = frame.labels.place(px, py, pair_width(a, b, 9.5), 12, 6, ["nw", "se", "ne", "sw"])
        if rect:
            pair_text(canvas, rect[0], (rect[1] + rect[3]) / 2, a, b, 9.5, canvas.accent, "start", halo=True)
    canvas.line(left - 4, bottom, right + 4, bottom, INK, 0.9)
    canvas.line(left, bottom + 4, left, top - 6, INK, 0.9)
    for value in axis_ticks(xr, xstep):
        if xr[0] - 1e-9 <= value <= xr[1] + 1e-9:
            x = frame.px(value)
            canvas.line(x, bottom, x, bottom + 3, INK, 0.8)
            mtext(canvas, x, bottom + 11, num(value), 9.5)
    for value in axis_ticks(yr, ystep):
        if yr[0] - 1e-9 <= value <= yr[1] + 1e-9:
            y = frame.py(value)
            canvas.line(left - 3, y, left, y, INK, 0.8)
            mtext(canvas, left - 6, y, num(value), 9.5, "end")
    if opts.get("xlabel"):
        mtext(canvas, (left + right) / 2, bottom + 30, opts.get("xlabel"), 10.5, plain=True)
    if opts.get("ylabel"):
        mtext(canvas, 16, (top + bottom) / 2, opts.get("ylabel"), 10.5, "middle", INK, angle=-90, plain=True)
    for index, text in enumerate(lines):
        mtext(canvas, left, 12 + index * 15, text, 10.5, "start", INK)
    finish(compiler, opts, line, canvas, REG_KEYS)


def padded(low, high):
    if high - low < 1e-9:
        low, high = low - 1, high + 1
    step = pick_step(low, high, 7)
    return math.floor(low / step - 0.3) * step, math.ceil(high / step + 0.3) * step


SUM_KEYS = TABLE_FIGURE | {"show", "places", "quartiles"}
STATS = [
    ("n", "Number of values, n"),
    ("mean", "Mean"),
    ("median", "Median"),
    ("mode", "Mode"),
    ("min", "Minimum"),
    ("q1", "Lower quartile, Q₁"),
    ("q3", "Upper quartile, Q₃"),
    ("max", "Maximum"),
    ("range", "Range"),
    ("iqr", "Interquartile range"),
    ("sd", "Standard deviation, s (sample)"),
    ("sdp", "Standard deviation, σ (population)"),
    ("var", "Variance, s² (sample)"),
    ("varp", "Variance, σ² (population)"),
    ("sum", "Sum"),
]
DEFAULT_STATS = "n, mean, median, mode, min, q1, q3, max, range, iqr, sd, sdp"


def linear_quartiles(values):
    data = sorted(values)

    def at(p):
        pos = (len(data) - 1) * p
        low = int(math.floor(pos))
        high = min(low + 1, len(data) - 1)
        return data[low] + (data[high] - data[low]) * (pos - low)

    return at(0.25), at(0.75)


def draw_summary(compiler, body, line):
    head, rest = compiler.split_options(body, known=SUM_KEYS)
    from ..util import Options

    opts = Options.parse(head, compiler.report, line.where)
    report = compiler.report
    groups = []
    for ln in rest:
        text = ln.text.strip()
        if not text or text.startswith(("%%", "//")):
            continue
        name, colon, values = text.partition(":")
        if colon and re.search(r"[A-Za-z]", name):
            groups.append([name.strip(), values_of(values)])
        elif groups and not groups[-1][0]:
            groups[-1][1] += values_of(text)
        else:
            groups.append(["", values_of(text)])
    groups = [g for g in groups if g[1]]
    if not groups:
        report.error(line.where, "summarystats needs numbers such as '4, 7, 7, 9, 12'")
        return
    wanted = [w.strip() for w in (opts.get("show") or DEFAULT_STATS).lower().replace("σ", "sdp").replace("\u060c", ",").split(",") if w.strip()]
    known = {key for key, _ in STATS}
    for word in wanted:
        if word not in known:
            report.error(line.where, f"cannot show '{word}' (use {', '.join(k for k, _ in STATS)})")
    wanted = [w for w in wanted if w in known]
    places = int(opts.number("places", 3))
    method = (opts.get("quartiles") or "halves").lower()
    columns = []
    for name, data in groups:
        q1, q3 = linear_quartiles(data) if method.startswith("lin") or method.startswith("incl") else quartiles(data)
        counts = {v: data.count(v) for v in set(data)}
        top = max(counts.values())
        modes = sorted(v for v, c in counts.items() if c == top)
        values = {
            "n": num(len(data)),
            "mean": num(mean(data), places),
            "median": num(median(data), places),
            "mode": "none" if top == 1 and len(data) > 1 else ", ".join(num(m, places) for m in modes),
            "min": num(min(data), places),
            "q1": num(q1, places),
            "q3": num(q3, places),
            "max": num(max(data), places),
            "range": num(max(data) - min(data), places),
            "iqr": num(q3 - q1, places),
            "sd": num(math.sqrt(variance(data, True)), places) if len(data) > 1 else "–",
            "sdp": num(math.sqrt(variance(data, False)), places),
            "var": num(variance(data, True), places) if len(data) > 1 else "–",
            "varp": num(variance(data, False), places),
            "sum": num(math.fsum(data), places),
        }
        columns.append(values)
    labels = dict(STATS)
    rows = [[html.escape(labels[key])] + [col[key] for col in columns] for key in wanted]
    head_row = ["Statistic"] + [html.escape(name or "Value") for name, _ in groups]
    emit_table(compiler, opts, line, [head_row], rows, [""] + ["r"] * len(groups))
    opts.finish(SUM_KEYS)


PD_KEYS = TABLE_FIGURE | {"show", "places", "variable"}


def draw_probdist(compiler, body, line):
    head, rest = compiler.split_options(body, known=PD_KEYS)
    from ..util import Options

    opts = Options.parse(head, compiler.report, line.where)
    report = compiler.report
    xs_text, ps_text = [], []
    for ln in rest:
        text = ln.text.strip()
        if not text or text.startswith(("%%", "//")):
            continue
        name, colon, values = text.partition(":")
        key = name.strip().lower()
        if key in {"x", "value", "values"}:
            xs_text = [v.strip() for v in values.replace("\u060c", ",").split(",") if v.strip()]
        elif key in {"p", "p(x = x)", "p(x=x)", "probability", "probabilities"}:
            ps_text = [v.strip() for v in values.replace("\u060c", ",").split(",") if v.strip()]
        elif colon:
            xs_text.append(name.strip())
            ps_text.append(values.strip())
        else:
            report.error(ln.where, f"cannot read '{text[:40]}' (write 'x: 0, 1, 2' and 'P: 0.2, 0.5, 0.3', or '0: 0.2')")
    if not xs_text or len(xs_text) != len(ps_text):
        report.error(line.where, "probdist needs as many probabilities as values ('x: 0, 1, 2' and 'P: 0.2, 0.5, 0.3')")
        return
    xs = []
    for item in xs_text:
        value = exact(item)
        if value is None:
            value = constant(item)
            if value is None:
                report.error(line.where, f"'{item}' is not a number")
                return
            value = Fraction(value).limit_denominator(10**6)
        xs.append(value)
    linear = []
    for item in ps_text:
        try:
            fn = Formula(item, ("k",))
        except MathError as error:
            report.error(line.where, f"{error} in '{item}'")
            return
        b, a = fn(0.0), (fn(1.0) or 0) - (fn(0.0) or 0)
        if b is None:
            report.error(line.where, f"'{item}' is not a probability")
            return
        as_exact = exact(item)
        linear.append((a, b, as_exact))
    total_a = sum(a for a, _, _ in linear)
    note = []
    k = None
    if abs(total_a) > 1e-12:
        k = (1 - sum(b for _, b, _ in linear)) / total_a
        note.append(f"k = {frac_text(Fraction(k).limit_denominator(1000)) if abs(Fraction(k).limit_denominator(1000) - k) < 1e-9 and Fraction(k).limit_denominator(1000).denominator <= 100 else num(k, 4)}")
    probs = []
    for a, b, as_exact in linear:
        value = a * (k or 0) + b
        if as_exact is not None and not a:
            probs.append(as_exact)
        else:
            fraction = Fraction(value).limit_denominator(1000)
            probs.append(fraction if abs(float(fraction) - value) < 1e-12 else value)
    if any(float(p) < -1e-12 or float(p) > 1 + 1e-12 for p in probs):
        report.error(line.where, "every probability must be between 0 and 1")
    total = sum(float(p) for p in probs)
    if abs(total - 1) > 1e-9 and k is None:
        report.warn(line.where, f"the probabilities add up to {num(total, 4)}, not 1")
    places = int(opts.number("places", 4))
    exact_all = all(isinstance(p, Fraction) for p in probs)
    e = sum(x * p for x, p in zip(xs, probs)) if exact_all else sum(float(x) * float(p) for x, p in zip(xs, probs))
    e2 = sum(x * x * p for x, p in zip(xs, probs)) if exact_all else sum(float(x) ** 2 * float(p) for x, p in zip(xs, probs))
    var = e2 - e * e

    def show_value(value):
        if isinstance(value, Fraction):
            if value.denominator == 1:
                return num(float(value))
            decimal = num(float(value), places)
            exact_text = f"{'−' if value < 0 else ''}{abs(value.numerator)}/{value.denominator}"
            return exact_text if len(str(value.denominator)) <= 3 and float(value) != float(num(float(value), places).replace("−", "-")) else decimal
        return num(value, places)

    variable = (opts.get("variable") or "X").strip()
    show = (opts.get("show") or "mean, variance").lower()
    if "mean" in show or "expect" in show:
        note.append(f"E({variable}) = {show_value(e)}")
    if "var" in show:
        note.append(f"Var({variable}) = {show_value(var)}")
    if "sd" in show or "standard" in show:
        note.append(f"SD = {num(math.sqrt(float(var)), places)}")
    head_row = [html_math(variable.lower())] + [num(float(x)) for x in xs]
    row = [html_math(f"P({variable} = {variable.lower()})")] + [html_math(t) for t in ps_text]
    note_html = ", &ensp;".join(html_math(part) for part in note)
    emit_table(compiler, opts, line, [head_row], [row], [""] + ["c"] * len(xs), False, note_html)
    opts.finish(PD_KEYS)


EVENT = re.compile(r"^(?:p\s*\()?\s*(?P<body>.+?)\s*\)?\s*$", re.I)


def event_set(text, low, high, var="x"):
    t = normal_text(text).lower().replace("≤", "<=").replace("≥", ">=")
    m = EVENT.match(t)
    t = m.group("body") if m else t
    t = t.replace(" ", "")
    parts = re.split(r"(<=|>=|<|>|=)", t)
    names = {"x", "k", "y", "r", "t", var.lower()}
    if len(parts) == 3:
        left, op, right = parts
        if left in names:
            bound, flip = constant(right), False
        elif right in names:
            bound, flip = constant(left), True
        else:
            return None
        if bound is None:
            return None
        if flip:
            op = {"<": ">", ">": "<", "<=": ">=", ">=": "<=", "=": "="}[op]
        tests = {"<": lambda k: k < bound, "<=": lambda k: k <= bound + 1e-9, ">": lambda k: k > bound, ">=": lambda k: k >= bound - 1e-9, "=": lambda k: abs(k - bound) < 1e-9}
        return {k for k in range(low, high + 1) if tests[op](k)}
    if len(parts) == 5 and parts[2] in names:
        a, b = constant(parts[0]), constant(parts[4])
        if a is None or b is None:
            return None
        lo = (lambda k: k >= a - 1e-9) if parts[1] == "<=" else (lambda k: k > a)
        hi = (lambda k: k <= b + 1e-9) if parts[3] == "<=" else (lambda k: k < b)
        return {k for k in range(low, high + 1) if lo(k) and hi(k)}
    return None


DISC_KEYS = FIGURE_KEYS | {"n", "p", "mean", "lambda", "shade", "values", "show", "places", "height", "range"}


def draw_discrete(compiler, body, line, kind):
    opts, rows = begin(compiler, body, line, DISC_KEYS)
    report = compiler.report
    for ln in rows:
        report.error(ln.where, f"{kind} has no rows; use the options")
    if kind == "binomial":
        n, p = opts.number("n"), constant(opts.get("p") or "")
        if n is None or n < 1 or n != int(n) or n > 1000 or p is None or not 0 <= p <= 1:
            report.error(line.where, "binomial needs a whole number 'n: 10' and a probability 'p: 0.3'")
            return
        n = int(n)
        pmf = lambda k: binomial_pmf(k, n, p)
        mu, sd = n * p, math.sqrt(n * p * (1 - p))
        title = f"X ~ B({n}, {num(p, 4)})"
        support = (0, n)
    else:
        lam = constant(opts.get("mean") or opts.get("lambda") or "")
        if lam is None or lam <= 0 or lam > 500:
            report.error(line.where, "poisson needs a positive mean such as 'mean: 3'")
            return
        pmf = lambda k: poisson_pmf(k, lam)
        mu, sd = lam, math.sqrt(lam)
        title = f"X ~ Po({num(lam, 4)})"
        support = (0, 10**9)
    given = span_of(opts.get("range"))
    if given:
        low, high = int(math.floor(given[0])), int(math.ceil(given[1]))
    else:
        low = max(support[0], int(mu - 4.5 * sd - 1))
        high = min(support[1], int(math.ceil(mu + 4.5 * sd + 1)))
        while low > support[0] and pmf(low - 1) > 5e-4:
            low -= 1
        while high < support[1] and pmf(high + 1) > 5e-4:
            high += 1
        if kind == "binomial" and n <= 30:
            low, high = 0, n
    places = int(opts.number("places", 4))
    shade = opts.get("shade")
    chosen = set()
    if shade:
        found = event_set(shade, support[0], min(support[1], high + 2000))
        if found is None:
            report.error(line.where, f"cannot read 'shade: {shade}' (write 'X <= 3', 'X > 6' or '2 <= X <= 5')")
        else:
            chosen = found
    probs = {k: pmf(k) for k in range(low, high + 1)}
    top = max(probs.values())
    step = pick_step(0, top, 5)
    canvas = new_canvas(compiler, 470, 300)
    frame = Frame(canvas, (62, 34, 450, 252), (low - 0.7, high + 0.7), (0, math.ceil(top / step + 0.1) * step))
    left, top_, right, bottom = frame.box
    for value in axis_ticks((0, frame.y1), step):
        canvas.line(left, frame.py(value), right, frame.py(value), GRID, 0.55)
        canvas.line(left - 3, frame.py(value), left, frame.py(value), INK, 0.8)
        mtext(canvas, left - 6, frame.py(value), num(value), 9.5, "end")
    bar = min(0.7, 0.7) * frame.unit_x()
    pale = mix(INK, 0.16)
    for k, value in probs.items():
        x = frame.px(k)
        colour = canvas.accent if k in chosen else pale
        canvas.rect(x - bar / 2, frame.py(value), bar, bottom - frame.py(value), colour, INK if k in chosen else "#9a9a9a", 0.6, opacity=0.85 if k in chosen else 1)
        if opts.flag("values", False) and len(probs) <= 16:
            mtext(canvas, x, frame.py(value) - 7, num(value, 3), 8.5)
    canvas.line(left - 4, bottom, right + 4, bottom, INK, 0.9)
    canvas.line(left, bottom + 4, left, top_ - 6, INK, 0.9)
    every = max(1, math.ceil(len(probs) / 16))
    for k in probs:
        if (k - low) % every == 0:
            canvas.line(frame.px(k), bottom, frame.px(k), bottom + 3, INK, 0.8)
            mtext(canvas, frame.px(k), bottom + 11, str(k), 9.5)
    mtext(canvas, (left + right) / 2, bottom + 28, "x", 11)
    mtext(canvas, 18, (top_ + bottom) / 2, "P(X = x)", 10.5, "middle", INK, angle=-90)
    mtext(canvas, left, 14, title, 10.5, "start", INK)
    if chosen:
        total = math.fsum(pmf(k) for k in chosen)
        label = re.sub(r"^\s*p\s*\(|\)\s*$", "", shade.strip(), flags=re.I)
        mtext(canvas, right, 14, f"P({label}) = {num(total, places)}", 10.5, "end", INK, "bold")
    show = (opts.get("show") or "").lower()
    if "mean" in show:
        mtext(canvas, right, 30, f"E(X) = {num(mu, places)},  Var(X) = {num(sd * sd, places)}", 10, "end", SOFT)
    finish(compiler, opts, line, canvas, DISC_KEYS)


CONT_KEYS = FIGURE_KEYS | {"df", "shade", "alpha", "tails", "statistic", "normal", "places", "height", "label"}
TAIL = re.compile(r"(?P<var>[a-zχ²2]+)?\s*(?P<op><=|>=|<|>)\s*(?P<v>[-+]?\d*\.?\d+)", re.I)


def cont_intervals(text):
    t = normal_text(text).lower().replace("≤", "<=").replace("≥", ">=").replace("χ²", "x").replace("chi2", "x")
    m = re.match(r"^\s*\|\s*\w+\s*\|\s*(?:>=?)\s*([-+]?\d*\.?\d+)\s*$", t)
    if m:
        v = abs(float(m.group(1)))
        return [(-math.inf, -v), (v, math.inf)]
    m = re.match(r"^\s*(?:outside|beyond|tails?)\s*([-+]?\d*\.?\d+)\s*(?:and|,|to)\s*([-+]?\d*\.?\d+)\s*$", t)
    if m:
        a, b = sorted((float(m.group(1)), float(m.group(2))))
        return [(-math.inf, a), (b, math.inf)]
    m = re.match(r"^\s*([-+]?\d*\.?\d+)\s*<=?\s*\w+\s*<=?\s*([-+]?\d*\.?\d+)\s*$", t) or re.match(r"^\s*(?:between\s+)?([-+]?\d*\.?\d+)\s*(?:to|and)\s*([-+]?\d*\.?\d+)\s*$", t)
    if m:
        a, b = sorted((float(m.group(1)), float(m.group(2))))
        return [(a, b)]
    m = re.match(r"^\s*\w*\s*(<=|>=|<|>)\s*([-+]?\d*\.?\d+)\s*$", t)
    if m:
        v = float(m.group(2))
        return [(-math.inf, v)] if m.group(1).startswith("<") else [(v, math.inf)]
    return None


def draw_continuous(compiler, body, line, kind):
    opts, rows = begin(compiler, body, line, CONT_KEYS)
    report = compiler.report
    for ln in rows:
        report.error(ln.where, f"{kind} has no rows; use the options")
    df = opts.number("df")
    if df is None or df <= 0 or df > 10000:
        report.error(line.where, f"{kind} needs degrees of freedom such as 'df: 5'")
        return
    places = int(opts.number("places", 3))
    if kind == "tdist":
        pdf, cdf, inv = (lambda x: t_pdf(x, df)), (lambda x: t_cdf(x, df)), (lambda p: t_inv(p, df))
        reach = max(4.0, min(t_inv(0.999, df), 8.0))
        xr = (-reach, reach)
        name = "t"
    else:
        pdf, cdf, inv = (lambda x: chi2_pdf(x, df)), (lambda x: chi2_cdf(x, df)), (lambda p: chi2_inv(p, df))
        xr = (0.0, max(chi2_inv(0.999, df), 8.0))
        name = "χ²"
    intervals = []
    if opts.get("shade"):
        found = cont_intervals(opts.get("shade"))
        if found is None:
            report.error(line.where, f"cannot read 'shade: {opts.get('shade')}' (write 't > 2.1', '|t| > 2' or '-2 < t < 2')")
        else:
            intervals = found
    alpha = constant(opts.get("alpha")) if opts.get("alpha") else None
    if opts.get("alpha") and (alpha is None or not 0 < alpha < 1):
        report.error(line.where, "'alpha' must be between 0 and 1, like 0.05")
        alpha = None
    tails = (opts.get("tails") or ("right" if kind == "chisquare" else "two")).lower()
    if tails not in {"two", "left", "right", "one", "upper", "lower", "both"}:
        report.error(line.where, "'tails' must be two, left or right")
        tails = "two"
    tails = {"one": "right", "upper": "right", "lower": "left", "both": "two"}.get(tails, tails)
    criticals = []
    if alpha:
        if tails == "two" and kind == "tdist":
            c = inv(1 - alpha / 2)
            criticals = [-c, c]
            intervals = intervals or [(-math.inf, -c), (c, math.inf)]
        elif tails == "left":
            c = inv(alpha)
            criticals = [c]
            intervals = intervals or [(-math.inf, c)]
        else:
            c = inv(1 - alpha)
            criticals = [c]
            intervals = intervals or [(c, math.inf)]
    statistic = constant(opts.get("statistic")) if opts.get("statistic") else None
    if opts.get("statistic") and statistic is None:
        report.error(line.where, "'statistic' needs a number")
    peak = max(pdf(xr[0] + (xr[1] - xr[0]) * i / 400) for i in range(1, 400))
    peak = min(peak, 1.2)
    canvas = new_canvas(compiler, 480, 236)
    frame = Frame(canvas, (30, 40, 450, 186), xr, (0, peak * 1.1))
    base = frame.py(0)
    for low, high in intervals:
        lo, hi = max(low, xr[0]), min(high, xr[1])
        if hi <= lo:
            continue
        pts = [(frame.px(lo + (hi - lo) * i / 120), frame.py(min(pdf(lo + (hi - lo) * i / 120), peak * 1.1))) for i in range(121)]
        canvas.path(f"M{fmt(pts[0][0])},{fmt(base)} " + " ".join(f"L{fmt(x)},{fmt(y)}" for x, y in pts) + f" L{fmt(pts[-1][0])},{fmt(base)} Z", canvas.accent, "none", 0, opacity=0.32)
    if opts.flag("normal", False) and kind == "tdist":
        pts = [(frame.px(xr[0] + (xr[1] - xr[0]) * i / 300), frame.py(normal_pdf(xr[0] + (xr[1] - xr[0]) * i / 300))) for i in range(301)]
        canvas.path(polyline(pts), "none", SOFT, 1.1, "5 3")
        mtext(canvas, frame.px(0) + 40, frame.py(normal_pdf(0.6)) - 8, "N(0, 1)", 9.5, "start", SOFT)
    pts = [(frame.px(xr[0] + (xr[1] - xr[0]) * i / 400), frame.py(min(pdf(xr[0] + (xr[1] - xr[0]) * i / 400), peak * 1.1))) for i in range(401)]
    canvas.path(polyline(pts), "none", INK, 1.7)
    canvas.line(frame.px(xr[0]) - 6, base, frame.px(xr[1]) + 6, base, INK, 1)
    for value in axis_ticks(xr, pick_step(*xr, 8)):
        if xr[0] <= value <= xr[1]:
            canvas.line(frame.px(value), base, frame.px(value), base + 3, INK, 0.8)
            mtext(canvas, frame.px(value), base + 11, num(value), 9.5)
    mtext(canvas, frame.px(xr[1]) + 8, base - 9, name if kind == "tdist" else "x", 11, "end")
    for c in criticals:
        canvas.line(frame.px(c), base, frame.px(c), frame.py(pdf(c)) - 10, canvas.accent, 1.2)
        mtext(canvas, frame.px(c), frame.py(pdf(c)) - 17, num(c, places), 9.5, "middle", canvas.accent, "bold", halo=True)
    total = 0.0
    for low, high in intervals:
        total += (cdf(high) if high != math.inf else 1.0) - (cdf(low) if low != -math.inf else 0.0)
    lines_ = [f"{'t' if kind == 'tdist' else 'χ^2'}, {num(df)} degrees of freedom"]
    if alpha:
        lines_.append(f"α = {num(alpha, 4)}, critical value{'s' if len(criticals) > 1 else ''} {' and '.join(num(c, places) for c in criticals)}")
    elif intervals:
        lines_.append(f"Shaded area = {num(total, 4)}")
    if statistic is not None:
        if kind == "tdist":
            p = {"two": 2 * (1 - t_cdf(abs(statistic), df)), "left": t_cdf(statistic, df), "right": 1 - t_cdf(statistic, df)}[tails]
        else:
            p = 1 - chi2_cdf(statistic, df)
        x = min(max(statistic, xr[0]), xr[1])
        canvas.line(frame.px(x), base + 2, frame.px(x), frame.py(min(pdf(x), peak)) - 4, INK, 1.4, "3 2")
        mtext(canvas, frame.px(x), base + 25, f"{'t' if kind == 'tdist' else 'χ^2'} = {num(statistic, places)}", 10, "middle", INK, "bold", halo=True)
        lines_.append(f"p-value = {num(p, 4)}")
    for index, text in enumerate(lines_):
        mtext(canvas, 30, 12 + index * 14, text, 10.5 if index == 0 else 10, "start", INK if index == 0 else SOFT)
    finish(compiler, opts, line, canvas, CONT_KEYS)


CHI_KEYS = TABLE_FIGURE | {"columns", "expected", "alpha", "yates", "places", "show"}


def draw_chitest(compiler, body, line):
    head, rest = compiler.split_options(body, known=CHI_KEYS)
    from ..util import Options

    opts = Options.parse(head, compiler.report, line.where)
    report = compiler.report
    names = [n.strip() for n in (opts.get("columns") or "").replace("\u060c", ",").split(",") if n.strip()]
    data = []
    for ln in rest:
        text = ln.text.strip()
        if not text or text.startswith(("%%", "//")):
            continue
        name, colon, values = text.partition(":")
        numbers = values_of(values if colon else text)
        if not numbers:
            report.error(ln.where, f"cannot read '{text[:40]}' (write 'Male: 12, 8')")
            continue
        data.append((name.strip() if colon else "Observed", numbers))
    if not data:
        report.error(line.where, "chitest needs observed counts such as 'Male: 12, 8'")
        return
    width = max(len(v) for _, v in data)
    if any(len(v) != width for _, v in data) or width < 2:
        report.error(line.where, "every row needs the same number of counts (at least two)")
        return
    names = names if len(names) == width else [f"{chr(65 + k)}" for k in range(width)]
    places = int(opts.number("places", 2))
    alpha = constant(opts.get("alpha") or "0.05")
    goodness = len(data) == 1
    observed = [v for _, v in data]
    if goodness:
        spec = (opts.get("expected") or "uniform").strip().lower()
        total = sum(observed[0])
        if spec in {"uniform", "equal", "even"}:
            expected = [[total / width] * width]
        else:
            given = values_of(spec)
            if len(given) != width:
                report.error(line.where, f"'expected' needs {width} values, or 'uniform'")
                return
            if abs(sum(given) - 1) < 1e-9 or abs(sum(given) - 100) < 1e-9:
                scale = total / sum(given)
                given = [g * scale for g in given]
            expected = [given]
        df = width - 1
    else:
        grand = sum(sum(v) for v in observed)
        rows_t = [sum(v) for v in observed]
        cols_t = [sum(v[k] for v in observed) for k in range(width)]
        expected = [[r * c / grand for c in cols_t] for r in rows_t]
        df = (len(observed) - 1) * (width - 1)
    yates = opts.flag("yates", False) and df == 1
    stat = 0.0
    for o_row, e_row in zip(observed, expected):
        for o, e in zip(o_row, e_row):
            if e <= 0:
                report.error(line.where, "an expected count is 0, so the test cannot be done")
                return
            diff = abs(o - e) - 0.5 if yates else abs(o - e)
            stat += max(diff, 0) ** 2 / e
    small = sum(1 for row in expected for e in row if e < 5)
    if small:
        report.warn(line.where, f"{small} expected count{'s are' if small > 1 else ' is'} below 5, so the test may not be reliable")
    p = 1 - chi2_cdf(stat, df)
    rows = []
    for (name, values), e_row in zip(data, expected):
        cells = [f"{num(o)} <span class=\"ms-exp\">({num(e, places)})</span>" for o, e in zip(values, e_row)]
        rows.append([html.escape(name)] + cells + [num(sum(values))])
    if not goodness:
        rows.append(["Total"] + [num(sum(v[k] for v in observed)) for k in range(width)] + [num(sum(sum(v) for v in observed))])
    head_row = [""] + [html.escape(n) for n in names] + ["Total"]
    parts = [f"χ^2 = {num(stat, 3)}", f"df = {df}", f"p = {num(p, 4)}"]
    if alpha:
        crit = chi2_inv(1 - alpha, df)
        parts.append(f"critical value = {num(crit, 3)} at α = {num(alpha, 3)}")
    verdict = ""
    if alpha:
        verdict = f"Reject H_0 at the {num(alpha * 100, 2)}% level." if p < alpha else f"Do not reject H_0 at the {num(alpha * 100, 2)}% level."
    note = ", &ensp;".join(html_math(part) for part in parts) + (". " + html_math(verdict) if verdict else "")
    caption_note = "Observed counts with expected counts in brackets." if (opts.get("show") or "expected").lower() != "none" else ""
    emit_table(compiler, opts, line, [head_row], rows, [""] + ["r"] * (width + 1), not goodness, note + (f'<div class="ms-key">{caption_note}</div>' if caption_note else ""))
    opts.finish(CHI_KEYS)


CONF_KEYS = FIGURE_KEYS | {"level", "known", "reference", "xlabel", "places", "values", "height"}
CONF_ROW = re.compile(r"^(?:(?P<name>[^:]+):)?\s*(?P<body>.+)$")


def draw_confidence(compiler, body, line):
    opts, rows = begin(compiler, body, line, CONF_KEYS)
    report = compiler.report
    level = constant((opts.get("level") or "95").replace("%", ""))
    if level is None or not 0 < level < 100:
        report.error(line.where, "'level' must be a percentage such as 95")
        level = 95.0
    level = level / 100 if level > 1 else level
    known = opts.flag("known", False)
    places = int(opts.number("places", 2))
    items = []
    for ln in rows:
        match = CONF_ROW.match(ln.text.strip())
        name = (match.group("name") or "").strip()
        text = match.group("body").lower().replace("±", "+-")
        fields = dict(re.findall(r"(mean|sd|n|p|estimate|se|margin)\s*=?\s*([-+]?\d*\.?\d+)", text))
        given = re.match(r"^\s*([-+]?\d*\.?\d+)\s*(?:to|,|–|-)\s*([-+]?\d*\.?\d+)\s*$", text)
        pm = re.match(r"^\s*([-+]?\d*\.?\d+)\s*\+-\s*(\d*\.?\d+)\s*$", text)
        if given:
            low, high = sorted((float(given.group(1)), float(given.group(2))))
            items.append((name, (low + high) / 2, low, high))
        elif pm:
            centre, margin = float(pm.group(1)), float(pm.group(2))
            items.append((name, centre, centre - margin, centre + margin))
        elif "p" in fields and "n" in fields:
            p, n = float(fields["p"]), float(fields["n"])
            if not 0 <= p <= 1 or n < 1:
                report.error(ln.where, "a proportion needs p between 0 and 1 and n of 1 or more")
                continue
            margin = normal_inv(0.5 + level / 2) * math.sqrt(p * (1 - p) / n)
            items.append((name, p, p - margin, p + margin))
        elif "mean" in fields and "sd" in fields and "n" in fields:
            m, s, n = float(fields["mean"]), float(fields["sd"]), float(fields["n"])
            if n < 2 or s < 0:
                report.error(ln.where, "a mean needs sd of 0 or more and n of 2 or more")
                continue
            crit = normal_inv(0.5 + level / 2) if known else t_inv(0.5 + level / 2, n - 1)
            margin = crit * s / math.sqrt(n)
            items.append((name, m, m - margin, m + margin))
        else:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'mean 52.3, sd 4.1, n 30', 'p 0.42, n 200' or '12.1 to 15.3')")
    if not items:
        report.error(line.where, "confidence needs a row such as 'mean 52.3, sd 4.1, n 30'")
        return
    reference = constant(opts.get("reference")) if opts.get("reference") else None
    lows = [i[2] for i in items] + ([reference] if reference is not None else [])
    highs = [i[3] for i in items] + ([reference] if reference is not None else [])
    span = max(highs) - min(lows) or 1
    step = pick_step(min(lows) - 0.08 * span, max(highs) + 0.08 * span, 7)
    xr = (math.floor((min(lows) - 0.08 * span) / step) * step, math.ceil((max(highs) + 0.08 * span) / step) * step)
    named = any(i[0] for i in items)
    label_w = max((mwidth(i[0], 10.5) for i in items), default=0) + 14 if named else 10
    values_on = opts.flag("values", True)
    value_w = max(mwidth(f"{num(i[1], places)} ({num(i[2], places)}, {num(i[3], places)})", 10) for i in items) + 14 if values_on else 10
    pitch = 26
    height = 30 + pitch * len(items) + 40
    canvas = new_canvas(compiler, 480, height)
    left, right = 14 + label_w, 470 - value_w
    frame = Frame(canvas, (left, 30, right, 30 + pitch * len(items)), xr, (0, 1))
    bottom = frame.box[3] + 6
    for value in axis_ticks(xr, step):
        if xr[0] - 1e-9 <= value <= xr[1] + 1e-9:
            canvas.line(frame.px(value), 26, frame.px(value), bottom, GRID, 0.55)
            canvas.line(frame.px(value), bottom, frame.px(value), bottom + 3, INK, 0.8)
            mtext(canvas, frame.px(value), bottom + 12, num(value), 9.5)
    canvas.line(left - 4, bottom, right + 4, bottom, INK, 0.9)
    if reference is not None:
        canvas.line(frame.px(reference), 22, frame.px(reference), bottom, INK, 1, "5 3")
        mtext(canvas, frame.px(reference), 14, num(reference, places), 9.5, "middle", INK)
    for index, (name, centre, low, high) in enumerate(items):
        y = 30 + pitch * (index + 0.5)
        canvas.line(frame.px(low), y, frame.px(high), y, canvas.accent, 1.8)
        for end_ in (low, high):
            canvas.line(frame.px(end_), y - 5, frame.px(end_), y + 5, canvas.accent, 1.8)
        canvas.circle(frame.px(centre), y, 3.4, INK, WHITE, 1)
        if name:
            mtext(canvas, left - 12, y, name, 10.5, "end", INK, plain=True)
        if values_on:
            mtext(canvas, right + 14, y, f"{num(centre, places)}  ({num(low, places)}, {num(high, places)})", 10, "start", INK, plain=True)
    mtext(canvas, left, 12, f"{num(level * 100, 2)}% confidence interval{'s' if len(items) > 1 else ''}", 10.5, "start", INK)
    if opts.get("xlabel"):
        mtext(canvas, (left + right) / 2, bottom + 28, opts.get("xlabel"), 10.5, plain=True)
    finish(compiler, opts, line, canvas, CONF_KEYS)


HYP_KEYS = TABLE_FIGURE | {"h0", "h1", "alpha", "test", "statistic", "df", "p", "conclusion", "places", "n"}


def draw_hypothesis(compiler, body, line):
    head, rest = compiler.split_options(body, known=HYP_KEYS)
    from ..util import Options

    opts = Options.parse(head + [ln.text for ln in rest], compiler.report, line.where)
    report = compiler.report
    h0, h1 = opts.get("h0"), opts.get("h1")
    if not h0 or not h1:
        report.error(line.where, "hypothesis needs 'h0: mu = 50' and 'h1: mu > 50'")
        return
    alpha = constant((opts.get("alpha") or "0.05").replace("%", ""))
    if alpha is not None and alpha >= 1:
        alpha /= 100
    if alpha is None or not 0 < alpha < 1:
        report.error(line.where, "'alpha' must be a significance level such as 0.05 or 5%")
        alpha = 0.05
    test = (opts.get("test") or "t").lower().replace("-", " ")
    tails = "two" if re.search(r"!=|≠|=/=|not equal|<>", h1) else "left" if re.search(r"<", h1) else "right"
    statistic = constant(opts.get("statistic")) if opts.get("statistic") else None
    df = opts.number("df")
    places = int(opts.number("places", 4))
    p = constant(opts.get("p")) if opts.get("p") else None
    if p is None and statistic is not None:
        if test.startswith("z") or test.startswith("norm") or test.startswith("prop"):
            cdf = normal_cdf
        elif test.startswith("t"):
            if df is None:
                report.error(line.where, "a t-test needs 'df: 29'")
                return
            cdf = lambda x: t_cdf(x, df)
        elif test.startswith("chi") or test.startswith("χ"):
            if df is None:
                report.error(line.where, "a chi-squared test needs 'df: 2'")
                return
            cdf = lambda x: chi2_cdf(x, df)
            tails = "right"
        else:
            cdf = None
            report.error(line.where, "'test' must be z, t or chi-squared (or give 'p: 0.03')")
        if cdf:
            p = {"two": 2 * min(cdf(statistic), 1 - cdf(statistic)), "left": cdf(statistic), "right": 1 - cdf(statistic)}[tails]
    if p is None:
        report.error(line.where, "give the test statistic ('statistic: 2.1') or the p-value ('p: 0.03')")
        return
    tail_text = {"two": "two-tailed", "left": "one-tailed (left)", "right": "one-tailed (right)"}[tails]
    test_name = {"t": "t-test", "z": "z-test", "chi squared": "χ² test", "chi square": "χ² test", "chi": "χ² test"}.get(test, f"{test} test")
    if test.startswith("prop"):
        test_name = "test for a proportion"
    detail = f"{test_name}, {tail_text}" + (f", {num(df)} degrees of freedom" if df is not None else "")
    rows = [
        ("Null hypothesis", f"$H_0: {h0}$"),
        ("Alternative hypothesis", f"$H_1: {h1}$"),
        ("Significance level", f"{num(alpha * 100, 2)}%"),
        ("Test", html.escape(detail)),
    ]
    if statistic is not None:
        symbol = "t" if test.startswith("t") else "z" if test.startswith(("z", "norm", "prop")) else "chi^2" if test.startswith(("chi", "χ")) else "T"
        rows.append(("Test statistic", f"${symbol} = {num(statistic, places).replace('−', '-')}$"))
    rows.append(("p-value", num(p, places)))
    reject = p < alpha
    sign = "<" if reject else "≥"
    rows.append(("Decision", f"{num(p, places)} {sign} {num(alpha, 4)}, so {'reject' if reject else 'do not reject'} $H_0$."))
    conclusion = opts.get("conclusion")
    if conclusion:
        rows.append(("Conclusion", html.escape(conclusion)))
    else:
        rows.append(("Conclusion", f"There is {'' if reject else 'not '}enough evidence at the {num(alpha * 100, 2)}% level to support $H_1$."))
    body_rows = [[html.escape(a), compiler.inline(b, line) if "$" in b else b] for a, b in rows]
    if opts.get("caption"):
        emit_table(compiler, opts, line, [["", ""]], body_rows, ["", ""], heads=0)
    else:
        compiler.ensure_section(line)
        cells = "".join(f'<tr><th>{a}</th><td>{b}</td></tr>' for a, b in body_rows)
        compiler.emit(f'<div class="ms-hyp"><table>{cells}</table></div>')
    opts.finish(HYP_KEYS)


SPACE_KEYS = FIGURE_KEYS | {"rows", "columns", "cell", "shade", "labels", "show"}


def outcome_list(text, default):
    text = (text or default).strip()
    m = re.fullmatch(r"(-?\d+)\s*(?:-|to|\.\.)\s*(-?\d+)", text)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if b < a or b - a > 19:
            return None
        return [str(v) for v in range(a, b + 1)]
    items = [t.strip() for t in text.replace("\u060c", ",").split(",") if t.strip()]
    return items if 1 < len(items) <= 20 else None


def draw_samplespace(compiler, body, line):
    opts, rows = begin(compiler, body, line, SPACE_KEYS)
    report = compiler.report
    for ln in rows:
        report.error(ln.where, "samplespace has no rows; use the options")
    a, b = outcome_list(opts.get("rows"), "1-6"), outcome_list(opts.get("columns"), "1-6")
    if a is None or b is None:
        report.error(line.where, "'rows' and 'columns' need outcomes such as '1-6' or 'H, T'")
        return
    rule = (opts.get("cell") or "sum").lower()
    ops = {"sum": lambda x, y: x + y, "total": lambda x, y: x + y, "product": lambda x, y: x * y, "difference": lambda x, y: abs(x - y), "max": max, "maximum": max, "min": min, "minimum": min}
    numeric = all(re.fullmatch(r"-?\d+", v) for v in a + b)
    if rule not in ops and rule not in {"pair", "pairs", "outcome"}:
        report.error(line.where, "'cell' must be sum, product, difference, max, min or pair")
        rule = "sum"
    if rule in ops and not numeric:
        rule = "pair"
    values = {}
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            values[(i, j)] = ops[rule](int(x), int(y)) if rule in ops else None
    chosen = set()
    shade = opts.get("shade")
    if shade:
        t = shade.lower().replace(" ", "")
        if t in {"even", "odd"} and rule in ops:
            chosen = {k for k, v in values.items() if v % 2 == (0 if t == "even" else 1)}
        elif t in {"double", "doubles", "same"}:
            chosen = {(i, j) for i in range(len(a)) for j in range(len(b)) if a[i] == b[j]}
        else:
            m = re.fullmatch(r"(?:sum|product|difference|max|min|total|value)?(<=|>=|=|<|>|≤|≥)?(-?\d+)", t.replace("≤", "<=").replace("≥", ">="))
            if m and rule in ops:
                v, op = int(m.group(2)), m.group(1) or "="
                test = {"<": lambda z: z < v, "<=": lambda z: z <= v, ">": lambda z: z > v, ">=": lambda z: z >= v, "=": lambda z: z == v}[op]
                chosen = {k for k, z in values.items() if test(z)}
            else:
                report.error(line.where, f"cannot read 'shade: {shade}' (write 'sum = 7', 'sum > 8', 'even' or 'doubles')")
    names = [n.strip() for n in (opts.get("labels") or "First, Second").replace("\u060c", ",").split(",")]
    names = (names + ["", ""])[:2]
    size = min(30, 300 / max(len(a), len(b)))
    width = 60 + size * (len(b) + 1)
    height = 50 + size * (len(a) + 1) + 26
    canvas = new_canvas(compiler, max(width + 40, 300), height)
    x0, y0 = (canvas.width - size * (len(b) + 1)) / 2 + 10, 34
    mtext(canvas, x0 + size * (len(b) + 1) / 2 + size / 2, 14, names[1], 10.5, plain=True)
    mtext(canvas, x0 - 18, y0 + size * (len(a) + 1) / 2 + size / 2, names[0], 10.5, "middle", INK, angle=-90, plain=True)
    for j, y in enumerate(b):
        mtext(canvas, x0 + size * (j + 1.5), y0 + size / 2, y, 10.5, "middle", INK, "bold")
    for i, x in enumerate(a):
        mtext(canvas, x0 + size / 2, y0 + size * (i + 1.5), x, 10.5, "middle", INK, "bold")
        for j, y in enumerate(b):
            cx, cy = x0 + size * (j + 1), y0 + size * (i + 1)
            if (i, j) in chosen:
                canvas.rect(cx, cy, size, size, canvas.accent, "none", 0, opacity=0.26)
            text = str(values[(i, j)]) if values[(i, j)] is not None else f"{x}{y}" if len(x + y) <= 3 else f"{x},{y}"
            mtext(canvas, cx + size / 2, cy + size / 2, text, 10 if size >= 24 else 8.5)
    total_w, total_h = size * (len(b) + 1), size * (len(a) + 1)
    for k in range(len(b) + 2):
        canvas.line(x0 + size * k, y0 + (size if k == 0 else 0), x0 + size * k, y0 + total_h, INK if k in (1, len(b) + 1) else "#bdbdbd", 0.9 if k in (1, len(b) + 1) else 0.6)
    for k in range(len(a) + 2):
        canvas.line(x0 + (size if k == 0 else 0), y0 + size * k, x0 + total_w, y0 + size * k, INK if k in (1, len(a) + 1) else "#bdbdbd", 0.9 if k in (1, len(a) + 1) else 0.6)
    if chosen and shade:
        count, whole = len(chosen), len(a) * len(b)
        fraction = Fraction(count, whole)
        tail = f" = {fraction.numerator}/{fraction.denominator}" if fraction.denominator != whole else ""
        label = shade.strip()
        if re.fullmatch(r"(<=|>=|=|<|>|≤|≥)?\s*-?\d+", label) and rule in ops:
            label = f"{rule} {label}" if label[0] in "<>=≤≥" else f"{rule} = {label}"
        mtext(canvas, canvas.width / 2, y0 + total_h + 18, f"P({label}) = {count}/{whole}{tail}", 10.5, "middle", INK)
    finish(compiler, opts, line, canvas, SPACE_KEYS)
