import random
import re
import zlib

from ..util import Options, paper_size
from .script import digits as numerals
from .script import ORDINALS, doc_writing, term, writing

COMMENT = re.compile(r"^\s*(%%|//(\s|$))")
WEIGHT = re.compile(r"^(.*?)\s*\*\s*(\d+(?:\.\d+)?)\s*$")
TALL = re.compile(r"^(.*?)\s*:\s*(\d+)\s*lines?\s*$", re.I)
SIZE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(mm|cm|in|pt)?\s*$", re.I)
UNITS = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72}
ASKED = re.compile(r"^(.*?[:?\u061f])\s+(.+)$")
TICK = re.compile(r"\[\s*[xX]?\s*\]")
GAP = re.compile(r"\[([^\[\]@^][^\[\]]*)\](?![(\[{])")
PAIR = re.compile(r"^(.*?)\s*(?:=|->)\s*(.*)$")
MARK = re.compile(r"^\[\s*([^\]]*?)\s*\]\s*(.*)$")
LEVEL = re.compile(r"^(.*?)\s*(?:\(\s*([\d.]+(?:\s*-\s*[\d.]+)?)\s*\)|\s([\d.]+(?:\s*-\s*[\d.]+)?))?\s*$")
OPS = {"+": "+", "add": "+", "plus": "+", "-": "-", "subtract": "-", "minus": "-", "x": "x", "*": "x", "times": "x", "multiply": "x", "\u00d7": "x", "/": "/", "divide": "/", "\u00f7": "/"}
SHOWN = {"+": "+", "-": "\u2212", "x": "\u00d7", "/": "\u00f7"}
SCALES = {
    "agree": ["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"],
    "agree4": ["Strongly disagree", "Disagree", "Agree", "Strongly agree"],
    "frequency": ["Never", "Rarely", "Sometimes", "Often", "Always"],
    "satisfaction": ["Very dissatisfied", "Dissatisfied", "Neutral", "Satisfied", "Very satisfied"],
    "quality": ["Poor", "Fair", "Good", "Very good", "Excellent"],
    "yes-no": ["Yes", "No"],
    "yes-no-unsure": ["Yes", "No", "Not sure"],
    "true-false": ["True", "False"],
    "1-5": ["1", "2", "3", "4", "5"],
    "1-10": [str(k) for k in range(1, 11)],
}
SCISSORS = (
    '<svg class="fm-snip" viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">'
    '<circle cx="5.5" cy="6.5" r="3"/><circle cx="5.5" cy="17.5" r="3"/><path d="M8.2 8.1 21 17.2M8.2 15.9 21 6.8"/></g></svg>'
)
EXERCISE_KEYS = {"title", "answers", "seed"}


def zoom(doc):
    try:
        size = float(doc.cfg.get("font-size", 11))
    except (TypeError, ValueError):
        size = 11.0
    return max(0.5, min(2.0, size / 12))


def page_box(doc):
    width, height = paper_size(doc.cfg)
    try:
        margin = float(doc.cfg.get("margins", 25))
    except (TypeError, ValueError):
        margin = 25.0
    return width - 2 * margin, height - 2 * margin


def mm(doc, value):
    return f"{value / zoom(doc):.3f}mm"


def num(value):
    return f"{value:.3f}".rstrip("0").rstrip(".")


def read(doc, body, line, keys):
    doc.ensure_section(line)
    head, rest = doc.split_options(body, known=keys)
    opts = Options.parse(head, doc.report, line.where)
    return opts, [ln for ln in rest if not COMMENT.match(ln.text)]


def used(rest):
    return [ln for ln in rest if ln.text.strip()]


NUMBERED = re.compile(r'(<(?:span|b|div|th|td)\b[^>]*class="(?:[^"]*\s)?(?:fm-n|fm-st-no|fm-fc-no|fm-sd-no|fm-gn|fm-mg-t)(?:\s[^"]*)?"[^>]*>)([\d.,/ ]+)(?=<)')
OPENING = re.compile(r'^<div class="fm\b[^>]*>')


def localised(doc, html):
    how = doc_writing(doc)
    if writing(doc, re.sub(r"<[^>]+>", " ", html)).rtl:
        opening = OPENING.match(html)
        if opening and " dir=" not in opening.group(0):
            html = opening.group(0)[:-1] + ' dir="rtl">' + html[opening.end() :]
    if how.digits != "western":
        html = NUMBERED.sub(lambda found: found.group(1) + numerals(found.group(2), how), html)
    return html


def quiet(doc, html):
    doc.emit("<!--WC-SKIP-->")
    doc.emit(localised(doc, html))
    doc.emit("<!--/WC-SKIP-->")


def listed(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " or " + items[-1]


def choose(doc, opts, key, allowed, default, line):
    raw = opts.get(key)
    value = (raw or default).strip().lower()
    if value not in allowed:
        doc.report.error(line.where, f"{key} must be {listed(allowed)}, not '{raw}'")
        return default
    return value


def whole(doc, opts, key, default, low, high, line):
    raw = opts.get(key)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(float(raw.strip()))
    except (ValueError, OverflowError):
        doc.report.error(line.where, f"{key} must be a whole number from {low} to {high}, not '{raw}'")
        return default
    if not low <= value <= high:
        doc.report.error(line.where, f"{key} must be from {low} to {high}, not {value}")
        return max(low, min(high, value))
    return value


def size_of(text, bare="mm"):
    found = SIZE.match(text or "")
    if not found:
        return None
    return float(found.group(1)) * UNITS[(found.group(2) or bare).lower()]


def length(doc, opts, key, default, low, high, line):
    raw = opts.get(key)
    if raw is None or not raw.strip():
        return default
    value = size_of(raw)
    if value is None:
        doc.report.error(line.where, f"{key} must be a length like 8mm or 1cm, not '{raw}'")
        return default
    if not low <= value <= high:
        doc.report.error(line.where, f"{key} must be between {num(low)}mm and {num(high)}mm")
        return max(low, min(high, value))
    return value


def seeded(opts, *parts):
    raw = (opts.get("seed") or "").strip()
    text = raw if raw else "\n".join(str(part) for part in parts)
    return random.Random(zlib.crc32(text.encode("utf-8")))


def shuffled(rng, items, avoid_same=True):
    order = list(range(len(items)))
    for _ in range(40):
        rng.shuffle(order)
        if not avoid_same or len(items) < 2 or order != sorted(order):
            break
    return order


def split_list(text):
    return [part.strip() for part in re.split(r"\s*[,;|\u060c\u061b]\s*", text or "") if part.strip()]


def title_html(doc, opts, line):
    title = (opts.get("title") or "").strip()
    return f'<div class="fm-title">{doc.inline(title, line)}</div>' if title else ""


def cell_spec(text):
    text = text.strip()
    tall = TALL.match(text)
    rows = int(tall.group(2)) if tall else 1
    text = tall.group(1) if tall else text.rstrip(":").strip()
    weight = WEIGHT.match(text)
    share = float(weight.group(2)) if weight else 1.0
    label = (weight.group(1) if weight else text).strip()
    return label, max(0.25, min(12.0, share)), max(1, min(20, rows))


def underline_row(doc, cells, line):
    spans = []
    for text in cells:
        label, share, _ = cell_spec(text)
        spans.append(f'<span class="fm-uf" style="flex:{num(share)} 1 0"><em>{doc.inline(label, line)}</em><i></i></span>')
    return f'<div class="fm-ufs">{"".join(spans)}</div>'


def fields_html(doc, opts, line):
    names = split_list(opts.get("fields"))
    return underline_row(doc, names, line) if names else ""


def tick_option(doc, text, shape, line):
    text = text.strip()
    other = text.endswith("...") or text.endswith("\u2026")
    text = text.rstrip(".\u2026").strip() if other else text
    tail = "<i class=\"fm-other\"></i>" if other else ""
    return f'<span class="fm-opt"><i class="fm-mark {shape}"></i><span>{doc.inline(text, line)}</span>{tail}</span>'


def scale_of(doc, opts, default, line):
    raw = (opts.get("scale") or default).strip()
    if raw.lower() in SCALES:
        how = doc_writing(doc)
        shown = Scale(term(how, word) for word in SCALES[raw.lower()])
        shown.english = SCALES[raw.lower()]
        return shown
    found = re.fullmatch(r"(\d+)\s*-\s*(\d+)", raw)
    if found:
        low, high = int(found.group(1)), int(found.group(2))
        if 0 <= low < high and high - low <= 10:
            return [str(k) for k in range(low, high + 1)]
    items = split_list(raw)
    if len(items) >= 2:
        return items[:10]
    doc.report.error(line.where, f"scale must be {listed(sorted(SCALES))} or a list like Never, Sometimes, Often")
    return SCALES.get(default) or split_list(default)


def rating_table(doc, rows, scale, line, numbered, mark, picks, head):
    wide = max(len(word) for word in scale) > 3
    cols = "".join(f'<col style="width:{"16mm" if wide else "9mm"}">' for _ in scale)
    heads = "".join(f"<th>{doc.inline(word, line)}</th>" for word in scale)
    body = []
    for index, (text, pick) in enumerate(zip(rows, picks)):
        number = f'<span class="fm-n">{index + 1}.</span>' if numbered else ""
        cells = "".join(f'<td><i class="fm-mark {mark}{" on" if pick == k else ""}"></i></td>' for k in range(len(scale)))
        body.append(f'<tr><td class="fm-lk-q">{number}<span>{doc.inline(text, line)}</span></td>{cells}</tr>')
    first = doc.inline(head, line) if head else ""
    return (
        f'<table class="fm-lk{" numbered" if numbered else ""}"><colgroup><col>{cols}</colgroup>'
        f'<thead><tr><th class="fm-lk-q">{first}</th>{heads}</tr></thead><tbody>{"".join(body)}</tbody></table>'
    )


class Scale(list):
    english = None


def pick_of(word, scale):
    word = word.strip().lower()
    if not word:
        return None
    for names in (scale, getattr(scale, "english", None) or []):
        for index, item in enumerate(names):
            if item.lower() == word or item.lower()[:1] == word[:1] and len(word) == 1:
                return index
    if word.isdigit() and 1 <= int(word) <= len(scale):
        return int(word) - 1
    return None


def gap_width(answers):
    longest = max((len(word) for word in answers), default=6)
    return max(16.0, min(70.0, 3.0 * longest + 6))


def make_sums(rng, ops, low, high, count, negatives):
    seen, out = set(), []
    for _ in range(count * 60):
        if len(out) >= count:
            break
        op = rng.choice(ops)
        a, b = rng.randint(low, high), rng.randint(low, high)
        if op == "-" and not negatives and b > a:
            a, b = b, a
        if op == "/":
            b = max(b, 1)
            a = b * rng.randint(max(low, 0), high)
            result = a // b
        else:
            result = {"+": a + b, "-": a - b, "x": a * b}[op]
        key = (a, op, b)
        if key in seen and len(seen) < (high - low + 1) ** 2:
            continue
        seen.add(key)
        out.append((a, op, b, result))
    return out


class Kit:
    DIRS = {
        "boxfields",
        "officeuse",
        "charboxes",
        "tickboxes",
        "surveyscale",
        "selfcheck",
        "truefalse",
        "replyslip",
        "filltable",
        "signin",
        "lines",
        "answerbox",
        "cloze",
        "matching",
        "ordering",
        "markgrid",
        "rubric",
        "cards",
        "flashcards",
        "bingo",
        "seating",
        "arithmetic",
    }

    def dir_boxfields(self, args, body, line, shaded=False, heading=""):
        keys = {"title", "shade"}
        opts, rest = read(self, body, line, keys)
        title = (opts.get("title") or heading).strip()
        shade = opts.flag("shade", shaded)
        opts.finish(keys)
        rows = []
        for ln in used(rest):
            cells = [cell_spec(part) for part in ln.text.split("|")]
            grid = " ".join(f"minmax(0,{num(share)}fr)" for _, share, _ in cells)
            spans = "".join(f'<div class="fm-bf-cell" style="--n:{tall}"><span>{self.inline(label, line)}</span></div>' for label, _, tall in cells)
            rows.append(f'<div class="fm-bf-row" style="grid-template-columns:{grid}">{spans}</div>')
        if not rows:
            return
        head = f'<div class="fm-bf-title">{self.inline(title, line)}</div>' if title else ""
        quiet(self, f'<div class="fm fm-bf{" shaded" if shade else ""}">{head}{"".join(rows)}</div>')

    def dir_officeuse(self, args, body, line):
        self.dir_boxfields(args, body, line, True, term(doc_writing(self), "For office use only"))

    def dir_charboxes(self, args, body, line):
        opts, rest = read(self, body, line, set())
        opts.finish(set())
        rows = []
        for ln in used(rest):
            label, colon, pattern = ln.text.strip().rpartition(":")
            if not colon or not pattern.strip():
                self.report.error(ln.where, f"write 'Label: 8' or 'Label: DD/MM/YYYY', not '{ln.text.strip()[:40]}'")
                continue
            groups = re.findall(r"[A-Za-z0-9]+|[^A-Za-z0-9]", pattern.strip())
            parts, total = [], 0
            for group in groups:
                if group.isdigit():
                    cells = "<i></i>" * min(int(group), 40)
                    total += min(int(group), 40)
                elif group.isalnum():
                    cells = "".join(f"<i>{ch}</i>" for ch in group)
                    total += len(group)
                else:
                    parts.append(f"<b>{group}</b>" if group.strip() else '<b class="sp"></b>')
                    continue
                parts.append(f'<span class="fm-cb-group">{cells}</span>')
            if not total or total > 40:
                self.report.error(ln.where, "a row needs 1 to 40 boxes")
                continue
            rows.append(f'<div class="fm-cb-row"><span class="fm-cb-label">{self.inline(label.strip(), line)}</span><span class="fm-cb-cells">{"".join(parts)}</span></div>')
        if rows:
            quiet(self, f'<div class="fm fm-cb">{"".join(rows)}</div>')

    def dir_tickboxes(self, args, body, line):
        keys = {"layout", "shape", "columns"}
        opts, rest = read(self, body, line, keys)
        layout = choose(self, opts, "layout", ["row", "column"], "row", line)
        shape = choose(self, opts, "shape", ["box", "circle"], "box", line)
        columns = whole(self, opts, "columns", 1, 1, 6, line)
        opts.finish(keys)
        rows = []
        for ln in used(rest):
            text = ln.text.strip()
            asked = ASKED.match(text)
            label, options = (asked.group(1), asked.group(2)) if asked else ("", text)
            choices = [part for part in re.split(r"\s*[;\u061b]\s*", options) if part.strip()]
            if not choices:
                continue
            spans = "".join(tick_option(self, part, "sq" if shape == "box" else "circle", line) for part in choices)
            shown = self.inline(label.rstrip(":").strip(), line) if label else ""
            head = f'<span class="fm-tb-label">{shown}</span>' if label else ""
            rows.append(f'<div class="fm-tb-row{"" if label else " bare"}">{head}<span class="fm-tb-opts">{spans}</span></div>')
        if rows:
            quiet(self, f'<div class="fm fm-tb {layout}" style="--cols:{columns}">{"".join(rows)}</div>')

    def forms_rating(self, body, line, default, numbered, mark, answers_allowed):
        keys = {"scale", "numbers", "mark", "title", "answers"}
        opts, rest = read(self, body, line, keys)
        scale = scale_of(self, opts, default, line)
        numbered = opts.flag("numbers", numbered)
        mark = "circle" if choose(self, opts, "mark", ["circle", "box"], mark, line) == "circle" else "sq"
        head = (opts.get("title") or "").strip()
        answers = opts.flag("answers", False) and answers_allowed
        opts.finish(keys)
        rows, picks = [], []
        for ln in used(rest):
            text = ln.text.strip()
            found = MARK.match(text)
            pick = None
            if found and answers_allowed:
                pick = pick_of(found.group(1), scale)
                if pick is None and found.group(1).strip():
                    self.report.error(ln.where, f"[{found.group(1)}] is not one of {listed(scale)}")
                text = found.group(2)
            rows.append(text)
            picks.append(pick if answers else None)
        if rows:
            quiet(self, f'<div class="fm">{rating_table(self, rows, scale, line, numbered, mark, picks, head)}</div>')

    def dir_surveyscale(self, args, body, line):
        self.forms_rating(body, line, "agree", False, "circle", False)

    def dir_selfcheck(self, args, body, line):
        how = doc_writing(self)
        self.forms_rating(body, line, ", ".join(term(how, word) for word in ("Not yet", "Nearly", "Got it")), False, "box", False)

    def dir_truefalse(self, args, body, line):
        self.forms_rating(body, line, "true-false", True, "box", True)

    def dir_replyslip(self, args, body, line):
        keys = {"title", "cut"}
        opts, rest = read(self, body, line, keys)
        title = (opts.get("title") or "").strip()
        cut = opts.flag("cut", True)
        opts.finish(keys)
        parts = [f'<div class="fm-rs-title">{self.inline(title, line)}</div>'] if title else []
        for ln in used(rest):
            text = ln.text.strip()
            tall = TALL.match(text)
            if TICK.match(text):
                options = [part.strip(" ;") for part in TICK.split(text) if part.strip(" ;")]
                parts.append('<div class="fm-rs-ticks">' + "".join(tick_option(self, part, "sq", line) for part in options) + "</div>")
            elif tall:
                ruled = "<i></i>" * int(tall.group(2))
                parts.append(f'<div class="fm-rs-lines"><em>{self.inline(tall.group(1).strip(), line)}</em>{ruled}</div>')
            elif "|" in text or text.endswith(":"):
                parts.append(underline_row(self, text.split("|"), line))
            else:
                parts.append(f"<p>{self.inline(text, line)}</p>")
        edge = f'<div class="fm-cut">{SCISSORS}</div>' if cut else ""
        if parts or cut:
            quiet(self, f'<div class="fm fm-rs">{edge}<div class="fm-rs-body">{"".join(parts)}</div></div>')

    def dir_filltable(self, args, body, line, defaults=None):
        keys = {"columns", "rows", "numbers", "height", "title", "fields"}
        defaults = defaults or {}
        opts, rest = read(self, body, line, keys)
        columns = [cell_spec(part) for part in split_list(opts.get("columns") or defaults.get("columns", ""))]
        count = whole(self, opts, "rows", defaults.get("rows", 10), 1, 200, line)
        numbered = opts.flag("numbers", defaults.get("numbers", False))
        height = length(self, opts, "height", defaults.get("height", 9.0), 5, 80, line)
        top = title_html(self, opts, line) + fields_html(self, opts, line)
        opts.finish(keys)
        filled = [[part.strip() for part in ln.text.split("|")] for ln in used(rest)]
        width = max([len(columns)] + [len(row) for row in filled])
        if not width:
            return
        columns += [("", 1.0, 1)] * (width - len(columns))
        total = sum(share for _, share, _ in columns)
        cols = ('<col class="fm-ft-no">' if numbered else "") + "".join(f'<col style="width:{num(100 * share / total)}%">' for _, share, _ in columns)
        named = any(label for label, _, _ in columns)
        head = ""
        if named:
            cells = ("<th></th>" if numbered else "") + "".join(f"<th>{self.inline(label, line)}</th>" for label, _, _ in columns)
            head = f"<thead><tr>{cells}</tr></thead>"
        rows = []
        for index in range(max(count, len(filled))):
            given = filled[index] if index < len(filled) else []
            cells = "".join(f"<td>{self.inline(given[k], line) if k < len(given) else ''}</td>" for k in range(width))
            lead = f'<td class="fm-ft-no">{index + 1}</td>' if numbered else ""
            rows.append(f"<tr>{lead}{cells}</tr>")
        style = f"--row:{mm(self, height)}"
        quiet(self, f'<div class="fm">{top}<table class="fm-ft" style="{style}"><colgroup>{cols}</colgroup>{head}<tbody>{"".join(rows)}</tbody></table></div>')

    def dir_signin(self, args, body, line):
        self.dir_filltable(args, body, line, {"columns": "Name *3, Signature *2, Time", "rows": 20, "numbers": True, "height": 9.0})

    def dir_lines(self, args, body, line):
        keys = {"count", "spacing", "style", "label", "numbers", "page", "margin", "fields"}
        opts, rest = read(self, body, line, keys)
        spacing = length(self, opts, "spacing", 8.0, 4, 30, line)
        style = choose(self, opts, "style", ["solid", "dotted", "dashed"], "solid", line)
        label = (opts.get("label") or "").strip()
        numbered = opts.flag("numbers", False)
        page = opts.flag("page", False)
        margin = opts.flag("margin", False)
        top = fields_html(self, opts, line)
        count = whole(self, opts, "count", 4, 1, 120, line)
        opts.finish(keys)
        if page:
            room = page_box(self)[1] - (12 if top else 0) - 4
            count = max(1, int(room // spacing))
        ruled = []
        for index in range(count):
            mark = f"<b>{index + 1}</b>" if numbered else ""
            lead = f"<em>{self.inline(label, line)}</em>" if label and index == 0 else ""
            ruled.append(f"<i>{mark}{lead}</i>")
        classes = f"fm-ln {style}{' numbered' if numbered else ''}{' margin' if margin else ''}"
        quiet(self, f'<div class="fm fm-lines{" page" if page else ""}">{top}<div class="{classes}" style="--gap:{mm(self, spacing)}">{"".join(ruled)}</div></div>')

    def dir_answerbox(self, args, body, line):
        keys = {"height", "label", "fill", "marks", "spacing"}
        opts, rest = read(self, body, line, keys)
        raw = (opts.get("height") or "6").strip()
        spacing = length(self, opts, "spacing", 5.0 if (opts.get("fill") or "").strip().lower() in {"squares", "dots"} else 8.0, 3, 20, line)
        height = 8.0 * float(raw) if re.fullmatch(r"\d+(\.\d+)?", raw) else size_of(raw)
        if height is None or not 8 <= height <= 260:
            self.report.error(line.where, f"height must be a number of lines (like 6) or a length up to 260mm, not '{raw}'")
            height = 48.0
        label = (opts.get("label") or "").strip()
        fill = choose(self, opts, "fill", ["blank", "lines", "squares", "dots"], "blank", line)
        marks = (opts.get("marks") or "").strip()
        opts.finish(keys)
        width = page_box(self)[0]
        art = ""
        if fill != "blank":
            art = pattern_svg(self, width, height, fill, spacing, 7.0 if label and fill == "lines" else 0)
        words = f'<span class="fm-ab-label">{self.inline(label, line)}</span>' if label else ""
        worth = f'<div class="fm-ab-marks">[{self.inline(marks, line)}]</div>' if marks else ""
        quiet(self, f'<div class="fm fm-abw"><div class="fm-ab" style="height:{mm(self, height)}">{art}{words}</div>{worth}</div>')

    def dir_cloze(self, args, body, line):
        keys = EXERCISE_KEYS | {"bank", "extra", "numbers", "gaps"}
        opts, rest = read(self, body, line, keys)
        answers = opts.flag("answers", False)
        bank = opts.flag("bank", True)
        numbered = opts.flag("numbers", False)
        gaps = choose(self, opts, "gaps", ["equal", "fit"], "equal", line)
        extra = split_list(opts.get("extra"))
        top = title_html(self, opts, line)
        texts = [ln.text.strip() for ln in used(rest)]
        rng = seeded(opts, *texts)
        opts.finish(keys)
        found = [GAP.findall(text) for text in texts]
        words = [word.strip() for group in found for word in group]
        if not texts:
            return
        if not words:
            self.report.error(line.where, "mark each missing word in square brackets, like Plants need [light] to grow")
        equal = gap_width(words)
        items, counter = [], 0
        for text in texts:
            pieces, last = [], 0
            for match in GAP.finditer(text):
                pieces.append(self.inline(text[last : match.start()], line))
                counter += 1
                word = match.group(1).strip()
                width = equal if gaps == "equal" else gap_width([word])
                shown = self.inline(word, line) if answers else ""
                tag = f'<sup class="fm-gn">{counter}</sup>' if numbered else ""
                pieces.append(f'{tag}<span class="fm-gap" style="width:{mm(self, width)}">{shown}</span>')
                last = match.end()
            pieces.append(self.inline(text[last:], line))
            items.append("".join(pieces))
        pool = words + extra
        order = shuffled(rng, pool, True)
        box = ""
        if bank and pool:
            box = '<div class="fm-bank">' + "".join(f"<span>{self.inline(pool[k], line)}</span>" for k in order) + "</div>"
        if len(items) > 1:
            listed_html = "".join(f'<div class="fm-item"><span class="fm-n">{k + 1}.</span><div>{item}</div></div>' for k, item in enumerate(items))
        else:
            listed_html = f'<div class="fm-item solo"><div>{items[0]}</div></div>'
        quiet(self, f'<div class="fm fm-cloze{" answers" if answers else ""}">{top}{box}{listed_html}</div>')

    def dir_matching(self, args, body, line):
        keys = EXERCISE_KEYS | {"extra", "write"}
        opts, rest = read(self, body, line, keys)
        answers = opts.flag("answers", False)
        write = choose(self, opts, "write", ["lines", "letters"], "lines", line)
        extra = split_list(opts.get("extra"))
        top = title_html(self, opts, line)
        pairs = []
        for ln in used(rest):
            found = PAIR.match(ln.text.strip())
            if not found or not found.group(1).strip() or not found.group(2).strip() or "=" not in ln.text and "->" not in ln.text:
                self.report.error(ln.where, f"write each pair as 'left = right', not '{ln.text.strip()[:40]}'")
                continue
            pairs.append((found.group(1).strip(), found.group(2).strip()))
        rng = seeded(opts, *[f"{a}={b}" for a, b in pairs])
        opts.finish(keys)
        if not pairs:
            return
        right = [b for _, b in pairs] + extra
        order = shuffled(rng, right, True)
        how = writing(self, *[f"{a} {b}" for a, b in pairs])
        marks = ORDINALS[how.script]
        letter_of = {source: marks[place % len(marks)] for place, source in enumerate(order)}
        blank = "<span></span>"
        dot = '<i class="fm-dot"></i>' if write == "lines" else blank
        cells = []
        for k in range(max(len(pairs), len(right))):
            if k < len(pairs):
                key = letter_of[k] if answers else ""
                slot = f'<span class="fm-slot">{key}</span>' if write == "letters" else f'<span class="fm-key">{key}</span>'
                cells += [f'<span class="fm-n">{k + 1}.</span>', f'<span class="fm-mt-a">{self.inline(pairs[k][0], line)}</span>', slot, dot]
            else:
                cells += [blank] * 4
            cells.append(blank)
            if k < len(order):
                cells += [dot, f'<span class="fm-n">{marks[k % len(marks)]}.</span>', f'<span class="fm-mt-b">{self.inline(right[order[k]], line)}</span>']
            else:
                cells += [blank] * 3
        quiet(self, f'<div class="fm fm-mt {write}">{top}<div class="fm-mt-grid">{"".join(cells)}</div></div>')

    def dir_ordering(self, args, body, line):
        opts, rest = read(self, body, line, EXERCISE_KEYS)
        answers = opts.flag("answers", False)
        top = title_html(self, opts, line)
        items = [ln.text.strip() for ln in used(rest)]
        items = [re.sub(r"^(\d+[.)]|[-*])\s+", "", text) for text in items]
        rng = seeded(opts, *items)
        opts.finish(EXERCISE_KEYS)
        if not items:
            return
        order = shuffled(rng, items, True)
        rows = "".join(
            f'<div class="fm-or-row"><span class="fm-slot">{k + 1 if answers else ""}</span><span>{self.inline(items[k], line)}</span></div>'
            for k in order
        )
        quiet(self, f'<div class="fm fm-or">{top}{rows}</div>')

    def dir_markgrid(self, args, body, line):
        keys = {"title", "questions", "layout"}
        opts, rest = read(self, body, line, keys)
        title = (opts.get("title") or "").strip()
        many = whole(self, opts, "questions", 0, 0, 40, line)
        layout = choose(self, opts, "layout", ["auto", "across", "down"], "auto", line)
        opts.finish(keys)
        rows = []
        for ln in used(rest):
            label, colon, worth = ln.text.strip().partition(":")
            worth = worth.strip()
            if worth and not re.fullmatch(r"\d+(\.\d+)?", worth):
                self.report.error(ln.where, f"write each question as 'number: marks', like 3: 6, not '{ln.text.strip()[:40]}'")
                continue
            rows.append((label.strip(), worth))
        if not rows:
            rows = [(str(k), "") for k in range(1, many + 1)]
        if not rows:
            return
        total = sum(float(worth) for _, worth in rows if worth)
        shown = (str(int(total)) if total == int(total) else str(total)) if total else ""
        across = layout == "across" or layout == "auto" and len(rows) <= 12
        how = doc_writing(self)
        say = {word: term(how, word) for word in ("Question", "Total", "Out of", "Mark")}
        head = f'<div class="fm-title">{self.inline(title, line)}</div>' if title else ""
        if across:
            first = "".join(f"<th>{self.inline(label, line)}</th>" for label, _ in rows)
            second = "".join(f"<td>{worth}</td>" for _, worth in rows)
            third = "<td></td>" * len(rows)
            table = (
                f'<table class="fm-mg across"><tr><th class="fm-mg-h">{say["Question"]}</th>{first}<th class="fm-mg-t">{say["Total"]}</th></tr>'
                f'<tr><th class="fm-mg-h">{say["Out of"]}</th>{second}<td class="fm-mg-t">{shown}</td></tr>'
                f'<tr class="fm-mg-mark"><th class="fm-mg-h">{say["Mark"]}</th>{third}<td class="fm-mg-t"></td></tr></table>'
            )
        else:
            body_rows = "".join(f"<tr><th>{self.inline(label, line)}</th><td>{worth}</td><td></td></tr>" for label, worth in rows)
            table = (
                f'<table class="fm-mg down"><thead><tr><th>{say["Question"]}</th><th>{say["Out of"]}</th><th>{say["Mark"]}</th></tr></thead>'
                f'<tbody>{body_rows}<tr class="fm-mg-t"><th>{say["Total"]}</th><td>{shown}</td><td></td></tr></tbody></table>'
            )
        quiet(self, f'<div class="fm fm-mgw">{head}{table}</div>')

    def dir_rubric(self, args, body, line):
        keys = {"levels", "score", "title"}
        opts, rest = read(self, body, line, keys)
        levels = []
        for part in split_list(opts.get("levels")):
            found = LEVEL.match(part)
            name, points = (found.group(1).strip(), (found.group(2) or found.group(3) or "").strip()) if found else (part, "")
            levels.append((name or part, points))
        score = opts.flag("score", False)
        head = (opts.get("title") or "").strip()
        opts.finish(keys)
        rows = []
        for ln in used(rest):
            name, colon, rest_text = ln.text.strip().partition(":")
            if not colon:
                self.report.error(ln.where, f"write each criterion as 'Criterion: level 1; level 2; level 3', not '{ln.text.strip()[:40]}'")
                continue
            rows.append((name.strip(), [part.strip() for part in rest_text.replace("\u061b", ";").split(";")], ln))
        if not rows:
            return
        count = len(levels) or max(len(cells) for _, cells, _ in rows)
        if not levels:
            levels = [(str(k + 1), "") for k in range(count)]
        for name, cells, ln in rows:
            if len(cells) > count:
                self.report.warn(ln.where, f"'{name}' has {len(cells)} descriptions but there are {count} levels")
        tops = "".join(f"<th><span>{self.inline(name, line)}</span>" + (f"<em>{points}</em>" if points else "") + "</th>" for name, points in levels)
        tail = f'<th class="fm-rb-s">{term(doc_writing(self), "Score")}</th>' if score else ""
        slot = '<td class="fm-rb-s"></td>' if score else ""
        body_rows = []
        for name, cells, _ in rows:
            cells = (cells + [""] * count)[:count]
            tds = "".join(f"<td>{self.inline(cell, line)}</td>" for cell in cells)
            body_rows.append(f"<tr><th>{self.inline(name, line)}</th>{tds}{slot}</tr>")
        first = self.inline(head, line) if head else ""
        quiet(self, f'<div class="fm"><table class="fm-rb"><thead><tr><th class="fm-rb-c">{first}</th>{tops}{tail}</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>')

    def dir_cards(self, args, body, line):
        keys = {"columns", "height", "lines", "repeat", "align", "size"}
        opts, rest = read(self, body, line, keys)
        columns = whole(self, opts, "columns", 2, 1, 5, line)
        height = length(self, opts, "height", 55.0, 15, 250, line)
        ruled = whole(self, opts, "lines", 0, 0, 20, line)
        repeat = whole(self, opts, "repeat", 1, 1, 60, line)
        align = choose(self, opts, "align", ["top", "center"], "top", line)
        size = choose(self, opts, "size", ["normal", "large"], "normal", line)
        opts.finish(keys)
        texts = [ln.text.strip() for ln in used(rest)] * repeat
        if not texts and not ruled:
            return
        texts = texts or [""] * columns
        cards = []
        for text in texts:
            parts = [self.inline(piece.strip(), line) for piece in text.split(" | ")] if text else []
            words = "".join(f"<p>{part}</p>" for part in parts)
            lines_html = f'<div class="fm-cd-lines">{"<i></i>" * ruled}</div>' if ruled else ""
            cards.append(f'<div class="fm-cd">{words}{lines_html}</div>')
        rows = "".join(f'<div class="fm-cd-row">{"".join(cards[k : k + columns])}</div>' for k in range(0, len(cards), columns))
        style = f"--cols:{columns};--h:{mm(self, height)}"
        quiet(self, f'<div class="fm fm-cards {align} {size}" style="{style}">{rows}</div>')

    def dir_flashcards(self, args, body, line):
        keys = {"columns", "rows", "backs"}
        opts, rest = read(self, body, line, keys)
        columns = whole(self, opts, "columns", 2, 1, 4, line)
        per = whole(self, opts, "rows", 4, 1, 8, line)
        backs = opts.flag("backs", True)
        opts.finish(keys)
        pairs = []
        for ln in used(rest):
            term, colon, meaning = ln.text.strip().partition(":")
            if not colon:
                self.report.error(ln.where, f"write each card as 'front: back', not '{ln.text.strip()[:40]}'")
                continue
            pairs.append((term.strip(), meaning.strip()))
        if not pairs:
            return
        sheet = columns * per
        row_h = (page_box(self)[1] - 3) / per
        sheets = []
        for start in range(0, len(pairs), sheet):
            chunk = pairs[start : start + sheet]
            chunk += [None] * (-len(chunk) % columns)
            used_rows = len(chunk) // columns
            style = f"--cols:{columns};--rows:{used_rows};--sheet:{mm(self, row_h * used_rows)}"
            fronts = "".join(flash_card(self, item, 0, start + k + 1, line) for k, item in enumerate(chunk))
            sheets.append(f'<div class="fm-fc-sheet" style="{style}">{fronts}</div>')
            if backs:
                mirrored = []
                for row in range(0, len(chunk), columns):
                    group = list(enumerate(chunk[row : row + columns], row))
                    mirrored.extend(flash_card(self, item, 1, start + k + 1, line) for k, item in reversed(group))
                sheets.append(f'<div class="fm-fc-sheet back" style="{style}">{"".join(mirrored)}</div>')
        quiet(self, f'<div class="fm fm-fc">{"".join(sheets)}</div>')

    def dir_bingo(self, args, body, line):
        keys = {"size", "count", "free", "title", "seed"}
        opts, rest = read(self, body, line, keys)
        size = whole(self, opts, "size", 5, 3, 6, line)
        count = whole(self, opts, "count", 4, 1, 60, line)
        free = opts.flag("free", size % 2 == 1) and size % 2 == 1
        title = (opts.get("title") or "").strip()
        words = []
        for ln in used(rest):
            words.extend(part for part in split_list(ln.text) if part not in words)
        how = writing(self, *words)
        rng = seeded(opts, *words)
        opts.finish(keys)
        if not words:
            return
        need = size * size - (1 if free else 0)
        if len(words) < need:
            self.report.error(line.where, f"a {size} by {size} bingo card needs at least {need} different words (there are {len(words)})")
            return
        longest = max(len(word) for word in words)
        scale = 1.0 if longest <= 8 else 0.86 if longest <= 11 else 0.74
        cards, seen = [], set()
        for _ in range(count):
            for _ in range(30):
                picked = rng.sample(words, need)
                if frozenset(picked) not in seen or len(seen) > 2000:
                    break
            seen.add(frozenset(picked))
            cells = [self.inline(word, line) for word in picked]
            if free:
                cells.insert(need // 2, f'<span class="fm-bg-free">{term(how, "Free")}</span>')
            head = f'<div class="fm-bg-title">{self.inline(title, line)}</div>' if title else ""
            grid = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells[r : r + size]) + "</tr>" for r in range(0, len(cells), size))
            cards.append(f'<div class="fm-bg-card">{head}<table class="fm-bg-grid">{grid}</table></div>')
        per = 1 if size >= 5 else 2
        width = 100.0 if per == 1 else 70.0
        style = f"--per:{per};--w:{mm(self, width)};--n:{size};--s:{scale}"
        rows = "".join(f'<div class="fm-bg-row">{"".join(cards[k : k + per])}</div>' for k in range(0, len(cards), per))
        quiet(self, f'<div class="fm fm-bingo"{how.dir} style="{style}">{rows}</div>')

    def dir_seating(self, args, body, line):
        keys = {"rows", "columns", "front", "group", "numbers"}
        opts, rest = read(self, body, line, keys)
        names = []
        for ln in used(rest):
            names.extend(part.strip() for part in ln.text.replace("\u060c", ",").split(","))
        rows = whole(self, opts, "rows", 5, 1, 12, line)
        columns = whole(self, opts, "columns", 6, 1, 12, line)
        group = whole(self, opts, "group", 2, 1, 12, line)
        front = (opts.get("front") if opts.get("front") is not None else term(doc_writing(self), "Front")).strip()
        numbered = opts.flag("numbers", not any(names))
        opts.finish(keys)
        if len(names) > rows * columns:
            self.report.warn(line.where, f"{len(names)} names but only {rows * columns} desks; set rows and columns")
        tracks, place = [], []
        for col in range(columns):
            if col and col % group == 0:
                tracks.append("6mm")
            tracks.append("minmax(0, 1fr)")
            place.append(len(tracks))
        desks = []
        for k in range(rows * columns):
            name = names[k] if k < len(names) else ""
            empty = name in {"", "-", "."}
            number = f'<span class="fm-st-no">{k + 1}</span>' if numbered else ""
            shown = "" if empty else self.inline(name, line)
            desks.append(f'<div class="fm-st-desk" style="grid-column:{place[k % columns]}">{number}<span>{shown}</span></div>')
        head = f'<div class="fm-st-front"><span>{self.inline(front, line)}</span></div>' if front and front.lower() not in {"no", "none"} else ""
        gap = "2.5mm" if group > 1 else "4mm"
        quiet(self, f'<div class="fm fm-st">{head}<div class="fm-st-grid" style="grid-template-columns:{" ".join(tracks)};column-gap:{gap}">{"".join(desks)}</div></div>')

    def dir_arithmetic(self, args, body, line):
        keys = {"ops", "range", "count", "columns", "layout", "answers", "missing", "negatives", "seed", "title"}
        opts, rest = read(self, body, line, keys)
        ops = []
        for token in re.split(r"[\s,]+", (opts.get("ops") or "+").strip().lower()):
            if not token:
                continue
            if token not in OPS:
                self.report.error(line.where, f"ops must be +, -, x or \u00f7, not '{token}'")
                continue
            if OPS[token] not in ops:
                ops.append(OPS[token])
        ops = ops or ["+"]
        span = (opts.get("range") or "1-10").strip()
        found = re.fullmatch(r"(\d+)\s*(?:-|to)\s*(\d+)", span)
        low, high = (int(found.group(1)), int(found.group(2))) if found else (1, 10)
        if not found or low > high or high > 100000:
            self.report.error(line.where, f"range must look like 1-20, not '{span}'")
            low, high = 1, 10
        count = whole(self, opts, "count", 20, 1, 200, line)
        columns = whole(self, opts, "columns", 4, 1, 6, line)
        layout = choose(self, opts, "layout", ["across", "stacked"], "across", line)
        answers = opts.flag("answers", False)
        missing = opts.flag("missing", False)
        negatives = opts.flag("negatives", False)
        top = title_html(self, opts, line)
        rng = seeded(opts, " ".join(ops), low, high, count)
        opts.finish(keys)
        sums = make_sums(rng, ops, low, high, count, negatives)
        items = []
        for index, (a, op, b, result) in enumerate(sums):
            hole = rng.randrange(3) if missing and layout == "across" else 2
            values = [a, b, result]
            shown = [f'<span class="fm-ar-gap">{values[k] if answers else ""}</span>' if k == hole else str(values[k]) for k in range(3)]
            if layout == "across":
                body_html = f"{shown[0]} {SHOWN[op]} {shown[1]} = {shown[2]}"
            else:
                body_html = f'<span class="fm-ar-top">{a}</span><span class="fm-ar-op">{SHOWN[op]}</span><span class="fm-ar-bot">{b}</span><span class="fm-ar-res">{result if answers else ""}</span>'
            items.append(f'<div class="fm-ar-item"><span class="fm-n">{index + 1}.</span><span class="fm-ar-sum">{body_html}</span></div>')
        quiet(self, f'<div class="fm fm-ar {layout}{" answers" if answers else ""}" style="--cols:{columns}">{top}<div class="fm-ar-grid">{"".join(items)}</div></div>')


def flash_card(doc, item, side, number, line):
    if item is None:
        return '<div class="fm-fc-card blank"></div>'
    kind = " front" if side == 0 else ""
    return f'<div class="fm-fc-card{kind}"><p>{doc.inline(item[side], line)}</p><span class="fm-fc-no">{number}</span></div>'


def pattern_svg(doc, width, height, fill, step, skip):
    parts = []
    if fill == "lines":
        y = step + skip
        while y < height - 2:
            parts.append(f'<line x1="4" y1="{num(y)}" x2="{num(width - 4)}" y2="{num(y)}"/>')
            y += step
        group = f'<g stroke="#9a9a94" stroke-width="0.2">{"".join(parts)}</g>'
    else:
        cols = int(width // step)
        rows = int(height // step)
        left = (width - cols * step) / 2
        top = (height - rows * step) / 2
        if fill == "squares":
            for k in range(1, cols):
                x = left + k * step
                parts.append(f'<line x1="{num(x)}" y1="{num(top)}" x2="{num(x)}" y2="{num(top + rows * step)}"/>')
            for k in range(1, rows):
                y = top + k * step
                parts.append(f'<line x1="{num(left)}" y1="{num(y)}" x2="{num(left + cols * step)}" y2="{num(y)}"/>')
            group = f'<g stroke="#c4c4bd" stroke-width="0.15">{"".join(parts)}</g>'
        else:
            for i in range(1, cols):
                for j in range(1, rows):
                    parts.append(f'<circle cx="{num(left + i * step)}" cy="{num(top + j * step)}" r="0.32"/>')
            group = f'<g fill="#8f8f88">{"".join(parts)}</g>'
    return f'<svg class="fm-ab-art" viewBox="0 0 {num(width)} {num(height)}" preserveAspectRatio="xMinYMin slice" aria-hidden="true">{group}</svg>'
