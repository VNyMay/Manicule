import re

from ..styling import color
from ..util import Options
from .script import ORDINALS, writing
from .script import digits as numerals

KEYS = {"id", "show", "style", "title", "subtitle", "time", "fields", "letters", "columns", "marks", "start", "colour", "color", "answer"}
ASK = re.compile(r"^(\?{1,3}|\d+[.)])(?:\s+(.*))?$")
PART = re.compile(r"^#(?:\s+(.*))?$")
PICK = re.compile(r"^([(\[])([ xX*]?)[)\]](?:\s+(.*))?$")
WRITTEN = re.compile(r"^=\s?(.*)$")
SPACE = re.compile(r"^(lines|box)\s*:\s*(\d+)\s*$", re.I)
WORTH = re.compile(r"\s*\[(\d+(?:\.\d+)?)(?:\s*(?:marks?|pts?|points?))?\]\s*$", re.I)
BULLET = re.compile(r"^[-*]\s+(.*)$")
MORE = re.compile(r"^\+\s+(.*)$")
NAME = re.compile(r"[^\w-]+")
LETTERS = {"A": "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "a": "abcdefghijklmnopqrstuvwxyz", "1": None, "none": ""}
ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv", "xvi"]
ALPHA = "abcdefghijklmnopqrstuvwxyz"


def blank(kind="ask", ask=""):
    worth = WORTH.search(ask) if kind == "ask" else None
    return {
        "kind": kind,
        "ask": WORTH.sub("", ask) if worth else ask,
        "worth": worth.group(1) if worth else "",
        "picks": [],
        "many": False,
        "written": [],
        "space": None,
        "box": 0,
        "kids": [],
        "notes": [],
    }


def read_quiz(body):
    flow = []
    intro = []
    trail = []
    last = None
    for ln in body:
        text = ln.text.strip()
        if not text:
            last = None
            continue
        found = PART.match(text)
        if found:
            flow.append(blank("part", found.group(1) or ""))
            trail = []
            last = "part"
            continue
        found = ASK.match(text)
        if found:
            depth = len(found.group(1)) - 1 if found.group(1).startswith("?") else 0
            depth = min(depth, len(trail))
            item = blank("ask", found.group(2) or "")
            (trail[depth - 1]["kids"] if depth else flow).append(item)
            trail = trail[:depth] + [item]
            last = "ask"
            continue
        if not trail:
            if flow and flow[-1]["kind"] == "part":
                flow[-1]["notes"].append(text)
            else:
                intro.append(text)
            continue
        item = trail[-1]
        found = MORE.match(text)
        if found:
            extra = found.group(1)
            worth = WORTH.search(extra)
            if worth and not item["worth"]:
                item["worth"] = worth.group(1)
                extra = WORTH.sub("", extra)
            item["ask"] += "\n" + extra
            last = "ask"
            continue
        found = PICK.match(text)
        if found:
            item["picks"].append([found.group(2).strip() != "", found.group(3) or ""])
            item["many"] = item["many"] or found.group(1) == "["
            last = "pick"
            continue
        found = SPACE.match(text)
        if found:
            item["space" if found.group(1).lower() == "lines" else "box"] = min(40, int(found.group(2)))
            last = None
            continue
        found = WRITTEN.match(text)
        if found:
            item["written"].append(found.group(1))
            last = "written"
            continue
        if last == "pick":
            item["picks"][-1][1] += " " + text
        elif last == "written":
            item["written"][-1] += " " + text
        else:
            item["ask"] = (item["ask"] + " " + text).strip()
            last = "ask"
    return intro, flow


def tag(index, style, how=None):
    if style is None:
        return f"{numerals(index + 1, how) if how else index + 1}."
    if not style:
        return ""
    if how is not None and how.script != "latin" and style[0] in "Aa":
        style = ORDINALS[how.script]
    return f"{style[index % len(style)]}."


def score(item):
    below = sum(score(kid) for kid in item["kids"])
    return below or (float(item["worth"]) if item["worth"] else 0)


def neat(value):
    return str(int(value)) if value == int(value) else str(value)


def notes_html(parser, notes, line, name):
    out = []
    listed = []
    for text in notes:
        found = BULLET.match(text)
        if found:
            listed.append(f"<li>{parser.inline(found.group(1), line)}</li>")
            continue
        if listed:
            out.append(f"<ul>{''.join(listed)}</ul>")
            listed = []
        out.append(f"<p>{parser.inline(text, line)}</p>")
    if listed:
        out.append(f"<ul>{''.join(listed)}</ul>")
    return f'<div class="{name}">{"".join(out)}</div>' if out else ""


def ask_html(parser, item, label, depth, look, line):
    how = look.get("how")
    cells = [f'<span class="qa-n">{label}</span>']
    worth = f'<span class="qa-worth">[{numerals(item["worth"], how) if how else item["worth"]}]</span>' if look["marks"] and item["worth"] else "<span></span>"
    if item["ask"] or not item["kids"]:
        said = [text for text in item["ask"].split("\n") if text.strip()]
        shown = "".join(f"<p>{parser.inline(text, line)}</p>" for text in said) if len(said) > 1 else parser.inline("".join(said), line)
        cells.append(f'<div class="qa-ask">{shown}</div>{worth}')
    if item["picks"]:
        picks = "".join(
            f'<li class="{"on" if chosen and look["answers"] else "off"}"><span class="qa-dot"></span>'
            f'<span class="qa-let">{tag(position, LETTERS[look["letters"]], how)}</span><span class="qa-pick">{parser.inline(text, line)}</span></li>'
            for position, (chosen, text) in enumerate(item["picks"])
        )
        cells.append(f'<ul class="qa-picks{" many" if item["many"] else ""}">{picks}</ul>')
    written = [text for text in item["written"] if text.strip()]
    if written and look["answers"]:
        cells.append('<div class="qa-written">' + "<br>".join(parser.inline(text, line) for text in written) + "</div>")
    else:
        space = item["space"]
        if space is None:
            space = max(2, min(12, -(-sum(len(text) for text in written) // 80))) if written and not item["box"] else 0
            if not (item["picks"] or item["kids"] or item["box"] or space):
                space = 2
        if space:
            cells.append('<div class="qa-lines">' + "<i></i>" * space + "</div>")
        if item["box"]:
            cells.append(f'<div class="qa-box" style="--n:{item["box"]}"></div>')
    for index, kid in enumerate(item["kids"]):
        mark = ALPHA[index % 26] if depth == 0 else ROMAN[index % len(ROMAN)]
        if how is not None and how.script != "latin":
            mark = ORDINALS[how.script][index % len(ORDINALS[how.script])] if depth == 0 else numerals(index + 1, how)
        cells.append(ask_html(parser, kid, f"({mark})" if look["exam"] else f"{mark})", depth + 1, look, line))
    return f'<div class="qa-q d{depth}{" stem" if item["kids"] else ""}">{"".join(cells)}</div>'


class Kit:
    DIRS = {"quiz"}

    def dir_quiz(self, args, body, line):
        self.ensure_section(line)
        head, rest = self.split_options(body, known=KEYS)
        opts = Options.parse(head, self.report, line.where)
        show = (opts.get("show") or "answers").strip().lower()
        if show not in {"answers", "blank"}:
            self.report.error(line.where, "show must be answers or blank")
            show = "answers"
        style = (opts.get("style") or "worksheet").strip().lower()
        if style not in {"worksheet", "exam"}:
            self.report.error(line.where, "style must be worksheet or exam")
            style = "worksheet"
        letters = (opts.get("letters") or "A").strip()
        if letters not in LETTERS:
            self.report.error(line.where, "letters must be A, a, 1 or none")
            letters = "A"
        columns = int(opts.number("columns", 1) or 1)
        if not 1 <= columns <= 4:
            self.report.error(line.where, "columns must be 1, 2, 3 or 4")
            columns = 1
        start = int(opts.number("start", 1) or 1)
        tone = (opts.get("colour") or opts.get("color") or "").strip()
        glow = (opts.get("answer") or "").strip()
        for name, value in (("colour", tone), ("answer", glow)):
            if value and not color(value):
                self.report.error(line.where, f"bad {name} '{value}'")
        title = (opts.get("title") or "").strip()
        subtitle = (opts.get("subtitle") or "").strip()
        time = (opts.get("time") or "").strip()
        fields = [name.strip() for name in (opts.get("fields") or "").replace("\u060c", ",").split(",") if name.strip()]
        intro, flow = read_quiz(rest)
        asked = [item for item in flow if item["kind"] == "ask"]
        total = sum(score(item) for item in asked)
        marks = opts.flag("marks", total > 0)
        opts.finish(KEYS)
        how = writing(self, title, *[item["ask"] for item in asked])
        look = {"answers": show == "answers", "exam": style == "exam", "letters": letters, "marks": marks, "how": how}
        paint = "".join(f"{key}:{color(value)};" for key, value in (("--qa", tone), ("--qa-hi", glow)) if value and color(value))
        paint += f"--qa-cols:{columns}"
        rows = []
        top = []
        if title or subtitle or time:
            words = f'<div class="qa-title">{self.inline(title, line)}</div>' if title else ""
            words += f'<div class="qa-sub">{self.inline(subtitle, line)}</div>' if subtitle else ""
            words += f'<div class="qa-time">{self.inline(time, line)}</div>' if time else ""
            side = f'<span class="qa-max"><i></i><b>{numerals(neat(total), how)}</b></span>' if marks and total else ""
            top.append(f'<div class="qa-top"><div class="qa-words">{words}</div>{side}</div>')
        if fields:
            top.append('<div class="qa-fields">' + "".join(f"<span><em>{self.inline(name, line)}</em><i></i></span>" for name in fields) + "</div>")
        if top:
            rows.append(f'<div class="qa-head">{"".join(top)}</div>')
        rows.append(notes_html(self, intro, line, "qa-intro"))
        number = start
        for item in flow:
            if item["kind"] == "part":
                rows.append(f'<div class="qa-part">{self.inline(item["ask"], line)}</div>' + notes_html(self, item["notes"], line, "qa-intro"))
                continue
            rows.append(ask_html(self, item, f"{numerals(number, how)}.", 0, look, line))
            number += 1
        if marks and total and not (title or subtitle or time):
            rows.append(f'<div class="qa-total">/ {numerals(neat(total), how)}</div>')
        anchor = NAME.sub("-", (opts.get("id") or "").strip()).strip("-")
        mark = f' id="{anchor}"' if anchor else ""
        self.emit(f'<div class="qa{" exam" if look["exam"] else ""}"{mark}{how.dir} style="{paint}">{"".join(rows)}</div>')
