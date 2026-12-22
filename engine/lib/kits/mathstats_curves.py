import math
import re
from fractions import Fraction

from . import FIGURE_KEYS
from .mathstats_draw import (
    GRID,
    SOFT,
    axis_values,
    draw_curve,
    mtext,
    mwidth,
    new_canvas,
    pair_text,
    pair_width,
    pick_step,
    polyline,
    span_of,
    style_of,
    value_text,
    value_width,
)
from .mathstats_expr import MathError, Formula, constant, normal_text, num, pi_label, simpson, snap
from .mathstats_plot import features, frame_for, names_for, split_top, step_option
from .mathstats_draw import finish
from .svgtools import GREY, INK, WHITE, begin, fmt, uid

PARAM_KEYS = FIGURE_KEYS | {"t", "x", "y", "grid", "labels", "mark", "arrows", "equal", "places", "xstep", "ystep", "height"}
PARAM_ROW = re.compile(r"^(?:x\s*=\s*(?P<x>.+?)\s*,\s*y\s*=\s*(?P<y>.+?)|\((?P<pair>.+)\))(?:\s*:\s*(?P<label>.*))?$", re.I)


def t_label(value):
    text = pi_label(value)
    return text


def auto_box(xs, ys, pad=0.12):
    low_x, high_x, low_y, high_y = min(xs), max(xs), min(ys), max(ys)
    span = max(high_x - low_x, high_y - low_y, 1e-9)
    low_x, high_x = min(low_x, 0.0), max(high_x, 0.0)
    low_y, high_y = min(low_y, 0.0), max(high_y, 0.0)
    step = pick_step(0, span * (1 + 2 * pad), 8)
    return (
        (math.floor((low_x - pad * span) / step) * step, math.ceil((high_x + pad * span) / step) * step),
        (math.floor((low_y - pad * span) / step) * step, math.ceil((high_y + pad * span) / step) * step),
    )


def arrow_along(canvas, frame, points, share, color):
    if len(points) < 4:
        return
    index = max(1, min(len(points) - 2, int(len(points) * share)))
    (x1, y1), (x2, y2) = points[index - 1], points[index + 1]
    length = math.hypot(x2 - x1, y2 - y1)
    if length < 1e-6:
        return
    canvas.head(points[index][0], points[index][1], (x2 - x1) / length, (y2 - y1) / length, 7.5, color)


def draw_parametric(compiler, body, line):
    opts, rows = begin(compiler, body, line, PARAM_KEYS)
    report = compiler.report
    span = span_of(opts.get("t")) or (0.0, 2 * math.pi)
    if opts.get("t") and not span_of(opts.get("t")):
        report.error(line.where, "'t' needs a range such as '0 to 2pi'")
    curves = []
    for ln in rows:
        match = PARAM_ROW.match(ln.text.strip())
        if not match:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'x = 3cos(t), y = 2sin(t)')")
            continue
        if match.group("pair"):
            parts = split_top(match.group("pair"))
            if len(parts) != 2:
                report.error(ln.where, "write the curve as (x(t), y(t)) with one comma")
                continue
            xs, ys = parts
        else:
            xs, ys = match.group("x"), match.group("y")
        try:
            fx, fy = Formula(xs, ("t",)), Formula(ys, ("t",))
        except MathError as error:
            report.error(ln.where, f"{error} (use t, like x = cos(t), y = sin(2t))")
            continue
        curves.append((fx, fy, match.group("label"), xs.strip(), ys.strip()))
    if not curves:
        report.error(line.where, "parametric needs a curve such as 'x = cos(t), y = sin(t)'")
        return
    count = 1400
    samples = []
    for fx, fy, *_ in curves:
        pts = []
        for i in range(count + 1):
            t = span[0] + (span[1] - span[0]) * i / count
            x, y = fx(t), fy(t)
            pts.append((t, x, y) if x is not None and y is not None else (t, None, None))
        samples.append(pts)
    xs = [p[1] for pts in samples for p in pts if p[1] is not None]
    ys = [p[2] for pts in samples for p in pts if p[2] is not None]
    if not xs:
        report.error(line.where, "the curve is not defined for these values of t")
        return
    xr, yr = auto_box(xs, ys)
    xr = span_of(opts.get("x")) or xr
    yr = span_of(opts.get("y")) or yr
    canvas, frame = frame_for(compiler, opts, xr, yr, opts.flag("equal", True))
    xstep = step_option(opts, "xstep", report, line.where)
    ystep = step_option(opts, "ystep", report, line.where)
    frame.axes("x", "y", opts.flag("grid", True), xstep, ystep, names_for(xstep), names_for(ystep))
    clip = frame.clip()
    marks = [constant(part) for part in re.split(r"\s*[,;\u060c\u061b]\s*", opts.get("mark") or "") if part.strip()]
    if opts.get("mark") and None in marks:
        report.error(line.where, "'mark' needs values of t such as '0, pi/2'")
        marks = [m for m in marks if m is not None]
    drawn = []
    for index, ((fx, fy, label, tx, ty), pts) in enumerate(zip(curves, samples)):
        color, dash, width = style_of(canvas, index)
        pieces, current = [], []
        for t, x, y in pts:
            if x is None or abs(x) > 1e6 or abs(y) > 1e6:
                if current:
                    pieces.append(current)
                current = []
                continue
            current.append((frame.px(x), frame.py(y)))
        if current:
            pieces.append(current)
        for piece in pieces:
            if len(piece) > 1:
                canvas.path(polyline(piece), "none", color, width, dash, extra=clip)
                frame.block_points(piece, 2, 3)
        if opts.flag("arrows", True) and pieces:
            longest = max(pieces, key=len)
            for share in (0.2, 0.7):
                arrow_along(canvas, frame, longest, share, color)
        for t in marks:
            x, y = fx(t), fy(t)
            if x is None or y is None:
                continue
            px, py = frame.px(x), frame.py(y)
            canvas.circle(px, py, 2.9, INK, WHITE, 0.9)
            frame.labels.block_point(px, py, 3)
            text = f"t = {t_label(t)}"
            rect = frame.labels.place(px, py, mwidth(text, 10) + 4, 12, 6)
            if rect:
                mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", halo=True)
        drawn.append((label, tx, ty, pieces, color))
    for label, tx, ty, pieces, color in drawn:
        if opts.flag("labels", True):
            text = label if label is not None else f"x = {tx}, y = {ty}"
            if text:
                piece = max(pieces, key=len) if pieces else []
                for share in (0.1, 0.4, 0.6, 0.85):
                    if not piece:
                        break
                    px, py = piece[int((len(piece) - 1) * share)]
                    rect = frame.labels.place(px, py, mwidth(text, 10.5) + 4, 13, 6)
                    if rect:
                        mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10.5, "start", color, halo=True)
                        break
    frame.finish()
    finish(compiler, opts, line, canvas, PARAM_KEYS)


POLAR_KEYS = FIGURE_KEYS | {"theta", "r", "labels", "units", "grid", "mark", "places", "rays"}
POLAR_ROW = re.compile(r"^r\s*=\s*(?P<expr>.+?)(?:\s*:\s*(?P<label>.*))?$", re.I)


def draw_polar(compiler, body, line):
    opts, rows = begin(compiler, body, line, POLAR_KEYS)
    report = compiler.report
    span = span_of(opts.get("theta")) or (0.0, 2 * math.pi)
    if opts.get("theta") and not span_of(opts.get("theta")):
        report.error(line.where, "'theta' needs a range such as '0 to 2pi'")
    degrees = (opts.get("units") or "radians").lower().startswith("deg")
    curves = []
    for ln in rows:
        match = POLAR_ROW.match(normal_text(ln.text.strip()))
        if not match:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'r = 1 + cos(theta)')")
            continue
        try:
            fn = Formula(match.group("expr"), ("theta",))
        except MathError as error:
            report.error(ln.where, f"{error} (use theta, like r = 2sin(3theta))")
            continue
        curves.append((fn, match.group("label"), match.group("expr").strip()))
    if not curves:
        report.error(line.where, "polar needs a curve such as 'r = 1 + cos(theta)'")
        return
    count = 1600
    samples, reach = [], 0.0
    for fn, *_ in curves:
        pts = []
        for i in range(count + 1):
            th = span[0] + (span[1] - span[0]) * i / count
            r = fn(th)
            pts.append(None if r is None or abs(r) > 1e6 else (r * math.cos(th), r * math.sin(th)))
            if r is not None and abs(r) <= 1e6:
                reach = max(reach, abs(r))
        samples.append(pts)
    given = constant(opts.get("r")) if opts.get("r") else None
    step = pick_step(0, reach or 1, 4)
    outer = given or max(step, math.ceil((reach or 1) / step - 1e-9) * step)
    size = 300
    canvas = new_canvas(compiler, size + 120, size + 70)
    cx, cy, radius = (size + 120) / 2, size / 2 + 34, size / 2
    scale = radius / outer
    grid = opts.flag("grid", True)
    ring = pick_step(0, outer, 4)
    if grid:
        for value in axis_values(ring, outer, ring):
            canvas.circle(cx, cy, value * scale, "none", GRID if value < outer - 1e-9 else "#c8c8c8", 0.6)
    rays = int(opts.number("rays", 12))
    rays = rays if rays in {4, 8, 12, 16, 24, 36} else 12
    for k in range(rays):
        th = 2 * math.pi * k / rays
        x2, y2 = cx + radius * math.cos(th), cy - radius * math.sin(th)
        if grid:
            canvas.line(cx, cy, x2, y2, GRID, 0.6)
        text = f"{num(math.degrees(th))}°" if degrees else pi_label(th)
        lx, ly = cx + (radius + 16) * math.cos(th), cy - (radius + 13) * math.sin(th)
        mtext(canvas, lx, ly, text, 9.5, "middle", SOFT)
    canvas.line(cx - radius - 4, cy, cx + radius + 4, cy, INK, 0.9)
    canvas.line(cx, cy + radius + 4, cx, cy - radius - 4, INK, 0.9)
    for value in axis_values(ring, outer, ring):
        x = cx + value * scale
        canvas.line(x, cy - 2.2, x, cy + 2.2, INK, 0.8)
        mtext(canvas, x, cy + 9.5, num(value), 9, "middle", INK, halo=True)
    name = uid("pclip")
    canvas.add(f'<clipPath id="{name}"><circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(radius + 2)}"/></clipPath>')
    labels_on = opts.flag("labels", True)
    spots = []
    for index, ((fn, label, expr), pts) in enumerate(zip(curves, samples)):
        color, dash, width = style_of(canvas, index)
        pieces, current = [], []
        for point in pts:
            if point is None:
                if current:
                    pieces.append(current)
                current = []
                continue
            current.append((cx + point[0] * scale, cy - point[1] * scale))
        if current:
            pieces.append(current)
        for piece in pieces:
            if len(piece) > 1:
                canvas.path(polyline(piece), "none", color, width, dash, extra=f'clip-path="url(#{name})"')
        if labels_on:
            text = label if label is not None else f"r = {expr}"
            if text:
                spots.append((text, color))
    y = 14
    for text, color in spots:
        canvas.line(10, y, 26, y, color, 1.8)
        mtext(canvas, 31, y, text, 10.5, "start", INK)
        y += 16
    finish(compiler, opts, line, canvas, POLAR_KEYS)


REGION_KEYS = FIGURE_KEYS | {"x", "y", "grid", "shade", "objective", "goal", "vertices", "labels", "places", "lattice", "xlabel", "ylabel", "height"}
REL = re.compile(r"(<=|>=|<|>)")


def parse_relation(text):
    t = normal_text(text).replace("≤", "<=").replace("≥", ">=").replace("=<", "<=").replace("=>", ">=")
    parts = [p.strip() for p in REL.split(t)]
    if len(parts) == 3:
        return [(parts[0], parts[1], parts[2])]
    if len(parts) == 5:
        return [(parts[0], parts[1], parts[2]), (parts[2], parts[3], parts[4])]
    return None


class Constraint:
    def __init__(self, left, op, right, text):
        self.text = text
        g = Formula(f"({left}) - ({right})", ("x", "y"))
        a0 = g(0.0, 0.0)
        if a0 is None:
            raise MathError("this inequality cannot be read")
        a = g(1.0, 0.0) - a0
        b = g(0.0, 1.0) - a0
        linear = all(
            g(px, py) is not None and abs(g(px, py) - (a * px + b * py + a0)) < 1e-8 * (1 + abs(a) + abs(b) + abs(a0))
            for px, py in ((2.7, -1.3), (-3.1, 4.2), (11.5, 7.25))
        )
        self.strict = op in {"<", ">"}
        sign = 1 if op.startswith("<") else -1
        if linear:
            self.kind = "line"
            self.a, self.b, self.c = (exactish(v * sign) for v in (a, b, a0))
        else:
            self.kind = "curve"
            if left.strip() == "y":
                self.fn, self.above = Formula(right, ("x",)), op.startswith(">")
            elif right.strip() == "y":
                self.fn, self.above = Formula(left, ("x",)), op.startswith("<")
            else:
                raise MathError("only straight lines, or y compared with a function of x, can be shaded")
        self.label = re.sub(r"(<=|>=|<|>|≤|≥)", "=", text)

    def value(self, x, y):
        if self.kind == "line":
            return float(self.a) * x + float(self.b) * y + float(self.c)
        f = self.fn(x)
        if f is None:
            return None
        return f - y if self.above else y - f

    def ok(self, x, y, tol=1e-9):
        v = self.value(x, y)
        return v is not None and v <= tol * (1 + abs(x) + abs(y))


def exactish(value):
    fraction = Fraction(value).limit_denominator(1000)
    return fraction if abs(float(fraction) - value) < 1e-9 else value


def meet(p, q):
    det = p.a * q.b - p.b * q.a
    if abs(float(det)) < 1e-12:
        return None
    x = (p.b * q.c - q.b * p.c) / det
    y = (q.a * p.c - p.a * q.c) / det
    return x, y


def exact_text(value, places):
    if isinstance(value, Fraction):
        if value.denominator == 1:
            return num(float(value), places)
        if value.denominator <= 12:
            return f"{'−' if value < 0 else ''}{abs(value.numerator)}/{value.denominator}"
        return num(float(value), places)
    return num(value, places)


def clip_half(poly, a, b, c):
    out = []
    for i, current in enumerate(poly):
        previous = poly[i - 1]
        vc = a * current[0] + b * current[1] + c
        vp = a * previous[0] + b * previous[1] + c
        if vc <= 0:
            if vp > 0:
                t = vp / (vp - vc)
                out.append((previous[0] + t * (current[0] - previous[0]), previous[1] + t * (current[1] - previous[1])))
            out.append(current)
        elif vp <= 0:
            t = vp / (vp - vc)
            out.append((previous[0] + t * (current[0] - previous[0]), previous[1] + t * (current[1] - previous[1])))
    return out


def region_shape(frame, rule, wanted=True):
    box = [(frame.x0, frame.y0), (frame.x1, frame.y0), (frame.x1, frame.y1), (frame.x0, frame.y1)]
    if rule.kind == "line":
        sign = 1 if wanted else -1
        poly = clip_half(box, sign * float(rule.a), sign * float(rule.b), sign * float(rule.c))
        return [(frame.px(x), frame.py(y)) for x, y in poly]
    count = 400
    edge = []
    for i in range(count + 1):
        x = frame.x0 + (frame.x1 - frame.x0) * i / count
        f = rule.fn(x)
        f = frame.y0 - 1e3 if f is None and rule.above == wanted else frame.y1 + 1e3 if f is None else f
        f = max(min(f, frame.y1 + 1e3), frame.y0 - 1e3)
        edge.append((frame.px(x), frame.py(f)))
    up = rule.above == wanted
    far = frame.box[1] - 2000 if up else frame.box[3] + 2000
    return edge + [(frame.box[2] + 5, far), (frame.box[0] - 5, far)]


def draw_region(compiler, body, line):
    opts, rows = begin(compiler, body, line, REGION_KEYS)
    report = compiler.report
    places = int(opts.number("places", 2))
    rules = []
    for ln in rows:
        found = parse_relation(ln.text.strip())
        if not found:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'x + y <= 8' or 'y > x^2')")
            continue
        for left, op, right in found:
            try:
                text = f"{left} {op} {right}" if len(found) > 1 else ln.text.strip()
                rules.append(Constraint(left, op, right, text))
            except MathError as error:
                report.error(ln.where, f"{error} (write 'x + y <= 8' or 'y > x^2')")
    if not rules:
        report.error(line.where, "region needs inequalities such as 'x + y <= 8'")
        return
    lines = [r for r in rules if r.kind == "line"]
    corners = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            spot = meet(lines[i], lines[j])
            if spot is not None:
                corners.append(spot)
    vertices = []
    for x, y in corners:
        if all(rule.ok(float(x), float(y)) for rule in rules) and not any(abs(float(x) - float(a)) < 1e-9 and abs(float(y) - float(b)) < 1e-9 for a, b in vertices):
            vertices.append((x, y))
    xr, yr = span_of(opts.get("x")), span_of(opts.get("y"))
    if not (xr and yr):
        pool = [(float(x), float(y)) for x, y in corners if abs(float(x)) < 1e6 and abs(float(y)) < 1e6]
        for rule in lines:
            if rule.a:
                pool.append((float(-rule.c / rule.a), 0.0))
            if rule.b:
                pool.append((0.0, float(-rule.c / rule.b)))
        pool = pool or [(0.0, 0.0), (5.0, 5.0)]
        auto = auto_box([p[0] for p in pool], [p[1] for p in pool], 0.08)
        xr, yr = xr or auto[0], yr or auto[1]
    canvas, frame = frame_for(compiler, opts, xr, yr, True, 0, 18)
    frame.axes((opts.get("xlabel") or "x").strip(), (opts.get("ylabel") or "y").strip(), opts.flag("grid", True))
    clip = frame.clip()
    mode = (opts.get("shade") or "wanted").lower()
    if mode not in {"wanted", "region", "feasible", "unwanted", "outside", "none", "no"}:
        report.error(line.where, "'shade' must be region or unwanted")
        mode = "wanted"
    if mode in {"wanted", "region", "feasible"}:
        names = []
        for rule in rules:
            name = uid("rgn")
            canvas.add(f'<clipPath id="{name}"><path d="{polyline(region_shape(frame, rule))} Z"/></clipPath>')
            names.append(name)
        left, top, right, bottom = frame.box
        canvas.add("".join(f'<g clip-path="url(#{n})">' for n in names))
        canvas.add(f'<rect x="{fmt(left)}" y="{fmt(top)}" width="{fmt(right - left)}" height="{fmt(bottom - top)}" fill="{canvas.accent}" fill-opacity="0.24"/>')
        canvas.add("</g>" * len(names))
    elif mode in {"unwanted", "outside"}:
        for rule in rules:
            canvas.path(polyline(region_shape(frame, rule, False)) + " Z", canvas.accent, "none", 0, opacity=0.16, extra=clip)
    for index, rule in enumerate(rules):
        dash = "6 4" if rule.strict else None
        if rule.kind == "line":
            ends_ = line_ends(frame, rule)
            if not ends_:
                continue
            (x1, y1), (x2, y2) = ends_
            canvas.line(frame.px(x1), frame.py(y1), frame.px(x2), frame.py(y2), INK, 1.3, dash)
            pts = [(frame.px(x1 + (x2 - x1) * k / 60), frame.py(y1 + (y2 - y1) * k / 60)) for k in range(61)]
            frame.block_points(pts, 1, 3)
        else:
            draw_curve(canvas, frame, rule.fn, frame.x0, frame.x1, INK, 1.3, dash, clip)
    if opts.flag("labels", True):
        for rule in rules:
            if rule.kind == "line" and float(rule.c) == 0 and (float(rule.a) == 0 or float(rule.b) == 0):
                continue
            label_boundary(canvas, frame, rule)
    if opts.flag("lattice", False):
        for gx in range(math.ceil(frame.x0), math.floor(frame.x1) + 1):
            for gy in range(math.ceil(frame.y0), math.floor(frame.y1) + 1):
                if all(rule.value(gx, gy) is not None and (rule.value(gx, gy) < 0 if rule.strict else rule.ok(gx, gy)) for rule in rules):
                    canvas.circle(frame.px(gx), frame.py(gy), 1.8, INK, INK, 0.5)
    best = objective(opts, report, line, vertices, rules)
    if opts.flag("vertices", True):
        for x, y in vertices:
            px, py = frame.px(float(x)), frame.py(float(y))
            if not (frame.box[0] - 1 <= px <= frame.box[2] + 1 and frame.box[1] - 1 <= py <= frame.box[3] + 1):
                continue
            canvas.circle(px, py, 2.9, INK, WHITE, 0.9)
            frame.labels.block_point(px, py, 3)
        for x, y in vertices:
            px, py = frame.px(float(x)), frame.py(float(y))
            if not (frame.box[0] - 1 <= px <= frame.box[2] + 1 and frame.box[1] - 1 <= py <= frame.box[3] + 1):
                continue
            a, b = exact_text(x, places), exact_text(y, places)
            rect = frame.labels.place(px, py, pair_width(a, b, 9.5), 20 if "/" in a + b else 12, 6)
            if rect:
                pair_text(canvas, rect[0], (rect[1] + rect[3]) / 2, a, b, 9.5, INK, "start", halo=True)
    if best:
        text, (x, y) = best
        canvas.circle(frame.px(float(x)), frame.py(float(y)), 6, "none", canvas.accent, 1.6)
        mtext(canvas, frame.box[0], frame.box[3] + 34, text, 10.5, "start", INK)
    frame.finish()
    finish(compiler, opts, line, canvas, REGION_KEYS)


def line_ends(frame, rule):
    a, b, c = float(rule.a), float(rule.b), float(rule.c)
    box = [(frame.x0, frame.y0), (frame.x1, frame.y0), (frame.x1, frame.y1), (frame.x0, frame.y1)]
    hits = []
    for i in range(4):
        (x1, y1), (x2, y2) = box[i], box[(i + 1) % 4]
        v1, v2 = a * x1 + b * y1 + c, a * x2 + b * y2 + c
        if v1 == 0:
            hits.append((x1, y1))
        if v1 * v2 < 0:
            t = v1 / (v1 - v2)
            hits.append((x1 + t * (x2 - x1), y1 + t * (y2 - y1)))
    unique = []
    for point in hits:
        if not any(abs(point[0] - q[0]) < 1e-9 and abs(point[1] - q[1]) < 1e-9 for q in unique):
            unique.append(point)
    return unique[:2] if len(unique) >= 2 else None


def label_boundary(canvas, frame, rule):
    text = rule.label
    width = mwidth(text, 10) + 4
    if rule.kind == "line":
        ends_ = line_ends(frame, rule)
        if not ends_:
            return
        (x1, y1), (x2, y2) = sorted(ends_)
        tries = [(x1 + (x2 - x1) * share, y1 + (y2 - y1) * share) for share in (0.86, 0.14, 0.7, 0.3, 0.5)]
    else:
        tries = [(frame.x0 + (frame.x1 - frame.x0) * s, rule.fn(frame.x0 + (frame.x1 - frame.x0) * s)) for s in (0.85, 0.15, 0.7, 0.3)]
    for x, y in tries:
        if y is None or not frame.y0 <= y <= frame.y1:
            continue
        rect = frame.labels.place(frame.px(x), frame.py(y), width, 12, 5, ["nw", "ne", "se", "sw"])
        if rect:
            mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", INK, halo=True)
            return


def objective(opts, report, line, vertices, rules):
    text = opts.get("objective")
    if not text:
        return None
    name, _, expr = text.rpartition("=")
    name = name.strip() or "P"
    try:
        fn = Formula(expr, ("x", "y"))
    except MathError as error:
        report.error(line.where, f"{error} in the objective (write 'P = 3x + 2y')")
        return None
    if not vertices:
        report.error(line.where, "the region has no corners to test the objective at")
        return None
    goal = (opts.get("goal") or "max").lower()
    if goal not in {"max", "maximum", "maximise", "maximize", "min", "minimum", "minimise", "minimize"}:
        report.error(line.where, "'goal' must be max or min")
        goal = "max"
    biggest = goal.startswith("max")
    scored = [(fn(float(x), float(y)), (x, y)) for x, y in vertices]
    scored = [item for item in scored if item[0] is not None]
    value, spot = (max if biggest else min)(scored, key=lambda item: item[0])
    probe = 1e5
    far = [(probe, 0), (0, probe), (probe, probe), (-probe, 0), (0, -probe), (-probe, -probe), (probe, -probe), (-probe, probe)]
    for x, y in far:
        if all(rule.ok(x, y, 1e-6) for rule in rules):
            other = fn(x, y)
            if other is not None and ((other > value + 1e-6) if biggest else (other < value - 1e-6)):
                report.warn(line.where, f"the region is unbounded, so {name} has no {'maximum' if biggest else 'minimum'}")
                return None
    word = "Maximum" if biggest else "Minimum"
    places = int(opts.number("places", 2))
    where = f"({exact_text(spot[0], places).replace('−', '-')}, {exact_text(spot[1], places).replace('−', '-')})"
    return f"{word} {name} = {num(snap(value), places)} at {where}", spot


SLOPE_KEYS = FIGURE_KEYS | {"x", "y", "grid", "density", "labels", "places", "height"}
SLOPE_ROW = re.compile(r"^(?:dy\s*/\s*dx|y')\s*=\s*(?P<expr>.+)$", re.I)


def draw_slopefield(compiler, body, line):
    opts, rows = begin(compiler, body, line, SLOPE_KEYS)
    report = compiler.report
    field, starts = None, []
    for ln in rows:
        text = ln.text.strip()
        match = SLOPE_ROW.match(text)
        if match:
            try:
                field = Formula(match.group("expr"), ("x", "y"))
                field_text = text
            except MathError as error:
                report.error(ln.where, f"{error} (write 'dy/dx = x - y')")
            continue
        found = re.match(r"^(?:through|solution through|curve through|point)?\s*\((.+)\)\s*$", text, re.I)
        if found:
            parts = split_top(found.group(1))
            point = [constant(p) for p in parts] if len(parts) == 2 else [None]
            if None in point:
                report.error(ln.where, f"cannot read the point '{text[:40]}'")
                continue
            starts.append(tuple(point))
            continue
        report.error(ln.where, f"cannot read '{text[:40]}' (write 'dy/dx = x - y' or 'through (0, 1)')")
    if field is None:
        report.error(line.where, "slopefield needs 'dy/dx = ...'")
        return
    xr = span_of(opts.get("x")) or (-4.0, 4.0)
    yr = span_of(opts.get("y")) or (-4.0, 4.0)
    canvas, frame = frame_for(compiler, opts, xr, yr, True)
    frame.axes("x", "y", False)
    density = int(opts.number("density", 17))
    density = max(6, min(density, 31))
    cell = (frame.box[2] - frame.box[0]) / density
    rows_n = max(2, round((frame.box[3] - frame.box[1]) / cell))
    half = cell * 0.36
    for i in range(density):
        for j in range(rows_n):
            px = frame.box[0] + (i + 0.5) * cell
            py = frame.box[1] + (j + 0.5) * (frame.box[3] - frame.box[1]) / rows_n
            x = frame.x0 + (px - frame.box[0]) / frame.unit_x()
            y = frame.y1 - (py - frame.box[1]) / frame.unit_y()
            m = field(x, y)
            if m is None:
                continue
            dx, dy = frame.unit_x(), -m * frame.unit_y()
            length = math.hypot(dx, dy)
            ux, uy = dx / length, dy / length
            canvas.line(px - ux * half, py - uy * half, px + ux * half, py + uy * half, SOFT, 0.9, cap="round")
    clip = frame.clip()
    for index, (x0, y0) in enumerate(starts):
        pts = solve_ode(field, x0, y0, frame)
        for piece in pts:
            if len(piece) > 1:
                canvas.path(polyline([(frame.px(x), frame.py(y)) for x, y in piece]), "none", canvas.accent, 1.9, extra=clip)
        canvas.circle(frame.px(x0), frame.py(y0), 3, canvas.accent, WHITE, 0.9)
    if opts.flag("labels", True):
        mtext(canvas, frame.box[0], 12, field_text, 10.5, "start", INK)
    frame.finish()
    finish(compiler, opts, line, canvas, SLOPE_KEYS)


def solve_ode(field, x0, y0, frame):
    out = []
    span = frame.y1 - frame.y0
    for direction in (1, -1):
        h = direction * (frame.x1 - frame.x0) / 700
        x, y, piece = x0, y0, [(x0, y0)]
        for _ in range(1400):
            k1 = field(x, y)
            k2 = field(x + h / 2, y + h / 2 * k1) if k1 is not None else None
            k3 = field(x + h / 2, y + h / 2 * k2) if k2 is not None else None
            k4 = field(x + h, y + h * k3) if k3 is not None else None
            if k4 is None:
                break
            y += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
            x += h
            if not (frame.x0 - 1e-9 <= x <= frame.x1 + 1e-9) or abs(y) > 1e6 or not (frame.y0 - span <= y <= frame.y1 + span):
                piece.append((x, y))
                break
            piece.append((x, y))
        out.append(piece if direction == 1 else piece[::-1])
    return out


TRIG_KEYS = FIGURE_KEYS | {"x", "y", "grid", "show", "units", "labels", "places", "height"}


def draw_trig(compiler, body, line):
    opts, rows = begin(compiler, body, line, TRIG_KEYS)
    report = compiler.report
    degrees = (opts.get("units") or "radians").lower().startswith("deg")
    curves = []
    for ln in rows:
        match = re.match(r"^(?:y|[a-z]\s*\(\s*x\s*\))\s*=\s*(?P<expr>.+?)(?:\s*:\s*(?P<label>.*))?$", ln.text.strip(), re.I)
        if not match:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'y = 2sin(3x) + 1')")
            continue
        try:
            fn = Formula(match.group("expr"), ("x",), None, degrees)
        except MathError as error:
            report.error(ln.where, f"{error} (write 'y = 2sin(3x) + 1')")
            continue
        curves.append((fn, match.group("label"), ln.text.strip().split(":")[0].strip()))
    if not curves:
        report.error(line.where, "trig needs a curve such as 'y = 2sin(3x)'")
        return
    full = 360.0 if degrees else 2 * math.pi
    xr = span_of(opts.get("x")) or (0.0, full)
    show = {part.strip() for part in (opts.get("show") or "amplitude, period, axis").lower().replace("\u060c", ",").split(",") if part.strip()}
    known = {"amplitude", "period", "axis", "max", "min", "maxima", "minima", "none"}
    for word in show - known:
        report.error(line.where, f"cannot show '{word}' (use amplitude, period, axis, max, min)")
    info = []
    values = []
    for fn, *_ in curves:
        found = wave_shape(fn, xr, full)
        info.append(found)
        for i in range(401):
            y = fn(xr[0] + (xr[1] - xr[0]) * i / 400)
            if y is not None and abs(y) < 1e3:
                values.append(y)
    yr = span_of(opts.get("y"))
    if not yr:
        low, high = min(values + [0.0]), max(values + [0.0])
        if any(item is None for item in info):
            low, high = max(low, -6), min(high, 6)
        step = pick_step(low, high, 6)
        yr = (math.floor(low / step - 0.35) * step, math.ceil(high / step + 0.35) * step)
    canvas, frame = frame_for(compiler, opts, xr, yr, False, 4 + 15 * max(0, len(curves) - 1))
    quarter = 90.0 if degrees else math.pi / 2
    while (xr[1] - xr[0]) / quarter > 12:
        quarter *= 2
    while (xr[1] - xr[0]) / quarter < 4:
        quarter /= 2
    namer = (lambda v: f"{num(v)}°") if degrees else pi_label
    frame.axes("x", "y", opts.flag("grid", True), quarter, None, namer)
    clip = frame.clip()
    places = int(opts.number("places", 2))
    for index, ((fn, label, text), shape) in enumerate(zip(curves, info)):
        color, dash, width = style_of(canvas, index)
        draw_curve(canvas, frame, fn, xr[0], xr[1], color, width, dash, clip, 1200)
        if shape and "none" not in show:
            mark_wave(canvas, frame, fn, shape, show, degrees, places)
    if opts.flag("labels", True):
        y = 12
        for index, (fn, label, text) in enumerate(curves):
            color, dash, width = style_of(canvas, index)
            shown = label or text
            right = frame.box[2]
            if len(curves) > 1:
                canvas.line(right - mwidth(shown, 10.5) - 22, y, right - mwidth(shown, 10.5) - 6, y, color, 1.8, dash)
            mtext(canvas, right, y, shown, 10.5, "end", INK)
            y += 15
    frame.finish()
    finish(compiler, opts, line, canvas, TRIG_KEYS)


def wave_shape(fn, xr, full):
    probe = [fn(xr[0] + full * 4 * i / 4000) for i in range(4001)]
    if any(v is None or abs(v) > 1e6 for v in probe):
        return None
    top, low = max(probe), min(probe)
    if top - low < 1e-9:
        return None
    _, turning, _ = features(fn, xr[0] - full, xr[1] + full * 2, top - low, 6000)
    peaks = [x for x, y, kind in turning if kind == "max" and abs(y - top) < 1e-6 * (top - low)]
    if len(peaks) < 2:
        return None
    period = snap(min(b - a for a, b in zip(peaks, peaks[1:])), full)
    middle = (top + low) / 2
    for x in [xr[0] + period * k / 2000 for k in range(2001)]:
        a, b = fn(x), fn(x + period)
        if a is None or b is None or abs(a - b) > 1e-6 * (top - low):
            return None
    return {"amplitude": snap((top - low) / 2), "period": period, "axis": snap(middle), "top": snap(top), "low": snap(low), "peaks": peaks, "turning": turning}


def mark_wave(canvas, frame, fn, shape, show, degrees, places):
    labels = frame.labels
    named = (lambda v: f"{num(v, places)}°") if degrees else (lambda v: pi_label(v, 12, 1e-6) if pi_label(v, 12, 1e-6) != num(v) else num(v, places))
    if "axis" in show and abs(shape["axis"]) > 1e-9:
        y = frame.py(shape["axis"])
        canvas.line(frame.box[0], y, frame.box[2], y, SOFT, 1, "5 4")
        text = f"y = {num(shape['axis'], places)}"
        rect = labels.place(frame.box[2] - 2, y, mwidth(text, 10) + 4, 12, 3, ["nw", "sw"])
        if rect:
            mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", SOFT, halo=True)
    peaks = [x for x in shape["peaks"] if frame.x0 - 1e-9 <= x <= frame.x1 + 1e-9]
    if "amplitude" in show and peaks:
        y1, y2 = frame.py(shape["axis"]), frame.py(shape["top"])
        if abs(y1 - y2) > 14:
            edge = frame.box[2] + 12
            canvas.line(frame.px(peaks[-1]) + 4, y2, edge + 4, y2, GREY, 0.7, "2 2")
            canvas.line(frame.box[2], y1, edge + 4, y1, GREY, 0.7, "2 2")
            canvas.arrow(edge, y1, edge, y2, INK, 1, 5, both=True)
            mtext(canvas, edge + 8, (y1 + y2) / 2, f"amplitude {num(shape['amplitude'], places)}", 10, "middle", INK, angle=-90)
    peaks = [x for x in shape["peaks"] if frame.x0 - 1e-9 <= x <= frame.x1 + 1e-9]
    if "period" in show and peaks:
        start = peaks[0]
        stop = start + shape["period"]
        if stop > frame.x1:
            start, stop = start - shape["period"], start
        if start >= frame.x0 - 1e-9 and stop <= frame.x1 + 1e-9:
            y = frame.py(shape["top"]) - 12
            canvas.line(frame.px(start), frame.py(shape["top"]) - 3, frame.px(start), y - 4, GREY, 0.7)
            canvas.line(frame.px(stop), frame.py(shape["top"]) - 3, frame.px(stop), y - 4, GREY, 0.7)
            canvas.arrow(frame.px(start), y, frame.px(stop), y, INK, 1, 5, both=True)
            labels.block((frame.px(start), y - 4, frame.px(stop), y + 4))
            text = f"period {named(shape['period'])}"
            mid = (frame.px(start) + frame.px(stop)) / 2
            rect = labels.place(mid, y, mwidth(text, 10) + 4, 12, 3, ["n", "s"], inside=False)
            if rect:
                mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", INK, halo=True)
    for x, y, kind in shape["turning"]:
        if not frame.x0 <= x <= frame.x1:
            continue
        if (kind == "max" and ({"max", "maxima"} & show)) or (kind == "min" and ({"min", "minima"} & show)):
            px, py = frame.px(x), frame.py(y)
            canvas.circle(px, py, 2.9, INK, WHITE, 0.9)
            labels.block_point(px, py, 3)
            a, b = named(snap(x, 10)), num(y, places)
            rect = labels.place(px, py, pair_width(a, b, 9.5), 20 if "/" in a else 12, 5, ["n", "s", "ne", "nw"] if kind == "max" else ["s", "n", "se", "sw"])
            if rect:
                pair_text(canvas, rect[0], (rect[1] + rect[3]) / 2, a, b, 9.5, INK, "start", halo=True)


UNIT_KEYS = FIGURE_KEYS | {"angles", "units", "coordinates", "angle", "labels"}
EXACT = {0: ("1", "0"), 30: ("√3/2", "1/2"), 45: ("√2/2", "√2/2"), 60: ("1/2", "√3/2"), 90: ("0", "1")}


def exact_pair(degrees):
    d = degrees % 360
    ref = d if d <= 90 else 180 - d if d <= 180 else d - 180 if d <= 270 else 360 - d
    rad = math.radians(d)
    if ref not in EXACT:
        return num(math.cos(rad), 3), num(math.sin(rad), 3)
    out = []
    for value, actual in zip(EXACT[ref], (math.cos(rad), math.sin(rad))):
        out.append("−" + value if actual < -1e-12 and value != "0" else value)
    return tuple(out)


def angle_name(degrees, units):
    rad = pi_label(math.radians(degrees))
    deg = f"{num(degrees)}°"
    if units.startswith("deg"):
        return deg
    if units.startswith("rad"):
        return rad
    return f"{deg}|{rad}"


def draw_unitcircle(compiler, body, line):
    opts, rows = begin(compiler, body, line, UNIT_KEYS)
    report = compiler.report
    for ln in rows:
        report.error(ln.where, "unitcircle has no rows; use the options")
    mode = (opts.get("angles") or "all").lower().replace(" ", "")
    choices = {"all": [k * 30 for k in range(12)] + [45 + 90 * k for k in range(4)], "30": [k * 30 for k in range(12)], "45": [k * 45 for k in range(8)], "quadrant": [0, 30, 45, 60, 90], "none": []}
    if mode not in choices:
        report.error(line.where, "'angles' must be all, 30, 45, quadrant or none")
        mode = "all"
    angles = sorted(set(choices[mode]))
    units = (opts.get("units") or "both").lower()
    coords = opts.flag("coordinates", True)
    special = opts.get("angle")
    theta = None
    if special:
        theta = constant(special.replace("°", ""))
        if theta is None:
            report.error(line.where, "'angle' needs a number of degrees such as 135")
    size = 460
    canvas = new_canvas(compiler, size, size - 10)
    cx, cy, radius = size / 2, (size - 10) / 2, 138
    canvas.line(cx - radius - 34, cy, cx + radius + 40, cy, INK, 0.9)
    canvas.head(cx + radius + 40, cy, 1, 0, 6, INK)
    canvas.line(cx, cy + radius + 34, cx, cy - radius - 40, INK, 0.9)
    canvas.head(cx, cy - radius - 40, 0, -1, 6, INK)
    mtext(canvas, cx + radius + 42, cy - 10, "x", 11, "end")
    mtext(canvas, cx + 8, cy - radius - 38, "y", 11, "start")
    canvas.circle(cx, cy, radius, "none", INK, 1.3)
    for degrees in angles:
        rad = math.radians(degrees)
        px, py = cx + radius * math.cos(rad), cy - radius * math.sin(rad)
        canvas.line(cx, cy, px, py, "#d6d6d6", 0.6)
    for degrees in angles:
        rad = math.radians(degrees)
        px, py = cx + radius * math.cos(rad), cy - radius * math.sin(rad)
        canvas.circle(px, py, 2.6, INK, WHITE, 0.8)
        if opts.flag("labels", True) and units != "none":
            name = angle_name(degrees, units)
            inner = radius - 22
            lx, ly = cx + inner * math.cos(rad), cy - inner * math.sin(rad)
            parts = name.split("|")
            tall = 11 * len(parts) + (6 if "/" in name else 0)
            wide = max(value_width(part, 8.6) for part in parts) + 4
            canvas.rect(lx - wide / 2, ly - tall / 2, wide, tall, WHITE, "none", 0)
            for k, part in enumerate(parts):
                offset = (k - (len(parts) - 1) / 2) * (13 if "/" in name else 11)
                value_text(canvas, lx, ly + offset, part, 8.6, SOFT, "middle")
        if coords:
            a, b = exact_pair(degrees)
            reach = radius + 30 + 10 * abs(math.cos(rad))
            lx, ly = cx + reach * math.cos(rad), cy - (radius + 22) * math.sin(rad)
            pair_text(canvas, lx, ly, a, b, 9.4, INK, "middle", halo=True)
    if theta is not None:
        rad = math.radians(theta)
        px, py = cx + radius * math.cos(rad), cy - radius * math.sin(rad)
        canvas.line(cx, cy, px, py, canvas.accent, 1.9)
        canvas.line(px, py, px, cy, canvas.accent, 1.2, "4 3")
        canvas.line(cx, cy, px, cy, canvas.accent, 2.6)
        canvas.arc(cx, cy, 26, 0, rad, canvas.accent, 1.2)
        mid = rad / 2
        mtext(canvas, cx + 44 * math.cos(mid), cy - 44 * math.sin(mid), f"θ = {num(theta)}°", 10.5, "middle", canvas.accent, halo=True)
        canvas.circle(px, py, 3.4, canvas.accent, WHITE, 1)
        c, s = math.cos(rad), math.sin(rad)
        mtext(canvas, (cx + px) / 2, cy + (12 if s >= 0 else -12), f"cos θ = {num(c, 3)}", 9.5, "middle", canvas.accent, halo=True)
        mtext(canvas, px + (6 if c >= 0 else -6), (py + cy) / 2, f"sin θ = {num(s, 3)}", 9.5, "start" if c >= 0 else "end", canvas.accent, halo=True)
    finish(compiler, opts, line, canvas, UNIT_KEYS, 84.0)


SEQ_KEYS = FIGURE_KEYS | {"n", "show", "values", "grid", "places", "labels", "height"}
SEQ_ROW = re.compile(r"^(?P<name>[a-zA-Z])\s*(?:_\s*\{?\s*(?P<sub>n\s*(?:[+-]\s*1)?|\d+)\s*\}?|\(\s*(?P<arg>n\s*(?:[+-]\s*1)?|\d+)\s*\))\s*=\s*(?P<expr>.+)$")


def draw_seqplot(compiler, body, line):
    opts, rows = begin(compiler, body, line, SEQ_KEYS)
    report = compiler.report
    rule, start_values, name, recursive, shift = None, {}, "u", False, 0
    for ln in rows:
        text = normal_text(ln.text.strip())
        match = SEQ_ROW.match(text)
        if not match:
            report.error(ln.where, f"cannot read '{text[:40]}' (write 'u(n) = 1/n^2', or 'u(n+1) = u(n)/2 + 1' with 'u(1) = 8')")
            continue
        name = match.group("name")
        index = (match.group("sub") or match.group("arg")).replace(" ", "")
        expr = match.group("expr")
        if index.isdigit():
            value = constant(expr)
            if value is None:
                report.error(ln.where, f"'{name}({index})' needs a number")
                continue
            start_values[int(index)] = value
            continue
        body_text = re.sub(rf"\b{name}\s*(?:_\s*\{{?\s*|\(\s*)n\s*(?:-\s*1)?\s*\}}?\)?", " prev ", expr) if index == "n+1" else re.sub(rf"\b{name}\s*(?:_\s*\{{?\s*|\(\s*)n\s*-\s*1\s*\}}?\)?", " prev ", expr)
        recursive = "prev" in body_text
        shift = 1 if index == "n+1" else 0
        try:
            rule = Formula(body_text, ("n", "prev"))
        except MathError as error:
            report.error(ln.where, f"{error} (write 'u(n) = 1/n^2')")
    if rule is None:
        report.error(line.where, "seqplot needs a rule such as 'u(n) = 1/n^2'")
        return
    span = span_of(opts.get("n"))
    first = min(start_values) if start_values else 1
    low, high = (int(span[0]), int(span[1])) if span else (first, first + 9)
    if high - low > 200:
        report.error(line.where, "show at most 200 terms")
        high = low + 200
    if recursive and not start_values:
        report.error(line.where, f"a recurrence needs a first term such as '{name}(1) = 3'")
        return
    terms = sequence_terms(rule, recursive, shift, start_values, low, high)
    if terms is None:
        report.error(line.where, "a term could not be worked out (check the rule)")
        return
    show = {p.strip() for p in (opts.get("show") or "terms").lower().replace("\u060c", ",").split(",") if p.strip()}
    sums, total = [], 0.0
    for value in terms.values():
        total += value
        sums.append(total)
    plotted = list(terms.values()) + (sums if "sums" in show else [])
    limit = sum_limit = None
    if "limit" in show:
        limit = far_value(rule, recursive, shift, start_values, low)
        sum_limit = far_sum(rule, recursive, shift, start_values, low) if "sums" in show else None
        plotted += [v for v in (limit, sum_limit) if v is not None]
    ylow, yhigh = min(plotted + [0.0]), max(plotted + [0.0])
    if yhigh - ylow < 1e-9:
        yhigh += 1
    step = pick_step(ylow, yhigh, 6)
    yr = (math.floor(ylow / step - 0.2) * step, math.ceil(yhigh / step + 0.2) * step)
    xr = (low - 0.6, high + 0.8)
    canvas, frame = frame_for(compiler, opts, xr, yr, False, 4)
    nstep = max(1, int(pick_step(low, high, 10)))
    frame.axes("n", "", opts.flag("grid", True), nstep, None)
    places = int(opts.number("places", 3))
    for value, label in ((limit, "L"), (sum_limit, "S")):
        if value is not None and yr[0] <= value <= yr[1] and abs(value) > 1e-12:
            y = frame.py(value)
            canvas.line(frame.box[0], y, frame.box[2], y, SOFT, 1, "5 4")
            text = f"{label} = {num(value, places)}"
            rect = frame.labels.place(frame.box[2] - 2, y, mwidth(text, 10) + 4, 12, 3, ["nw", "sw"])
            if rect:
                mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", SOFT, halo=True)
    if "sums" in show:
        for n, value in zip(terms, sums):
            canvas.rect(frame.px(n) - 2.8, frame.py(value) - 2.8, 5.6, 5.6, WHITE, INK, 1.1)
            frame.labels.block_point(frame.px(n), frame.py(value), 3)
    for n, value in terms.items():
        px, py = frame.px(n), frame.py(value)
        canvas.line(px, frame.py(0) if yr[0] <= 0 <= yr[1] else frame.box[3], px, py, mixline(canvas), 0.8)
        canvas.circle(px, py, 3.1, canvas.accent, canvas.accent, 0.8)
        frame.labels.block_point(px, py, 3)
    if opts.flag("values", False):
        for n, value in terms.items():
            text = num(value, places)
            rect = frame.labels.place(frame.px(n), frame.py(value), mwidth(text, 8.5) + 2, 10, 4, ["n", "ne", "nw", "s"])
            if rect:
                mtext(canvas, (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2, text, 8.5, "middle", INK, halo=True)
    if opts.flag("labels", True):
        items = [("dot", f"{name}_n")]
        if "sums" in show:
            items.append(("box", "S_n"))
        x = frame.box[0] + 4
        for kind, text in items:
            if kind == "dot":
                canvas.circle(x + 4, 10, 3.1, canvas.accent, canvas.accent, 0.8)
            else:
                canvas.rect(x + 1.2, 7.2, 5.6, 5.6, WHITE, INK, 1.1)
            x += 12 + mtext(canvas, x + 12, 10, text, 10.5, "start") + 14
    frame.finish()
    finish(compiler, opts, line, canvas, SEQ_KEYS)


def mixline(canvas):
    return "#c4c4c4"


def sequence_terms(rule, recursive, shift, start_values, low, high):
    out = {}
    if not recursive:
        for n in range(low, high + 1):
            value = rule(float(n), 0.0)
            if value is None:
                return None
            out[n] = value
        return out
    first = min(start_values)
    value = start_values[first]
    n = first
    seen = {n: value}
    while n < high:
        nxt = rule(float(n + (0 if shift else 1)), value)
        if nxt is None:
            return None
        n += 1
        value = start_values.get(n, nxt)
        seen[n] = value
    return {k: v for k, v in seen.items() if low <= k <= high}


def far_value(rule, recursive, shift, start_values, low):
    if not recursive:
        a, b = rule(1e7, 0.0), rule(1e8, 0.0)
        if a is None or b is None or abs(a - b) > 1e-6 * max(1, abs(b)):
            return None
        return snap(round(b, 6))
    terms = sequence_terms(rule, True, shift, start_values, min(start_values), min(start_values) + 5000)
    if not terms:
        return None
    values = list(terms.values())
    if abs(values[-1] - values[-2]) > 1e-9 * max(1, abs(values[-1])) or abs(values[-1]) > 1e9:
        return None
    return snap(round(values[-1], 6))


def far_sum(rule, recursive, shift, start_values, low):
    count = 200000
    if recursive:
        terms = sequence_terms(rule, True, shift, start_values, low, low + 20000)
        if not terms:
            return None
        values = list(terms.values())
        total, early = math.fsum(values), math.fsum(values[: len(values) // 2])
    else:
        values = [rule(float(n), 0.0) for n in range(low, low + count)]
        if None in values:
            return None
        total, early = math.fsum(values), math.fsum(values[: count // 10])
    if abs(total - early) > 1e-4 * max(1, abs(total)):
        return None
    return snap(round(total, 4))


RIEMANN_KEYS = FIGURE_KEYS | {"from", "interval", "n", "method", "show", "grid", "y", "places", "height", "labels"}
METHODS = {"left": "Left", "right": "Right", "midpoint": "Midpoint", "middle": "Midpoint", "mid": "Midpoint", "trapezium": "Trapezium", "trapezoid": "Trapezium", "trapezoidal": "Trapezium", "upper": "Upper", "lower": "Lower"}


def draw_riemann(compiler, body, line):
    opts, rows = begin(compiler, body, line, RIEMANN_KEYS)
    report = compiler.report
    fn, text = None, ""
    for ln in rows:
        match = re.match(r"^(?:y|[a-z]\s*\(\s*x\s*\))\s*=\s*(?P<expr>.+)$", ln.text.strip(), re.I)
        if not match:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'y = x^2')")
            continue
        try:
            fn, text = Formula(match.group("expr"), ("x",)), ln.text.strip()
        except MathError as error:
            report.error(ln.where, f"{error} (write 'y = x^2')")
    if fn is None:
        report.error(line.where, "riemann needs a curve such as 'y = x^2'")
        return
    span = span_of(opts.get("from") or opts.get("interval")) or (0.0, 2.0)
    if (opts.get("from") or opts.get("interval")) and not span_of(opts.get("from") or opts.get("interval")):
        report.error(line.where, "'from' needs two numbers such as '0 to 2'")
    count = int(opts.number("n", 4))
    if not 1 <= count <= 200:
        report.error(line.where, "'n' must be between 1 and 200")
        count = 4
    method_word = (opts.get("method") or "left").lower()
    method = METHODS.get(method_word)
    if method is None:
        report.error(line.where, "'method' must be left, right, midpoint, trapezium, upper or lower")
        method = "Left"
    a, b = span
    width = (b - a) / count
    shapes, total = [], 0.0
    for k in range(count):
        x0, x1 = a + k * width, a + (k + 1) * width
        y0, y1 = fn(x0), fn(x1)
        if y0 is None or y1 is None:
            report.error(line.where, f"the curve is not defined at every point from {num(a)} to {num(b)}")
            return
        if method == "Trapezium":
            shapes.append([(x0, 0), (x0, y0), (x1, y1), (x1, 0)])
            total += (y0 + y1) / 2 * width
            continue
        if method == "Left":
            h = y0
        elif method == "Right":
            h = y1
        elif method == "Midpoint":
            h = fn((x0 + x1) / 2)
        else:
            probe = [fn(x0 + (x1 - x0) * i / 40) for i in range(41)]
            if None in probe:
                report.error(line.where, "the curve is not defined everywhere on the interval")
                return
            h = max(probe) if method == "Upper" else min(probe)
        shapes.append([(x0, 0), (x0, h), (x1, h), (x1, 0)])
        total += h * width
    exact = simpson(fn, a, b, 20000)
    pad = (b - a) * 0.12
    xr = (a - pad if a - pad < 0 < a else a - pad, b + pad)
    ys = [fn(xr[0] + (xr[1] - xr[0]) * i / 200) for i in range(201)]
    ys = [y for y in ys if y is not None] + [0.0]
    yr = span_of(opts.get("y"))
    if not yr:
        step = pick_step(min(ys), max(ys), 6)
        yr = (math.floor(min(ys) / step - 0.15) * step, math.ceil(max(ys) / step + 0.25) * step)
    show = (opts.get("show") or "sum, exact").lower()
    canvas, frame = frame_for(compiler, opts, xr, yr, False, 14 * sum(word in show for word in ("sum", "exact", "error")) + 4)
    frame.axes("x", "y", opts.flag("grid", True))
    clip = frame.clip()
    for shape in shapes:
        canvas.polygon([(frame.px(x), frame.py(y)) for x, y in shape], canvas.accent, INK, 0.9, 0.22)
    draw_curve(canvas, frame, fn, xr[0], xr[1], canvas.accent, 1.9, None, clip)
    places = int(opts.number("places", 3))
    lines = []
    if "sum" in show or "estimate" in show:
        lines.append(f"{method} sum with n = {count}: {num(total, places)}")
    if "exact" in show and exact is not None:
        lines.append(f"Exact value: {num(exact, places)}")
    if "error" in show and exact is not None:
        lines.append(f"Error: {num(total - exact, places)}")
    for index, text_line in enumerate(lines):
        mtext(canvas, frame.box[0], 12 + index * 14, text_line, 10.5, "start", INK)
    if opts.flag("labels", True):
        label_spot(canvas, frame, fn, text)
    frame.finish()
    finish(compiler, opts, line, canvas, RIEMANN_KEYS)


def label_spot(canvas, frame, fn, text):
    width = mwidth(text, 10.5) + 4
    for share in (0.95, 0.85, 0.1):
        x = frame.x0 + (frame.x1 - frame.x0) * share
        y = fn(x)
        if y is None or not frame.y0 < y < frame.y1:
            continue
        rect = frame.labels.place(frame.px(x), frame.py(y), width, 13, 5, ["nw", "sw", "w"])
        if rect:
            mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10.5, "start", canvas.accent, halo=True)
            return
