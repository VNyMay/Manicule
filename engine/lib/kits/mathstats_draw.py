import html
import math
import re

from .mathstats_expr import FUNCTIONS, GREEK, num, pi_label
from .svgtools import INK, WHITE, Canvas, accent_of, fmt, mix, uid

GRID = "#e4e4e4"
GRID_MINOR = "#f0f0f0"
SOFT = "#5c5c5c"
SYMBOLS = [
    ("<=", "≤"),
    (">=", "≥"),
    ("!=", "≠"),
    ("+-", "±"),
    ("->", "→"),
    ("=>", "⇒"),
    ("~~", "≈"),
]
THIN = "\u2009"
WORDS = sorted(set(FUNCTIONS) | set(GREEK) | {"dx", "dy", "dt"}, key=len, reverse=True)
UPRIGHT = set(FUNCTIONS) | {"pi", "dx", "dy", "dt"}
TOKEN = re.compile(r"\s+|\d+(?:\.\d+)?|[A-Za-z]+(?:-[A-Za-z]{2,})+|[A-Za-z]+|\*\*|<=|>=|!=|\+-|->|=>|~~|.", re.S)
BINARY = {"~": "~", "+": "+", "-": "−", "=": "=", "<": "<", ">": ">", "≤": "≤", "≥": "≥", "≠": "≠", "±": "±", "→": "→", "⇒": "⇒", "≈": "≈", "×": "×"}
WIDTHS = {"i": 0.28, "l": 0.28, "j": 0.28, "f": 0.32, "t": 0.34, "r": 0.38, " ": 0.26, "1": 0.5, ".": 0.25, ",": 0.25, "(": 0.33, ")": 0.33, "|": 0.25, "−": 0.6, "+": 0.6, "=": 0.6, "m": 0.82, "w": 0.74, "M": 0.88, "W": 0.95}


def letter_runs(word):
    out, k = [], 0
    while k < len(word):
        hit = next((w for w in WORDS if word.startswith(w, k)), None)
        if hit and len(hit) > 1:
            out.append(hit)
            k += len(hit)
        else:
            out.append(word[k])
            k += 1
    return out


UNITS = {"mm", "cm", "m", "km", "g", "kg", "mg", "s", "ms", "min", "h", "ml", "mL", "l", "L", "N", "J", "W", "V", "A", "Hz", "Pa", "rad"}
STOP = {"do", "df", "at", "of", "or", "to", "is", "in", "on", "if", "as", "by", "an", "be", "no", "so", "it", "we"}


def is_word(token):
    if not token[:1].isalpha():
        return False
    if "-" in token:
        return True
    if token.lower() in STOP:
        return True
    if len(token) < 3 or token in WORDS:
        return False
    parts = letter_runs(token)
    if parts[0] in FUNCTIONS and len(parts) == 2 and (len(parts[1]) == 1 or parts[1] in GREEK):
        return False
    if all(part in GREEK or part in FUNCTIONS for part in parts):
        return False
    return True


def groups(text):
    for old, new in SYMBOLS:
        text = text.replace(old, new)
    text = text.replace("\u2212", "-").replace("**", "^").replace("\u00b7", "*")
    out = []
    for tok in TOKEN.findall(text):
        if tok[:1].isalpha() and not is_word(tok) and tok not in UNITS:
            out += letter_runs(tok)
        else:
            out.append(tok)
    return out


def take_group(tokens, at):
    while at < len(tokens) and tokens[at].isspace():
        at += 1
    if at >= len(tokens):
        return [], at
    if tokens[at] in "({":
        depth, end = 0, at
        while end < len(tokens):
            if tokens[end] in "({":
                depth += 1
            elif tokens[end] in ")}":
                depth -= 1
                if depth == 0:
                    break
            end += 1
        return tokens[at + 1 : end], end + 1
    if tokens[at] == "-":
        inner, after = take_group(tokens, at + 1)
        return ["-"] + inner, after
    return [tokens[at]], at + 1


def runs(text, level=0):
    tokens = groups(text) if isinstance(text, str) else list(text)
    out, at, previous, spaced = [], 0, None, False

    def put(piece, italic, kind):
        nonlocal previous, spaced
        if spaced and (kind == "word" or previous == "word") and out:
            out.append([" ", False, level])
        elif previous == "func" and kind in {"var", "num", "word"}:
            out.append(["\u2009", False, level])
        out.append([piece, italic, level])
        previous, spaced = kind, False

    while at < len(tokens):
        token = tokens[at]
        if token.isspace():
            spaced = True
            at += 1
            continue
        if token in {"^", "_"}:
            inner, at = take_group(tokens, at + 1)
            out += runs(inner, level + (1 if token == "^" else -1))
            previous, spaced = "atom", False
            continue
        if token == "*":
            nxt = next((t for t in tokens[at + 1 :] if not t.isspace()), "")
            if previous == "num" and nxt[:1].isdigit():
                out.append([" \u00d7 ", False, level])
                previous = "op"
            at += 1
            spaced = False
            continue
        if token[:1].isdigit():
            put(token, False, "num")
            at += 1
            continue
        if token in {"sqrt", "abs"}:
            inner, at = take_group(tokens, at + 1)
            if token == "abs":
                put("|", False, "open")
                out += runs(inner, level)
                out.append(["|", False, level])
            elif len(inner) == 1 and inner[0].isalnum():
                put("\u221a", False, "open")
                out += runs(inner, level)
            else:
                put("\u221a(", False, "open")
                out += runs(inner, level)
                out.append([")", False, level])
            previous = "atom"
            continue
        if token[:1].isalpha():
            if spaced and previous == "num" and token in UNITS:
                out.append([" " + token, False, level])
                previous, spaced = "word", False
                at += 1
                continue
            if is_word(token) or token == "\u03c0":
                put(token, False, "word" if token != "\u03c0" else "var")
            elif token in GREEK:
                put(GREEK[token], token != "pi", "var")
            elif token in FUNCTIONS:
                put(token, False, "func")
            elif token in UPRIGHT:
                put(token, False, "atom")
            else:
                put(token, True, "var")
            at += 1
            continue
        if token in BINARY:
            sign = BINARY[token]
            if previous in {None, "op", "open", "func", "word"} and token in {"-", "+"} or level:
                out.append([sign, False, level])
            else:
                out.append([f" {sign} ", False, level])
            previous, spaced = "op", False
            at += 1
            continue
        if token in {",", ":", ";"}:
            out.append([token + " ", False, level])
            previous, spaced = "op", False
            at += 1
            continue
        put(token, False, "open" if token in "([{" else "atom")
        at += 1
    merged = []
    for text_, italic, lvl in out:
        if merged and merged[-1][1] == italic and merged[-1][2] == lvl:
            merged[-1][0] += text_
        else:
            merged.append([text_, italic, lvl])
    return merged


def char_width(ch):
    if ch in WIDTHS:
        return WIDTHS[ch]
    if ch.isupper():
        return 0.68
    if ch.isdigit():
        return 0.5
    return 0.5


def run_width(pieces, size):
    total = 0.0
    for text_, italic, level in pieces:
        scale = 0.72 ** abs(level)
        total += sum(char_width(ch) for ch in text_) * size * scale
    return total


def mwidth(text, size=11):
    return run_width(runs(text), size)


def tspans(pieces, size):
    out, current = [], 0.0
    for text_, italic, level in pieces:
        target = -size * 0.38 * level if level > 0 else size * 0.3 * -level
        delta = target - current
        current = target
        attrs = ""
        if delta:
            attrs += f' dy="{fmt(delta)}"'
        if level:
            attrs += f' font-size="{fmt(size * 0.72 ** abs(level))}"'
        if italic:
            attrs += ' font-style="italic"'
        body = html.escape(text_)
        out.append(f"<tspan{attrs}>{body}</tspan>" if attrs else body)
    if current:
        out.append(f'<tspan dy="{fmt(-current)}">​</tspan>')
    return "".join(out)


def mtext(canvas, x, y, text, size=11, anchor="middle", fill=INK, weight=None, halo=False, plain=False, angle=0):
    pieces = [[text, False, 0]] if plain else runs(text)
    attrs = f'x="{fmt(x)}" y="{fmt(y + size * 0.35)}" font-size="{fmt(size)}" text-anchor="{anchor}" fill="{fill}"'
    if angle:
        attrs += f' transform="rotate({fmt(angle)} {fmt(x)} {fmt(y)})"'
    if weight:
        attrs += f' font-weight="{weight}"'
    if halo:
        attrs += ' stroke="#fff" stroke-width="3.4" paint-order="stroke" stroke-linejoin="round"'
    canvas.add(f'<text {attrs} xml:space="preserve">{tspans(pieces, size)}</text>')
    return run_width(pieces, size)


def stacked(canvas, x, y, top, bottom, size=10, fill=INK, anchor="middle"):
    small = size * 0.86
    width = max(mwidth(top, small), mwidth(bottom, small)) + 2
    left = {"middle": x - width / 2, "start": x, "end": x - width}[anchor]
    mid = left + width / 2
    mtext(canvas, mid, y - small * 0.62, top, small, fill=fill)
    canvas.line(left, y, left + width, y, fill, 0.7)
    mtext(canvas, mid, y + small * 0.66, bottom, small, fill=fill)
    return width


def value_width(text, size):
    if "/" in text:
        top, _, bottom = text.partition("/")
        return max(mwidth(top.lstrip("−-"), size * 0.86), mwidth(bottom, size * 0.86)) + 2 + (size * 0.55 if text.startswith(("−", "-")) else 0)
    return mwidth(text, size)


def value_text(canvas, x, y, text, size=10, fill=INK, anchor="middle"):
    width = value_width(text, size)
    left = {"middle": x - width / 2, "start": x, "end": x - width}[anchor]
    if "/" not in text:
        mtext(canvas, left, y, text, size, "start", fill)
        return width
    top, _, bottom = text.partition("/")
    if top.startswith(("−", "-")):
        mtext(canvas, left, y, "−", size, "start", fill)
        left += size * 0.55
        top = top[1:]
    stacked(canvas, left, y, top, bottom, size, fill, "start")
    return width


def pair_width(a, b, size):
    return value_width(a, size) + value_width(b, size) + size * 1.2


def pair_text(canvas, x, y, a, b, size=10, fill=INK, anchor="middle", halo=False):
    width = pair_width(a, b, size)
    left = {"middle": x - width / 2, "start": x, "end": x - width}[anchor]
    if halo:
        tall = size * (1.9 if "/" in a + b else 1.1)
        canvas.rect(left - 2, y - tall / 2, width + 4, tall, WHITE, "none", 0, opacity=0.9)
    mtext(canvas, left, y, "(", size * (1.25 if "/" in a + b else 1), "start", fill, plain=True)
    left += size * 0.36
    left += value_text(canvas, left, y, a, size, fill, "start")
    mtext(canvas, left, y, ",", size, "start", fill, plain=True)
    left += size * 0.48
    left += value_text(canvas, left, y, b, size, fill, "start")
    mtext(canvas, left + 0.5, y, ")", size * (1.25 if "/" in a + b else 1), "start", fill, plain=True)
    return width


class Labels:
    def __init__(self, box):
        self.box, self.taken, self.placed = box, [], []

    def free(self, rect, inside=True):
        left, top, right, bottom = self.box
        x0, y0, x1, y1 = rect
        slack = 2 if inside else 30
        if x0 < left - slack or x1 > right + slack or y0 < top - slack or y1 > bottom + slack:
            return False
        pad = 2.5
        return all(x1 + pad < a or x0 - pad > c or y1 + pad < b or y0 - pad > d for a, b, c, d in self.taken)

    def block(self, rect):
        self.taken.append(rect)

    def block_point(self, x, y, r=4):
        self.taken.append((x - r, y - r, x + r, y + r))

    def place(self, x, y, width, height, gap=7, order=None, inside=True):
        spots = order or ["ne", "nw", "se", "sw", "n", "s", "e", "w"]
        for reach in (1, 1.9, 2.8):
            g = gap * reach if gap else 4 * (reach - 1)
            for spot in spots:
                dx = {"e": g, "w": -g - width, "n": -width / 2, "s": -width / 2, "ne": g - 2, "nw": -g - width + 2, "se": g - 2, "sw": -g - width + 2}[spot]
                dy = {"n": -g - height, "s": g, "e": -height / 2, "w": -height / 2, "ne": -g - height + 2, "nw": -g - height + 2, "se": g - 2, "sw": g - 2}[spot]
                rect = (x + dx, y + dy, x + dx + width, y + dy + height)
                if self.free(rect, inside):
                    self.taken.append(rect)
                    self.placed.append(rect)
                    return rect
        return None


def axis_values(low, high, step):
    first = math.ceil(low / step - 1e-9)
    last = math.floor(high / step + 1e-9)
    return [i * step for i in range(first, last + 1)]


def pick_step(low, high, target=8):
    span = high - low
    if span <= 0:
        return 1.0
    raw = span / max(target, 1)
    power = 10 ** math.floor(math.log10(raw))
    return next((m * power for m in (1, 2, 5, 10) if m * power >= raw * 0.999), 10 * power)


class Frame:
    def __init__(self, canvas, box, xrange, yrange):
        self.canvas, self.box = canvas, box
        self.x0, self.x1 = xrange
        self.y0, self.y1 = yrange
        self.labels = Labels(box)
        self.later = []
        self.ticks = []

    def block_points(self, points, every=3, radius=2.5):
        for x, y in points[::every]:
            self.labels.taken.append((x - radius, y - radius, x + radius, y + radius))

    def finish(self):
        for job in self.later:
            job()
        self.later = []

    def px(self, x):
        left, _, right, _ = self.box
        return left + (x - self.x0) / (self.x1 - self.x0) * (right - left)

    def py(self, y):
        _, top, _, bottom = self.box
        return bottom - (y - self.y0) / (self.y1 - self.y0) * (bottom - top)

    def unit_x(self):
        return (self.box[2] - self.box[0]) / (self.x1 - self.x0)

    def unit_y(self):
        return (self.box[3] - self.box[1]) / (self.y1 - self.y0)

    def clip(self, pad=0):
        left, top, right, bottom = self.box
        name = uid("msclip")
        self.canvas.add(
            f'<clipPath id="{name}"><rect x="{fmt(left - pad)}" y="{fmt(top - pad)}" '
            f'width="{fmt(right - left + 2 * pad)}" height="{fmt(bottom - top + 2 * pad)}"/></clipPath>'
        )
        return f'clip-path="url(#{name})"'

    def axes(self, xlabel="x", ylabel="y", grid=True, xstep=None, ystep=None, xnames=None, ynames=None, labels=True, minor=False):
        canvas = self.canvas
        left, top, right, bottom = self.box
        xstep = xstep or pick_step(self.x0, self.x1, 10)
        ystep = ystep or pick_step(self.y0, self.y1, 8)
        xs = axis_values(self.x0, self.x1, xstep)
        ys = axis_values(self.y0, self.y1, ystep)
        ax = self.px(0) if self.x0 <= 0 <= self.x1 else left
        ay = self.py(0) if self.y0 <= 0 <= self.y1 else bottom
        if grid:
            if minor:
                for value in axis_values(self.x0, self.x1, xstep / 5):
                    canvas.line(self.px(value), top, self.px(value), bottom, GRID_MINOR, 0.4)
                for value in axis_values(self.y0, self.y1, ystep / 5):
                    canvas.line(left, self.py(value), right, self.py(value), GRID_MINOR, 0.4)
            for value in xs:
                canvas.line(self.px(value), top, self.px(value), bottom, GRID, 0.55)
            for value in ys:
                canvas.line(left, self.py(value), right, self.py(value), GRID, 0.55)
        canvas.arrow(left - 4, ay, right + 9, ay, INK, 0.9, 5.5)
        canvas.arrow(ax, bottom + 4, ax, top - 9, INK, 0.9, 5.5)
        size = 9.5
        jobs = []
        if labels:
            for value in xs:
                x = self.px(value)
                canvas.line(x, ay - 2.2, x, ay + 2.2, INK, 0.8)
                if abs(x - ax) < 3:
                    continue
                text = xnames(value) if xnames else num(value)
                jobs.append((x, ay + 10.5, text, "middle"))
            for value in ys:
                y = self.py(value)
                canvas.line(ax - 2.2, y, ax + 2.2, y, INK, 0.8)
                if abs(y - ay) < 3:
                    continue
                text = ynames(value) if ynames else num(value)
                jobs.append((ax - 5, y, text, "end"))
            if self.x0 <= 0 <= self.x1 and self.y0 <= 0 <= self.y1:
                jobs.append((ax - 5, ay + 9.5, "0", "end"))
        for x, y, text, anchor in jobs:
            width = mwidth(text, size)
            left = x - width / 2 if anchor == "middle" else x - width
            self.labels.taken.append((left - 1.5, y - 5.5, left + width + 1.5, y + 5.5))
            self.ticks.append((left, y - 4.5, left + width, y + 4.5))
            self.later.append(lambda x=x, y=y, text=text, anchor=anchor: mtext(canvas, x, y, text, size, anchor, halo=True))
        if xlabel:
            mtext(canvas, right + 12, ay - 9, xlabel, 11, "end")
            self.labels.taken.append((right - mwidth(xlabel, 11), ay - 16, right + 14, ay - 2))
        if ylabel:
            mtext(canvas, ax + 7, top - 9, ylabel, 11, "start")
            self.labels.taken.append((ax + 5, top - 16, ax + 9 + mwidth(ylabel, 11), top - 2))
        return ax, ay


def span_of(text):
    from .mathstats_expr import constant, normal_text

    if text is None:
        return None
    parts = re.split(r"\s*(?:\bto\b|\.\.|,|;)\s*", normal_text(text).strip())
    if len(parts) != 2:
        return None
    low, high = constant(parts[0]), constant(parts[1])
    if low is None or high is None or low >= high:
        return None
    return low, high


def new_canvas(compiler, width, height):
    return Canvas(width, height, accent_of(compiler))


def tint(canvas, amount=0.22):
    return mix(canvas.accent, amount)


def polyline(points):
    return "M" + " L".join(f"{fmt(x)},{fmt(y)}" for x, y in points)


def curve_pieces(frame, fn, low, high, count=900, jump=None):
    span = frame.y1 - frame.y0
    jump = jump or 0.9 * span
    pieces, current, previous = [], [], None
    for i in range(count + 1):
        x = low + (high - low) * i / count
        y = fn(x)
        if y is None or abs(y) > 1e6 * max(1.0, span):
            if current:
                pieces.append(current)
            current, previous = [], None
            continue
        if previous is not None and abs(y - previous) > jump and (abs(y) > span or abs(previous) > span):
            pieces.append(current)
            current = []
        y_draw = max(min(y, frame.y1 + 3 * span), frame.y0 - 3 * span)
        current.append((frame.px(x), frame.py(y_draw)))
        previous = y
    if current:
        pieces.append(current)
    return [piece for piece in pieces if len(piece) > 1]


def draw_curve(canvas, frame, fn, low, high, color, width=1.7, dash=None, clip=None, count=900):
    clip = clip or frame.clip()
    for piece in curve_pieces(frame, fn, low, high, count):
        canvas.path(polyline(piece), "none", color, width, dash, extra=clip)
        left, top, right, bottom = frame.box
        frame.block_points([(x, y) for x, y in piece if left - 2 <= x <= right + 2 and top - 2 <= y <= bottom + 2], 2, 3)
    return clip


STYLES = [("accent", None, 1.8), ("ink", None, 1.5), ("ink", "6 3.5", 1.5), ("accent", "6 3.5", 1.6), ("grey", None, 1.5), ("grey", "2 2.5", 1.5)]


def style_of(canvas, index):
    color, dash, width = STYLES[index % len(STYLES)]
    return {"accent": canvas.accent, "ink": INK, "grey": SOFT}[color], dash, width


def legend(canvas, x, y, items, size=10):
    for color, dash, label, kind in items:
        if kind == "dot":
            canvas.circle(x + 9, y, 3, color, color, 1)
        elif kind == "ring":
            canvas.circle(x + 9, y, 3, WHITE, color, 1.2)
        elif kind == "box":
            canvas.rect(x + 2, y - 5, 14, 10, color, INK, 0.6, opacity=0.5)
        else:
            canvas.line(x, y, x + 18, y, color, 1.8, dash)
        mtext(canvas, x + 23, y, label, size, "start")
        y += size * 1.6
    return y


def pi_names(value):
    return pi_label(value)


def degree_names(value):
    return num(value) + "°"


def html_math(text):
    out = []
    for piece, italic, level in runs(text):
        body = html.escape(piece)
        if italic:
            body = f"<i>{body}</i>"
        if level > 0:
            body = f"<sup>{body}</sup>"
        elif level < 0:
            body = f"<sub>{body}</sub>"
        out.append(body)
    return "".join(out)


def finish(compiler, opts, line, canvas, keys, cap=64.0):
    width = min(86.0, 86.0 * canvas.width / 480, cap * canvas.width / max(canvas.height, 1))
    compiler.emit_figure(opts, line, canvas.svg(), "draw", f"{width:.1f}%")
    opts.finish(keys)
