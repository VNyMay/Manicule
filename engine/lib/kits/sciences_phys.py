import ast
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
from .sciences_data import ELEMENTS, find_element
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

RAY_KEYS = FIGURE_KEYS | {"type", "focal", "object", "height", "values", "labels"}
RAY_TYPES = ["converging lens", "diverging lens", "concave mirror", "convex mirror"]
RAY_ALIASES = {
    "convex lens": "converging lens",
    "concave lens": "diverging lens",
    "lens": "converging lens",
    "mirror": "concave mirror",
}


def ray_type(doc, opts, line):
    text = " ".join(words(opts.get("type") or "converging lens"))
    text = RAY_ALIASES.get(text, text)
    for item in RAY_TYPES:
        if text == item or text == item.split()[0]:
            return item
    doc.report.error(line.where, f"type must be one of: {', '.join(RAY_TYPES)}")
    return None


def describe_image(v, m):
    if v is None:
        return "no image (rays leave parallel)"
    nature = "real" if v > 0 else "virtual"
    way = "inverted" if m < 0 else "upright"
    size = (
        "magnified"
        if abs(m) > 1.005
        else "diminished" if abs(m) < 0.995 else "same size"
    )
    return f"{nature}, {way}, {size}"


def draw_raydiagram(doc, body, line):
    opts, _ = start(doc, body, line, RAY_KEYS)
    kind = ray_type(doc, opts, line)
    if kind is None:
        return
    f_value, unit = quantity(opts.get("focal") or "10 cm")
    u_value, u_unit = quantity(opts.get("object") or "")
    unit = unit or u_unit or "cm"
    if f_value is None or f_value == 0:
        doc.report.error(line.where, "focal must be a length, like 'focal: 10 cm'")
        return
    f_size = abs(f_value)
    if u_value is None:
        u_value = (
            3 * f_size if "converging" in kind or "concave" in kind else 2 * f_size
        )
    if u_value <= 0:
        doc.report.error(line.where, "the object distance must be more than zero")
        return
    ho_value, h_unit = quantity(opts.get("height") or "")
    ho = ho_value if ho_value else 1.0
    f = f_size if ("converging" in kind or "concave" in kind) else -f_size
    mirror = "mirror" in kind
    if abs(u_value - f) < 1e-9:
        v, hi, m = None, None, None
    else:
        v = 1 / (1 / f - 1 / u_value)
        m = -v / u_value
        hi = m * ho
    xs = [-u_value, -2 * f_size, 2 * f_size, -f_size, f_size]
    if v is not None:
        image_x = -v if mirror else v
        xs.append(image_x)
    reach = max(abs(x) for x in xs) * 1.18
    left_x = -reach
    right_x = reach * (0.55 if mirror and (v is None or v > 0) else 1.0)
    if mirror and v is not None and v < 0:
        right_x = max(abs(v), 2 * f_size) * 1.2
    canvas = new_canvas(doc, 480, 260)
    tall = max([ho] + ([abs(hi)] if hi is not None else []))
    tall = min(tall, ho * 3.2)
    plane = Plane(
        canvas, (20, 28, 460, 200), (left_x, right_x), (-tall * 1.35, tall * 1.35)
    )
    axis_y = plane.py(0)
    canvas.line(plane.px(left_x), axis_y, plane.px(right_x), axis_y, INK, 1)
    x0 = plane.px(0)
    top_y, bottom_y = plane.py(tall * 1.3), plane.py(-tall * 1.3)
    if mirror:
        depth = (bottom_y - top_y) / 2
        bow = 10 * (-1 if "concave" in kind else 1)
        canvas.path(
            f"M{fmt(x0 + bow)},{fmt(top_y)} Q{fmt(x0 - bow)},{fmt(axis_y)} {fmt(x0 + bow)},{fmt(bottom_y)}",
            "none",
            INK,
            2.4,
        )
        for k in range(11):
            t = k / 10
            y = top_y + t * 2 * depth
            x = x0 + bow * (1 - 2 * t * (1 - t) * 2) + 2
            canvas.line(x, y, x + 7, y - 6, GREY, 0.9)
    else:
        canvas.line(x0, top_y, x0, bottom_y, INK, 2.2)
        out = 1 if "converging" in kind else -1
        for y, d in ((top_y, -1), (bottom_y, 1)):
            canvas.line(x0, y, x0 - 6, y - d * 7 * out, INK, 2)
            canvas.line(x0, y, x0 + 6, y - d * 7 * out, INK, 2)
    marks = [(-f_size, "F"), (-2 * f_size, "C" if mirror else "2F")]
    if not mirror:
        marks += [(f_size, "F"), (2 * f_size, "2F")]
    elif f < 0:
        marks = [(f_size, "F"), (2 * f_size, "C")]
    for x, label in marks:
        if left_x <= x <= right_x:
            canvas.dot(plane.px(x), axis_y, 2.6)
            canvas.text(plane.px(x), axis_y + 13, label, 10.5, italic=True)
    ox = plane.px(-u_value)
    canvas.arrow(ox, axis_y, ox, plane.py(ho), INK, 2.4, 8)
    canvas.text(ox, plane.py(ho) - 9, "object", 10, weight="bold")
    tip = (-u_value, ho)
    rays = [(0.0, ho), (0.0, 0.0)]
    y3 = ho * f / (f - u_value) if abs(f - u_value) > 1e-9 else None
    if y3 is not None and abs(y3) <= 2.4 * tall:
        rays.append((0.0, y3))
    clip = plane.clip()
    colour = canvas.accent
    exit_x = left_x if mirror else right_x
    for px_, py_ in rays:
        pts = f"M{fmt(plane.px(tip[0]))},{fmt(plane.py(tip[1]))} L{fmt(plane.px(px_))},{fmt(plane.py(py_))}"
        if v is None:
            slope = ho / f if mirror else -ho / f
            end_y = py_ + slope * (exit_x - px_)
            pts += f" L{fmt(plane.px(exit_x))},{fmt(plane.py(end_y))}"
            canvas.path(pts, "none", colour, 1.3, extra=clip)
            continue
        ix, iy = (-v if mirror else v), hi
        real = v > 0
        if real:
            dx, dyy = ix - px_, iy - py_
        else:
            dx, dyy = px_ - ix, py_ - iy
        if abs(dx) < 1e-12:
            continue
        t = (exit_x - px_) / dx
        if t < 0:
            t = abs((exit_x - px_) / dx)
        end = (px_ + dx * t, py_ + dyy * t)
        pts += f" L{fmt(plane.px(end[0]))},{fmt(plane.py(end[1]))}"
        canvas.path(pts, "none", colour, 1.3, extra=clip)
        ux, uy = plane.px(end[0]) - plane.px(px_), plane.py(end[1]) - plane.py(py_)
        norm = math.hypot(ux, uy) or 1
        hx, hy = plane.px(px_) + ux / norm * 46, plane.py(py_) + uy / norm * 46
        if 20 <= hx <= 460 and 28 <= hy <= 200:
            canvas.head(hx, hy, ux / norm, uy / norm, 6, colour)
        if not real:
            canvas.path(
                f"M{fmt(plane.px(px_))},{fmt(plane.py(py_))} L{fmt(plane.px(ix))},{fmt(plane.py(iy))}",
                "none",
                colour,
                1.1,
                "4 3",
                extra=clip,
            )
    if v is not None:
        ix = plane.px(-v if mirror else v)
        shown_h = max(-tall * 1.3, min(tall * 1.3, hi))
        canvas.arrow(
            ix,
            axis_y,
            ix,
            plane.py(shown_h),
            INK,
            2.4,
            8,
            dash=None if v > 0 else "5 3",
        )
        canvas.text(
            ix,
            plane.py(shown_h) + (-9 if shown_h > 0 else 11),
            "image",
            10,
            weight="bold",
            halo=True,
        )
    if opts.flag("values", True):
        rows = [f"f = {sig(f, 3)} {unit}", f"u = {sig(u_value, 3)} {unit}"]
        if v is not None:
            rows += [f"v = {sig(v, 3)} {unit}", f"m = {sig(m, 2)}"]
        rows.append(describe_image(v, m))
        x = 20.0
        for item in rows[:-1]:
            canvas.text(x, 228, item, 10.5, "start")
            x += text_width(item, 10.5) + 18
        canvas.text(20, 246, rows[-1], 10.5, "start", fill=canvas.accent, weight="bold")
    finish(doc, opts, line, canvas, RAY_KEYS)


REFRACT_KEYS = FIGURE_KEYS | {"n1", "n2", "angle", "media", "reflected", "critical"}


def draw_refraction(doc, body, line):
    opts, _ = start(doc, body, line, REFRACT_KEYS)
    n1 = opts.number("n1", 1.0)
    n2 = opts.number("n2", 1.5)
    angle = opts.number("angle", 40.0)
    if not n1 or not n2 or n1 < 1 or n2 < 1:
        doc.report.error(line.where, "refractive indices must be 1 or more")
        return
    if angle is None or not 0 <= angle < 90:
        doc.report.error(
            line.where, "angle must be from 0 to 89 degrees (measured from the normal)"
        )
        return
    media = split_items(opts.get("media") or "", ",;")
    names = (media + ["", ""])[:2]
    if not media:
        names = [medium_name(n1), medium_name(n2)]
    canvas = new_canvas(doc, 420, 300)
    cx, cy, r = 210.0, 150.0, 122.0
    canvas.rect(
        20, cy, 380, 130, mix(canvas.accent, 0.12 if n2 > n1 else 0.05), "none", 0
    )
    canvas.rect(
        20, 20, 380, 130, mix(canvas.accent, 0.12 if n1 > n2 else 0.05), "none", 0
    )
    canvas.line(20, cy, 400, cy, INK, 1.4)
    canvas.line(cx, 24, cx, 276, GREY, 1, "5 4")
    canvas.text(28, 34, f"{names[0]}, n = {n1:.2f}", 10.5, "start")
    canvas.text(28, 268, f"{names[1]}, n = {n2:.2f}", 10.5, "start")
    canvas.text(cx + 4, 30, "normal", 9.5, "start", fill="#555", italic=True)
    t1 = math.radians(angle)
    sx, sy = cx - r * math.sin(t1), cy - r * math.cos(t1)
    canvas.line(sx, sy, cx, cy, INK, 2)
    canvas.head(
        cx - 0.7 * r * math.sin(t1),
        cy - 0.7 * r * math.cos(t1),
        math.sin(t1),
        math.cos(t1),
        8,
        INK,
    )
    arc(canvas, cx, cy, 40, -90 - 0, -90 - angle)
    canvas.text(
        cx - 50 * math.sin(t1 / 2) + 2,
        cy - 50 * math.cos(t1 / 2) - 4,
        f"{shown(angle, 1)}°",
        10,
        "end",
        halo=True,
    )
    ratio = n1 * math.sin(t1) / n2
    critical = math.degrees(math.asin(n2 / n1)) if n1 > n2 else None
    reflected = opts.flag("reflected", ratio > 1)
    if ratio > 1:
        ex, ey = cx + r * math.sin(t1), cy - r * math.cos(t1)
        canvas.line(cx, cy, ex, ey, INK, 2)
        canvas.head(
            cx + 0.7 * r * math.sin(t1),
            cy - 0.7 * r * math.cos(t1),
            math.sin(t1),
            -math.cos(t1),
            8,
            INK,
        )
        canvas.text(
            cx + 8,
            cy + 26,
            "total internal reflection",
            11,
            "start",
            fill=canvas.accent,
            weight="bold",
        )
    else:
        t2 = math.asin(ratio)
        ex, ey = cx + r * math.sin(t2), cy + r * math.cos(t2)
        canvas.line(cx, cy, ex, ey, canvas.accent, 2.2)
        canvas.head(
            cx + 0.7 * r * math.sin(t2),
            cy + 0.7 * r * math.cos(t2),
            math.sin(t2),
            math.cos(t2),
            8,
            canvas.accent,
        )
        arc(canvas, cx, cy, 40, 90, 90 - math.degrees(t2))
        lx = cx + 46 * math.tan(t2) + 8
        canvas.text(
            max(lx, cx + 22),
            cy + 46,
            f"{shown(math.degrees(t2), 1)}°",
            10,
            "start",
            fill=canvas.accent,
            weight="bold",
            halo=True,
        )
        if reflected:
            rx, ry = cx + r * 0.7 * math.sin(t1), cy - r * 0.7 * math.cos(t1)
            canvas.line(cx, cy, rx, ry, GREY, 1.2, "4 3")
    if critical is not None and opts.flag("critical", True):
        canvas.text(
            392,
            268 if n1 < n2 else 34,
            f"critical angle {shown(critical, 1)}°",
            10,
            "end",
            fill="#555",
        )
    finish(doc, opts, line, canvas, REFRACT_KEYS, cap=72.0)


def medium_name(n):
    table = [(1.0, "air"), (1.33, "water"), (1.5, "glass"), (2.42, "diamond")]
    for value, name in table:
        if abs(n - value) < 0.02:
            return name
    return "medium"


def arc(canvas, cx, cy, radius, start_deg, end_deg):
    a1, a2 = math.radians(start_deg), math.radians(end_deg)
    x1, y1 = cx + radius * math.cos(a1), cy + radius * math.sin(a1)
    x2, y2 = cx + radius * math.cos(a2), cy + radius * math.sin(a2)
    sweep = 1 if end_deg > start_deg else 0
    canvas.path(
        f"M{fmt(x1)},{fmt(y1)} A{fmt(radius)},{fmt(radius)} 0 0 {sweep} {fmt(x2)},{fmt(y2)}",
        "none",
        GREY,
        1.1,
    )


MOTION_KEYS = FIGURE_KEYS | {"graphs", "u", "start", "velocity", "unit"}


def motion_stages(doc, rows):
    stages = []
    for ln in rows:
        text = clean(ln.text).lower()
        values = numbers(text)
        if not values:
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write '4 s at 2 m/s^2' or '3 s steady')",
            )
            continue
        duration = values[0]
        accel = values[1] if len(values) > 1 else 0.0
        if re.search(r"\b(brake|braking|decelerat\w*|slow\w*)\b", text) and accel > 0:
            accel = -accel
        if duration <= 0:
            doc.report.error(ln.where, "each stage needs a time above zero")
            continue
        stages.append((duration, accel))
    return stages


def draw_motiongraphs(doc, body, line):
    opts, rows = start(doc, body, line, MOTION_KEYS)
    stages = motion_stages(doc, rows)
    if not stages:
        doc.report.error(
            line.where,
            "motiongraphs needs stages, one per line, like '4 s at 2 m/s^2' then '3 s steady'",
        )
        return
    wanted = [
        w
        for w in words(opts.get("graphs") or "s v a")
        if w
        in {
            "s",
            "v",
            "a",
            "displacement",
            "distance",
            "velocity",
            "speed",
            "acceleration",
        }
    ]
    keys = []
    for w in wanted:
        key = {
            "displacement": "s",
            "distance": "s",
            "velocity": "v",
            "speed": "v",
            "acceleration": "a",
        }.get(w, w)
        if key not in keys:
            keys.append(key)
    if not keys:
        doc.report.error(line.where, "graphs lists any of: s v a")
        return
    u = number(opts.get("u") or opts.get("start") or opts.get("velocity") or "0") or 0.0
    t, v, s = 0.0, u, 0.0
    samples = [(0.0, 0.0, u, stages[0][1])]
    corners = [(0.0, 0.0, u)]
    for duration, accel in stages:
        for k in range(1, 41):
            dt = duration * k / 40
            samples.append(
                (t + dt, s + v * dt + 0.5 * accel * dt * dt, v + accel * dt, accel)
            )
        s += v * duration + 0.5 * accel * duration**2
        v += accel * duration
        t += duration
        corners.append((t, s, v))
    names = {
        "s": ("Displacement / m", 1),
        "v": ("Velocity / m s^{-1}", 2),
        "a": ("Acceleration / m s^{-2}", 3),
    }
    panel_h = 112.0
    canvas = new_canvas(doc, 480, len(keys) * (panel_h + 26) + 26)
    for index, key in enumerate(keys):
        top = 14 + index * (panel_h + 26)
        values = [row[names[key][1]] for row in samples]
        low, high = min(values + [0.0]), max(values + [0.0])
        if high - low < 1e-9:
            high = low + 1
        pad = (high - low) * 0.12
        plane = Plane(
            canvas,
            (70, top + 8, 448, top + panel_h),
            (0, t * 1.02),
            (low - (pad if low < 0 else 0), high + pad),
        )
        plane.axes(
            "", "", True, True, nice_ticks(0, t, 8), nice_ticks(low, high, 4), size=9.5
        )
        canvas.text(
            20, top + panel_h / 2 + 4, names[key][0], 10, italic=True, angle=-90
        )
        if key == "a":
            parts = []
            clock = 0.0
            for duration, accel in stages:
                parts.append(
                    f"M{fmt(plane.px(clock))},{fmt(plane.py(accel))} L{fmt(plane.px(clock + duration))},{fmt(plane.py(accel))}"
                )
                clock += duration
            data = " ".join(parts)
        else:
            data = "M" + " L".join(
                f"{fmt(plane.px(row[0]))},{fmt(plane.py(row[names[key][1]]))}"
                for row in samples
            )
        canvas.path(data, "none", canvas.accent, 2.2)
        for clock, _, _ in corners[1:-1]:
            canvas.line(
                plane.px(clock),
                plane.py(plane.y0),
                plane.px(clock),
                plane.py(plane.y1),
                GREY,
                0.7,
                "3 3",
            )
        if index == len(keys) - 1:
            canvas.text(448, top + panel_h + 22, "Time / s", 10.5, "end", italic=True)
    finish(doc, opts, line, canvas, MOTION_KEYS)


FIELD_KEYS = FIGURE_KEYS | {"type", "lines", "current", "arrows"}


def field_at(charges, x, y):
    ex = ey = 0.0
    for q, cx, cy in charges:
        dx, dy = x - cx, y - cy
        r2 = dx * dx + dy * dy
        if r2 < 1e-9:
            return None
        r3 = r2 * math.sqrt(r2)
        ex += q * dx / r3
        ey += q * dy / r3
    return ex, ey


def trace(charges, x, y, sign, bounds, step=0.02, limit=1600):
    points = [(x, y)]
    xmin, xmax, ymin, ymax = bounds
    for _ in range(limit):
        e = field_at(charges, x, y)
        if e is None:
            break
        norm = math.hypot(*e)
        if norm < 1e-12:
            break
        k1 = (sign * e[0] / norm, sign * e[1] / norm)
        mid = field_at(charges, x + k1[0] * step / 2, y + k1[1] * step / 2)
        if mid is None:
            break
        n2 = math.hypot(*mid) or 1
        x += sign * mid[0] / n2 * step
        y += sign * mid[1] / n2 * step
        points.append((x, y))
        if not (xmin <= x <= xmax and ymin <= y <= ymax):
            break
        if any(
            q * sign < 0 and math.hypot(x - cx, y - cy) < 0.06 for q, cx, cy in charges
        ):
            break
    return points


def canvas_clip(canvas, x, y, w, h):
    from .svgtools import uid

    name = uid("fl")
    canvas.add(
        f'<clipPath id="{name}"><rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}"/></clipPath>'
    )
    return f'clip-path="url(#{name})"'


def parse_charges(doc, rows):
    out = []
    for ln in rows:
        text = clean(ln.text)
        match = re.match(
            r"^\s*([+-]?\s*\d*\.?\d*)\s*(?:q|c|μc|uc|nc)?\s*(?:at|@)?\s*\(?\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)?\s*$",
            text,
            re.I,
        )
        if not match:
            doc.report.error(
                ln.where, f"cannot read '{text[:40]}' (write '+1 at -1, 0')"
            )
            continue
        raw = match.group(1).replace(" ", "")
        q = float(raw + "1") if raw in {"+", "-", ""} else float(raw)
        if q == 0:
            doc.report.error(ln.where, "a charge cannot be zero")
            continue
        out.append((q, float(match.group(2)), float(match.group(3))))
    return out


def draw_lines(canvas, to_px, paths, colour, arrows=True):
    for points in paths:
        if len(points) < 3:
            continue
        data = "M" + " L".join(
            "{},{}".format(*(fmt(v) for v in to_px(*p))) for p in points
        )
        canvas.path(data, "none", colour, 1.2)
        if arrows:
            k = len(points) // 2
            (x1, y1), (x2, y2) = to_px(*points[k - 1]), to_px(*points[k + 1])
            norm = math.hypot(x2 - x1, y2 - y1) or 1
            mx, my = to_px(*points[k])
            canvas.head(
                mx + (x2 - x1) / norm * 3,
                my + (y2 - y1) / norm * 3,
                (x2 - x1) / norm,
                (y2 - y1) / norm,
                6.5,
                colour,
            )


def field_from_charges(charges, bounds, per_unit, skip=None):
    paths = []
    positive = [c for c in charges if c[0] > 0]
    seeds = positive or [c for c in charges if c[0] < 0]
    sign = 1 if positive else -1
    for q, cx, cy in seeds:
        count = max(4, round(per_unit * abs(q)))
        for k in range(count):
            angle = 2 * math.pi * (k + 0.5) / count
            sx, sy = cx + 0.07 * math.cos(angle), cy + 0.07 * math.sin(angle)
            points = trace(charges, sx, sy, sign, bounds)
            if skip:
                points = [p for p in points if not skip(*p)]
            paths.append(points if sign > 0 else list(reversed(points)))
    return paths


def draw_fieldlines(doc, body, line):
    opts, rows = start(doc, body, line, FIELD_KEYS)
    kind = choice(
        doc,
        opts,
        "type",
        ["charges", "plates", "magnet", "wire", "solenoid"],
        "charges" if rows else "magnet",
        line,
    )
    per_unit = opts.number("lines", 12.0) or 12.0
    canvas = new_canvas(doc, 440, 300)
    bounds = (-2.2, 2.2, -1.5, 1.5)
    scale = 440 / 4.4

    def to_px(x, y):
        return 220 + x * scale, 150 - y * scale

    if kind == "charges":
        charges = parse_charges(doc, rows)
        if not charges:
            doc.report.error(
                line.where,
                "write each charge on a line, like '+1 at -1, 0' and '-1 at 1, 0'",
            )
            return
        span = max(
            [abs(c[1]) for c in charges] + [abs(c[2]) * 1.45 for c in charges] + [0.5]
        )
        factor = 1.1 / span
        charges = [(q, x * factor, y * factor) for q, x, y in charges]
        paths = field_from_charges(charges, bounds, per_unit)
        draw_lines(canvas, to_px, paths, INK)
        for q, x, y in charges:
            px, py = to_px(x, y)
            canvas.circle(px, py, 11, canvas.accent if q > 0 else WHITE, INK, 1.4)
            mark = "+" if q > 0 else "−"
            canvas.text(
                px,
                py,
                mark if abs(q) == 1 else f"{shown(abs(q))}{mark}",
                12 if abs(q) == 1 else 9,
                fill=WHITE if q > 0 else INK,
                weight="bold",
            )
    elif kind == "plates":
        top_y, bottom_y = 70.0, 230.0
        canvas.rect(80, top_y - 10, 280, 10, mix(canvas.accent, 0.5), INK, 1.2)
        canvas.rect(80, bottom_y, 280, 10, mix(canvas.accent, 0.15), INK, 1.2)
        for k in range(7):
            x = 100 + k * 40
            canvas.arrow(x, top_y + 2, x, bottom_y - 2, INK, 1.2, 7)
        for side in (-1, 1):
            edge = 80 if side < 0 else 360
            for k, bend in enumerate((16, 30)):
                canvas.path(
                    f"M{fmt(edge + side * 2)},{fmt(top_y + 2)} Q{fmt(edge + side * bend * 1.6)},150 {fmt(edge + side * 2)},{fmt(bottom_y - 2)}",
                    "none",
                    INK,
                    1.1,
                )
                canvas.head(edge + side * (2 + bend * 0.78), 153, 0, 1, 6, INK)
        for k in range(8):
            canvas.text(96 + k * 35, top_y - 18, "+", 12, weight="bold")
            canvas.text(96 + k * 35, bottom_y + 22, "−", 12, weight="bold")
    elif kind == "wire":
        out = choice(doc, opts, "current", ["out", "in"], "out", line) == "out"
        cx, cy = 220.0, 150.0
        for k, radius in enumerate((26, 48, 76, 110)):
            canvas.circle(cx, cy, radius, "none", INK, 1.1)
            for angle in (45, 225):
                a = math.radians(angle)
                x, y = cx + radius * math.cos(a), cy - radius * math.sin(a)
                direction = 1 if out else -1
                tx, ty = -math.sin(a) * direction, -math.cos(a) * direction
                canvas.head(x + tx * 3, y + ty * 3, tx, ty, 6.5, INK)
        canvas.circle(cx, cy, 9, WHITE, INK, 1.6)
        if out:
            canvas.dot(cx, cy, 2.6)
        else:
            canvas.line(cx - 5, cy - 5, cx + 5, cy + 5, INK, 1.6)
            canvas.line(cx - 5, cy + 5, cx + 5, cy - 5, INK, 1.6)
        canvas.text(
            cx,
            cy + 128,
            "current " + ("out of the page" if out else "into the page"),
            10,
            fill="#555",
        )
    else:
        half, thick = (0.8, 0.28) if kind == "magnet" else (0.9, 0.36)
        poles = [(1.0, half - 0.12, 0.0), (-1.0, -half + 0.12, 0.0)]

        def inside(x, y):
            return abs(x) < half and abs(y) < thick

        paths = []
        count = int(per_unit) if opts.get("lines") else 16
        for k in range(count):
            angle = 2 * math.pi * (k + 0.5) / count
            if abs(math.degrees(angle) - 180) <= 20:
                continue
            sx, sy = poles[0][1] + 0.06 * math.cos(angle), 0.06 * math.sin(angle)
            points = trace(poles, sx, sy, 1, (-9, 9, -9, 9), step=0.025, limit=3000)
            outside = [p for p in points if not inside(*p)]
            if math.hypot(points[-1][0] - poles[1][1], points[-1][1]) > 0.2:
                back = trace(
                    poles,
                    poles[1][1] - 0.06 * math.cos(angle),
                    0.06 * math.sin(angle),
                    -1,
                    (-9, 9, -9, 9),
                    step=0.025,
                    limit=3000,
                )
                tail = [p for p in back if not inside(*p)]
                if len(tail) > 4:
                    paths.append(list(reversed(tail)))
            if len(outside) > 4 and max(abs(p[1]) for p in outside) > thick * 1.25:
                paths.append(outside)
        clip = canvas_clip(canvas, 0, 0, 440, 300)
        for points in paths:
            data = "M" + " L".join(
                "{},{}".format(*(fmt(v) for v in to_px(*p))) for p in points
            )
            canvas.path(data, "none", INK, 1.2, extra=clip)
            top_point = max(points, key=lambda p: abs(p[1]) if abs(p[0]) < 0.4 else -1)
            k = points.index(top_point)
            if 0 < k < len(points) - 1 and abs(top_point[1]) < 1.45:
                (x1, y1), (x2, y2) = to_px(*points[k - 1]), to_px(*points[k + 1])
                norm = math.hypot(x2 - x1, y2 - y1) or 1
                mx, my = to_px(*top_point)
                canvas.head(
                    mx + (x2 - x1) / norm * 3,
                    my + (y2 - y1) / norm * 3,
                    (x2 - x1) / norm,
                    (y2 - y1) / norm,
                    6.5,
                    INK,
                )
        x1, y1 = to_px(-half, thick)
        x2, y2 = to_px(half, -thick)
        if kind == "magnet":
            canvas.rect(
                x1, y1, (x2 - x1) / 2, y2 - y1, mix(canvas.accent, 0.15), INK, 1.4
            )
            canvas.rect(
                (x1 + x2) / 2,
                y1,
                (x2 - x1) / 2,
                y2 - y1,
                mix(canvas.accent, 0.55),
                INK,
                1.4,
            )
            canvas.text(x1 + (x2 - x1) / 4, (y1 + y2) / 2, "S", 15, weight="bold")
            canvas.text(x1 + 3 * (x2 - x1) / 4, (y1 + y2) / 2, "N", 15, weight="bold")
        else:
            canvas.rect(
                x1,
                y1,
                x2 - x1,
                y2 - y1,
                "none",
                GREY,
                0.8,
                extra='stroke-dasharray="3 3"',
            )
            turns = 12
            for k in range(turns + 1):
                x = x1 + (x2 - x1) * k / turns
                canvas.path(
                    f"M{fmt(x)},{fmt(y1 - 5)} C{fmt(x + 9)},{fmt(y1 + 10)} {fmt(x + 9)},{fmt(y2 - 10)} {fmt(x)},{fmt(y2 + 5)}",
                    "none",
                    canvas.accent,
                    1.6,
                )
            for y in (y1 + (y2 - y1) * 0.3, y1 + (y2 - y1) * 0.7):
                canvas.arrow(x1 + 6, y, x2 - 6, y, INK, 1.2, 7)
            canvas.text(x2 + 8, y2 + 18, "N", 13, "start", weight="bold")
            canvas.text(x1 - 8, y2 + 18, "S", 13, "end", weight="bold")
    finish(doc, opts, line, canvas, FIELD_KEYS, cap=80.0)


STANDING_KEYS = FIGURE_KEYS | {"type", "harmonic", "length", "speed", "labels"}


def draw_standingwave(doc, body, line):
    opts, _ = start(doc, body, line, STANDING_KEYS)
    kind = choice(
        doc, opts, "type", ["string", "open pipe", "closed pipe"], "string", line
    )
    n = int(opts.number("harmonic", 1) or 1)
    if not 1 <= n <= 9:
        doc.report.error(line.where, "harmonic must be from 1 to 9")
        return
    if kind == "closed pipe" and n % 2 == 0:
        doc.report.error(
            line.where, "a pipe closed at one end has only odd harmonics (1, 3, 5, ...)"
        )
        return
    length, unit = quantity(opts.get("length"))
    speed, _ = quantity(opts.get("speed"))
    canvas = new_canvas(doc, 480, 210)
    left, right, mid, amp = 50.0, 430.0, 96.0, 40.0
    width = right - left
    if kind == "closed pipe":
        k = n * math.pi / 2
        shape = lambda t: math.cos(k * t)
        wavelength = 4 / n
    elif kind == "open pipe":
        k = n * math.pi
        shape = lambda t: math.cos(k * t)
        wavelength = 2 / n
    else:
        k = n * math.pi
        shape = lambda t: math.sin(k * t)
        wavelength = 2 / n
    if kind == "string":
        canvas.line(left, mid - 30, left, mid + 30, INK, 3)
        canvas.line(right, mid - 30, right, mid + 30, INK, 3)
    else:
        canvas.line(left, mid - amp - 10, right, mid - amp - 10, INK, 2.2)
        canvas.line(left, mid + amp + 10, right, mid + amp + 10, INK, 2.2)
        if kind == "closed pipe":
            canvas.line(right, mid - amp - 10, right, mid + amp + 10, INK, 3.4)
    xs = [i / 300 for i in range(301)]
    for sign, colour in ((1, canvas.accent), (-1, mix(canvas.accent, 0.55))):
        data = "M" + " L".join(
            f"{fmt(left + x * width)},{fmt(mid - sign * amp * shape(x))}" for x in xs
        )
        canvas.path(data, "none", colour, 2)
    canvas.line(left, mid, right, mid, GREY, 0.7, "3 3")
    if opts.flag("labels", True):
        for i in range(0, 4 * n + 1):
            t = i / (4 * n) * (1 if kind != "closed pipe" else 1)
            if kind == "closed pipe":
                t = i / (2 * n)
                if t > 1:
                    break
            value = shape(t)
            x = left + t * width
            if abs(value) < 1e-6:
                canvas.dot(x, mid, 3)
                canvas.text(x, mid + amp + 26, "N", 10.5, weight="bold")
            elif abs(abs(value) - 1) < 1e-6:
                canvas.text(
                    x, mid + amp + 26, "A", 10.5, weight="bold", fill=canvas.accent
                )
    name = {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")
    parts = [f"{name} harmonic" + (" (fundamental)" if n == 1 else "")]
    top = 4 if kind == "closed pipe" else 2
    common = math.gcd(top, n)
    over = n // common
    rule = f"{top // common}L" + (f" / {over}" if over > 1 else "")
    if length:
        lam = wavelength * length
        parts.append(f"λ = {rule} = {sig(lam, 3)} {unit}")
        if speed:
            parts.append(f"f = v / λ = {sig(speed / lam, 3)} Hz")
    else:
        parts.append(f"λ = {rule}".replace("= 1L", "= L"))
    widths = [text_width(p, 11) for p in parts]
    x = 240 - (sum(widths) + 22 * (len(parts) - 1)) / 2
    for part, w in zip(parts, widths):
        canvas.text(x, 184, part, 11, "start", weight="bold")
        x += w + 22
    finish(doc, opts, line, canvas, STANDING_KEYS)


EM_KEYS = FIGURE_KEYS | {"frequency", "visible", "uses"}
EM_BANDS = [
    ("radio waves", 4.0, 0.0),
    ("microwaves", 0.0, -3.0),
    ("infrared", -3.0, math.log10(7e-7)),
    ("visible", math.log10(7e-7), math.log10(4e-7)),
    ("ultraviolet", math.log10(4e-7), -8.0),
    ("X-rays", -8.0, -11.0),
    ("gamma rays", -11.0, -14.0),
]


def wavelength_rgb(nm):
    if nm < 380 or nm > 750:
        return "#000000"
    if nm < 440:
        r, g, b = -(nm - 440) / 60, 0.0, 1.0
    elif nm < 490:
        r, g, b = 0.0, (nm - 440) / 50, 1.0
    elif nm < 510:
        r, g, b = 0.0, 1.0, -(nm - 510) / 20
    elif nm < 580:
        r, g, b = (nm - 510) / 70, 1.0, 0.0
    elif nm < 645:
        r, g, b = 1.0, -(nm - 645) / 65, 0.0
    else:
        r, g, b = 1.0, 0.0, 0.0
    fade = (
        0.3 + 0.7 * (nm - 380) / 40
        if nm < 420
        else 0.3 + 0.7 * (750 - nm) / 50 if nm > 700 else 1.0
    )
    return "#" + "".join(f"{round(255 * (c * fade) ** 0.8):02x}" for c in (r, g, b))


def draw_emspectrum(doc, body, line):
    opts, rows = start(doc, body, line, EM_KEYS)
    uses = {}
    for ln in rows:
        name, colon, text = ln.text.partition(":")
        key = name.strip().lower()
        match = (
            next(
                (
                    band[0]
                    for band in EM_BANDS
                    if key
                    and (
                        band[0].lower().startswith(key[:4])
                        or key.startswith(band[0].lower()[:4])
                    )
                ),
                None,
            )
            if colon
            else None
        )
        if not match:
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write 'microwaves: cooking, radar')",
            )
            continue
        uses[match] = text.strip()
    show_f = opts.flag("frequency", True)
    show_v = opts.flag("visible", True)
    left, right = 16.0, 464.0
    hi, lo = 4.0, -14.0

    def x_of(power):
        return left + (hi - power) / (hi - lo) * (right - left)

    top, height = 44.0, 34.0
    axis_y = top + height + 14
    freq_y = axis_y + 34
    uses_y = (freq_y + 30) if show_f else (axis_y + 30)
    zoom_y = uses_y + (22 if uses else 0) + 18
    canvas = new_canvas(
        doc, 480, (zoom_y + 44) if show_v else uses_y + (14 if uses else -6)
    )
    shades = [0.1, 0.18, 0.26, 0.0, 0.34, 0.42, 0.5]
    for (name, a, b), shade in zip(EM_BANDS, shades):
        x1, x2 = x_of(a), x_of(b)
        if name == "visible":
            steps = 12
            for k in range(steps):
                nm = 700 - 300 * (k + 0.5) / steps
                canvas.rect(
                    x1 + (x2 - x1) * k / steps,
                    top,
                    (x2 - x1) / steps + 0.3,
                    height,
                    wavelength_rgb(nm),
                    "none",
                    0,
                )
        else:
            canvas.rect(x1, top, x2 - x1, height, mix(canvas.accent, shade), "none", 0)
            canvas.text((x1 + x2) / 2, top - 9, name, 10, weight="bold")
        canvas.line(x1, top, x1, top + height, INK, 0.6)
        if name in uses and name != "visible":
            canvas.text((x1 + x2) / 2, uses_y, uses[name], 8.5, fill="#555")
    canvas.rect(left, top, right - left, height, "none", INK, 1.1)
    for power in range(4, -15, -2):
        x = x_of(power)
        canvas.line(x, top + height, x, top + height + 4, INK, 0.8)
        canvas.text(x, axis_y, f"10^{{{power}}}", 9)
    canvas.text(
        left, axis_y + 14, "wavelength / m", 9.5, "start", italic=True, fill="#555"
    )
    if show_f:
        for power in range(6, 23, 2):
            x = x_of(math.log10(2.99792458e8) - power)
            if left <= x <= right:
                canvas.line(x, freq_y - 12, x, freq_y - 8, GREY, 0.8)
                canvas.text(x, freq_y, f"10^{{{power}}}", 9, fill="#555")
        canvas.text(
            right, freq_y + 14, "frequency / Hz", 9.5, "end", italic=True, fill="#555"
        )
    canvas.arrow(left + 150, 14, right - 150, 14, INK, 1, 6)
    canvas.text(left + 144, 14, "longer wavelength", 9, "end", fill="#555")
    canvas.text(right - 144, 14, "higher frequency and energy", 9, "start", fill="#555")
    if show_v:
        vx1, vx2 = x_of(math.log10(7e-7)), x_of(math.log10(4e-7))
        sx1, sx2 = 130.0, 350.0
        canvas.path(
            f"M{fmt(vx1)},{fmt(top + height)} L{fmt(sx1)},{fmt(zoom_y)} M{fmt(vx2)},{fmt(top + height)} L{fmt(sx2)},{fmt(zoom_y)}",
            "none",
            GREY,
            0.7,
            "3 3",
        )
        steps = 60
        for k in range(steps):
            nm = 700 - 300 * (k + 0.5) / steps
            canvas.rect(
                sx1 + (sx2 - sx1) * k / steps,
                zoom_y,
                (sx2 - sx1) / steps + 0.3,
                16,
                wavelength_rgb(nm),
                "none",
                0,
            )
        canvas.rect(sx1, zoom_y, sx2 - sx1, 16, "none", INK, 0.8)
        for nm in (700, 600, 500, 400):
            x = sx1 + (700 - nm) / 300 * (sx2 - sx1)
            canvas.text(x, zoom_y + 26, f"{nm} nm", 8.5)
        canvas.text(
            sx2 + 10,
            zoom_y + 8,
            "visible light" + (f": {uses['visible']}" if "visible" in uses else ""),
            9.5,
            "start",
            weight="bold",
        )
    finish(doc, opts, line, canvas, EM_KEYS, cap=100.0)


LEVEL_KEYS = FIGURE_KEYS | {"atom", "levels", "transitions", "unit", "values"}
HC = 1239.84198


def draw_energylevels(doc, body, line):
    opts, rows = start(doc, body, line, LEVEL_KEYS)
    levels = []
    for ln in rows:
        name, colon, value = ln.text.rpartition(":")
        energy = number(value) if colon else None
        if energy is None or not name.strip():
            doc.report.error(
                ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'n = 2: -3.4')"
            )
            continue
        levels.append((name.strip(), energy))
    unit = (opts.get("unit") or "eV").strip()
    if not levels:
        count = int(opts.number("levels", 6) or 6)
        count = max(2, min(count, 7))
        levels = [(f"n = {n}", -13.598 / n**2) for n in range(1, count + 1)]
        levels.append(("n = ∞", 0.0))
        unit = "eV"
    names = [name.lower().replace(" ", "") for name, _ in levels]
    transitions = []
    for piece in split_items(opts.get("transitions") or "", ",;"):
        ends = re.split(r"\s*(?:->|→|to|-)\s*", piece.strip())
        if len(ends) != 2:
            doc.report.error(
                line.where, f"cannot read transition '{piece}' (write '3 -> 2')"
            )
            continue
        found = []
        for end in ends:
            key = end.lower().replace(" ", "")
            index = next(
                (
                    i
                    for i, name in enumerate(names)
                    if name == key or name == f"n={key}" or name.endswith(f"={key}")
                ),
                None,
            )
            if index is None:
                doc.report.error(line.where, f"no level called '{end}'")
                break
            found.append(index)
        if len(found) == 2 and found[0] != found[1]:
            transitions.append(tuple(found))
    energies = [e for _, e in levels]
    low, high = min(energies), max(energies)
    if high - low <= 0:
        doc.report.error(line.where, "levels need different energies")
        return
    canvas = new_canvas(doc, 480, 290)
    plane = Plane(canvas, (110, 20, 440, 262), (0, 1), (low, high))
    order = sorted(range(len(levels)), key=lambda i: energies[i])
    last_y = None
    for i in order:
        name, energy = levels[i]
        y = plane.py(energy)
        canvas.line(110, y, 440, y, INK, 1.6 if energy == low else 1.2)
        crowded = last_y is not None and abs(last_y - y) < 11
        if not crowded:
            canvas.text(
                104,
                y,
                (
                    f"{energy:.2f} {unit}".replace("-", "−")
                    if opts.flag("values", True)
                    else ""
                ),
                9.5,
                "end",
            )
            canvas.text(446, y, name, 9.5, "start")
            last_y = y
    canvas.text(18, 141, f"Energy / {unit}", 10.5, italic=True, angle=-90)
    count = len(transitions)
    for k, (a, b) in enumerate(transitions):
        x = 140 + (k + 0.5) * min(54.0, 280 / max(count, 1))
        y1, y2 = plane.py(energies[a]), plane.py(energies[b])
        colour = canvas.accent if energies[a] > energies[b] else INK
        canvas.arrow(x, y1, x, y2, colour, 1.6, 7)
        delta = abs(energies[a] - energies[b])
        tag = f"{shown(delta, 2)} {unit}"
        if unit.lower() == "ev" and delta > 0:
            tag = f"{sig(HC / delta, 3)} nm"
        if abs(y1 - y2) > 60:
            canvas.text(
                x + 9, (y1 + y2) / 2, tag, 8.5, fill=colour, halo=True, angle=-90
            )
        else:
            canvas.text(x + 3, (y1 + y2) / 2, tag, 8.5, "start", fill=colour, halo=True)
    finish(doc, opts, line, canvas, LEVEL_KEYS)


SANKEY_KEYS = FIGURE_KEYS | {"input", "unit", "efficiency"}


def draw_energyflow(doc, body, line):
    opts, rows = start(doc, body, line, SANKEY_KEYS)
    given, rest = quantity(opts.get("input") or "")
    unit, _, in_name = rest.partition(" ")
    in_name = in_name.strip()
    outputs = []
    for ln in rows:
        name, colon, value = ln.text.partition(":")
        amount, rest = quantity(value) if colon else (None, "")
        if amount is None or amount < 0 or not name.strip():
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write 'Light: 20 J useful')",
            )
            continue
        wasted = bool(re.search(r"\b(wasted|waste|lost|loss)\b", value, re.I))
        unit_here = re.sub(
            r"\b(useful|wasted|waste|lost|loss)\b", "", rest, flags=re.I
        ).strip()
        outputs.append((name.strip(), amount, wasted, unit_here))
    if not outputs:
        doc.report.error(
            line.where,
            "energyflow needs outputs, like 'Light: 20 J useful' and 'Heat: 80 J wasted'",
        )
        return
    unit = unit or next((u for _, _, _, u in outputs if u), "J")
    unit = re.sub(r"\b(useful|wasted)\b", "", unit).strip() or "J"
    total = sum(o[1] for o in outputs)
    if given is None:
        given = total
    elif abs(total - given) > 1e-6 * max(given, 1):
        doc.report.error(
            line.where,
            f"the outputs add up to {shown(total)} {unit} but the input is {shown(given)} {unit}",
        )
        return
    if not any(o[2] for o in outputs) and len(outputs) > 1:
        outputs = [(n, a, i > 0, u) for i, (n, a, _, u) in enumerate(outputs)]
    useful = [o for o in outputs if not o[2]]
    wasted = [o for o in outputs if o[2]]
    scale = 100 / given
    band = given * scale
    y_top, start_x, end_x, radius = 30.0, 30.0, 330.0, 14.0
    legs, leg_x = [], 150.0
    for name, amount, _, _ in reversed(wasted):
        h = max(amount * scale, 1.2)
        legs.append((name, amount, h, leg_x))
        leg_x += h + 46
    drop = y_top + band + radius + 60
    canvas = new_canvas(doc, 480, drop + 44 + 14 * max(len(legs) - 1, 0))
    good_fill, lost_fill = mix(canvas.accent, 0.4), mix(canvas.accent, 0.16)
    y = y_top
    for name, amount, _, _ in useful:
        h = max(amount * scale, 1.2)
        tip = min(20.0, h / 2 + 8)
        canvas.polygon(
            [
                (start_x, y),
                (end_x, y),
                (end_x + tip, y + h / 2),
                (end_x, y + h),
                (start_x, y + h),
            ],
            good_fill,
            INK,
            1,
        )
        canvas.text(end_x + tip + 8, y + h / 2 - 7, name, 10.5, "start", weight="bold")
        canvas.text(
            end_x + tip + 8, y + h / 2 + 7, f"{shown(amount)} {unit}", 10, "start"
        )
        y += h
    bottom = y_top + band
    for name, amount, h, leg in legs:
        y_b, y_a = bottom, bottom - h
        turn = leg - radius
        data = (
            f"M{fmt(start_x)},{fmt(y_a)} L{fmt(turn)},{fmt(y_a)} "
            f"A{fmt(radius + h)},{fmt(radius + h)} 0 0 1 {fmt(leg + h)},{fmt(y_b + radius)} "
            f"L{fmt(leg + h)},{fmt(drop)} L{fmt(leg + h / 2)},{fmt(drop + min(16, h / 2 + 7))} L{fmt(leg)},{fmt(drop)} "
            f"L{fmt(leg)},{fmt(y_b + radius)} A{fmt(radius)},{fmt(radius)} 0 0 0 {fmt(turn)},{fmt(y_b)} L{fmt(start_x)},{fmt(y_b)} Z"
        )
        canvas.path(data, lost_fill, INK, 1)
        label_y = (
            drop
            + min(16, h / 2 + 7)
            + 12
            + 14 * len([1 for item in legs if item[3] < leg])
        )
        canvas.text(
            leg + h / 2,
            label_y,
            f"{name} {shown(amount)} {unit}",
            10,
            weight="bold",
            halo=True,
        )
        bottom = y_a
    canvas.text(
        start_x + 8,
        y_top + band / 2 - (7 if in_name else 0),
        f"{shown(given)} {unit}",
        11,
        "start",
        weight="bold",
        halo=True,
    )
    if in_name:
        canvas.text(start_x + 8, y_top + band / 2 + 8, in_name, 10, "start", halo=True)
    useful_total = sum(o[1] for o in useful)
    if opts.flag("efficiency", True) and given and useful:
        canvas.text(
            470,
            y_top + sum(o[1] for o in useful) * scale + 34,
            f"efficiency = {shown(useful_total)} / {shown(given)} = {shown(100 * useful_total / given, 1)}%",
            11,
            "end",
            fill=canvas.accent,
            weight="bold",
        )
    finish(doc, opts, line, canvas, SANKEY_KEYS)


HALF_KEYS = FIGURE_KEYS | {
    "halflife",
    "half-life",
    "initial",
    "start",
    "halflives",
    "y",
    "unit",
}


def draw_halflife(doc, body, line):
    opts, _ = start(doc, body, line, HALF_KEYS)
    text = opts.get("halflife") or opts.get("half-life") or ""
    half, unit = quantity(text)
    if half is None or half <= 0:
        doc.report.error(
            line.where, "halflife needs the half-life, like 'halflife: 5730 years'"
        )
        return
    first_text = opts.get("initial") or opts.get("start") or "100 %"
    n0, n_unit = quantity(first_text)
    if n0 is None or n0 <= 0:
        doc.report.error(
            line.where, "initial must be a number above zero, like 'initial: 800 Bq'"
        )
        return
    count = int(opts.number("halflives", 4) or 4)
    count = max(1, min(count, 8))
    ylabel = (
        opts.get("y")
        or (
            "Activity"
            if n_unit.lower() in {"bq", "counts/min", "cpm", "counts per minute"}
            else "Amount remaining"
        )
    ).strip()
    canvas = new_canvas(doc, 480, 280)
    tmax = half * (count + 0.4)
    plane = Plane(canvas, (68, 24, 446, 226), (0, tmax), (0, n0 * 1.08))
    ticks = [half * k for k in range(count + 1)]
    plane.axes("", "", False, False, ticks, nice_ticks(0, n0, 5), size=9.5)
    canvas.text(257, 258, f"Time / {unit or 'years'}", 11, italic=True)
    canvas.text(
        22,
        125,
        f"{ylabel} / {n_unit}" if n_unit else ylabel,
        11,
        italic=True,
        angle=-90,
    )
    xs = [tmax * i / 300 for i in range(301)]
    data = "M" + " L".join(
        f"{fmt(plane.px(x))},{fmt(plane.py(n0 * 0.5 ** (x / half)))}" for x in xs
    )
    canvas.path(data, "none", canvas.accent, 2.4)
    for k in range(1, count + 1):
        level = n0 * 0.5**k
        x, y = plane.px(half * k), plane.py(level)
        canvas.line(plane.px(0), y, x, y, GREY, 0.9, "4 3")
        canvas.line(x, y, x, plane.py(0), GREY, 0.9, "4 3")
        canvas.dot(x, y, 2.6, canvas.accent, canvas.accent)
        if k <= 3:
            canvas.text(x + 6, y - 9, f"{shown(level, 3)}", 9.5, "start", halo=True)
    canvas.text(
        440,
        34,
        f"half-life = {shown(half, 4)} {unit}".strip(),
        10.5,
        "end",
        weight="bold",
    )
    finish(doc, opts, line, canvas, HALF_KEYS)


DECAY_KEYS = FIGURE_KEYS | {"start", "nuclide", "style"}
DECAYS = {
    "alpha": (-4, -2, "α", (4, 2, "He")),
    "a": (-4, -2, "α", (4, 2, "He")),
    "α": (-4, -2, "α", (4, 2, "He")),
    "beta": (0, 1, "β^{−}", (0, -1, "e")),
    "beta-": (0, 1, "β^{−}", (0, -1, "e")),
    "β": (0, 1, "β^{−}", (0, -1, "e")),
    "β-": (0, 1, "β^{−}", (0, -1, "e")),
    "beta+": (0, -1, "β^{+}", (0, 1, "e")),
    "positron": (0, -1, "β^{+}", (0, 1, "e")),
    "β+": (0, -1, "β^{+}", (0, 1, "e")),
    "gamma": (0, 0, "γ", None),
    "γ": (0, 0, "γ", None),
    "ec": (0, -1, "EC", None),
    "capture": (0, -1, "EC", None),
}


def parse_nuclide(text):
    text = clean(text or "")
    match = re.match(r"^\s*([A-Za-z]+)\s*-?\s*(\d+)\s*$", text) or re.match(
        r"^\s*(\d+)\s*([A-Za-z]+)\s*$", text
    )
    if not match:
        return None
    first, second = match.groups()
    name, mass = (first, second) if not first.isdigit() else (second, first)
    element = find_element(name)
    if not element:
        return None
    return int(mass), element["z"]


def nuclide(canvas, x, y, a, z, symbol, size=15, colour=INK):
    canvas.text(x, y, symbol, size, "start", fill=colour, weight="bold")
    canvas.text(x - 2, y - size * 0.42, str(a), size * 0.62, "end", fill=colour)
    canvas.text(
        x - 2,
        y + size * 0.42,
        str(z).replace("-", "−"),
        size * 0.62,
        "end",
        fill=colour,
    )
    return x + text_width(symbol, size) * 1.05


def draw_decaychain(doc, body, line):
    opts, rows = start(doc, body, line, DECAY_KEYS)
    first = parse_nuclide(opts.get("start") or opts.get("nuclide"))
    if first is None:
        doc.report.error(
            line.where, "decaychain needs the starting nuclide, like 'start: U-238'"
        )
        return
    steps = []
    for ln in rows:
        for piece in split_items(ln.text, ",;"):
            key = piece.strip().lower().replace(" ", "")
            key = re.sub(r"(decay|emission)$", "", key)
            if key not in DECAYS:
                doc.report.error(
                    ln.where,
                    f"'{piece}' is not a decay (use alpha, beta, beta+, gamma)",
                )
                continue
            steps.append(DECAYS[key])
    if not steps:
        doc.report.error(
            line.where, "write the decays in order, like 'alpha, beta, beta'"
        )
        return
    style = choice(doc, opts, "style", ["chain", "equations"], "chain", line)
    chain = [first]
    for da, dz, _, _ in steps:
        a, z = chain[-1]
        a, z = a + da, z + dz
        if z < 1 or a < z or z > len(ELEMENTS):
            doc.report.error(line.where, "the decays take the nucleus out of range")
            return
        chain.append((a, z))

    def symbol(z):
        return ELEMENTS[z - 1]["symbol"]

    if style == "equations":
        canvas = new_canvas(doc, 420, 20 + 34 * len(steps))
        for k, (da, dz, mark, particle) in enumerate(steps):
            y = 26 + k * 34
            (a1, z1), (a2, z2) = chain[k], chain[k + 1]
            x = nuclide(canvas, 60, y, a1, z1, symbol(z1))
            canvas.arrow(x + 8, y, x + 40, y, INK, 1.3, 7)
            x = nuclide(canvas, x + 66, y, a2, z2, symbol(z2))
            canvas.text(x + 10, y, "+", 14)
            if particle:
                pa, pz, ps = particle
                nuclide(canvas, x + 44, y, pa, pz, ps)
            else:
                canvas.text(x + 30, y, mark, 15, "start", weight="bold")
        finish(doc, opts, line, canvas, DECAY_KEYS)
        return
    per_row = 5
    rows_n = (len(chain) + per_row - 1) // per_row
    canvas = new_canvas(doc, 480, rows_n * 62 + 12)
    for k, (a, z) in enumerate(chain):
        row, col = divmod(k, per_row)
        x = 34 + col * 92
        y = 34 + row * 62
        nuclide(canvas, x, y, a, z, symbol(z), 16, canvas.accent if k == 0 else INK)
        if k < len(steps):
            mark = steps[k][2]
            if col < per_row - 1:
                canvas.arrow(x + 32, y, x + 70, y, INK, 1.3, 7)
                canvas.text(x + 51, y - 10, mark, 11, weight="bold")
            else:
                canvas.path(
                    f"M{fmt(x + 34)},{fmt(y)} L{fmt(x + 44)},{fmt(y)} L{fmt(x + 44)},{fmt(y + 31)} L{fmt(30)},{fmt(y + 31)} L{fmt(30)},{fmt(y + 44)}",
                    "none",
                    INK,
                    1.3,
                )
                canvas.head(30, y + 50, 0, 1, 7, INK)
                canvas.text(x + 50, y + 18, mark, 11, "start", weight="bold")
    finish(doc, opts, line, canvas, DECAY_KEYS)


CONSTANTS = [
    ("c", "speed of light in a vacuum", "$c$", "2.99792458e8", "m s^-1", True),
    ("h", "Planck constant", "$h$", "6.62607015e-34", "J s", True),
    ("e", "elementary charge", "$e$", "1.602176634e-19", "C", True),
    ("me", "electron rest mass", "$m_e$", "9.1093837015e-31", "kg", False),
    ("mp", "proton rest mass", "$m_p$", "1.67262192369e-27", "kg", False),
    ("mn", "neutron rest mass", "$m_n$", "1.67492749804e-27", "kg", False),
    ("u", "unified atomic mass unit", "u", "1.66053906660e-27", "kg", False),
    ("na", "Avogadro constant", "$N_A$", "6.02214076e23", "mol^-1", True),
    ("k", "Boltzmann constant", "$k_B$", "1.380649e-23", "J K^-1", True),
    ("r", "molar gas constant", "$R$", "8.314462618", "J K^-1 mol^-1", True),
    ("f", "Faraday constant", "$F$", "96485.33212", "C mol^-1", True),
    ("g", "gravitational constant", "$G$", "6.67430e-11", "N m^2 kg^-2", False),
    ("gn", "standard acceleration of gravity", "$g$", "9.80665", "m s^-2", True),
    (
        "e0",
        "permittivity of free space",
        "$\\varepsilon_0$",
        "8.8541878128e-12",
        "F m^-1",
        False,
    ),
    (
        "mu0",
        "permeability of free space",
        "$\\mu_0$",
        "1.25663706212e-6",
        "N A^-2",
        False,
    ),
    ("ke", "Coulomb constant", "$k$", "8.9875517923e9", "N m^2 C^-2", False),
    (
        "sigma",
        "Stefan–Boltzmann constant",
        "$\\sigma$",
        "5.670374419e-8",
        "W m^-2 K^-4",
        True,
    ),
    ("b", "Wien displacement constant", "$b$", "2.897771955e-3", "m K", True),
    ("ev", "electronvolt", "eV", "1.602176634e-19", "J", True),
    (
        "vm",
        "molar volume of an ideal gas at 273.15 K and 100 kPa",
        "$V_m$",
        "22.71095464e-3",
        "m^3 mol^-1",
        True,
    ),
    ("kw", "ionic product of water at 298 K", "$K_w$", "1.0e-14", "mol^2 dm^-6", False),
]
CONSTANT_KEYS = FIGURE_KEYS | {"show", "figures", "place", "size", "style"}
CONSTANT_WORDS = {
    "speed of light": "c",
    "planck": "h",
    "charge": "e",
    "electron": "me",
    "proton": "mp",
    "neutron": "mn",
    "avogadro": "na",
    "boltzmann": "k",
    "gas": "r",
    "faraday": "f",
    "gravitational": "g",
    "gravity": "gn",
    "permittivity": "e0",
    "permeability": "mu0",
    "coulomb": "ke",
    "stefan": "sigma",
    "wien": "b",
    "electronvolt": "ev",
    "molar volume": "vm",
    "water": "kw",
}


def power_text(value, figures):
    if value == 0:
        return "0"
    power = int(math.floor(math.log10(abs(value))))
    mantissa = value / 10**power
    if figures:
        mantissa = round(mantissa, figures - 1)
        if abs(mantissa) >= 10:
            mantissa /= 10
            power += 1
        body = f"{mantissa:.{figures - 1}f}"
    else:
        body = repr(mantissa)
        body = f"{float(body):.12g}"
    if -2 <= power <= 4:
        exact = value if not figures else round(value, figures - 1 - power)
        return (
            f"{exact:.{max(0, (figures or 12) - 1 - power)}f}".rstrip("0").rstrip(".")
            if not figures
            else f"{exact:.{max(0, figures - 1 - power)}f}"
        )
    return f"{body} × 10^{power}"


def draw_constants(doc, body, line):
    opts, rows = start(doc, body, line, CONSTANT_KEYS)
    wanted = split_items(opts.get("show") or " ".join(ln.text for ln in rows), ",;")
    picked = []
    for item in wanted:
        key = item.strip().lower().replace(" ", "").replace("_", "")
        hit = next((c for c in CONSTANTS if c[0] == key), None)
        if not hit:
            hit = next(
                (
                    c
                    for word, k in CONSTANT_WORDS.items()
                    if word in item.lower()
                    for c in CONSTANTS
                    if c[0] == k
                ),
                None,
            )
        if not hit:
            doc.report.error(line.where, f"'{item}' is not in the constants list")
            continue
        if hit not in picked:
            picked.append(hit)
    if not wanted:
        picked = [
            c
            for c in CONSTANTS
            if c[0] in {"c", "h", "e", "me", "mp", "na", "k", "r", "g", "gn", "e0"}
        ]
    if not picked:
        return
    figures = opts.get("figures")
    digits = int(number(figures)) if figures and number(figures) else None
    if digits is not None and not 2 <= digits <= 10:
        doc.report.error(line.where, "figures must be from 2 to 10")
        digits = None
    out = [["Quantity", "Symbol", "Value", "Unit"]]
    for key, name, symbol, value, unit, exact in picked:
        number_text = power_text(float(value), digits) if digits else full_text(value)
        out.append([name[0].upper() + name[1:], symbol, number_text, unit])
    table_out(doc, opts, line, out, CONSTANT_KEYS, align="l c l l")


def full_text(value):
    mantissa, _, power = value.partition("e")
    if not power:
        return mantissa
    return f"{mantissa} × 10^{int(power)}"


SI_KEYS = FIGURE_KEYS | {"show", "range", "place", "size", "style"}
PREFIXES = [
    ("quetta", "Q", 30),
    ("ronna", "R", 27),
    ("yotta", "Y", 24),
    ("zetta", "Z", 21),
    ("exa", "E", 18),
    ("peta", "P", 15),
    ("tera", "T", 12),
    ("giga", "G", 9),
    ("mega", "M", 6),
    ("kilo", "k", 3),
    ("hecto", "h", 2),
    ("deca", "da", 1),
    ("deci", "d", -1),
    ("centi", "c", -2),
    ("milli", "m", -3),
    ("micro", "μ", -6),
    ("nano", "n", -9),
    ("pico", "p", -12),
    ("femto", "f", -15),
    ("atto", "a", -18),
    ("zepto", "z", -21),
    ("yocto", "y", -24),
    ("ronto", "r", -27),
    ("quecto", "q", -30),
]
BASE_UNITS = [
    ("time", "second", "s"),
    ("length", "metre", "m"),
    ("mass", "kilogram", "kg"),
    ("electric current", "ampere", "A"),
    ("thermodynamic temperature", "kelvin", "K"),
    ("amount of substance", "mole", "mol"),
    ("luminous intensity", "candela", "cd"),
]
DERIVED_UNITS = [
    ("frequency", "hertz", "Hz", "s^-1"),
    ("force", "newton", "N", "kg m s^-2"),
    ("pressure", "pascal", "Pa", "N m^-2 = kg m^-1 s^-2"),
    ("energy, work", "joule", "J", "N m = kg m^2 s^-2"),
    ("power", "watt", "W", "J s^-1 = kg m^2 s^-3"),
    ("electric charge", "coulomb", "C", "A s"),
    ("potential difference", "volt", "V", "J C^-1 = kg m^2 s^-3 A^-1"),
    ("resistance", "ohm", "Ω", "V A^-1 = kg m^2 s^-3 A^-2"),
    ("capacitance", "farad", "F", "C V^-1 = kg^-1 m^-2 s^4 A^2"),
    ("magnetic flux density", "tesla", "T", "Wb m^-2 = kg s^-2 A^-1"),
    ("magnetic flux", "weber", "Wb", "V s = kg m^2 s^-2 A^-1"),
    ("activity", "becquerel", "Bq", "s^-1"),
    ("absorbed dose", "gray", "Gy", "J kg^-1 = m^2 s^-2"),
    ("Celsius temperature", "degree Celsius", "°C", "K"),
]


def draw_siunits(doc, body, line):
    opts, _ = start(doc, body, line, SI_KEYS)
    show = choice(doc, opts, "show", ["prefixes", "base", "derived"], "prefixes", line)
    if show == "base":
        rows = [["Quantity", "Unit", "Symbol"]] + [
            [q[0].upper() + q[1:], u, s] for q, u, s in BASE_UNITS
        ]
        table_out(doc, opts, line, rows, SI_KEYS, align="l l c")
        return
    if show == "derived":
        rows = [["Quantity", "Unit", "Symbol", "In other units"]] + [
            [q[0].upper() + q[1:], u, s, d] for q, u, s, d in DERIVED_UNITS
        ]
        table_out(doc, opts, line, rows, SI_KEYS, align="l l c l")
        return
    span = choice(doc, opts, "range", ["common", "all"], "common", line)
    chosen = (
        PREFIXES
        if span == "all"
        else [p for p in PREFIXES if -15 <= p[2] <= 12 and p[2] not in {2, 1, -1}]
    )
    rows = [["Prefix", "Symbol", "Factor"]] + [[n, s, f"10^{p}"] for n, s, p in chosen]
    table_out(doc, opts, line, rows, SI_KEYS, align="l c l")


UNC_KEYS = FIGURE_KEYS | {"result", "unit", "method", "place", "size", "style"}
SAFE_FUNCS = {
    "sqrt": math.sqrt,
    "sin": lambda v: math.sin(math.radians(v)),
    "cos": lambda v: math.cos(math.radians(v)),
    "tan": lambda v: math.tan(math.radians(v)),
    "ln": math.log,
    "log": math.log10,
    "exp": math.exp,
}


def evaluate(node, names):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, names)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name):
        if node.id in names:
            return names[node.id]
        if node.id == "pi":
            return math.pi
        if node.id == "g" and "g" not in names:
            return 9.81
        raise ValueError(f"'{node.id}' is not one of the measured quantities")
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = evaluate(node.operand, names)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp):
        a, b = evaluate(node.left, names), evaluate(node.right, names)
        ops = {
            ast.Add: lambda: a + b,
            ast.Sub: lambda: a - b,
            ast.Mult: lambda: a * b,
            ast.Div: lambda: a / b,
            ast.Pow: lambda: a**b,
        }
        for kind, run in ops.items():
            if isinstance(node.op, kind):
                return run()
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in SAFE_FUNCS
        and len(node.args) == 1
    ):
        return SAFE_FUNCS[node.func.id](evaluate(node.args[0], names))
    raise ValueError(
        "the formula can use + - * / ^, brackets, sqrt, sin, cos, tan, ln, log and pi"
    )


def round_pair(value, error):
    if error <= 0 or not math.isfinite(error):
        return sig(value, 4), "0"
    power = int(math.floor(math.log10(error)))
    lead = error / 10**power
    places = -power + (1 if lead < 2 else 0)
    error_r = round(error, places)
    value_r = round(value, places)
    digits = max(0, places)
    return f"{value_r:.{digits}f}", f"{error_r:.{digits}f}"


def draw_uncertainty(doc, body, line):
    opts, rows = start(doc, body, line, UNC_KEYS)
    measured = []
    for ln in rows:
        text = clean(ln.text).replace("+/-", "±").replace("+-", "±")
        match = re.match(
            r"^\s*([A-Za-z]\w*)\s*[=:]\s*(-?[\d.]+(?:e-?\d+)?)\s*±\s*([\d.]+(?:e-?\d+)?)\s*(%?)\s*(.*)$",
            text,
        )
        if not match:
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write 'm = 25.0 ± 0.1 g')",
            )
            continue
        name, value, error, percent, unit = match.groups()
        value, error = float(value), float(error)
        if percent:
            error = abs(value) * error / 100
        measured.append(
            (name, value, error, unit.strip(), match.group(2), match.group(3))
        )
    if not measured:
        doc.report.error(
            line.where, "uncertainty needs measurements, like 'm = 25.0 ± 0.1 g'"
        )
        return
    method = choice(doc, opts, "method", ["simple", "quadrature"], "simple", line)
    out = [["Quantity", "Value", "Absolute uncertainty", "Percentage uncertainty"]]
    for name, value, error, unit, raw_v, raw_e in measured:
        share = f"{sig(100 * error / abs(value), 2)}%" if value else "–"
        out.append(
            [f"${name}$" + (f" / {unit}" if unit else ""), raw_v, f"± {raw_e}", share]
        )
    formula = (opts.get("result") or "").strip()
    note = None
    if formula:
        label, equals, expression = formula.partition("=")
        if not equals:
            label, expression = "result", formula
        label = label.strip() or "result"
        try:
            tree = ast.parse(expression.replace("^", "**").strip(), mode="eval")
            names = {m[0]: m[1] for m in measured}
            result = evaluate(tree, names)
            parts = []
            for name, value, error, *_ in measured:
                step = max(abs(value) * 1e-6, 1e-12)
                up = evaluate(tree, {**names, name: value + step})
                down = evaluate(tree, {**names, name: value - step})
                parts.append(abs((up - down) / (2 * step)) * error)
            total = (
                sum(parts)
                if method == "simple"
                else math.sqrt(sum(p * p for p in parts))
            )
        except (
            ValueError,
            SyntaxError,
            ZeroDivisionError,
            OverflowError,
            TypeError,
        ) as error:
            doc.report.error(line.where, f"cannot work out the result: {error}")
            return
        unit = (opts.get("unit") or "").strip()
        value_t, error_t = round_pair(result, total)
        share = f"{sig(100 * total / abs(result), 2)}%" if result else "–"
        out.append(
            [
                f"**{label}**" + (f" / {unit}" if unit else ""),
                f"**{value_t}**",
                f"**± {error_t}**",
                f"**{share}**",
            ]
        )
        note = f"{label} = ({value_t} ± {error_t}) {unit}".strip() + (
            ", uncertainties added in quadrature" if method == "quadrature" else ""
        )
    table_out(doc, opts, line, out, UNC_KEYS, align="l r r r", note=note)
