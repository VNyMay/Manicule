import math
import re

from . import FIGURE_KEYS
from .mathstats_draw import (
    SOFT,
    Frame,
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
)
from .mathstats_expr import (
    MathError,
    Formula,
    bisect,
    constant,
    normal_text,
    num,
    pi_label,
    simpson,
    slope,
    snap,
)
from .mathstats_draw import finish
from .svgtools import INK, WHITE, begin

GRAPH_KEYS = FIGURE_KEYS | {
    "x",
    "y",
    "range",
    "grid",
    "show",
    "labels",
    "equal",
    "xstep",
    "ystep",
    "xlabel",
    "ylabel",
    "places",
    "angles",
    "height",
}
SHOW_WORDS = {
    "roots": "roots",
    "root": "roots",
    "zeros": "roots",
    "zeroes": "roots",
    "x-intercepts": "roots",
    "x intercepts": "roots",
    "intercepts": "intercepts",
    "intercept": "intercepts",
    "y-intercept": "yint",
    "y intercept": "yint",
    "turning points": "turning",
    "turning": "turning",
    "stationary points": "turning",
    "maximum": "turning",
    "minimum": "turning",
    "max": "turning",
    "min": "turning",
    "vertex": "turning",
    "asymptotes": "asym",
    "asymptote": "asym",
    "intersections": "cross",
    "intersection": "cross",
    "all": "all",
}
RELATION = r"(<=|>=|<|>|≤|≥)"


def show_set(opts, report, where):
    text = (opts.get("show") or "").lower()
    found = set()
    for part in re.split(r"\s*[,;\u060c\u061b]\s*|\s+and\s+", text):
        part = part.strip()
        if not part or part in {"none", "no", "nothing"}:
            continue
        word = SHOW_WORDS.get(part) or SHOW_WORDS.get(part.rstrip("s"))
        if word is None:
            report.error(where, f"cannot show '{part}' (use roots, intercepts, turning points, asymptotes, intersections or all)")
            continue
        if word == "all":
            found |= {"roots", "yint", "turning", "asym", "cross"}
        elif word == "intercepts":
            found |= {"roots", "yint"}
        else:
            found.add(word)
    return found


def condition(text):
    t = normal_text(text).replace("≤", "<=").replace("≥", ">=").strip()
    parts = re.split(RELATION, t)
    if len(parts) == 3:
        left, op, right = (p.strip() for p in parts)
        if left == "x":
            bound = constant(right)
            if bound is None:
                return None
            return (-math.inf, False, bound, op == "<=") if op.startswith("<") else (bound, op == ">=", math.inf, False)
        if right == "x":
            bound = constant(left)
            if bound is None:
                return None
            return (bound, op == "<=", math.inf, False) if op.startswith("<") else (-math.inf, False, bound, op == ">=")
        return None
    if len(parts) == 5 and parts[2].strip() == "x":
        low, high = constant(parts[0]), constant(parts[4])
        if low is None or high is None or not parts[1].startswith("<") or not parts[3].startswith("<"):
            return None
        return low, parts[1] == "<=", high, parts[3] == "<="
    return None


def restrict(fn, cond):
    if cond is None:
        return fn
    low, low_in, high, high_in = cond

    def inner(x):
        if x < low or x > high or (x == low and not low_in) or (x == high and not high_in):
            return None
        return fn(x)

    return inner


CURVE = re.compile(r"^(?:(?P<name>[a-z])\s*\(\s*x\s*\)|y)\s*=\s*(?P<expr>.+?)(?:\s+for\s+(?P<cond>[^:]+?))?(?:\s*:\s*(?P<label>.*))?$", re.I)
VERTICAL = re.compile(r"^x\s*=\s*(?P<expr>[^:]+?)(?:\s*:\s*(?P<label>.*))?$", re.I)
POINT = re.compile(r"^(?:point\s+)?(?:(?P<name>[A-Za-z]\w*)\s*)?\((?P<body>.+)\)\s*(?::\s*(?P<label>.*))?$", re.I)
AREA = re.compile(r"^(?:shade|area|integral)\s+(?:(?:under|of)\s+)?(?:between\s+)?(?P<a>.+?)(?:\s+and\s+(?P<b>.+?))?(?:\s+from\s+(?P<lo>.+?)\s+to\s+(?P<hi>[^:]+?))?(?:\s*:\s*(?P<label>.*))?$", re.I)
TANGENT = re.compile(r"^(?P<kind>tangent|normal)\s+(?:to\s+)?(?P<target>.+?)\s+at\s+(?:x\s*=\s*)?(?P<at>[^:]+?)(?:\s*:\s*(?P<label>.*))?$", re.I)


def split_top(text, mark=","):
    parts, depth, current = [], 0, ""
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == mark and depth == 0:
            parts.append(current.strip())
            current = ""
        else:
            current += ch
    parts.append(current.strip())
    return parts


class Graph:
    def __init__(self, compiler, opts, rows, line, degrees=False):
        self.compiler, self.opts, self.rows, self.line = compiler, opts, rows, line
        self.report = compiler.report
        self.users, self.curves, self.verticals, self.points, self.areas, self.tangents = {}, [], [], [], [], []
        self.degrees = degrees

    def formula(self, text, ln):
        try:
            return Formula(text, ("x",), self.users, self.degrees)
        except MathError as error:
            self.report.error(ln.where, f"{error} (write things like 'y = x^2 - 3' or 'y = 2sin(x)')")
            return None

    def target(self, text, ln):
        text = text.strip()
        name = re.sub(r"\s*\(\s*x\s*\)$", "", text)
        if name in self.users:
            return self.users[name], name
        text = re.sub(r"^(?:y|[a-z]\s*\(\s*x\s*\))\s*=\s*", "", text)
        fn = self.formula(text, ln)
        return fn, text

    def read(self):
        for ln in self.rows:
            text = ln.text.strip()
            match = CURVE.match(text)
            if match and not re.match(r"^(?:area|shade|integral|tangent|normal|point)\b", text, re.I):
                cond = None
                if match.group("cond"):
                    cond = condition(match.group("cond"))
                    if cond is None:
                        self.report.error(ln.where, f"cannot read 'for {match.group('cond')}' (write 'for x < 2' or 'for 0 <= x < 3')")
                        continue
                fn = self.formula(match.group("expr"), ln)
                if fn is None:
                    continue
                name = match.group("name")
                if name and not cond:
                    self.users[name] = fn
                head = f"{name}(x)" if name else "y"
                self.curves.append({"fn": fn, "cond": cond, "label": match.group("label"), "text": f"{head} = {match.group('expr').strip()}", "name": name, "line": ln})
                continue
            match = VERTICAL.match(text)
            if match:
                value = constant(match.group("expr"))
                if value is None:
                    self.report.error(ln.where, f"cannot read 'x = {match.group('expr')}' (use a number)")
                    continue
                self.verticals.append((value, match.group("label"), ln))
                continue
            match = TANGENT.match(text)
            if match:
                self.tangents.append((match, ln))
                continue
            match = AREA.match(text)
            if match:
                self.areas.append((match, ln))
                continue
            match = POINT.match(text)
            if match:
                parts = split_top(match.group("body"))
                x, y = (constant(parts[0]), constant(parts[1])) if len(parts) == 2 else (None, None)
                if x is None or y is None:
                    self.report.error(ln.where, f"cannot read the point '{text[:40]}'")
                    continue
                self.points.append((x, y, match.group("name") or "", match.group("label"), ln))
                continue
            self.report.error(
                ln.where,
                f"cannot read '{text[:40]}' (write 'y = x^2', 'f(x) = 2x + 1', 'area under f from 0 to 2', 'tangent to f at 1' or 'A (2, 3)')",
            )

    def spans(self):
        xr = span_of(self.opts.get("x")) or span_of(self.opts.get("range"))
        if self.opts.get("x") and not xr:
            self.report.error(self.line.where, "'x' needs two numbers such as '-5 to 5'")
        if not xr:
            finite = [v for c in self.curves if c["cond"] for v in (c["cond"][0], c["cond"][2]) if abs(v) != math.inf]
            finite += [p[0] for p in self.points] + [v[0] for v in self.verticals]
            if finite:
                low, high = min(finite + [0]), max(finite + [0])
                pad = max(1.0, (high - low) * 0.15)
                xr = (math.floor(low - pad), math.ceil(high + pad))
            else:
                xr = (-5.0, 5.0)
        yr = span_of(self.opts.get("y")) or span_of(self.opts.get("range"))
        if self.opts.get("y") and not yr:
            self.report.error(self.line.where, "'y' needs two numbers such as '-3 to 8'")
        if not yr:
            yr = self.auto_y(xr)
        return xr, yr

    def auto_y(self, xr):
        values, marks = [p[1] for p in self.points], [p[1] for p in self.points]
        for curve in self.curves:
            fn = restrict(curve["fn"], curve["cond"])
            low, high = clamp(curve["cond"], xr)
            for i in range(241):
                y = fn(low + (high - low) * i / 240)
                if y is not None:
                    values.append(y)
            if low <= 0 <= high and fn(0) is not None:
                marks.append(fn(0))
            rough = [fn(low + (high - low) * i / 240) for i in range(241)]
            rough = [v for v in rough if v is not None]
            if rough:
                _, turning, _ = features(fn, low, high, max(rough) - min(rough) or 1.0, 600)
                marks += [y for _, y, _ in turning]
        if not values:
            return -5.0, 5.0
        values.sort()
        cut = int(len(values) * 0.04) if len(values) > 60 else 0
        low, high = values[cut], values[len(values) - 1 - cut]
        if len(set(round(m, 9) for m in marks + [0.0])) >= 3:
            inner_low, inner_high = min(marks + [0.0]), max(marks + [0.0])
            reach = (inner_high - inner_low) * 0.6
            low, high = max(low, inner_low - reach), min(high, inner_high + reach)
        low, high = min(low, 0.0), max(high, 0.0)
        if high - low < 1e-9:
            low, high = low - 1, high + 1
        pad = (high - low) * 0.1
        step = pick_step(low - pad, high + pad, 8)
        return math.floor((low - pad) / step) * step, math.ceil((high + pad) / step) * step


def golden(fn, a, b, sign):
    ratio = (math.sqrt(5) - 1) / 2
    c, d = b - ratio * (b - a), a + ratio * (b - a)
    fc, fd = fn(c), fn(d)
    for _ in range(90):
        if fc is None or fd is None:
            return None
        if sign * fc > sign * fd:
            b, d, fd = d, c, fc
            c = b - ratio * (b - a)
            fc = fn(c)
        else:
            a, c, fc = c, d, fd
            d = a + ratio * (b - a)
            fd = fn(d)
    return (a + b) / 2


def diverges(fn, at, side, scale):
    values = [fn(at + side * d * scale) for d in (1e-3, 1e-6, 1e-9)]
    if values[0] is None:
        return False
    if values[1] is None or values[2] is None:
        return True
    a, b, c = (abs(v) for v in values)
    return c > b > a and abs(values[2] - values[1]) > 0.5 * abs(values[1] - values[0]) > 1e-6


def edge(fn, a, b, defined_left):
    for _ in range(80):
        mid = (a + b) / 2
        if (fn(mid) is not None) == defined_left:
            a = mid
        else:
            b = mid
    return (a + b) / 2


def narrow_jump(fn, a, b):
    for _ in range(80):
        mid = (a + b) / 2
        fa, fm, fb = fn(a), fn(mid), fn(b)
        if fm is None:
            return mid
        if fa is None or fb is None:
            return mid
        if abs(fm - fa) >= abs(fb - fm):
            b = mid
        else:
            a = mid
    return (a + b) / 2


def nice_x(value, scale):
    snapped = snap(value, scale)
    for den in (1, 2, 3, 4, 6, 12):
        guess = round(value / math.pi * den) / den * math.pi
        if guess and abs(guess - value) < 1e-8 * max(1.0, scale):
            return guess
    return round(snapped, 9)


def features(fn, low, high, span, count=1400):
    xs = [low + (high - low) * i / count for i in range(count + 1)]
    ys = [fn(x) for x in xs]
    scale = max(1.0, abs(low), abs(high))
    roots, turning, poles = [], [], []
    for i in range(count):
        a, b, ya, yb = xs[i], xs[i + 1], ys[i], ys[i + 1]
        if (ya is None) != (yb is None):
            spot = edge(fn, a, b, ya is not None)
            if diverges(fn, spot, -1 if ya is not None else 1, scale):
                poles.append(spot)
            continue
        if ya is None:
            continue
        if ya == 0:
            roots.append(a)
        elif ya * yb < 0 and abs(ya) < 2 * span and abs(yb) < 2 * span:
            spot = bisect(fn, a, b, ya)
            if spot is not None and abs(fn(spot) or 0) < 1e-6 * span:
                roots.append(spot)
        if abs(yb - ya) > 0.5 * span:
            spot = narrow_jump(fn, a, b)
            if diverges(fn, spot, -1, scale) or diverges(fn, spot, 1, scale):
                poles.append(spot)
    if ys[-1] == 0:
        roots.append(xs[-1])
    for i in range(1, count):
        ya, yb, yc = ys[i - 1], ys[i], ys[i + 1]
        if None in (ya, yb, yc):
            continue
        if (yb - ya) * (yc - yb) < 0:
            sign = 1 if yb > ya else -1
            spot = golden(fn, xs[i - 1], xs[i + 1], sign)
            if spot is None:
                continue
            value = fn(spot)
            if value is None or abs(value) > 4 * span:
                continue
            if any(abs(spot - p) < (high - low) * 0.004 for p in poles):
                continue
            turning.append((spot, value, "max" if sign > 0 else "min"))
            if abs(value) < 1e-9 * max(1.0, span):
                roots.append(spot)
    return dedupe(roots, high - low), turning, dedupe(poles, high - low)


def dedupe(values, width):
    out = []
    for value in sorted(values):
        if not out or abs(value - out[-1]) > 1e-6 * max(1.0, width):
            out.append(value)
    return out


def horizontal(fn, low, high):
    found = []
    probe = [fn(low + (high - low) * i / 50) for i in range(51)]
    probe = [v for v in probe if v is not None]
    if probe and max(probe) - min(probe) < 1e-9:
        return found
    for sign in (1, -1):
        a, b = fn(sign * 1e6), fn(sign * 1e9)
        if a is None or b is None:
            continue
        if abs(a - b) < 1e-4 * max(1.0, abs(b)):
            value = snap(round(b, 6))
            if value not in found:
                found.append(value)
    return found


def coordinate(value, places):
    return num(value, places)


def equation_line(m, c, places):
    m, c = snap(round(m, 9)), snap(round(c, 9))
    if abs(m) < 1e-12:
        return f"y = {num(c, places)}"
    head = "" if abs(m - 1) < 1e-12 else "-" if abs(m + 1) < 1e-12 else num(m, places).replace("−", "-")
    tail = "" if abs(c) < 1e-12 else f" {'-' if c < 0 else '+'} {num(abs(c), places)}"
    return f"y = {head}x{tail}"


def plot_box(opts, xr, yr, equal):
    if equal:
        scale = min(400 / (xr[1] - xr[0]), 320 / (yr[1] - yr[0]))
        return scale * (xr[1] - xr[0]), scale * (yr[1] - yr[0])
    height = opts.number("height", 270)
    return 400, max(140, min(height, 420))


def frame_for(compiler, opts, xr, yr, equal=False, top_room=0, bottom_room=0):
    width, height = plot_box(opts, xr, yr, equal)
    total = max(width + 86, 320)
    left = (total - width) / 2 + 4
    canvas = new_canvas(compiler, total, height + 52 + top_room + bottom_room)
    frame = Frame(canvas, (left, 24 + top_room, left + width, 24 + top_room + height), xr, yr)
    return canvas, frame


def step_option(opts, name, report, where):
    text = opts.get(name)
    if not text:
        return None
    value = constant(text)
    if value is None or value <= 0:
        report.error(where, f"'{name}' must be a positive number such as 1, 0.5 or pi/2")
        return None
    return value


def names_for(step):
    if step and abs(step / math.pi - round(step / math.pi * 12) / 12) < 1e-9 and step >= math.pi / 12:
        return pi_label
    return None


def label_curve(canvas, frame, labels, fn, low, high, text, color):
    if not text:
        return
    width, height = mwidth(text, 10.5) + 4, 13
    left, top, right, bottom = frame.box
    for share in (0.86, 0.72, 0.94, 0.58, 0.3, 0.45, 0.15):
        x = low + (high - low) * share
        y = fn(x)
        if y is None or not frame.y0 < y < frame.y1:
            continue
        px, py = frame.px(x), frame.py(y)
        if py < top + 8 or py > bottom - 8:
            continue
        rect = labels.place(px, py, width, height, 6, ["nw", "se", "ne", "sw", "n", "s"])
        if rect:
            mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10.5, "start", color, halo=True)
            return


def point_label(canvas, labels, px, py, name, x, y, places, coords=True, order=None):
    if coords:
        a, b = coordinate(x, places), coordinate(y, places)
        width = pair_width(a, b, 9.5) + (mwidth(name, 10.5) + 3 if name else 0)
        rect = labels.place(px, py, width, 12, 6, order)
        if not rect:
            return
        left = rect[0]
        if name:
            left += mtext(canvas, left, (rect[1] + rect[3]) / 2, name, 10.5, "start", halo=True) + 3
        pair_text(canvas, left, (rect[1] + rect[3]) / 2, a, b, 9.5, INK, "start", halo=True)
    elif name:
        width = mwidth(name, 10.5) + 2
        rect = labels.place(px, py, width, 12, 6, order)
        if rect:
            mtext(canvas, rect[0], (rect[1] + rect[3]) / 2, name, 10.5, "start", halo=True)


def draw_graph(compiler, body, line, piecewise=False):
    opts, rows = begin(compiler, body, line, GRAPH_KEYS)
    report = compiler.report
    degrees = (opts.get("angles") or "radians").lower().startswith("deg")
    graph = Graph(compiler, opts, rows, line, degrees)
    graph.read()
    if not (graph.curves or graph.points or graph.verticals):
        report.error(line.where, "graph needs a curve such as 'y = x^2 - 3'")
        return
    show = show_set(opts, report, line.where)
    places = int(opts.number("places", 2))
    xr, yr = graph.spans()
    span = yr[1] - yr[0]
    equal = opts.flag("equal", False)
    canvas, frame = frame_for(compiler, opts, xr, yr, equal)
    xstep = step_option(opts, "xstep", report, line.where)
    ystep = step_option(opts, "ystep", report, line.where)
    frame.axes(
        (opts.get("xlabel") or "x").strip(),
        (opts.get("ylabel") or "y").strip(),
        opts.flag("grid", True),
        xstep,
        ystep,
        names_for(xstep),
        names_for(ystep),
    )
    clip = frame.clip()
    labels = frame.labels
    show_labels = opts.flag("labels", not piecewise)
    for match, ln in graph.areas:
        shade_area(graph, canvas, frame, labels, match, ln, clip, places)
    found_poles = []
    if "asym" in show:
        for curve in graph.curves:
            fn = restrict(curve["fn"], curve["cond"])
            low, high = clamp(curve["cond"], xr)
            _, _, poles = features(fn, low, high, span)
            found_poles += [(pole, curve) for pole in poles]
            if not curve["cond"]:
                for value in horizontal(curve["fn"], xr[0], xr[1]):
                    if yr[0] < value < yr[1]:
                        canvas.line(frame.box[0], frame.py(value), frame.box[2], frame.py(value), SOFT, 1, "5 4")
                        text = f"y = {num(value, places)}"
                        rect = labels.place(frame.box[2] - 4, frame.py(value), mwidth(text, 10) + 4, 12, 4, ["nw", "sw"])
                        if rect:
                            mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", SOFT, halo=True)
        for pole, curve in found_poles:
            x = nice_x(pole, max(abs(xr[0]), abs(xr[1])))
            canvas.line(frame.px(x), frame.box[1], frame.px(x), frame.box[3], SOFT, 1, "5 4")
            text = f"x = {pi_label(x) if names_for(xstep) else num(x, places)}"
            rect = labels.place(frame.px(x) + 4, frame.box[1] + 4, mwidth(text, 10) + 4, 12, 0, ["se", "sw"])
            if rect:
                mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", SOFT, halo=True)
    for index, (value, label, ln) in enumerate(graph.verticals):
        color, dash, width = style_of(canvas, len(graph.curves) + index)
        if xr[0] <= value <= xr[1]:
            canvas.line(frame.px(value), frame.box[1], frame.px(value), frame.box[3], color, width, dash)
            if show_labels:
                text = label or f"x = {num(value, places)}"
                rect = labels.place(frame.px(value), frame.box[1] + 6, mwidth(text, 10.5) + 4, 13, 5, ["se", "sw"])
                if rect:
                    mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10.5, "start", color, halo=True)
    styles = {}
    for curve in graph.curves:
        key = curve["name"] or id(curve)
        if piecewise:
            key = "piece"
        if key not in styles:
            styles[key] = style_of(canvas, len(styles))
        color, dash, width = styles[key]
        fn = restrict(curve["fn"], curve["cond"])
        low, high = clamp(curve["cond"], xr)
        draw_curve(canvas, frame, fn, low, high, color, width, dash, clip)
        curve["style"] = (color, dash, width)
    for curve in graph.curves:
        if curve["cond"]:
            ends(canvas, frame, curve)
    for match, ln in graph.tangents:
        draw_tangent(graph, canvas, frame, labels, match, ln, clip, places)
    marks = []
    for curve in graph.curves:
        fn = restrict(curve["fn"], curve["cond"])
        low, high = clamp(curve["cond"], xr)
        if show & {"roots", "turning"}:
            roots, turning, _ = features(fn, low, high, span)
            if "roots" in show:
                marks += [(root, 0.0, "") for root in roots]
            if "turning" in show:
                marks += [(x, y, "") for x, y, _ in turning]
        if "yint" in show and low <= 0 <= high and fn(0) is not None:
            marks.append((0.0, fn(0), ""))
    if "cross" in show:
        plain = [c for c in graph.curves if not c["cond"]]
        for i in range(len(plain)):
            for j in range(i + 1, len(plain)):
                f, g = plain[i]["fn"], plain[j]["fn"]
                diff = lambda x, f=f, g=g: None if f(x) is None or g(x) is None else f(x) - g(x)
                roots, _, _ = features(diff, xr[0], xr[1], span)
                marks += [(x, f(x), "") for x in roots if f(x) is not None]
    for x, y, name, label, ln in graph.points:
        marks.append((x, y, label if label is not None else name, True))
    seen = []
    for mark in marks:
        x, y = mark[0], mark[1]
        if not (xr[0] <= x <= xr[1] and yr[0] <= y <= yr[1]):
            continue
        if any(abs(frame.px(x) - frame.px(a)) < 2 and abs(frame.py(y) - frame.py(b)) < 2 for a, b in seen):
            continue
        seen.append((x, y))
        labels.block_point(frame.px(x), frame.py(y), 3)
    for mark in marks:
        x, y = mark[0], mark[1]
        if (x, y) not in seen:
            continue
        seen.remove((x, y))
        px, py = frame.px(x), frame.py(y)
        canvas.circle(px, py, 2.9, INK, WHITE, 0.9)
        user = len(mark) > 3
        point_label(canvas, labels, px, py, mark[2], x, y, places, coords=not user or not mark[2])
    if show_labels:
        for curve in graph.curves:
            if curve["cond"] and not curve["label"]:
                continue
            fn = restrict(curve["fn"], curve["cond"])
            low, high = clamp(curve["cond"], xr)
            label_curve(canvas, frame, labels, fn, low, high, curve["label"] or curve["text"], curve["style"][0] if curve["style"][0] != SOFT else INK)
    frame.finish()
    finish(compiler, opts, line, canvas, GRAPH_KEYS)


def clamp(cond, xr):
    if not cond:
        return xr
    return max(cond[0], xr[0]), min(cond[2], xr[1])


def ends(canvas, frame, curve):
    low, low_in, high, high_in = curve["cond"]
    color = curve["style"][0]
    for value, closed, side in ((low, low_in, 1), (high, high_in, -1)):
        if abs(value) == math.inf or not frame.x0 <= value <= frame.x1:
            continue
        y = curve["fn"](value)
        if y is None:
            y = curve["fn"](value + side * 1e-9)
        if y is None or not frame.y0 <= y <= frame.y1:
            continue
        canvas.circle(frame.px(value), frame.py(y), 3.3, color if closed else WHITE, color, 1.4)


def shade_area(graph, canvas, frame, labels, match, ln, clip, places):
    report = graph.report
    first, a_text = graph.target(match.group("a"), ln)
    if first is None:
        return
    second = None
    if match.group("b"):
        second, _ = graph.target(match.group("b"), ln)
        if second is None:
            return
    if match.group("lo"):
        low, high = constant(match.group("lo")), constant(match.group("hi"))
        if low is None or high is None or low >= high:
            report.error(ln.where, "an area needs bounds like 'from 0 to 2'")
            return
    elif second is not None:
        diff = lambda x: None if first(x) is None or second(x) is None else first(x) - second(x)
        roots, _, _ = features(diff, frame.x0, frame.x1, frame.y1 - frame.y0)
        if len(roots) < 2:
            report.error(ln.where, "these curves do not cross twice in view; add 'from a to b'")
            return
        low, high = roots[0], roots[-1]
    else:
        report.error(ln.where, "an area needs bounds like 'area under f from 0 to 2'")
        return
    base = second or (lambda x: 0.0)
    count = 400
    top, bottom = [], []
    for i in range(count + 1):
        x = low + (high - low) * i / count
        y1, y2 = first(x), base(x)
        if y1 is None or y2 is None:
            report.error(ln.where, f"the curve is not defined everywhere from {num(low)} to {num(high)}")
            return
        top.append((frame.px(x), frame.py(max(min(y1, frame.y1 + 1e3), frame.y0 - 1e3))))
        bottom.append((frame.px(x), frame.py(max(min(y2, frame.y1 + 1e3), frame.y0 - 1e3))))
    data = polyline(top + bottom[::-1]) + " Z"
    canvas.path(data, canvas.accent, "none", 0, opacity=0.24, extra=clip)
    for x in (low, high):
        y1, y2 = first(x), base(x)
        canvas.line(frame.px(x), frame.py(max(min(y1, frame.y1), frame.y0)), frame.px(x), frame.py(max(min(y2, frame.y1), frame.y0)), canvas.accent, 1)
    value = simpson(lambda x: abs(first(x) - base(x)), low, high, 4000)
    label = match.group("label")
    text = label if label is not None else f"Area = {num(value, places)}"
    if not text:
        return
    mid = (low + high) / 2
    y = (first(mid) + base(mid)) / 2
    y = max(min(y, frame.y1), frame.y0)
    width = mwidth(text, 10.5) + 6
    rect = labels.place(frame.px(mid), frame.py(y), width, 13, 0, ["e", "w", "n", "s"])
    spot = ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2) if rect else (frame.px(mid), frame.py(y))
    mtext(canvas, spot[0], spot[1], text, 10.5, "middle", INK, "bold", halo=True)


def draw_tangent(graph, canvas, frame, labels, match, ln, clip, places):
    fn, _ = graph.target(match.group("target"), ln)
    if fn is None:
        return
    at = constant(match.group("at"))
    if at is None:
        graph.report.error(ln.where, f"cannot read the point 'at {match.group('at')}'")
        return
    y0, m = fn(at), slope(fn, at)
    if y0 is None or m is None:
        graph.report.error(ln.where, f"the curve has no tangent at x = {num(at)}")
        return
    m = snap(round(m, 7))
    normal = match.group("kind").lower() == "normal"
    if normal:
        if abs(m) < 1e-12:
            canvas.line(frame.px(at), frame.box[1], frame.px(at), frame.box[3], SOFT, 1.2)
            text = f"x = {num(at, places)}"
        else:
            m = -1 / m
    if not (normal and abs(slope(fn, at) or 0) < 1e-12):
        c = y0 - m * at
        xs = (frame.x0, frame.x1)
        points = [(frame.px(x), frame.py(m * x + c)) for x in xs]
        canvas.path(polyline(points), "none", SOFT, 1.2, extra=clip)
        text = equation_line(m, c, places)
    canvas.circle(frame.px(at), frame.py(y0), 2.9, INK, WHITE, 0.9)
    labels.block_point(frame.px(at), frame.py(y0), 3)
    label = match.group("label")
    text = label if label is not None else text
    if not text:
        return
    width = mwidth(text, 10) + 4
    for share in (0.88, 0.12, 0.75, 0.25):
        x = frame.x0 + (frame.x1 - frame.x0) * share
        y = m * x + (y0 - m * at)
        if not frame.y0 < y < frame.y1:
            continue
        rect = labels.place(frame.px(x), frame.py(y), width, 12, 5, ["nw", "se", "ne", "sw"])
        if rect:
            mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", SOFT, halo=True)
            return
