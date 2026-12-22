import html
import math
import re
from functools import lru_cache

from .. import fonts
from ..util import Options
from .drawing import mix, n, shade, tint

INK = "#141414"
GREY = "#5f5f5a"
SOFT = "#8a8a84"
RULE = "#bdbdb4"
WHITE = "#ffffff"
LINK = "#55554f"
SCALE = 86 / 520
COMMENT = re.compile(r"^\s*(%%|//(\s|$))")
NARROW = set("iljt.,;:'|!()[]{}f /\\-")
SLIM = set("rsI1\"`")
WIDE = set("mwMW@%")
BROAD = set("ABCDGHKNOQRUVXYZ&")


@lru_cache(maxsize=64)
def face(family, bold):
    try:
        from PIL import ImageFont
    except ImportError:
        return None
    names = [f"{family} Bold", family] if bold else [family]
    for name in names:
        try:
            path = fonts.find_system(name)
        except Exception:
            path = None
        if path and path.is_file():
            try:
                return ImageFont.truetype(str(path), 100), name == family and bold
            except OSError:
                continue
    ident = fonts.font_id(fonts.TWINS.get(family.lower(), family))
    files = fonts.PACKAGES / ident / "files"
    weight = 700 if bold else 400
    for suffix in ("woff2", "woff"):
        for weight_try in (weight, 400):
            path = files / f"{ident}-latin-{weight_try}-normal.{suffix}"
            if path.is_file():
                try:
                    return ImageFont.truetype(str(path), 100), bold and weight_try != weight
                except OSError:
                    continue
    return None


def guess(content, size, bold):
    total = 0.0
    for ch in content:
        if ch in NARROW:
            total += 0.3
        elif ch in SLIM:
            total += 0.4
        elif ch in WIDE:
            total += 0.86
        elif ch in BROAD or ch.isupper():
            total += 0.7
        elif ch.isdigit():
            total += 0.52
        else:
            total += 0.5
    return total * size * (1.08 if bold else 1.0)


@lru_cache(maxsize=8192)
def measure(family, content, size, bold=False):
    found = face(family, bool(bold))
    if found is None:
        return guess(content, size, bold)
    font, fake = found
    return font.getlength(content) * size / 100 * (1.07 if fake else 1.0) * 1.02


class Ink:
    def __init__(self, doc):
        family = fonts.parse_family(doc.cfg.get("font") or "Cambria")[0] or "Cambria"
        self.family = family
        self.accent = doc.cfg.get("accent") or "#1f4e79"
        self.deep = shade(self.accent, 0.3)

    def width(self, content, size, bold=False):
        return measure(self.family, content, float(size), bool(bold))

    def wrap(self, content, limit, size, bold=False):
        rows, current = [], ""
        for word in str(content).split():
            trial = f"{current} {word}".strip()
            if current and self.width(trial, size, bold) > limit:
                rows.append(current)
                current = word
            else:
                current = trial
            while self.width(current, size, bold) > limit and len(current) > 12:
                cut = len(current) - 1
                while cut > 6 and self.width(current[:cut] + "-", size, bold) > limit:
                    cut -= 1
                rows.append(current[:cut] + "-")
                current = current[cut:]
        if current:
            rows.append(current)
        return rows or [""]

    def widest(self, rows, size, bold=False):
        return max((self.width(row, size, bold) for row in rows), default=0.0)

    def tint(self, amount):
        return tint(self.accent, amount)


class Svg:
    def __init__(self):
        self.parts = []
        self.box = [math.inf, math.inf, -math.inf, -math.inf]

    def grow(self, x0, y0, x1, y1):
        self.box[0] = min(self.box[0], x0, x1)
        self.box[1] = min(self.box[1], y0, y1)
        self.box[2] = max(self.box[2], x0, x1)
        self.box[3] = max(self.box[3], y0, y1)

    def add(self, markup, *bounds):
        self.parts.append(markup)
        if bounds:
            self.grow(*bounds)

    def rect(self, x, y, w, h, fill="none", stroke=INK, sw=0.9, r=0.0, dash=None):
        extra = f' rx="{n(r)}"' if r else ""
        extra += f' stroke-dasharray="{dash}"' if dash else ""
        self.add(
            f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{n(sw)}"{extra}/>',
            x,
            y,
            x + w,
            y + h,
        )

    def line(self, x1, y1, x2, y2, stroke=LINK, sw=0.9, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(
            f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke="{stroke}" '
            f'stroke-width="{n(sw)}" stroke-linecap="round"{extra}/>',
            x1,
            y1,
            x2,
            y2,
        )

    def path(self, d, fill="none", stroke=LINK, sw=0.9, dash=None, bounds=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(
            f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{n(sw)}" '
            f'stroke-linejoin="round" stroke-linecap="round"{extra}/>',
            *(bounds or ()),
        )

    def polygon(self, points, fill="none", stroke=INK, sw=0.9):
        shown = " ".join(f"{n(x)},{n(y)}" for x, y in points)
        self.add(
            f'<polygon points="{shown}" fill="{fill}" stroke="{stroke}" stroke-width="{n(sw)}" '
            'stroke-linejoin="round"/>',
            min(x for x, _ in points),
            min(y for _, y in points),
            max(x for x, _ in points),
            max(y for _, y in points),
        )

    def circle(self, x, y, r, fill="none", stroke=INK, sw=0.9):
        self.add(
            f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{n(sw)}"/>',
            x - r,
            y - r,
            x + r,
            y + r,
        )

    def head(self, x, y, angle, color=LINK, size=6.5):
        wing = size * 0.42
        bx, by = x - size * math.cos(angle), y - size * math.sin(angle)
        left = (bx + wing * math.sin(angle), by - wing * math.cos(angle))
        right = (bx - wing * math.sin(angle), by + wing * math.cos(angle))
        self.polygon([(x, y), left, right], color, color, 0.5)

    def arrow(self, x1, y1, x2, y2, color=LINK, sw=0.9, size=6.5, both=False):
        angle = math.atan2(y2 - y1, x2 - x1)
        back = size * 0.8
        sx, sy = (x1 + back * math.cos(angle), y1 + back * math.sin(angle)) if both else (x1, y1)
        self.line(sx, sy, x2 - back * math.cos(angle), y2 - back * math.sin(angle), color, sw)
        self.head(x2, y2, angle, color, size)
        if both:
            self.head(x1, y1, angle + math.pi, color, size)

    def text(self, x, y, content, size=11.0, anchor="middle", weight=None, fill=INK, italic=False, ink=None, halo=False):
        attrs = f'x="{n(x)}" y="{n(y)}" font-size="{n(size)}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if weight:
            attrs += f' font-weight="{weight}"'
        if italic:
            attrs += ' font-style="italic"'
        attrs += f' fill="{fill}"'
        if halo:
            attrs += ' stroke="#ffffff" stroke-width="3" stroke-linejoin="round" paint-order="stroke"'
        width = ink.width(content, size, weight == "bold") if ink else len(content) * size * 0.5
        left = x - (width / 2 if anchor == "middle" else width if anchor == "end" else 0)
        self.add(
            f"<text {attrs}>{html.escape(str(content), quote=False)}</text>",
            left,
            y - size * 0.8,
            left + width,
            y + size * 0.25,
        )

    def lines(self, x, middle, rows, size=11.0, step=None, **style):
        step = step or size * 1.24
        top = middle - (len(rows) - 1) * step / 2 + size * 0.35
        for index, row in enumerate(rows):
            self.text(x, top + index * step, row, size, **style)

    def svg(self, pad=6.0):
        x0, y0, x1, y1 = self.box
        if x0 == math.inf:
            x0 = y0 = 0.0
            x1 = y1 = 10.0
        x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
        style = "width:100%;height:auto;display:block;font-family:inherit;overflow:visible"
        view = f"{n(x0)} {n(y0)} {n(x1 - x0)} {n(y1 - y0)}"
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" style="{style}" role="img">'
            f'{"".join(self.parts)}</svg>',
            x1 - x0,
        )


def read(doc, body, line_, keys):
    doc.ensure_section(line_)
    head, rest = doc.split_options(body, known=keys)
    opts = Options.parse(head, doc.report, line_.where)
    rest = [ln for ln in rest if ln.text.strip() and not COMMENT.match(ln.text)]
    return opts, rest


def show(doc, opts, line_, svg, keys, limit=100.0):
    markup, width = svg.svg()
    share = min(limit, max(30.0, width * SCALE))
    opts.finish(keys)
    doc.emit_figure(opts, line_, markup, "draw d2", f"{share:.1f}%")


def items_of(content):
    return [part.strip() for part in re.split(r"\s*[;\u061b]\s*", content or "") if part.strip()]


def split_head(content):
    match = re.match(r"^(.+?)\s*:(?:\s+(.*))?$", content.strip())
    if match and not re.search(r"\d$", match.group(1)) or match and match.group(2):
        return match.group(1).strip(), (match.group(2) or "").strip()
    name, bar, rest = content.partition("|")
    if bar:
        return name.strip(), rest.strip()
    return content.strip().rstrip(":").strip(), ""


def outline(rest):
    rows, widths = [], []
    for ln in rest:
        raw = ln.text.expandtabs(4).rstrip()
        indent = len(raw) - len(raw.lstrip())
        text = re.sub(r"^[-*+]\s+", "", raw.strip())
        while widths and indent < widths[-1]:
            widths.pop()
        if not widths or indent > widths[-1]:
            widths.append(indent)
        rows.append((len(widths) - 1, text, ln))
    return rows


def nest(rows, make):
    roots, stack = [], []
    for depth, text, ln in rows:
        node = make(text, ln)
        if node is None:
            continue
        node["kids"] = []
        del stack[depth:]
        if stack:
            stack[-1]["kids"].append(node)
        else:
            roots.append(node)
        stack.append(node)
    return roots


def walk(node):
    yield node
    for kid in node["kids"]:
        yield from walk(kid)


def ramp(ink, index, count, light=0.9, dark=0.5):
    if count <= 1:
        return ink.tint((light + dark) / 2)
    return ink.tint(light - (light - dark) * index / (count - 1))


def contrast(fill):
    value = fill.lstrip("#")
    red, green, blue = (int(value[i : i + 2], 16) for i in (0, 2, 4))
    return WHITE if 0.299 * red + 0.587 * green + 0.114 * blue < 140 else INK


def blend(a, b, amount):
    return mix(a, b, amount)


class Layout:
    def __init__(self, gap=18.0, rank=34.0, horizontal=False, hang=16.0, limit=600.0):
        self.gap, self.rank, self.horizontal, self.hang, self.limit = gap, rank, horizontal, hang, limit

    def along(self, node):
        return node["h"] if self.horizontal else node["w"]

    def across(self, node):
        return node["w"] if self.horizontal else node["h"]

    def span(self, node):
        kids = node["kids"]
        if not kids:
            return self.along(node)
        if node.get("hanging"):
            return max(self.along(node), node.get("pivot", min(node["w"] / 2, 14.0)) + self.hang + max(k["w"] for k in kids))
        total = sum(self.span(k) for k in kids) + self.gap * (len(kids) - 1)
        return max(self.along(node), total)

    def depths(self, roots):
        sizes = {}

        def visit(node, depth):
            node["depth"] = depth
            if not node.get("hung"):
                sizes[depth] = max(sizes.get(depth, 0.0), self.across(node))
            for kid in node["kids"]:
                kid["hung"] = bool(node.get("hanging"))
                visit(kid, depth + 1)

        for root in roots:
            visit(root, 0)
        starts, at = {}, 0.0
        for depth in sorted(sizes):
            starts[depth] = at
            at += sizes[depth] + self.rank
        return starts, sizes

    def place(self, node, left, starts, sizes):
        span = self.span(node)
        depth = node["depth"]
        if self.horizontal:
            node["x"] = starts[depth]
            node["y"] = left + (span - node["h"]) / 2
        elif node.get("hanging"):
            node["x"] = left
            node["y"] = starts[depth] + (sizes[depth] - node["h"]) / 2
        else:
            node["x"] = left + (span - node["w"]) / 2
            node["y"] = starts[depth] + (sizes[depth] - node["h"]) / 2
        if node.get("hanging"):
            spine = node["x"] + node.get("pivot", min(node["w"] / 2, 14.0))
            y = node["y"] + node["h"] + 12
            for kid in node["kids"]:
                kid["x"], kid["y"] = spine + self.hang, y
                y += kid["h"] + 9
            node["spine"] = spine
            return
        cursor = left + (span - (sum(self.span(k) for k in node["kids"]) + self.gap * (len(node["kids"]) - 1))) / 2
        for kid in node["kids"]:
            self.place(kid, cursor, starts, sizes)
            cursor += self.span(kid) + self.gap

    def run(self, roots):
        for root in roots:
            for node in walk(root):
                node["hanging"] = False
        while True:
            width = sum(self.span(r) for r in roots) + self.gap * 2 * (len(roots) - 1)
            if self.horizontal or width <= self.limit:
                break
            choices = [
                node
                for root in roots
                for node in walk(root)
                if node["kids"] and not node["hanging"] and all(not k["kids"] for k in node["kids"]) and len(node["kids"]) >= 2
            ]
            if not choices:
                break
            best = max(choices, key=lambda node: self.span(node) - max(node["w"], node.get("pivot", min(node["w"] / 2, 14.0)) + self.hang + max(k["w"] for k in node["kids"])))
            best["hanging"] = True
        starts, sizes = self.depths(roots)
        cursor = 0.0
        for root in roots:
            self.place(root, cursor, starts, sizes)
            cursor += self.span(root) + self.gap * 2

    def links(self, svg, node, outgoing=None, incoming=None, color=LINK, sw=0.9):
        kids = node["kids"]
        if not kids:
            return
        ox, oy = outgoing(node) if outgoing else self.exit(node)
        if node.get("hanging"):
            last = kids[-1]
            spine = node["spine"]
            svg.path(f"M{n(spine)},{n(oy)} V{n(last['y'] + last['h'] / 2)}", stroke=color, sw=sw)
            for kid in kids:
                mid = kid["y"] + kid["h"] / 2
                svg.path(f"M{n(spine)},{n(mid)} H{n(kid['x'])}", stroke=color, sw=sw)
            return
        ends = [incoming(kid) if incoming else self.entry(kid) for kid in kids]
        if self.horizontal:
            mid = ox + (min(x for x, _ in ends) - ox) / 2
            low, high = min([oy] + [y for _, y in ends]), max([oy] + [y for _, y in ends])
            svg.path(f"M{n(ox)},{n(oy)} H{n(mid)}", stroke=color, sw=sw)
            if high - low > 0.5:
                svg.path(f"M{n(mid)},{n(low)} V{n(high)}", stroke=color, sw=sw)
            for x, y in ends:
                svg.path(f"M{n(mid)},{n(y)} H{n(x)}", stroke=color, sw=sw)
            return
        mid = oy + (min(y for _, y in ends) - oy) / 2
        low, high = min([ox] + [x for x, _ in ends]), max([ox] + [x for x, _ in ends])
        svg.path(f"M{n(ox)},{n(oy)} V{n(mid)}", stroke=color, sw=sw)
        if high - low > 0.5:
            svg.path(f"M{n(low)},{n(mid)} H{n(high)}", stroke=color, sw=sw)
        for x, y in ends:
            svg.path(f"M{n(x)},{n(mid)} V{n(y)}", stroke=color, sw=sw)

    def exit(self, node):
        if self.horizontal:
            return node["x"] + node["w"], node["y"] + node["h"] / 2
        return node["x"] + node["w"] / 2, node["y"] + node["h"]

    def entry(self, node):
        if self.horizontal:
            return node["x"], node["y"] + node["h"] / 2
        return node["x"] + node["w"] / 2, node["y"]
