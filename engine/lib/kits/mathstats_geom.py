import ast
import cmath
import math
import re

from . import FIGURE_KEYS
from .mathstats_draw import (
    SOFT,
    Frame,
    Labels,
    mtext,
    mwidth,
    new_canvas,
    pick_step,
    polyline,
    span_of,
)
from .mathstats_expr import ALLOWED, MathError, Parser, constant, lex, normal_text, num
from .mathstats_plot import split_top
from .mathstats_draw import finish
from .svgtools import INK, WHITE, begin, fmt, mix

GEO_KEYS = FIGURE_KEYS | {"labels", "scale"}
PT = re.compile(r"^(?:point\s+)?(?P<name>[A-Z][A-Za-z0-9']*)\s*\((?P<body>.+)\)\s*$")


def unit(dx, dy):
    length = math.hypot(dx, dy) or 1.0
    return dx / length, dy / length


def foot(p, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    t = ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1)
    return ax + t * dx, ay + t * dy


def circumcentre(a, b, c):
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-12:
        return None
    ux = ((a[0] ** 2 + a[1] ** 2) * (b[1] - c[1]) + (b[0] ** 2 + b[1] ** 2) * (c[1] - a[1]) + (c[0] ** 2 + c[1] ** 2) * (a[1] - b[1])) / d
    uy = ((a[0] ** 2 + a[1] ** 2) * (c[0] - b[0]) + (b[0] ** 2 + b[1] ** 2) * (a[0] - c[0]) + (c[0] ** 2 + c[1] ** 2) * (b[0] - a[0])) / d
    return ux, uy


def names_in(text):
    return re.findall(r"[A-Z][a-z0-9']*", text)


class Scene:
    def __init__(self, report):
        self.report = report
        self.points, self.circles, self.items = {}, {}, []
        self.on_circle = {}

    def need(self, names, ln):
        missing = [n for n in names if n not in self.points]
        if missing:
            known = ", ".join(self.points) or "none yet"
            self.report.error(ln.where, f"point '{missing[0]}' is not defined yet (known: {known})")
            return False
        return True

    def read(self, ln):
        text = normal_text(ln.text.strip())
        match = PT.match(text)
        if match:
            parts = split_top(match.group("body"))
            values = [constant(p) for p in parts] if len(parts) == 2 else [None]
            if None in values:
                self.report.error(ln.where, f"cannot read the point '{text[:40]}'")
                return
            self.points[match.group("name")] = tuple(values)
            return
        match = re.match(r"^(?P<name>[A-Z]\w*'?)\s+on\s+circle\s+(?P<c>[A-Z]\w*)\s+at\s+(?P<a>-?[\d.]+)\s*°?$", text, re.I)
        if match:
            centre = match.group("c")
            if centre not in self.circles:
                self.report.error(ln.where, f"there is no circle with centre {centre}")
                return
            r = self.circles[centre]
            angle = math.radians(float(match.group("a")))
            cx, cy = self.points[centre]
            self.points[match.group("name")] = (cx + r * math.cos(angle), cy + r * math.sin(angle))
            self.on_circle[match.group("name")] = centre
            return
        match = re.match(r"^midpoint\s+(?P<name>[A-Z]\w*)\s+of\s+(?P<a>[A-Z]\w*)\s*(?:and)?\s*(?P<b>[A-Z]\w*)$", text, re.I)
        if match:
            a, b = match.group("a"), match.group("b")
            if self.need([a, b], ln):
                pa, pb = self.points[a], self.points[b]
                self.points[match.group("name")] = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
            return
        match = re.match(r"^foot\s+(?P<name>[A-Z]\w*)\s+(?:of|from)\s+(?P<p>[A-Z]\w*)\s+(?:on|to)\s+(?P<a>[A-Z]\w*)\s*(?P<b>[A-Z]\w*)$", text, re.I)
        if match:
            p, a, b = match.group("p"), match.group("a"), match.group("b")
            if self.need([p, a, b], ln):
                self.points[match.group("name")] = foot(self.points[p], self.points[a], self.points[b])
                self.items.append(("segment", [p, match.group("name")], True, ln))
                self.items.append(("right", [p, match.group("name"), a], ln))
            return
        match = re.match(r"^regular\s+(?P<n>\d+)\s+(?P<names>(?:[A-Z]\w*\s*)+)$", text, re.I)
        if match:
            n, names = int(match.group("n")), match.group("names").split()
            if len(names) != n or not 3 <= n <= 12:
                self.report.error(ln.where, f"a regular {n}-gon needs {n} vertex names")
                return
            for k, name in enumerate(names):
                angle = -math.pi / 2 - math.pi / n + 2 * math.pi * k / n
                self.points[name] = (3 * math.cos(angle), 3 * math.sin(angle))
            self.items.append(("polygon", names, False, ln))
            return
        match = re.match(r"^circle\s+(?P<c>[A-Z]\w*)\s+(?:radius\s+)?(?P<r>[\d.]+)$", text, re.I)
        if match:
            c = match.group("c")
            if self.need([c], ln):
                self.circles[c] = float(match.group("r"))
                self.items.append(("circle", c, ln))
            return
        match = re.match(r"^circle\s+(?P<c>[A-Z]\w*)\s+through\s+(?P<p>[A-Z]\w*)$", text, re.I)
        if match:
            c, p = match.group("c"), match.group("p")
            if self.need([c, p], ln):
                self.circles[c] = math.dist(self.points[c], self.points[p])
                self.items.append(("circle", c, ln))
            return
        match = re.match(r"^circle\s+through\s+(?P<a>[A-Z]\w*)\s*,?\s*(?P<b>[A-Z]\w*)\s*,?\s*(?P<c>[A-Z]\w*)(?:\s+centre\s+(?P<o>[A-Z]\w*))?$", text, re.I)
        if match:
            names = [match.group("a"), match.group("b"), match.group("c")]
            if self.need(names, ln):
                centre = circumcentre(*(self.points[n] for n in names))
                if centre is None:
                    self.report.error(ln.where, "these three points are on one line")
                    return
                name = match.group("o") or f"_c{len(self.circles)}"
                self.points[name] = centre
                self.circles[name] = math.dist(centre, self.points[names[0]])
                self.items.append(("circle", name, ln))
            return
        match = re.match(r"^tangent\s+at\s+(?P<p>[A-Z]\w*)$", text, re.I)
        if match:
            p = match.group("p")
            if p not in self.on_circle:
                self.report.error(ln.where, f"'{p}' must be placed with '{p} on circle O at 40°' first")
                return
            self.items.append(("tangent", p, ln))
            return
        match = re.match(r"^(?P<kind>triangle|polygon|quadrilateral|shape|shade)\s+(?P<names>.+)$", text, re.I)
        if match:
            names = names_in(match.group("names"))
            if len(names) < 3:
                self.report.error(ln.where, "a polygon needs three or more points")
                return
            if self.need(names, ln):
                self.items.append(("polygon", names, match.group("kind").lower() == "shade", ln))
            return
        match = re.match(r"^(?P<kind>segment|line|ray|dashed)\s+(?P<a>[A-Z]\w*)\s*(?:-|to)?\s*(?P<b>[A-Z]\w*)$", text, re.I)
        if match:
            a, b = match.group("a"), match.group("b")
            if self.need([a, b], ln):
                kind = match.group("kind").lower()
                self.items.append(("segment" if kind in {"segment", "dashed"} else kind, [a, b], kind == "dashed", ln))
            return
        match = re.match(r"^(?P<a>[A-Z]\w*)\s*(?:-|to)\s*(?P<b>[A-Z]\w*)$", text)
        if match:
            if self.need([match.group("a"), match.group("b")], ln):
                self.items.append(("segment", [match.group("a"), match.group("b")], False, ln))
            return
        match = re.match(r"^(?P<right>right\s+)?angle\s+(?P<names>[A-Z][\w\s]*?)(?:\s*[:=]\s*(?P<label>.*))?$", text, re.I)
        if match:
            names = names_in(match.group("names"))
            if len(names) != 3:
                self.report.error(ln.where, "write an angle with three points, like 'angle A B C: 40°'")
                return
            if self.need(names, ln):
                if match.group("right"):
                    self.items.append(("right", names, ln))
                else:
                    self.items.append(("angle", names, match.group("label"), ln))
            return
        match = re.match(r"^(?P<kind>equal|parallel)\s+(?P<pairs>.+)$", text, re.I)
        if match:
            pairs = re.findall(r"([A-Z]\w*?)\s*([A-Z]\w*)(?=\s|,|$)", match.group("pairs").replace(",", " "))
            pairs = [list(p) for p in pairs]
            if len(pairs) < 2:
                self.report.error(ln.where, f"'{match.group('kind')}' needs two or more sides, like 'equal AB AC'")
                return
            if self.need([n for p in pairs for n in p], ln):
                self.items.append((match.group("kind").lower(), pairs, ln))
            return
        match = re.match(r"^label\s+(?P<a>[A-Z]\w*?)\s*(?P<b>[A-Z]\w*)\s*[:=]?\s*(?P<text>.+)$", text, re.I)
        if match:
            if self.need([match.group("a"), match.group("b")], ln):
                self.items.append(("label", [match.group("a"), match.group("b")], match.group("text").strip(), ln))
            return
        self.report.error(
            ln.where,
            f"cannot read '{text[:40]}' (write 'A (0, 0)', 'triangle A B C', 'circle O 3', 'angle A B C: 40°', 'equal AB AC' or 'parallel AB DC')",
        )


def draw_geometry(compiler, body, line):
    opts, rows = begin(compiler, body, line, GEO_KEYS)
    scene = Scene(compiler.report)
    for ln in rows:
        scene.read(ln)
    if not scene.points:
        compiler.report.error(line.where, "geometry needs points such as 'A (0, 0)'")
        return
    xs = [p[0] for n, p in scene.points.items() if not n.startswith("_")]
    ys = [p[1] for n, p in scene.points.items() if not n.startswith("_")]
    for c, r in scene.circles.items():
        cx, cy = scene.points[c]
        xs += [cx - r, cx + r]
        ys += [cy - r, cy + r]
    for item in scene.items:
        if item[0] == "tangent":
            p = scene.points[item[1]]
            o = scene.points[scene.on_circle[item[1]]]
            r = scene.circles[scene.on_circle[item[1]]]
            ux, uy = unit(-(p[1] - o[1]), p[0] - o[0])
            xs += [p[0] + ux * r * 1.1, p[0] - ux * r * 1.1]
            ys += [p[1] + uy * r * 1.1, p[1] - uy * r * 1.1]
    scale = min(380 / max(max(xs) - min(xs), 1e-9), 280 / max(max(ys) - min(ys), 1e-9))
    width, height = (max(xs) - min(xs)) * scale + 90, (max(ys) - min(ys)) * scale + 70
    canvas = new_canvas(compiler, max(width, 260), height)
    ox = (canvas.width - (max(xs) - min(xs)) * scale) / 2 - min(xs) * scale
    oy = 35 + max(ys) * scale

    def at(name):
        x, y = scene.points[name]
        return ox + x * scale, oy - y * scale

    labels = Labels((0, 0, canvas.width, canvas.height))
    centre = (sum(at(n)[0] for n in scene.points) / len(scene.points), sum(at(n)[1] for n in scene.points) / len(scene.points))
    tint = mix(canvas.accent, 0.18)
    equal_groups, parallel_groups = 0, 0
    pending = []
    for name in scene.points:
        if not name.startswith("_"):
            labels.block_point(*at(name), 5)
    for item in scene.items:
        kind = item[0]
        if kind == "polygon":
            pts = [at(n) for n in item[1]]
            canvas.polygon(pts, tint if item[2] else "none", INK, 1.4)
            block_path(labels, pts + [pts[0]])
        elif kind == "circle":
            cx, cy = at(item[1])
            canvas.circle(cx, cy, scene.circles[item[1]] * scale, "none", INK, 1.4)
            if not item[1].startswith("_"):
                canvas.circle(cx, cy, 1.8, INK, INK, 0.5)
            block_path(labels, [(cx + scene.circles[item[1]] * scale * math.cos(k / 40 * math.tau), cy + scene.circles[item[1]] * scale * math.sin(k / 40 * math.tau)) for k in range(41)])
        elif kind in {"segment", "line", "ray"}:
            (x1, y1), (x2, y2) = at(item[1][0]), at(item[1][1])
            if kind in {"line", "ray"}:
                ux, uy = unit(x2 - x1, y2 - y1)
                reach = 2000
                x2, y2 = x1 + ux * reach, y1 + uy * reach
                if kind == "line":
                    x1, y1 = x1 - ux * reach, y1 - uy * reach
                canvas.add(f'<g clip-path="url(#{clip_box(canvas)})">')
                canvas.line(x1, y1, x2, y2, INK, 1.2, "6 4" if item[2] else None)
                canvas.add("</g>")
            else:
                canvas.line(x1, y1, x2, y2, INK, 1.4, "5 4" if item[2] else None)
                block_path(labels, [(x1 + (x2 - x1) * k / 20, y1 + (y2 - y1) * k / 20) for k in range(21)])
        elif kind == "tangent":
            p = item[1]
            px, py = at(p)
            o = at(scene.on_circle[p])
            ux, uy = unit(-(py - o[1]), px - o[0])
            r = scene.circles[scene.on_circle[p]] * scale
            canvas.line(px - ux * r * 1.1, py - uy * r * 1.1, px + ux * r * 1.1, py + uy * r * 1.1, INK, 1.2)
            block_path(labels, [(px + ux * r * k / 10, py + uy * r * k / 10) for k in range(-11, 12)])
        elif kind == "right":
            a, b, c = (at(n) for n in item[1])
            ua, uc = unit(a[0] - b[0], a[1] - b[1]), unit(c[0] - b[0], c[1] - b[1])
            s = 9
            p1 = (b[0] + ua[0] * s, b[1] + ua[1] * s)
            p2 = (p1[0] + uc[0] * s, p1[1] + uc[1] * s)
            p3 = (b[0] + uc[0] * s, b[1] + uc[1] * s)
            canvas.path(polyline([p1, p2, p3]), "none", INK, 1)
        elif kind == "angle":
            a, b, c = (at(n) for n in item[1])
            start = math.atan2(-(a[1] - b[1]), a[0] - b[0])
            stop = math.atan2(-(c[1] - b[1]), c[0] - b[0])
            delta = (stop - start + math.pi) % (2 * math.pi) - math.pi
            radius = 18
            canvas.arc(b[0], b[1], radius, start, start + delta, canvas.accent, 1.3)
            text = (item[2] or "").strip()
            if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
                text += "°"
            if text:
                mid = start + delta / 2
                gap = radius + (12 if abs(delta) > 0.7 else 20) + mwidth(text, 10.5) * 0.25
                lx, ly = b[0] + gap * math.cos(mid), b[1] - gap * math.sin(mid)
                mtext(canvas, lx, ly, text, 10.5, "middle", INK, halo=True)
                labels.block((lx - 10, ly - 6, lx + 10, ly + 6))
        elif kind == "equal":
            equal_groups += 1
            for a, b in item[1]:
                ticks(canvas, at(a), at(b), equal_groups)
        elif kind == "parallel":
            parallel_groups += 1
            for a, b in item[1]:
                arrows(canvas, at(a), at(b), parallel_groups)
        elif kind == "label":
            pending.append(item)
    for item in pending:
        (x1, y1), (x2, y2) = at(item[1][0]), at(item[1][1])
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        nx, ny = unit(-(y2 - y1), x2 - x1)
        if (mx + nx - centre[0]) ** 2 + (my + ny - centre[1]) ** 2 < (mx - centre[0]) ** 2 + (my - centre[1]) ** 2:
            nx, ny = -nx, -ny
        w = mwidth(item[2], 10.5) + 4
        for shift in (0, 0.22, -0.22, 0.38, -0.38):
            sx, sy = mx + (x2 - x1) * shift, my + (y2 - y1) * shift
            gap = 8 + abs(nx) * w / 2 + abs(ny) * 4
            lx, ly = sx + nx * gap, sy + ny * gap
            rect = (lx - w / 2, ly - 7, lx + w / 2, ly + 7)
            if labels.free(rect, False):
                labels.block(rect)
                mtext(canvas, lx, ly, item[2], 10.5, "middle", INK, halo=True)
                break
        else:
            mtext(canvas, mx + nx * 12, my + ny * 12, item[2], 10.5, "middle", INK, halo=True)
    if opts.flag("labels", True):
        for name in scene.points:
            if name.startswith("_"):
                continue
            x, y = at(name)
            canvas.circle(x, y, 1.6, INK, INK, 0.4)
            ux, uy = unit(x - centre[0], y - centre[1])
            if abs(x - centre[0]) < 1 and abs(y - centre[1]) < 1:
                ux, uy = 0.7, -0.7
            placed = False
            for turn in (0, 0.5, -0.5, 1.0, -1.0, 1.6, -1.6, 3.14):
                cx_, cy_ = ux * math.cos(turn) - uy * math.sin(turn), ux * math.sin(turn) + uy * math.cos(turn)
                lx, ly = x + cx_ * 12, y + cy_ * 12
                rect = (lx - 6, ly - 7, lx + 6 + 4 * (len(name) - 1), ly + 7)
                if labels.free(rect, False):
                    labels.block(rect)
                    mtext(canvas, lx, ly, name, 12, "middle", INK, plain=True)
                    placed = True
                    break
            if not placed:
                mtext(canvas, x + ux * 12, y + uy * 12, name, 12, "middle", INK, plain=True)
    finish(compiler, opts, line, canvas, GEO_KEYS)


def clip_box(canvas):
    from .svgtools import uid

    name = uid("gclip")
    canvas.add(f'<clipPath id="{name}"><rect x="6" y="6" width="{fmt(canvas.width - 12)}" height="{fmt(canvas.height - 12)}"/></clipPath>')
    return name


def block_path(labels, pts):
    for x, y in pts:
        labels.taken.append((x - 2.5, y - 2.5, x + 2.5, y + 2.5))


def ticks(canvas, a, b, count):
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    ux, uy = unit(b[0] - a[0], b[1] - a[1])
    nx, ny = -uy, ux
    for k in range(count):
        off = (k - (count - 1) / 2) * 3.6
        cx, cy = mx + ux * off, my + uy * off
        canvas.line(cx - nx * 5, cy - ny * 5, cx + nx * 5, cy + ny * 5, INK, 1.1)


def arrows(canvas, a, b, count):
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    ux, uy = unit(b[0] - a[0], b[1] - a[1])
    nx, ny = -uy, ux
    for k in range(count):
        off = (k - (count - 1) / 2) * 5 + 2
        tip = (mx + ux * off, my + uy * off)
        back = (tip[0] - ux * 6, tip[1] - uy * 6)
        canvas.path(polyline([(back[0] + nx * 4, back[1] + ny * 4), tip, (back[0] - nx * 4, back[1] - ny * 4)]), "none", INK, 1.1)


SOLID_KEYS = FIGURE_KEYS | {"type", "side", "length", "height", "radius", "base", "depth", "units", "show", "places"}
DEPTH = (math.cos(math.radians(35)) * 0.5, -math.sin(math.radians(35)) * 0.5)


def dims(opts, report, line, names):
    out = {}
    for name in names:
        text = opts.get(name)
        value = constant(text.split()[0]) if text else None
        if value is None or value <= 0:
            report.error(line.where, f"this solid needs '{name}' (a positive number, like '{name}: 4')")
            return None
        out[name] = value
    return out


def pi_form(coefficient, places, unit_text):
    rounded = round(coefficient, 6)
    exact_ = num(rounded, 3) if abs(rounded - round(rounded, 3)) < 1e-9 else None
    approx = num(coefficient * math.pi, places)
    if exact_ and exact_ not in {"0"}:
        head = "π" if exact_ == "1" else f"{exact_}π"
        return f"{head} ≈ {approx}{unit_text}"
    return f"≈ {approx}{unit_text}"


def draw_solid(compiler, body, line):
    opts, rows = begin(compiler, body, line, SOLID_KEYS)
    report = compiler.report
    for ln in rows:
        report.error(ln.where, "solid has no rows; use the options")
    kind = (opts.get("type") or "cuboid").lower().replace("square-based pyramid", "pyramid").replace("square pyramid", "pyramid").replace("triangular prism", "prism")
    kinds = {"cube": ["side"], "cuboid": ["length", "depth", "height"], "cylinder": ["radius", "height"], "cone": ["radius", "height"], "sphere": ["radius"], "hemisphere": ["radius"], "pyramid": ["base", "height"], "prism": ["base", "height", "length"]}
    if kind not in kinds:
        report.error(line.where, f"'type' must be one of: {', '.join(kinds)}")
        return
    d = dims(opts, report, line, kinds[kind])
    if d is None:
        return
    unit_name = (opts.get("units") or "").strip()
    u = f" {unit_name}" if unit_name else ""
    places = int(opts.number("places", 1))
    canvas = new_canvas(compiler, 420, 300)
    biggest = max(d.values())
    s = 150 / biggest
    cx, cy = 170, 210
    dash = "4 3"
    tint = mix(canvas.accent, 0.12)
    lines_ = []

    def lab(x, y, text, anchor="middle"):
        mtext(canvas, x, y, text, 11, anchor, INK, halo=True)

    if kind in {"cube", "cuboid"}:
        l, w, h = (d["side"],) * 3 if kind == "cube" else (d["length"], d["depth"], d["height"])
        L, W, H = l * s, w * s, h * s
        dx, dy = DEPTH[0] * W, DEPTH[1] * W
        x0, y0 = cx - (L + dx) / 2, cy
        f = [(x0, y0), (x0 + L, y0), (x0 + L, y0 - H), (x0, y0 - H)]
        b = [(x + dx, y + dy) for x, y in f]
        canvas.polygon([f[0], f[1], b[1], b[2], b[3], f[3]], tint, "none", 0)
        canvas.polygon(f, "none", INK, 1.4)
        for i in (1, 2, 3):
            canvas.line(f[i][0], f[i][1], b[i][0], b[i][1], INK, 1.4)
        canvas.line(b[1][0], b[1][1], b[2][0], b[2][1], INK, 1.4)
        canvas.line(b[2][0], b[2][1], b[3][0], b[3][1], INK, 1.4)
        for p, q in ((b[0], b[1]), (b[0], b[3]), (f[0], b[0])):
            canvas.line(p[0], p[1], q[0], q[1], SOFT, 1, dash)
        lab((f[0][0] + f[1][0]) / 2, y0 + 14, f"{num(l)}{u}")
        lab(f[1][0] + dx / 2 + 8, y0 + dy / 2 + 6, f"{num(w)}{u}", "start")
        lab(x0 - 8, y0 - H / 2, f"{num(h)}{u}", "end")
        volume, surface = l * w * h, 2 * (l * w + l * h + w * h)
        lines_ = [f"V = {num(volume, places)}{u}^3", f"Surface area = {num(surface, places)}{u}^2"]
    elif kind in {"cylinder", "cone"}:
        r, h = d["radius"], d["height"]
        R, H = r * s * 0.9, h * s * 0.9
        ry = R * 0.32
        x0 = cx
        canvas.add(f'<path d="M{fmt(x0 - R)},{fmt(cy)} A{fmt(R)},{fmt(ry)} 0 0 1 {fmt(x0 + R)},{fmt(cy)}" fill="none" stroke="{SOFT}" stroke-width="1" stroke-dasharray="{dash}"/>')
        canvas.add(f'<path d="M{fmt(x0 - R)},{fmt(cy)} A{fmt(R)},{fmt(ry)} 0 0 0 {fmt(x0 + R)},{fmt(cy)}" fill="none" stroke="{INK}" stroke-width="1.4"/>')
        if kind == "cylinder":
            canvas.add(f'<ellipse cx="{fmt(x0)}" cy="{fmt(cy - H)}" rx="{fmt(R)}" ry="{fmt(ry)}" fill="{tint}" stroke="{INK}" stroke-width="1.4"/>')
            canvas.line(x0 - R, cy, x0 - R, cy - H, INK, 1.4)
            canvas.line(x0 + R, cy, x0 + R, cy - H, INK, 1.4)
            canvas.line(x0, cy - H, x0 + R, cy - H, INK, 1)
            canvas.circle(x0, cy - H, 1.6, INK, INK, 0.4)
            lab(x0 + R / 2, cy - H - 10, f"{num(r)}{u}")
            lab(x0 + R + 8, cy - H / 2, f"{num(h)}{u}", "start")
            volume, surface = r * r * h, 2 * r * r + 2 * r * h
            lines_ = [f"V = πr^2h = {pi_form(volume, places, u + '^3')}", f"Surface area = {pi_form(surface, places, u + '^2')}"]
        else:
            canvas.line(x0 - R, cy, x0, cy - H, INK, 1.4)
            canvas.line(x0 + R, cy, x0, cy - H, INK, 1.4)
            canvas.line(x0, cy, x0, cy - H, SOFT, 1, dash)
            canvas.line(x0, cy, x0 + R, cy, SOFT, 1, dash)
            canvas.path(polyline([(x0, cy - 8), (x0 + 8, cy - 8), (x0 + 8, cy)]), "none", SOFT, 0.9)
            lab(x0 + R / 2, cy + 12, f"{num(r)}{u}")
            lab(x0 - 6, cy - H / 2, f"{num(h)}{u}", "end")
            slant = math.hypot(r, h)
            volume, surface = r * r * h / 3, r * r + r * slant
            lines_ = [f"V = 1/3 πr^2h = {pi_form(volume, places, u + '^3')}", f"Slant height l = {num(slant, 2)}{u}", f"Surface area = πr^2 + πrl = {pi_form(surface, places, u + '^2')}"]
    elif kind in {"sphere", "hemisphere"}:
        r = d["radius"]
        R = 110
        ry = R * 0.3
        if kind == "sphere":
            canvas.circle(cx, cy - R, R, tint, INK, 1.4)
            canvas.add(f'<path d="M{fmt(cx - R)},{fmt(cy - R)} A{fmt(R)},{fmt(ry)} 0 0 1 {fmt(cx + R)},{fmt(cy - R)}" fill="none" stroke="{SOFT}" stroke-width="1" stroke-dasharray="{dash}"/>')
            canvas.add(f'<path d="M{fmt(cx - R)},{fmt(cy - R)} A{fmt(R)},{fmt(ry)} 0 0 0 {fmt(cx + R)},{fmt(cy - R)}" fill="none" stroke="{INK}" stroke-width="1.1"/>')
            canvas.line(cx, cy - R, cx + R, cy - R, INK, 1)
            canvas.circle(cx, cy - R, 1.6, INK, INK, 0.4)
            lab(cx + R / 2, cy - R - 10, f"{num(r)}{u}")
            lines_ = [f"V = 4/3 πr^3 = {pi_form(4 / 3 * r**3, places, u + '^3')}", f"Surface area = 4πr^2 = {pi_form(4 * r * r, places, u + '^2')}"]
        else:
            canvas.add(f'<path d="M{fmt(cx - R)},{fmt(cy - 30)} A{fmt(R)},{fmt(R)} 0 0 1 {fmt(cx + R)},{fmt(cy - 30)}" fill="{tint}" stroke="{INK}" stroke-width="1.4"/>')
            canvas.add(f'<ellipse cx="{fmt(cx)}" cy="{fmt(cy - 30)}" rx="{fmt(R)}" ry="{fmt(ry)}" fill="{tint}" stroke="{INK}" stroke-width="1.4"/>')
            canvas.line(cx, cy - 30, cx + R, cy - 30, INK, 1)
            canvas.circle(cx, cy - 30, 1.6, INK, INK, 0.4)
            lab(cx + R / 2, cy - 40, f"{num(r)}{u}")
            lines_ = [f"V = 2/3 πr^3 = {pi_form(2 / 3 * r**3, places, u + '^3')}", f"Surface area = 3πr^2 = {pi_form(3 * r * r, places, u + '^2')}"]
    elif kind == "pyramid":
        b_, h = d["base"], d["height"]
        B, H = b_ * s * 0.9, h * s * 0.9
        dx, dy = DEPTH[0] * B, DEPTH[1] * B
        x0 = cx - (B + dx) / 2
        f0, f1, b1, b0 = (x0, cy), (x0 + B, cy), (x0 + B + dx, cy + dy), (x0 + dx, cy + dy)
        apex = ((f0[0] + b1[0]) / 2, (f0[1] + b1[1]) / 2 - H)
        mid = ((f0[0] + b1[0]) / 2, (f0[1] + b1[1]) / 2)
        canvas.polygon([f0, f1, b1, apex], tint, "none", 0)
        canvas.line(f0[0], f0[1], f1[0], f1[1], INK, 1.4)
        canvas.line(f1[0], f1[1], b1[0], b1[1], INK, 1.4)
        for p in (f0, f1, b1):
            canvas.line(p[0], p[1], apex[0], apex[1], INK, 1.4)
        canvas.line(f0[0], f0[1], b0[0], b0[1], SOFT, 1, dash)
        canvas.line(b0[0], b0[1], b1[0], b1[1], SOFT, 1, dash)
        canvas.line(b0[0], b0[1], apex[0], apex[1], SOFT, 1, dash)
        canvas.line(mid[0], mid[1], apex[0], apex[1], SOFT, 1, dash)
        lab((f0[0] + f1[0]) / 2, cy + 14, f"{num(b_)}{u}")
        lab(apex[0] + 6, (apex[1] + mid[1]) / 2, f"{num(h)}{u}", "start")
        slant = math.hypot(h, b_ / 2)
        lines_ = [f"V = 1/3 b^2h = {num(b_ * b_ * h / 3, places)}{u}^3", f"Surface area = {num(b_ * b_ + 2 * b_ * slant, places)}{u}^2"]
    else:
        b_, a_, l = d["base"], d["height"], d["length"]
        B, A, Lz = b_ * s * 0.9, a_ * s * 0.9, l * s * 0.9
        dx, dy = DEPTH[0] * Lz, DEPTH[1] * Lz
        x0 = cx - (B + dx) / 2
        f = [(x0, cy), (x0 + B, cy), (x0 + B / 2, cy - A)]
        b = [(x + dx, y + dy) for x, y in f]
        canvas.polygon([f[0], f[1], b[1], b[2], f[2]], tint, "none", 0)
        canvas.polygon(f, "none", INK, 1.4)
        canvas.line(f[1][0], f[1][1], b[1][0], b[1][1], INK, 1.4)
        canvas.line(f[2][0], f[2][1], b[2][0], b[2][1], INK, 1.4)
        canvas.line(b[1][0], b[1][1], b[2][0], b[2][1], INK, 1.4)
        canvas.line(f[0][0], f[0][1], b[0][0], b[0][1], SOFT, 1, dash)
        canvas.line(b[0][0], b[0][1], b[1][0], b[1][1], SOFT, 1, dash)
        canvas.line(b[0][0], b[0][1], b[2][0], b[2][1], SOFT, 1, dash)
        canvas.line(f[2][0], f[2][1], f[2][0], cy, SOFT, 1, dash)
        lab((f[0][0] + f[1][0]) / 2, cy + 14, f"{num(b_)}{u}")
        lab(f[2][0] - 6, cy - A / 2, f"{num(a_)}{u}", "end")
        lab(f[1][0] + dx / 2 + 8, cy + dy / 2 + 6, f"{num(l)}{u}", "start")
        side = math.hypot(a_, b_ / 2)
        lines_ = [f"V = 1/2 bhl = {num(b_ * a_ * l / 2, places)}{u}^3", f"Surface area = {num(b_ * a_ + l * (b_ + 2 * side), places)}{u}^2"]
    show = (opts.get("show") or "volume, surface").lower()
    shown = [text for text in lines_ if ("volume" in show and text.startswith("V")) or ("surface" in show and text.startswith(("Surface", "Slant")))]
    for index, text in enumerate(shown):
        mtext(canvas, 300, 70 + index * 18, text, 10.5, "start", INK)
    if shown:
        canvas.width = max(canvas.width, 300 + max(mwidth(t, 10.5) for t in shown) + 16)
    finish(compiler, opts, line, canvas, SOLID_KEYS)


NET_KEYS = FIGURE_KEYS | {"type", "side", "length", "depth", "height", "radius", "base", "units"}


def draw_net(compiler, body, line):
    opts, rows = begin(compiler, body, line, NET_KEYS)
    report = compiler.report
    for ln in rows:
        report.error(ln.where, "net has no rows; use the options")
    kind = (opts.get("type") or "cube").lower().replace("square pyramid", "pyramid").replace("triangular prism", "prism")
    kinds = {"cube": ["side"], "cuboid": ["length", "depth", "height"], "cylinder": ["radius", "height"], "cone": ["radius", "height"], "pyramid": ["base", "height"], "prism": ["base", "height", "length"], "tetrahedron": ["side"]}
    if kind not in kinds:
        report.error(line.where, f"'type' must be one of: {', '.join(kinds)}")
        return
    d = dims(opts, report, line, kinds[kind])
    if d is None:
        return
    u = f" {opts.get('units').strip()}" if opts.get("units") else ""
    faces, folds, labels_ = [], [], []
    if kind in {"cube", "cuboid"}:
        l, w, h = (d["side"],) * 3 if kind == "cube" else (d["length"], d["depth"], d["height"])
        x = [0, h, h + l, 2 * h + l, 2 * h + 2 * l]
        faces = [rect(x[i], h, x[i + 1] - x[i], w) for i in range(4)]
        faces += [rect(h, 0, l, h), rect(h, h + w, l, h)]
        labels_ = [((h + h + l) / 2, h + w + h, f"{num(l)}{u}", "below"), (h + l, h + w / 2, f"{num(w)}{u}", "right-in"), (h + l + h / 2, h + w, f"{num(h)}{u}", "below")]
    elif kind == "prism":
        b_, a_, l = d["base"], d["height"], d["length"]
        side = math.hypot(a_, b_ / 2)
        x = [0, side, side + b_, 2 * side + b_]
        faces = [rect(x[i], a_, x[i + 1] - x[i], l) for i in range(3)]
        faces.append([(side, a_), (side + b_ / 2, 0), (side + b_, a_)])
        faces.append([(side, a_ + l), (side + b_, a_ + l), (side + b_ / 2, 2 * a_ + l)])
        labels_ = [(side + b_ / 2, 2 * a_ + l, f"{num(b_)}{u}", "below"), (2 * side + b_, a_ + l / 2, f"{num(l)}{u}", "right")]
    elif kind == "pyramid":
        b_, h = d["base"], d["height"]
        slant = math.hypot(h, b_ / 2)
        o = slant
        faces = [rect(o, o, b_, b_), [(o, o), (o + b_ / 2, 0), (o + b_, o)], [(o, o + b_), (o + b_, o + b_), (o + b_ / 2, 2 * o + b_)], [(o, o), (0, o + b_ / 2), (o, o + b_)], [(o + b_, o), (2 * o + b_, o + b_ / 2), (o + b_, o + b_)]]
        labels_ = [(o + b_ / 2, o + b_, f"{num(b_)}{u}", "above-in"), (o + b_ * 0.75, o / 2, f"{num(slant, 2)}{u}", "right")]
    elif kind == "tetrahedron":
        s_ = d["side"]
        hgt = s_ * math.sqrt(3) / 2
        A, B, C = (0, 2 * hgt), (2 * s_, 2 * hgt), (s_, 0)
        mab, mbc, mca = (s_, 2 * hgt), (1.5 * s_, hgt), (0.5 * s_, hgt)
        faces = [[A, mab, mca], [mab, B, mbc], [mca, mbc, C], [mca, mab, mbc]]
        labels_ = [((A[0] + mab[0]) / 2, 2 * hgt, f"{num(s_)}{u}", "below")]
    elif kind == "cylinder":
        r, h = d["radius"], d["height"]
        c = 2 * math.pi * r
        faces = [rect(0, 2 * r, c, h)]
        circles = [(r * 2.2, r, r), (r * 2.2, 3 * r + h, r)]
        labels_ = [(c / 2, 2 * r + h, f"{num(c, 2)}{u}", "below-in"), (c, 2 * r + h / 2, f"{num(h)}{u}", "right"), (r * 2.2, r, f"r = {num(r)}{u}", "centre")]
        faces_circles = circles
    else:
        r, h = d["radius"], d["height"]
        slant = math.hypot(r, h)
        angle = 2 * math.pi * r / slant
        apex = (slant, 0)
        start = math.pi / 2 - angle / 2
        arc = [(apex[0] + slant * math.cos(start + angle * k / 80), apex[1] + slant * math.sin(start + angle * k / 80)) for k in range(81)]
        faces = [[apex] + arc]
        mid = (apex[0], apex[1] + slant)
        faces_circles = [(mid[0], mid[1] + r, r)]
        labels_ = [((apex[0] + arc[0][0]) / 2, (apex[1] + arc[0][1]) / 2, f"{num(slant, 2)}{u}", "left"), (mid[0], mid[1] + r, f"r = {num(r)}{u}", "centre"), (apex[0], apex[1] + slant * 0.55, f"{num(math.degrees(angle), 1)}°", "centre")]
    circles = locals().get("faces_circles", [])
    xs = [p[0] for f in faces for p in f] + [c[0] - c[2] for c in circles] + [c[0] + c[2] for c in circles]
    ys = [p[1] for f in faces for p in f] + [c[1] - c[2] for c in circles] + [c[1] + c[2] for c in circles]
    scale = min(400 / (max(xs) - min(xs)), 300 / (max(ys) - min(ys)))
    canvas = new_canvas(compiler, (max(xs) - min(xs)) * scale + 80, (max(ys) - min(ys)) * scale + 50)
    ox, oy = 40 - min(xs) * scale, 25 - min(ys) * scale
    at = lambda p: (ox + p[0] * scale, oy + p[1] * scale)
    tint = mix(canvas.accent, 0.12)
    edges = {}
    for face in faces:
        pts = [at(p) for p in face]
        canvas.polygon(pts, tint, "none", 0)
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            key = tuple(sorted([(round(a[0], 1), round(a[1], 1)), (round(b[0], 1), round(b[1], 1))]))
            edges[key] = edges.get(key, 0) + 1
    if kind == "cone":
        pts = [at(p) for p in faces[0]]
        canvas.path(polyline(pts) + " Z", "none", INK, 1.4)
    else:
        for (a, b), count in edges.items():
            canvas.line(a[0], a[1], b[0], b[1], SOFT if count > 1 else INK, 1 if count > 1 else 1.4, "5 3" if count > 1 else None)
    for cx_, cy_, r in circles:
        x, y = at((cx_, cy_))
        canvas.circle(x, y, r * scale, tint, INK, 1.4)
    for x, y, text, where in labels_:
        px, py = at((x, y))
        dx, dy, anchor = {"below": (0, 12, "middle"), "below-in": (0, -10, "middle"), "above-in": (0, -10, "middle"), "right": (8, 0, "start"), "right-in": (-6, 0, "end"), "left": (-8, 0, "end"), "centre": (0, 0, "middle")}[where]
        mtext(canvas, px + dx, py + dy, text, 10.5, anchor, INK, halo=True)
    finish(compiler, opts, line, canvas, NET_KEYS)


def rect(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


BEAR_KEYS = FIGURE_KEYS | {"find", "units", "north"}
LEG = re.compile(r"^(?P<name>[A-Z]\w*)\s*:?\s*(?P<b>\d{1,3}(?:\.\d+)?)\s*°?\s*(?:,\s*)?(?P<d>\d*\.?\d+)\s*(?P<u>[a-zA-Z]*)\s+from\s+(?P<from>[A-Z]\w*)$")


def three_figure(value):
    value %= 360
    whole = round(value, 1)
    if abs(whole - round(whole)) < 1e-9:
        return f"{int(round(whole)) % 360:03d}°"
    return f"{whole:05.1f}°"


def draw_bearings(compiler, body, line):
    opts, rows = begin(compiler, body, line, BEAR_KEYS)
    report = compiler.report
    points, legs, unit_name = {}, [], ""
    for ln in rows:
        text = normal_text(ln.text.strip()).replace("º", "°")
        match = PT.match(text)
        if match:
            parts = split_top(match.group("body"))
            values = [constant(p) for p in parts] if len(parts) == 2 else [None]
            if None in values:
                report.error(ln.where, f"cannot read the point '{text[:40]}'")
                continue
            points[match.group("name")] = tuple(values)
            continue
        match = LEG.match(text)
        if match:
            start = match.group("from")
            if start not in points:
                if not points:
                    points[start] = (0.0, 0.0)
                else:
                    report.error(ln.where, f"'{start}' is not placed yet")
                    continue
            bearing, distance = float(match.group("b")), float(match.group("d"))
            unit_name = match.group("u") or unit_name
            sx, sy = points[start]
            points[match.group("name")] = (sx + distance * math.sin(math.radians(bearing)), sy + distance * math.cos(math.radians(bearing)))
            legs.append((start, match.group("name"), bearing, distance))
            continue
        if re.fullmatch(r"[A-Z]\w*", text):
            points.setdefault(text, (0.0, 0.0))
            continue
        report.error(ln.where, f"cannot read '{text[:40]}' (write 'B: 060° 5 km from A')")
    if not legs:
        report.error(line.where, "bearings needs legs such as 'B: 060° 5 km from A'")
        return
    finds = []
    for part in re.split(r"\s*[,;\u060c\u061b]\s*", opts.get("find") or ""):
        match = re.fullmatch(r"([A-Z]\w*)\s+to\s+([A-Z]\w*)", part.strip())
        if part.strip() and not match:
            report.error(line.where, "'find' must look like 'A to C'")
        elif match:
            a, b = match.groups()
            if a not in points or b not in points:
                report.error(line.where, f"'{a}' or '{b}' is not placed")
            else:
                finds.append((a, b))
    xs, ys = [p[0] for p in points.values()], [p[1] for p in points.values()]
    scale = min(320 / max(max(xs) - min(xs), 1e-9), 250 / max(max(ys) - min(ys), 1e-9), 1e9)
    north = 34
    width = (max(xs) - min(xs)) * scale + 140
    extra = 20 * len(finds)
    canvas = new_canvas(compiler, max(width, 300), (max(ys) - min(ys)) * scale + 80 + north + extra)
    ox = (canvas.width - (max(xs) - min(xs)) * scale) / 2 - min(xs) * scale
    oy = 30 + north + max(ys) * scale
    at = lambda n: (ox + points[n][0] * scale, oy - points[n][1] * scale)
    u = f" {unit_name}" if unit_name else ""
    for a, b, bearing, distance in legs:
        (x1, y1), (x2, y2) = at(a), at(b)
        canvas.line(x1, y1, x2, y2, INK, 1.5)
        canvas.head((x1 + x2) / 2 + (x2 - x1) * 0.06, (y1 + y2) / 2 + (y2 - y1) * 0.06, *unit(x2 - x1, y2 - y1), 7, INK)
        nx, ny = unit(-(y2 - y1), x2 - x1)
        if nx < 0:
            nx, ny = -nx, -ny
        mtext(canvas, (x1 + x2) / 2 + nx * 13, (y1 + y2) / 2 + ny * 13, f"{num(distance)}{u}", 10.5, "middle", INK, halo=True)
    starts = {a for a, _, _, _ in legs} | {a for a, _ in finds}
    for name in points:
        x, y = at(name)
        if name in starts:
            canvas.arrow(x, y, x, y - north - 6, SOFT, 1, 6)
            mtext(canvas, x, y - north - 14, "N", 10.5, "middle", SOFT, "bold", plain=True)
    for a, b, bearing, _ in legs:
        x, y = at(a)
        radius = 20
        canvas.arc(x, y, radius, math.pi / 2, math.pi / 2 - math.radians(bearing), canvas.accent, 1.3)
        mid = math.pi / 2 - math.radians(bearing) / 2
        mtext(canvas, x + (radius + 18) * math.cos(mid), y - (radius + 12) * math.sin(mid), three_figure(bearing), 10, "middle", canvas.accent, halo=True)
    for a, b in finds:
        (x1, y1), (x2, y2) = at(a), at(b)
        canvas.line(x1, y1, x2, y2, SOFT, 1.1, "5 3")
    for name in points:
        x, y = at(name)
        canvas.circle(x, y, 2.4, INK, INK, 0.4)
        mtext(canvas, x - 9, y + 11, name, 12, "middle", INK, plain=True)
    for index, (a, b) in enumerate(finds):
        dx, dy = points[b][0] - points[a][0], points[b][1] - points[a][1]
        bearing = math.degrees(math.atan2(dx, dy)) % 360
        distance = math.hypot(dx, dy)
        mtext(canvas, 16, canvas.height - 14 - 20 * (len(finds) - 1 - index), f"Bearing of {b} from {a} = {three_figure(bearing)},  distance {a}{b} = {num(distance, 2)}{u}", 10.5, "start", INK)
    finish(compiler, opts, line, canvas, BEAR_KEYS)


TRANS_KEYS = FIGURE_KEYS | {"shape", "name", "x", "y", "grid", "chain", "labels"}


def transform_point(kind, value, p):
    x, y = p
    if kind == "translate":
        return x + value[0], y + value[1]
    if kind == "reflect":
        a, b, c = value
        d = (a * x + b * y + c) / (a * a + b * b)
        return x - 2 * a * d, y - 2 * b * d
    if kind == "rotate":
        angle, (cx, cy) = value
        t = math.radians(angle)
        dx, dy = x - cx, y - cy
        return cx + dx * math.cos(t) - dy * math.sin(t), cy + dx * math.sin(t) + dy * math.cos(t)
    if kind == "enlarge":
        k, (cx, cy) = value
        return cx + k * (x - cx), cy + k * (y - cy)
    m = value
    return m[0][0] * x + m[0][1] * y, m[1][0] * x + m[1][1] * y


def mirror(text):
    t = text.lower().replace(" ", "").replace("-axis", "axis")
    if t in {"xaxis", "x"}:
        return (0, 1, 0), "x-axis"
    if t in {"yaxis", "y"}:
        return (1, 0, 0), "y-axis"
    m = re.fullmatch(r"x=([-+]?\d*\.?\d+)", t)
    if m:
        return (1, 0, -float(m.group(1))), f"x = {num(float(m.group(1)))}"
    m = re.fullmatch(r"y=([-+]?\d*\.?\d+)", t)
    if m:
        return (0, 1, -float(m.group(1))), f"y = {num(float(m.group(1)))}"
    m = re.fullmatch(r"y=([-+]?\d*\.?\d*)x([-+]\d*\.?\d+)?", t)
    if m:
        k = m.group(1)
        k = 1.0 if k in {"", "+"} else -1.0 if k == "-" else float(k)
        c = float(m.group(2) or 0)
        return (k, -1, c), text.strip()
    return None, None


def read_point(text):
    parts = split_top(text.strip().strip("()"))
    values = [constant(p) for p in parts] if len(parts) == 2 else [None]
    return None if None in values else tuple(values)


def draw_transformation(compiler, body, line):
    opts, rows = begin(compiler, body, line, TRANS_KEYS)
    report = compiler.report
    shape = [read_point(p) for p in re.findall(r"\([^()]*\)", opts.get("shape") or "")]
    if len(shape) < 2 or None in shape:
        report.error(line.where, "transformation needs 'shape: (1, 1), (3, 1), (1, 2)'")
        return
    base_name = (opts.get("name") or "A").strip()
    chain = opts.flag("chain", False)
    images = []
    current = shape
    for index, ln in enumerate(rows):
        text = normal_text(ln.text.strip())
        label = None
        if ":" in text:
            text, label = (part.strip() for part in text.rsplit(":", 1))
        source = current if chain else shape
        low = text.lower()
        guide = None
        m = re.match(r"^reflect(?:ion)?\s+(?:in|over|across)\s+(?:the\s+)?(?:line\s+)?(.+)$", low)
        if m:
            value, name = mirror(m.group(1))
            if value is None:
                report.error(ln.where, "reflect in the x-axis, the y-axis, x = 2, y = -1 or y = x")
                continue
            out = [transform_point("reflect", value, p) for p in source]
            guide = ("mirror", value, name)
        elif low.startswith(("rotate", "rotation")):
            m = re.match(r"^rotat(?:e|ion)\s+(-?\d+(?:\.\d+)?)\s*°?\s*(clockwise|anticlockwise|counterclockwise|anti-clockwise)?\s*(?:about|around)\s*(\(.+\)|origin|o)$", low)
            if not m:
                report.error(ln.where, "write 'rotate 90° anticlockwise about (0, 0)'")
                continue
            angle = float(m.group(1)) * (-1 if m.group(2) == "clockwise" else 1)
            centre = (0.0, 0.0) if m.group(3) in {"origin", "o"} else read_point(m.group(3))
            if centre is None:
                report.error(ln.where, "the centre must be a point such as (1, 2)")
                continue
            out = [transform_point("rotate", (angle, centre), p) for p in source]
            guide = ("centre", centre)
        elif low.startswith(("enlarge", "enlargement", "dilate", "dilation")):
            m = re.match(r"^\w+\s+(?:by\s+)?(?:scale factor\s+)?(-?[\d./]+)\s*(?:about|from|centre|center)\s*(\(.+\)|origin|o)$", low)
            k = constant(m.group(1)) if m else None
            centre = ((0.0, 0.0) if m.group(2) in {"origin", "o"} else read_point(m.group(2))) if m else None
            if k is None or centre is None:
                report.error(ln.where, "write 'enlarge 2 about (0, 0)'")
                continue
            out = [transform_point("enlarge", (k, centre), p) for p in source]
            guide = ("rays", centre, source, out)
        elif low.startswith(("translate", "translation")):
            m = re.search(r"\((.+)\)", low)
            vector = read_point(m.group(1)) if m else None
            if vector is None:
                report.error(ln.where, "write 'translate (3, -2)'")
                continue
            out = [transform_point("translate", vector, p) for p in source]
            guide = ("vector", source[0], out[0])
        elif low.startswith("matrix"):
            m = re.search(r"\[(.+)\]", low)
            cells = [[constant(c) for c in (r.replace(",", " ").split())] for r in m.group(1).split(";")] if m else []
            if len(cells) != 2 or any(len(r) != 2 or None in r for r in cells):
                report.error(ln.where, "write 'matrix [0 -1; 1 0]'")
                continue
            out = [transform_point("matrix", cells, p) for p in source]
        else:
            report.error(ln.where, f"cannot read '{text[:40]}' (reflect, rotate, enlarge, translate or matrix)")
            continue
        images.append((out, label or base_name + "'" * (index + 1), guide))
        current = out
    every = shape + [p for out, _, _ in images for p in out]
    xr = span_of(opts.get("x")) or (math.floor(min(min(p[0] for p in every), 0) - 1), math.ceil(max(max(p[0] for p in every), 0) + 1))
    yr = span_of(opts.get("y")) or (math.floor(min(min(p[1] for p in every), 0) - 1), math.ceil(max(max(p[1] for p in every), 0) + 1))
    size = min(400 / (xr[1] - xr[0]), 320 / (yr[1] - yr[0]), 40)
    width, height = size * (xr[1] - xr[0]), size * (yr[1] - yr[0])
    canvas = new_canvas(compiler, max(width + 80, 300), height + 50)
    left = (canvas.width - width) / 2
    frame = Frame(canvas, (left, 22, left + width, 22 + height), xr, yr)
    frame.axes("x", "y", opts.flag("grid", True), 1, 1, labels=True)
    clip = frame.clip()
    canvas.polygon([(frame.px(x), frame.py(y)) for x, y in shape], mix(canvas.accent, 0.3), INK, 1.4)
    tag(canvas, frame, shape, base_name)
    for out, name, guide in images:
        if guide and guide[0] == "mirror":
            a, b, c = guide[1]
            if abs(b) > 1e-12:
                pts = [(x, -(a * x + c) / b) for x in (xr[0], xr[1])]
            else:
                pts = [(-c / a, yr[0]), (-c / a, yr[1])]
            canvas.path(polyline([(frame.px(x), frame.py(y)) for x, y in pts]), "none", canvas.accent, 1.3, "6 4", extra=clip)
        elif guide and guide[0] == "centre":
            canvas.circle(frame.px(guide[1][0]), frame.py(guide[1][1]), 3, canvas.accent, WHITE, 1)
        elif guide and guide[0] == "rays":
            cx, cy = guide[1]
            for p, q in zip(guide[2], guide[3]):
                far = q if math.dist((cx, cy), q) > math.dist((cx, cy), p) else p
                canvas.line(frame.px(cx), frame.py(cy), frame.px(far[0]), frame.py(far[1]), SOFT, 0.8, "3 3")
            canvas.circle(frame.px(cx), frame.py(cy), 3, canvas.accent, WHITE, 1)
        elif guide and guide[0] == "vector":
            (x1, y1), (x2, y2) = guide[1], guide[2]
            canvas.arrow(frame.px(x1), frame.py(y1), frame.px(x2), frame.py(y2), SOFT, 1.1, 7, "4 3")
        canvas.polygon([(frame.px(x), frame.py(y)) for x, y in out], "none", INK, 1.6)
        tag(canvas, frame, out, name)
    frame.finish()
    finish(compiler, opts, line, canvas, TRANS_KEYS)


def tag(canvas, frame, pts, name):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    mtext(canvas, frame.px(cx), frame.py(cy), name, 11.5, "middle", INK, "bold", halo=True, plain=True)


ARG_KEYS = FIGURE_KEYS | {"show", "x", "y", "grid", "places", "vectors"}
COMPLEX_FUNCS = {"conj": lambda z: complex(z).conjugate(), "abs": abs, "arg": lambda z: cmath.phase(z), "sqrt": cmath.sqrt, "exp": cmath.exp, "re": lambda z: complex(z).real, "im": lambda z: complex(z).imag}


def complex_eval(text, names):
    tokens = lex(text.replace("*", "*"), tuple(names) + ("i",), {})
    source = Parser(tokens).parse()
    tree = ast.parse(source, mode="eval")
    known = set(names) | {"i", "_pow", "pi", "e"} | set(COMPLEX_FUNCS) | {"sin", "cos"}
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED):
            raise MathError(f"cannot read '{text[:30]}'")
        if isinstance(node, ast.Name) and node.id not in known:
            raise MathError(f"'{node.id}' is not known here")
    space = {"__builtins__": {}, "i": 1j, "_pow": lambda a, b: a**b, "pi": math.pi, "e": math.e, "sin": cmath.sin, "cos": cmath.cos, **COMPLEX_FUNCS, **names}
    return complex(eval(compile(tree, "<z>", "eval"), space))


def complex_text(z, places):
    re_, im_ = round(z.real, places), round(z.imag, places)
    if abs(im_) < 10 ** -places:
        return num(re_, places)
    imag = "i" if abs(abs(im_) - 1) < 1e-12 else f"{num(abs(im_), places)}i"
    if abs(re_) < 10 ** -places:
        return ("−" if im_ < 0 else "") + imag
    return f"{num(re_, places)} {'−' if im_ < 0 else '+'} {imag}"


def draw_argand(compiler, body, line):
    opts, rows = begin(compiler, body, line, ARG_KEYS)
    report = compiler.report
    names, points, polygons = {}, [], []
    places = int(opts.number("places", 2))
    for ln in rows:
        text = normal_text(ln.text.strip())
        label = None
        if ":" in text and not text.lower().startswith("roots"):
            text, label = (part.strip() for part in text.rsplit(":", 1))
        m = re.match(r"^roots\s+of\s+z\s*\^\s*(\d+)\s*=\s*(.+)$", text, re.I)
        if m:
            n = int(m.group(1))
            try:
                w = complex_eval(m.group(2), names)
            except (MathError, ZeroDivisionError, OverflowError, TypeError, ValueError) as error:
                report.error(ln.where, f"{error}")
                continue
            if not 2 <= n <= 12:
                report.error(ln.where, "use a power from 2 to 12")
                continue
            r = abs(w) ** (1 / n)
            base = cmath.phase(w) / n
            roots = [cmath.rect(r, base + 2 * math.pi * k / n) for k in range(n)]
            polygons.append((roots, r))
            for k, z in enumerate(roots):
                points.append((z, f"z_{k}", False))
            continue
        m = re.match(r"^([a-z]\w*)\s*=\s*(.+)$", text)
        name = None
        if m and m.group(1) != "i":
            name, text = m.group(1), m.group(2)
        try:
            z = complex_eval(text, names)
        except (MathError, ZeroDivisionError, OverflowError, TypeError, ValueError) as error:
            report.error(ln.where, f"{error} (write 'z = 3 + 2i', then 'z + w' or 'zw')")
            continue
        if name:
            names[name] = z
        points.append((z, label or (name if name else text), True))
    if not points:
        report.error(line.where, "argand needs numbers such as 'z = 3 + 2i'")
        return
    reach = max(max(abs(z.real), abs(z.imag)) for z, _, _ in points) or 1
    step = pick_step(0, reach, 4)
    edge = math.ceil(reach * 1.2 / step) * step
    xr = span_of(opts.get("x")) or (-edge, edge)
    yr = span_of(opts.get("y")) or (-edge, edge)
    size = min(380 / (xr[1] - xr[0]), 320 / (yr[1] - yr[0]))
    width, height = size * (xr[1] - xr[0]), size * (yr[1] - yr[0])
    canvas = new_canvas(compiler, width + 90, height + 50)
    frame = Frame(canvas, (45, 24, 45 + width, 24 + height), xr, yr)
    frame.axes("Re", "Im", opts.flag("grid", True), step, step)
    show = (opts.get("show") or "").lower()
    vectors = opts.flag("vectors", True)
    for roots, r in polygons:
        canvas.circle(frame.px(0), frame.py(0), r * size, "none", SOFT, 1, extra='stroke-dasharray="4 3"')
        canvas.polygon([(frame.px(z.real), frame.py(z.imag)) for z in roots], mix(canvas.accent, 0.14), canvas.accent, 1.2)
    for z, label, own in points:
        px, py = frame.px(z.real), frame.py(z.imag)
        if vectors and own:
            canvas.arrow(frame.px(0), frame.py(0), px, py, canvas.accent, 1.5, 7)
            frame.block_points([(frame.px(0) + (px - frame.px(0)) * k / 12, frame.py(0) + (py - frame.py(0)) * k / 12) for k in range(13)], 1, 3)
        canvas.circle(px, py, 2.8, INK, WHITE, 0.8)
        frame.labels.block_point(px, py, 3)
        if "modulus" in show or "argument" in show:
            if "argument" in show and own and abs(z) > 0:
                angle = cmath.phase(z)
                canvas.arc(frame.px(0), frame.py(0), 22, 0, angle, SOFT, 1)
    for z, label, own in points:
        px, py = frame.px(z.real), frame.py(z.imag)
        text = f"{label} = {complex_text(z, places)}" if label else complex_text(z, places)
        if not own:
            text = complex_text(z, places)
        if "modulus" in show and own:
            text += f",  |{label}| = {num(abs(z), places)}"
        if "argument" in show and own:
            text += f",  arg = {num(cmath.phase(z), places)}"
        rect = frame.labels.place(px, py, mwidth(text, 10) + 4, 12, 6, ["ne", "nw", "se", "sw", "e", "w"])
        if rect:
            mtext(canvas, rect[0] + 2, (rect[1] + rect[3]) / 2, text, 10, "start", INK, halo=True)
    frame.finish()
    finish(compiler, opts, line, canvas, ARG_KEYS)
