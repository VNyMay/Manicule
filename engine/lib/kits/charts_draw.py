import html
import math
import re

from .svgtools import uid

INK = "#141414"
MUTE = "#5d5d58"
GRID = "#e3e3dc"
HAIR = "#c9c9c2"
TRACK = "#ecece6"
RED = "#c0392b"
GREEN = "#2e7d32"
PALETTE = [
    "#1f4e79",
    "#c0392b",
    "#2e7d32",
    "#d98200",
    "#6a3d9a",
    "#141414",
    "#0e8a8a",
    "#8c564b",
]
DASH = ["", "7 3.5", "2 3", "9 3 2 3"]
FS = 12.0
COLOUR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$|^[a-zA-Z]{3,20}$")
NUMBER = re.compile(
    r"^\(?\s*([-−–+]?)\s*([$€£¥₹]?)\s*([-−–+]?)\s*(\d[\d,]*\.?\d*|\.\d+)"
    r"(?:[eE]([-+]?\d+))?\s*([kKmMbB]n?|bn)?\s*(%?)\s*\)?$"
)
SCALES = {"k": 1e3, "m": 1e6, "b": 1e9, "bn": 1e9}


def esc(value):
    return html.escape(str(value), quote=True)


def n(value):
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


def tw(text, size=FS):
    return len(str(text)) * size * 0.54


def value_of(text):
    text = str(text).strip().replace(" ", "").replace(" ", "")
    if not text:
        return None
    match = NUMBER.match(text)
    if not match:
        return None
    first, _, second, digits, power, scale, _ = match.groups()
    if "," in digits and not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", digits):
        return None
    number = float(digits.replace(",", ""))
    if power:
        number *= 10 ** int(power)
    number *= SCALES.get((scale or "").lower(), 1)
    if (
        text.startswith("(")
        and text.endswith(")")
        or any(s in "-−–" for s in first + second)
    ):
        number = -number
    return number


def rgb(color):
    color = color.strip().lstrip("#")
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    try:
        return tuple(int(color[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (31, 78, 121)


def mix(color, other, amount):
    a, b = rgb(color), rgb(other)
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def tint(color, amount):
    return mix(color, "#ffffff", amount)


def dark(color):
    red, green, blue = rgb(color)
    return (0.299 * red + 0.587 * green + 0.114 * blue) / 255 < 0.52


def palette(accent, given=None, count=8):
    base = [accent] + [c for c in PALETTE[1:] if c.lower() != accent.lower()]
    picked = [c for c in (given or []) if c]
    out = picked + base
    return [out[i % len(out)] for i in range(max(count, 1))]


def colour_list(text):
    found = []
    for part in re.split(r"\s*,\s*", text or ""):
        if part and COLOUR.match(part):
            found.append(part)
    return found


class Numbers:
    def __init__(self, decimals=None, prefix="", unit="", compact=None):
        self.decimals, self.prefix, self.unit, self.compact = (
            decimals,
            prefix,
            unit,
            compact,
        )

    def suffix(self):
        unit = self.unit
        if not unit:
            return ""
        return unit if not unit[0].isalpha() else f" {unit}"

    def plain(self, value, decimals=None):
        if decimals is None:
            decimals = self.decimals
        size = abs(value)
        if decimals is None:
            whole = abs(value - round(value)) < 1e-9
            decimals = 0 if whole or size >= 1000 else 1 if size >= 100 else 2
            body = f"{size:,.{decimals}f}"
            if "." in body:
                body = body.rstrip("0").rstrip(".")
        else:
            body = f"{size:,.{decimals}f}"
        negative = value < 0 and any(ch not in "0.," for ch in body)
        return ("−" if negative else ""), body

    def __call__(self, value, decimals=None, unit=True):
        sign, body = self.plain(value, decimals)
        return f"{sign}{self.prefix}{body}{self.suffix() if unit else ''}"

    def short(self, value, step=None, unit=True):
        unit = unit and len(self.unit) <= 2
        big = max(abs(value), abs(step or 0))
        if self.compact is not False and big >= 1e5:
            for size, mark in ((1e9, "bn"), (1e6, "m"), (1e3, "k")):
                if big >= size:
                    scaled = value / size
                    places = max(0, -math.floor(math.log10(step / size))) if step else 1
                    sign, body = self.plain(scaled, min(places, 2))
                    return f"{sign}{self.prefix}{body}{mark}{self.suffix() if unit else ''}"
        places = 0
        if step and step < 1:
            places = max(0, -math.floor(math.log10(step) + 1e-9))
        elif self.decimals is not None and not step:
            places = self.decimals
        sign, body = self.plain(value, places)
        return f"{sign}{self.prefix}{body}{self.suffix() if unit else ''}"


def nice_step(span, target):
    raw = span / max(target, 1)
    if raw <= 0:
        return 1.0
    power = 10 ** math.floor(math.log10(raw))
    fraction = raw / power
    return (
        1 if fraction < 1.5 else 2 if fraction < 3 else 5 if fraction < 7 else 10
    ) * power


class Scale:
    def __init__(
        self,
        low,
        high,
        size,
        target=5,
        fixed_low=None,
        fixed_high=None,
        flip=False,
        step=None,
    ):
        if low == high:
            low, high = low - 1, high + 1
        step = step or nice_step(high - low, target)
        self.step = step
        self.min = (
            fixed_low if fixed_low is not None else math.floor(low / step + 1e-9) * step
        )
        self.max = (
            fixed_high
            if fixed_high is not None
            else math.ceil(high / step - 1e-9) * step
        )
        if self.max <= self.min:
            self.max = self.min + step
        first = math.ceil(self.min / step - 1e-9)
        self.ticks = []
        value = first * step
        while value <= self.max + step * 1e-6:
            self.ticks.append(float(f"{value:.12g}"))
            first += 1
            value = first * step
        self.size, self.flip = size, flip

    def __call__(self, value):
        at = (value - self.min) / (self.max - self.min) * self.size
        return self.size - at if self.flip else at


def bump(step):
    power = 10 ** math.floor(math.log10(step) + 1e-9)
    fraction = round(step / power, 6)
    return (2 if fraction < 2 else 5 if fraction < 5 else 10) * power


def matched(low, high, count, size):
    low = min(low, 0.0)
    if high <= low:
        high = low + 1
    step = nice_step((high - low) / max(count, 1), 1)
    while True:
        start = math.floor(low / step + 1e-9) * step
        stop = start + count * step
        if stop >= high - 1e-9:
            return Scale(
                start,
                stop,
                size,
                step=step,
                fixed_low=start,
                fixed_high=stop,
                flip=True,
            )
        step = bump(step)


class Svg:
    def __init__(self, width, height, title="Chart"):
        self.width, self.height, self.title = width, height, title
        self.parts = []

    def add(self, markup):
        self.parts.append(markup)

    def line(self, x1, y1, x2, y2, stroke=INK, width=1.0, dash=None, cap=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        extra += f' stroke-linecap="{cap}"' if cap else ""
        self.add(
            f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke="{stroke}" stroke-width="{n(width)}"{extra}/>'
        )

    def rect(self, x, y, w, h, fill, stroke="none", width=1.0, extra=""):
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        line = (
            f' stroke="{stroke}" stroke-width="{n(width)}"' if stroke != "none" else ""
        )
        self.add(
            f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}"{line}{extra}/>'
        )

    def circle(self, x, y, r, fill, stroke="none", width=1.0, extra=""):
        line = (
            f' stroke="{stroke}" stroke-width="{n(width)}"' if stroke != "none" else ""
        )
        self.add(
            f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}"{line}{extra}/>'
        )

    def path(self, d, fill="none", stroke="none", width=1.0, dash=None, extra=""):
        line = (
            f' stroke="{stroke}" stroke-width="{n(width)}" stroke-linejoin="round"'
            if stroke != "none"
            else ""
        )
        line += f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="{fill}"{line}{extra}/>')

    def text(
        self,
        x,
        y,
        content,
        anchor="start",
        size=FS,
        fill=INK,
        weight=None,
        italic=False,
        halo=False,
        rotate=None,
    ):
        attrs = f'x="{n(x)}" y="{n(y)}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if size != FS:
            attrs += f' font-size="{n(size)}"'
        attrs += f' fill="{fill}"'
        if weight:
            attrs += f' font-weight="{weight}"'
        if italic:
            attrs += ' font-style="italic"'
        if halo:
            attrs += ' stroke="#fff" stroke-width="3" stroke-linejoin="round" paint-order="stroke"'
        if rotate is not None:
            attrs += f' transform="rotate({n(rotate)} {n(x)} {n(y)})"'
        self.add(f"<text {attrs}>{esc(content)}</text>")

    def clip(self, x, y, w, h):
        name = uid("chc")
        self.add(
            f'<defs><clipPath id="{name}"><rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"/></clipPath></defs>'
        )
        return name

    def markup(self):
        style = f"width:100%;height:auto;display:block;font-size:{n(FS)}px;font-family:inherit"
        head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(self.width)} {n(self.height)}" width="{n(self.width)}" height="{n(self.height)}" role="img" style="{style}">'
        return f"{head}<title>{esc(self.title)}</title>{''.join(self.parts)}</svg>"


def marker(svg, kind, x, y, color, size=3.4):
    s = size
    if kind == 1:
        svg.rect(x - s, y - s, 2 * s, 2 * s, color)
    elif kind == 2:
        svg.path(
            f"M{n(x)} {n(y - s * 1.2)}L{n(x + s * 1.1)} {n(y + s)}L{n(x - s * 1.1)} {n(y + s)}Z",
            color,
        )
    elif kind == 3:
        svg.path(
            f"M{n(x)} {n(y - s * 1.3)}L{n(x + s * 1.3)} {n(y)}L{n(x)} {n(y + s * 1.3)}L{n(x - s * 1.3)} {n(y)}Z",
            color,
        )
    else:
        svg.circle(x, y, s, color)


def legend_size(items, width):
    rows, used = [[]], 0.0
    sizes = [30 + tw(item["name"]) + 18 for item in items]
    for index, size in enumerate(sizes):
        if used + size > width and rows[-1]:
            rows.append([])
            used = 0.0
        rows[-1].append(index)
        used += size
    return rows, sizes


def legend_height(items, width):
    if not items:
        return 0
    rows, _ = legend_size(items, width)
    return len(rows) * 20 + 6


def legend(svg, items, x0, y0, width):
    rows, sizes = legend_size(items, width)
    for r, row in enumerate(rows):
        total = sum(sizes[i] for i in row) - 18
        x = x0 + (width - total) / 2
        y = y0 + r * 20 + 10
        for i in row:
            item = items[i]
            kind = item.get("kind", "box")
            if kind == "box":
                svg.rect(
                    x, y - 5, 14, 10, item["color"], item.get("stroke", "none"), 0.8
                )
            elif kind == "dot":
                svg.circle(x + 7, y, 4.2, item["color"])
            else:
                svg.line(x, y, x + 22, y, item["color"], 2, item.get("dash"))
                if item.get("mark") is not None:
                    marker(svg, item["mark"], x + 11, y, item["color"], 3.2)
            svg.text(x + 28, y + 4, item["name"])
            x += sizes[i]


def years(values):
    real = [v for v in values if v is not None]
    return bool(real) and all(
        abs(v - round(v)) < 1e-9 and 1000 <= v <= 2999 for v in real
    )


def value_axis(svg, scale, box, fmt, side="left", grid=True, title=None):
    left, top, pw, ph = box
    for tick in scale.ticks:
        label = fmt.short(tick, scale.step)
        if side in {"left", "right"}:
            y = top + scale(tick)
            if grid and side == "left":
                svg.line(left, y, left + pw, y, GRID, 0.8)
            x = left if side == "left" else left + pw
            sign = -1 if side == "left" else 1
            svg.line(x, y, x + 4 * sign, y, INK, 1)
            svg.text(x + 8 * sign, y + 4, label, "end" if side == "left" else "start")
        else:
            x = left + scale(tick)
            if grid:
                svg.line(x, top, x, top + ph, GRID, 0.8)
            svg.line(x, top + ph, x, top + ph + 4, INK, 1)
            svg.text(x, top + ph + 18, label, "middle")
    if side == "right":
        svg.line(left + pw, top, left + pw, top + ph, INK, 1.2)


def axis_lines(svg, box, left_line=True, bottom_line=True):
    left, top, pw, ph = box
    if left_line:
        svg.line(left, top, left, top + ph, INK, 1.2)
    if bottom_line:
        svg.line(left, top + ph, left + pw, top + ph, INK, 1.2)


def tick_width(scale, fmt):
    return max((tw(fmt.short(t, scale.step)) for t in scale.ticks), default=10)


def thin(labels, room, size=FS):
    widest = max((tw(t, size) for t in labels), default=0) + 8
    if not labels or room <= 0:
        return 1
    return max(1, math.ceil(widest / room))


def wrap_words(text, limit, size=FS):
    lines, current = [], ""
    for word in str(text).split():
        trial = f"{current} {word}".strip()
        if current and tw(trial, size) > limit:
            lines.append(current)
            current = word
        else:
            current = trial
    return (lines + [current]) if current else (lines or [""])


def keep_apart(values, gap, low, high):
    order = sorted(range(len(values)), key=lambda i: values[i])
    placed = list(values)
    floor = low
    for index in order:
        placed[index] = max(placed[index], floor)
        floor = placed[index] + gap
    ceiling = high
    for index in reversed(order):
        placed[index] = min(placed[index], ceiling)
        ceiling = placed[index] - gap
    return placed


def squarify(items, x, y, w, h):
    total = sum(v for v, _ in items)
    if total <= 0 or w <= 0 or h <= 0:
        return []
    scale = w * h / total
    rest = [(v * scale, key) for v, key in items if v > 0]
    out = []
    while rest:
        short = min(w, h)
        row, best = [], math.inf
        for area, key in rest:
            trial = row + [(area, key)]
            sum_area = sum(a for a, _ in trial)
            worst = max(
                max(short * short * a / sum_area**2, sum_area**2 / (short * short * a))
                for a, _ in trial
            )
            if worst > best and row:
                break
            row, best = trial, worst
        rest = rest[len(row) :]
        sum_area = sum(a for a, _ in row)
        if w >= h:
            col = sum_area / h if h else 0
            cy = y
            for area, key in row:
                cell = area / col if col else 0
                out.append((key, x, cy, col, cell))
                cy += cell
            x, w = x + col, w - col
        else:
            tall = sum_area / w if w else 0
            cx = x
            for area, key in row:
                cell = area / tall if tall else 0
                out.append((key, cx, y, cell, tall))
                cx += cell
            y, h = y + tall, h - tall
    return out


def sankey_layout(nodes, links, width, height, node_w=12, pad=10):
    names = list(nodes)
    ins = {name: [] for name in names}
    outs = {name: [] for name in names}
    for link in links:
        outs[link["from"]].append(link)
        ins[link["to"]].append(link)
    depth = {name: 0 for name in names}
    for _ in range(len(names) + 1):
        changed = False
        for link in links:
            if depth[link["to"]] < depth[link["from"]] + 1 and depth[
                link["from"]
            ] + 1 <= len(names):
                depth[link["to"]] = depth[link["from"]] + 1
                changed = True
        if not changed:
            break
    last = max(depth.values()) if depth else 0
    for name in names:
        if not outs[name] and ins[name]:
            depth[name] = last
    columns = [[name for name in names if depth[name] == k] for k in range(last + 1)]
    value = {
        name: max(
            sum(l["value"] for l in ins[name]), sum(l["value"] for l in outs[name])
        )
        for name in names
    }
    room = min(
        (height - pad * (len(col) - 1)) / max(sum(value[c] for c in col), 1e-9)
        for col in columns
        if col
    )
    step = (width - node_w) / max(last, 1)
    box = {}
    for k, col in enumerate(columns):
        y = 0.0
        for name in col:
            h = max(value[name] * room, 1.0)
            box[name] = [k * step, y, node_w, h]
            y += h + pad

    def centre(name):
        return box[name][1] + box[name][3] / 2

    def settle(col):
        col.sort(key=lambda name: box[name][1])
        y = 0.0
        for name in col:
            box[name][1] = max(box[name][1], y)
            y = box[name][1] + box[name][3] + pad
        overflow = y - pad - height
        if overflow > 0:
            y = height
            for name in reversed(col):
                box[name][1] = min(box[name][1], y - box[name][3])
                y = box[name][1] - pad

    for k, col in enumerate(columns):
        total = sum(box[c][3] for c in col) + pad * (len(col) - 1)
        offset = (height - total) / 2
        for name in col:
            box[name][1] += offset
    for _ in range(24):
        for col in columns[1:]:
            for name in col:
                weight = sum(l["value"] for l in ins[name])
                if weight:
                    target = (
                        sum(centre(l["from"]) * l["value"] for l in ins[name]) / weight
                    )
                    box[name][1] += (target - centre(name)) * 0.5
            settle(col)
        for col in reversed(columns[:-1]):
            for name in col:
                weight = sum(l["value"] for l in outs[name])
                if weight:
                    target = (
                        sum(centre(l["to"]) * l["value"] for l in outs[name]) / weight
                    )
                    box[name][1] += (target - centre(name)) * 0.5
            settle(col)
    out_at = {name: box[name][1] for name in names}
    in_at = {name: box[name][1] for name in names}
    for name in names:
        outs[name].sort(key=lambda l: centre(l["to"]))
        ins[name].sort(key=lambda l: centre(l["from"]))
    for name in names:
        for link in outs[name]:
            thick = link["value"] * room
            link["y0"] = out_at[name] + thick / 2
            out_at[name] += thick
            link["thick"] = thick
    for name in names:
        for link in ins[name]:
            link["y1"] = in_at[name] + link["thick"] / 2
            in_at[name] += link["thick"]
    return box, depth, last, value


def seats(total):
    if total <= 0:
        return [], 0.0
    rows = max(1, round(math.sqrt(total / 3.6)))
    radii = [0.42 + 0.58 * (r + 0.5) / rows for r in range(rows)]
    counts = [max(1, round(total * r / sum(radii))) for r in radii]
    counts[-1] += total - sum(counts)
    while counts[-1] < 1 and len(counts) > 1:
        counts.pop()
        radii.pop()
        counts[-1] += total - sum(counts)
    spots = []
    for radius, count in zip(radii, counts):
        for k in range(count):
            angle = math.pi * (1 - (k + 0.5) / count)
            spots.append((angle, radius))
    spots.sort(key=lambda spot: (-spot[0], spot[1]))
    ring = 0.58 / rows
    along = math.pi * radii[0] / counts[0]
    return spots, min(ring, along) * 0.42
