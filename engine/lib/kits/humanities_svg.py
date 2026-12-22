import html
import math
import re

from ..util import Options
from .drawing import COMMENT, n, parse_number, shade, tint

INK = "#141414"
MUTE = "#5d5d58"
GRID = "#e3e3dc"
HAIR = "#b9b9b2"
WARM = "#b5452f"
OCHRE = "#b7791f"
FS = 12.0
SERIES = ["#1f4e79", "#b5452f", "#2e7d6b", "#b7791f", "#6a4c93", "#3f7ca8", "#8c564b", "#5d5d58"]
MINUS = "−"


def esc(value):
    return html.escape(str(value), quote=False)


def attr(value):
    return html.escape(str(value), quote=True)


def num(value, places=1):
    if value is None:
        return ""
    text = f"{value:,.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in {"-0", ""}:
        text = "0"
    return text.replace("-", MINUS)


def tw(content, size=FS, bold=False):
    total = 0.0
    for char in str(content):
        if char in "il.,:;'|!()[]1 ":
            total += 0.3
        elif char in "mwMW%@":
            total += 0.85
        elif char.isupper() or char.isdigit():
            total += 0.62
        else:
            total += 0.5
    return total * size * (1.06 if bold else 1.0)


def wrap(content, limit, size=FS, bold=False):
    lines, current = [], ""
    for word in str(content).split():
        trial = f"{current} {word}".strip()
        if current and tw(trial, size, bold) > limit:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines or [""]


def el(name, content="", **values):
    parts = []
    for key, value in values.items():
        if value is None or value is False:
            continue
        if isinstance(value, float):
            value = n(round(value, 2))
        parts.append(f'{key.rstrip("_").replace("_", "-")}="{value}"')
    head = f"<{name} {' '.join(parts)}"
    return f"{head}>{content}</{name}>" if content != "" else f"{head}/>"


def rect(x, y, w, h, fill="none", stroke="none", sw=1.0, **extra):
    return el("rect", x=float(x), y=float(y), width=float(max(w, 0)), height=float(max(h, 0)), fill=fill, stroke=stroke, stroke_width=float(sw), **extra)


def line(x1, y1, x2, y2, stroke=INK, sw=1.0, dash=None, **extra):
    return el("line", x1=float(x1), y1=float(y1), x2=float(x2), y2=float(y2), stroke=stroke, stroke_width=float(sw), stroke_dasharray=dash, **extra)


def path(d, fill="none", stroke=INK, sw=1.0, dash=None, **extra):
    return el("path", d=d, fill=fill, stroke=stroke, stroke_width=float(sw), stroke_dasharray=dash, stroke_linejoin="round", stroke_linecap="round", **extra)


def circle(x, y, r, fill=INK, stroke="none", sw=1.0, **extra):
    return el("circle", cx=float(x), cy=float(y), r=float(r), fill=fill, stroke=stroke, stroke_width=float(sw), **extra)


def poly(points, fill=INK, stroke="none", sw=1.0, **extra):
    shown = " ".join(f"{n(round(x, 2))},{n(round(y, 2))}" for x, y in points)
    return el("polygon", points=shown, fill=fill, stroke=stroke, stroke_width=float(sw), stroke_linejoin="round", **extra)


def text(x, y, content, size=FS, anchor="start", weight=None, fill=INK, italic=False, halo=False, **extra):
    style = {}
    if halo:
        style = {"stroke": "#ffffff", "stroke_width": 3.0, "paint_order": "stroke", "stroke_linejoin": "round"}
    return el(
        "text",
        esc(content),
        x=float(x),
        y=float(y),
        font_size=float(size),
        text_anchor=None if anchor == "start" else anchor,
        font_weight=weight,
        font_style="italic" if italic else None,
        fill=fill,
        **style,
        **extra,
    )


def lines_of(x, y, rows, size=FS, step=None, anchor="start", weight=None, **extra):
    step = step or size * 1.25
    return "".join(text(x, y + index * step, row, size, anchor, weight, **extra) for index, row in enumerate(rows))


def arrow(x1, y1, x2, y2, color=INK, sw=1.1, size=6.0, both=False):
    angle = math.atan2(y2 - y1, x2 - x1)

    def head(x, y, turn):
        bx, by = x - size * math.cos(turn), y - size * math.sin(turn)
        wing = size * 0.42
        return poly([(x, y), (bx + wing * math.sin(turn), by - wing * math.cos(turn)), (bx - wing * math.sin(turn), by + wing * math.cos(turn))], color)

    sx = x1 + (size * 0.8 * math.cos(angle) if both else 0)
    sy = y1 + (size * 0.8 * math.sin(angle) if both else 0)
    ex, ey = x2 - size * 0.8 * math.cos(angle), y2 - size * 0.8 * math.sin(angle)
    out = line(sx, sy, ex, ey, color, sw) + head(x2, y2, angle)
    if both:
        out += head(x1, y1, angle + math.pi)
    return out


def svg(width, height, parts, title=""):
    style = f"width:100%;height:auto;display:block;font-family:inherit;font-size:{n(FS)}px"
    label = f"<title>{esc(title)}</title>" if title else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(round(width, 2))} {n(round(height, 2))}" style="{style}" role="img">{label}{"".join(parts)}</svg>'


def nice_step(span, count):
    raw = span / max(count, 1) if span > 0 else 1.0
    power = 10 ** math.floor(math.log10(raw))
    for factor in (1, 2, 2.5, 5, 10):
        if raw <= factor * power * 1.0001:
            return factor * power
    return 10 * power


def nice_range(low, high, count=5, zero=True):
    if zero:
        low, high = min(low, 0.0), max(high, 0.0)
    if high <= low:
        high = low + 1
    step = nice_step(high - low, count)
    start = math.floor(low / step + 1e-9) * step
    stop = math.ceil(high / step - 1e-9) * step
    return start, stop, step


def ticks_of(start, stop, step):
    values, value = [], start
    while value <= stop + step * 1e-6:
        values.append(round(value, 10))
        value += step
    return values


def plain_lines(rest):
    return [ln for ln in rest if ln.text.strip() and not COMMENT.match(ln.text)]


def options(doc, body, line_, keys):
    doc.ensure_section(line_)
    head, rest = doc.split_options(body, known=keys)
    opts = Options.parse(head, doc.report, line_.where)
    return opts, plain_lines(rest)


def numbers_in(content):
    values = []
    for part in re.split(r"\s*[,;\u060c\u061b]\s*|\s+(?=[-−–]?\d)", content.strip()):
        if not part.strip():
            continue
        value = parse_number(part.strip())
        if value is None:
            return None
        values.append(value)
    return values


def key_value(text_):
    name, colon, rest = text_.partition(":")
    if not colon or not name.strip():
        return None, None
    return name.strip(), rest.strip()


def choice(doc, opts, key, allowed, default, where):
    value = (opts.get(key) or default).strip().lower()
    if value not in allowed:
        doc.report.error(where, f"{key} must be one of: {', '.join(allowed)} (not '{value}')")
        return default
    return value


def colour_of(value):
    value = (value or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value.lower()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", value):
        return "#" + "".join(ch * 2 for ch in value[1:]).lower()
    return None


def ramp(accent, count):
    if count <= 1:
        return [accent]
    return [tint(accent, 0.78 - 0.78 * index / (count - 1)) if index < count - 1 else accent for index in range(count)]


def deep(accent):
    return shade(accent, 0.25)


def legend(items, width, y, size=FS - 1):
    widths = [24 + tw(label, size) + 18 for _, _, label in items]
    rows, used = [[]], 0.0
    for index, w in enumerate(widths):
        if used + w > width and rows[-1]:
            rows.append([])
            used = 0.0
        rows[-1].append(index)
        used += w
    parts = []
    for row_index, row in enumerate(rows):
        total = sum(widths[i] for i in row) - 18
        x = (width - total) / 2
        cy = y + row_index * 18
        for index in row:
            kind, colour, label = items[index]
            if kind == "bar":
                parts.append(rect(x + 2, cy - 5, 14, 10, colour))
            elif kind == "outline":
                parts.append(rect(x + 2, cy - 5, 14, 10, "none", colour, 1.3))
            elif kind == "dash":
                parts.append(line(x, cy, x + 18, cy, colour, 2, "5 3"))
            else:
                parts.append(line(x, cy, x + 18, cy, colour, 2))
                if kind == "dot":
                    parts.append(circle(x + 9, cy, 3, colour, "#ffffff", 1))
            parts.append(text(x + 24, cy + size * 0.35, label, size))
            x += widths[index]
    return "".join(parts), len(rows) * 18
