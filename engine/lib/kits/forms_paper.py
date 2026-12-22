import math
import re

from .forms import choose, fields_html, length, mm, num, page_box, quiet, read, size_of, used, whole
from .script import doc_writing, term

PAPER_KEYS = {"height", "fields"}
MINOR = "#c3c3bc"
MAJOR = "#8a8a84"
STAFF = "#55554f"


def area(doc, opts, line, default="page"):
    raw = (opts.get("height") or default).strip().lower()
    header = 12.0 if (opts.get("fields") or "").strip() else 0.0
    full = page_box(doc)[1] - header - 3
    if raw == "page":
        return full, True
    value = size_of(raw)
    if value is None or not 10 <= value <= full + 0.01:
        doc.report.error(line.where, f"height must be page or a length from 10mm to {int(full)}mm, not '{raw}'")
        return min(80.0, full), False
    return value, False


def svg(doc, width, height, inner, extra=""):
    return (
        f'<svg class="fm-pp-art" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {num(width)} {num(height)}" '
        f'width="{mm(doc, width)}" height="{mm(doc, height)}" aria-hidden="true">{extra}{inner}</svg>'
    )


def wrap(doc, opts, line, art, page, kind):
    top = fields_html(doc, opts, line)
    quiet(doc, f'<div class="fm fm-pp {kind}{" page" if page else ""}">{top}{art}</div>')


def lines_across(ys, x1, x2, colour, weight, dash=None):
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    body = "".join(f'<line x1="{num(x1)}" y1="{num(y)}" x2="{num(x2)}" y2="{num(y)}"/>' for y in ys)
    return f'<g stroke="{colour}" stroke-width="{weight}"{extra}>{body}</g>'


def lines_down(xs, y1, y2, colour, weight):
    body = "".join(f'<line x1="{num(x)}" y1="{num(y1)}" x2="{num(x)}" y2="{num(y2)}"/>' for x in xs)
    return f'<g stroke="{colour}" stroke-width="{weight}">{body}</g>'


def clip(name, width, height):
    return f'<defs><clipPath id="{name}"><rect width="{num(width)}" height="{num(height)}"/></clipPath></defs>'


class Kit:
    DIRS = {"lined", "squared", "dotgrid", "graphpaper", "isometric", "hexpaper", "polar", "staves", "handwriting", "cornell", "storyboard"}

    def dir_lined(self, args, body, line):
        keys = PAPER_KEYS | {"spacing", "margin"}
        opts, _ = read(self, body, line, keys)
        step = length(self, opts, "spacing", 8.0, 5, 20, line)
        margin = opts.flag("margin", True)
        height, page = area(self, opts, line)
        width = page_box(self)[0]
        art = lines_across([y * step for y in range(1, int(height // step) + 1) if y * step <= height - 0.5], 0, width, MAJOR, 0.18)
        if margin:
            art += lines_down([min(25.0, width * 0.14)], 0, height, "#d49a9a", 0.25)
        wrap(self, opts, line, svg(self, width, height, art), page, "lined")
        opts.finish(keys)

    def forms_grid(self, body, line, kind, default, major_default):
        keys = PAPER_KEYS | {"size", "major"}
        opts, _ = read(self, body, line, keys)
        step = length(self, opts, "size", default, 1, 30, line)
        major = length(self, opts, "major", major_default, 0, 100, line) if major_default else 0.0
        height, page = area(self, opts, line)
        width = page_box(self)[0]
        unit = major if major and major % step < 0.01 else step
        cols, rows = int(width // unit * unit / step + 0.001), int(height // unit * unit / step + 0.001)
        left, top = (width - cols * step) / 2, (height - rows * step) / 2 if not page else 0.0
        xs = [left + k * step for k in range(cols + 1)]
        ys = [top + k * step for k in range(rows + 1)]
        if kind == "dots":
            dots = "".join(f'<circle cx="{num(x)}" cy="{num(y)}" r="0.3"/>' for x in xs for y in ys)
            art = f'<g fill="#7d7d77">{dots}</g>'
        else:
            every = round(unit / step) if major else 0
            weak = [x for k, x in enumerate(xs) if not every or k % every]
            strong = [x for k, x in enumerate(xs) if every and not k % every]
            art = lines_down(weak, ys[0], ys[-1], MINOR, 0.12) + lines_across([y for k, y in enumerate(ys) if not every or k % every], xs[0], xs[-1], MINOR, 0.12)
            if every:
                art += lines_down(strong, ys[0], ys[-1], MAJOR, 0.28) + lines_across([y for k, y in enumerate(ys) if not k % every], xs[0], xs[-1], MAJOR, 0.28)
            else:
                art += f'<rect x="{num(xs[0])}" y="{num(ys[0])}" width="{num(xs[-1] - xs[0])}" height="{num(ys[-1] - ys[0])}" fill="none" stroke="{MINOR}" stroke-width="0.12"/>'
        wrap(self, opts, line, svg(self, width, height, art), page, kind)
        opts.finish(keys)

    def dir_squared(self, args, body, line):
        self.forms_grid(body, line, "squares", 5.0, 0)

    def dir_dotgrid(self, args, body, line):
        self.forms_grid(body, line, "dots", 5.0, 0)

    def dir_graphpaper(self, args, body, line):
        self.forms_grid(body, line, "graph", 2.0, 10.0)

    def dir_isometric(self, args, body, line):
        keys = PAPER_KEYS | {"size", "style"}
        opts, _ = read(self, body, line, keys)
        step = length(self, opts, "size", 10.0, 3, 30, line)
        style = choose(self, opts, "style", ["dots", "lines"], "dots", line)
        height, page = area(self, opts, line)
        width = page_box(self)[0]
        across = step * math.sqrt(3) / 2
        cols = int(width // across)
        left = (width - cols * across) / 2
        if style == "dots":
            dots = []
            for i in range(cols + 1):
                y = step / 2 * (i % 2)
                while y <= height + 0.01:
                    dots.append(f'<circle cx="{num(left + i * across)}" cy="{num(y)}" r="0.35"/>')
                    y += step
            art = f'<g fill="#6f6f69">{"".join(dots)}</g>'
        else:
            xs = [left + i * across for i in range(cols + 1)]
            slope = 1 / math.sqrt(3)
            reach = width * slope
            body_lines = []
            k = -math.ceil(reach / step) - 1
            while k * step <= height + reach + step:
                c = k * step - left * slope
                body_lines.append(f'<line x1="0" y1="{num(c)}" x2="{num(width)}" y2="{num(c + width * slope)}"/>')
                body_lines.append(f'<line x1="0" y1="{num(c + width * slope)}" x2="{num(width)}" y2="{num(c)}"/>')
                k += 1
            art = lines_down(xs, 0, height, MINOR, 0.14) + f'<g stroke="{MINOR}" stroke-width="0.14" clip-path="url(#fm-iso)">{"".join(body_lines)}</g>'
            art = clip("fm-iso", width, height) + art
        wrap(self, opts, line, svg(self, width, height, art), page, "isometric")
        opts.finish(keys)

    def dir_hexpaper(self, args, body, line):
        keys = PAPER_KEYS | {"size"}
        opts, _ = read(self, body, line, keys)
        side = length(self, opts, "size", 5.0, 2, 30, line)
        height, page = area(self, opts, line)
        width = page_box(self)[0]
        tall = math.sqrt(3) * side
        cols = int((width - side / 2) // (1.5 * side))
        left = (width - (cols * 1.5 * side + side / 2)) / 2 + side
        shapes = []
        for i in range(cols):
            cx = left + i * 1.5 * side
            cy = tall / 2 + (tall / 2 if i % 2 else 0)
            while cy - tall / 2 < height - 0.01:
                points = " ".join(f"{num(cx + side * math.cos(math.radians(a)))},{num(cy + side * math.sin(math.radians(a)))}" for a in range(0, 360, 60))
                shapes.append(f'<polygon points="{points}"/>')
                cy += tall
        art = clip("fm-hex", width, height) + f'<g fill="none" stroke="{MAJOR}" stroke-width="0.16" clip-path="url(#fm-hex)">{"".join(shapes)}</g>'
        wrap(self, opts, line, svg(self, width, height, art), page, "hexpaper")
        opts.finish(keys)

    def dir_polar(self, args, body, line):
        keys = {"rings", "step", "size", "labels"}
        opts, _ = read(self, body, line, keys)
        rings = whole(self, opts, "rings", 10, 2, 30, line)
        step = whole(self, opts, "step", 15, 5, 90, line)
        labels = opts.flag("labels", True)
        width = page_box(self)[0]
        size = length(self, opts, "size", min(width, 150.0), 40, min(width, page_box(self)[1] - 20), line)
        opts.finish(keys)
        pad = 7.0 if labels else 1.0
        radius = size / 2 - pad
        cx, cy = width / 2, size / 2
        circles = "".join(f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(radius * k / rings)}"/>' for k in range(1, rings + 1))
        spokes, words = [], []
        for angle in range(0, 360, step):
            x = cx + radius * math.cos(math.radians(angle))
            y = cy - radius * math.sin(math.radians(angle))
            spokes.append(f'<line x1="{num(cx)}" y1="{num(cy)}" x2="{num(x)}" y2="{num(y)}"/>')
            if labels and angle % max(step, 30 if step < 30 else step) == 0:
                tx = cx + (radius + 3.6) * math.cos(math.radians(angle))
                ty = cy - (radius + 3.6) * math.sin(math.radians(angle)) + 1.1
                words.append(f'<text x="{num(tx)}" y="{num(ty)}" text-anchor="middle">{angle}\u00b0</text>')
        art = (
            f'<g fill="none" stroke="{MINOR}" stroke-width="0.15">{circles}{"".join(spokes)}</g>'
            f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(radius)}" fill="none" stroke="{MAJOR}" stroke-width="0.28"/>'
            f'<g font-size="3" fill="#5d5d58">{"".join(words)}</g>'
        )
        quiet(self, f'<div class="fm fm-pp polar">{svg(self, width, size, art)}</div>')

    def dir_staves(self, args, body, line):
        keys = PAPER_KEYS | {"size", "count"}
        opts, _ = read(self, body, line, keys)
        staff = length(self, opts, "size", 8.0, 4, 20, line)
        height, page = area(self, opts, line)
        pitch = staff * 2.55
        count = whole(self, opts, "count", max(1, int((height + pitch - staff) // pitch)), 1, 40, line)
        width = page_box(self)[0]
        if not page:
            height = count * pitch - (pitch - staff) + 1
        gap = (height - count * staff) / count if page else pitch - staff
        ys = []
        for k in range(count):
            top = gap / 2 + k * (staff + gap) if page else 0.5 + k * pitch
            ys.extend(top + j * staff / 4 for j in range(5))
        art = lines_across(ys, 0, width, STAFF, 0.2)
        wrap(self, opts, line, svg(self, width, height, art), page, "staves")
        opts.finish(keys)

    def dir_handwriting(self, args, body, line):
        keys = PAPER_KEYS | {"size", "descenders"}
        opts, _ = read(self, body, line, keys)
        size = length(self, opts, "size", 10.0, 4, 40, line)
        tails = opts.flag("descenders", True)
        height, page = area(self, opts, line, "page")
        width = page_box(self)[0]
        accent = self.cfg.get("accent") or "#1f4e79"
        band = size * (1.5 if tails else 1.0)
        pitch = band + size * 0.55
        count = max(1, int((height + size * 0.55) // pitch))
        tops, mids, bases, lows = [], [], [], []
        for k in range(count):
            top = 0.5 + k * pitch
            tops.append(top)
            mids.append(top + size / 2)
            bases.append(top + size)
            if tails:
                lows.append(top + size * 1.5)
        art = (
            lines_across(tops, 0, width, MAJOR, 0.16)
            + lines_across(mids, 0, width, MAJOR, 0.16, "1.6 1.2")
            + lines_across(bases, 0, width, accent, 0.3)
            + (lines_across(lows, 0, width, MINOR, 0.16) if tails else "")
        )
        if not page:
            height = count * pitch - size * 0.55 + 1
        wrap(self, opts, line, svg(self, width, height, art), page, "handwriting")
        opts.finish(keys)

    def dir_cornell(self, args, body, line):
        keys = {"fields", "spacing", "summary"}
        opts, _ = read(self, body, line, keys)
        if opts.get("fields") is None:
            how = doc_writing(self)
            opts.pairs.append(["fields", f"{term(how, 'Topic')} *3, {term(how, 'Date')}"])
        given = (opts.get("fields") or "").strip().lower()
        if given in {"no", "none"}:
            opts.pairs = [pair for pair in opts.pairs if pair[0] != "fields"]
        step = length(self, opts, "spacing", 8.0, 5, 15, line)
        summary = length(self, opts, "summary", 55.0, 20, 120, line)
        top = fields_html(self, opts, line)
        opts.finish(keys)
        how = doc_writing(self)
        total = page_box(self)[1] - (13 if top else 0) - 4
        notes = total - summary
        count = int((notes - 9) // step)
        tail = int((summary - 9) // step)
        quiet(
            self,
            f'<div class="fm fm-cn page" style="--gap:{mm(self, step)}">{top}'
            f'<div class="fm-cn-main" style="height:{mm(self, notes)}"><div class="fm-cn-cue"><span>{term(how, "Cues")}</span></div>'
            f'<div class="fm-cn-notes"><span>{term(how, "Notes")}</span>{"<i></i>" * count}</div></div>'
            f'<div class="fm-cn-sum" style="height:{mm(self, summary)}"><span>{term(how, "Summary")}</span>{"<i></i>" * tail}</div></div>',
        )

    def dir_storyboard(self, args, body, line):
        keys = {"columns", "rows", "ratio", "lines", "numbers"}
        opts, rest = read(self, body, line, keys)
        columns = whole(self, opts, "columns", 3, 1, 5, line)
        rows = whole(self, opts, "rows", 2, 1, 12, line)
        raw = (opts.get("ratio") or "16:9").strip()
        found = re.fullmatch(r"(\d+(?:\.\d+)?)\s*[:/x]\s*(\d+(?:\.\d+)?)", raw)
        if not found or float(found.group(1)) <= 0 or float(found.group(2)) <= 0:
            self.report.error(line.where, f"ratio must look like 16:9 or 4:3, not '{raw}'")
            found = None
        ratio = f"{found.group(1)} / {found.group(2)}" if found else "16 / 9"
        ruled = whole(self, opts, "lines", 2, 0, 8, line)
        numbered = opts.flag("numbers", True)
        opts.finish(keys)
        captions = [ln.text.strip() for ln in used(rest)]
        frames = []
        for k in range(max(columns * rows, len(captions))):
            text = self.inline(captions[k], line) if k < len(captions) else ""
            number = f'<span class="fm-sb-no">{k + 1}</span>' if numbered else ""
            ruled_html = [f"<i><span>{text}</span></i>" if text and j == 0 else "<i></i>" for j in range(ruled)]
            words = f"<p>{text}</p>" if text and not ruled else ""
            frames.append(f'<div class="fm-sb-cell">{number}<div class="fm-sb-frame"></div>{words}{"".join(ruled_html)}</div>')
        quiet(self, f'<div class="fm fm-sb" style="--cols:{columns};--ratio:{ratio}">{"".join(frames)}</div>')
