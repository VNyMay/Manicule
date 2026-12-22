import re
from decimal import Decimal

from ..util import resolve, suggest
from . import FIGURE_KEYS
from .drawing import (
    GREY,
    INK,
    WIDTH,
    accent_of,
    arrow,
    box,
    canvas,
    groups,
    line,
    lines_of_text,
    path,
    shade,
    show,
    text,
    tint,
    width_of,
    wrap,
)
from .planning_base import (
    guard,
    MONEY_KEYS,
    TABLE_PART,
    canon,
    cells,
    esc,
    group_row,
    head_row,
    language,
    money_of,
    read_block,
    row,
    section_of,
    table,
)
from .planning_calc import CalcError, amount, format_date, locale_of, parse_date

CANVAS_KEYS = FIGURE_KEYS
BMC = {
    "partners": ["key partners", "partners", "key partnerships", "partnerships"],
    "activities": ["key activities", "activities"],
    "resources": ["key resources", "resources"],
    "value": ["value propositions", "value proposition", "value", "offer"],
    "relationships": ["customer relationships", "relationships", "relationship"],
    "channels": ["channels", "channel"],
    "segments": ["customer segments", "segments", "customers"],
    "costs": ["cost structure", "costs", "cost"],
    "revenue": ["revenue streams", "revenue", "revenues", "income"],
}
BMC_TITLES = {
    "partners": "Key partners",
    "activities": "Key activities",
    "resources": "Key resources",
    "value": "Value propositions",
    "relationships": "Customer relationships",
    "channels": "Channels",
    "segments": "Customer segments",
    "costs": "Cost structure",
    "revenue": "Revenue streams",
}
BMC_PLACES = {
    "partners": "1/1/3/3",
    "activities": "1/3/2/5",
    "resources": "2/3/3/5",
    "value": "1/5/3/7",
    "relationships": "1/7/2/9",
    "channels": "2/7/3/9",
    "segments": "1/9/3/11",
    "costs": "3/1/4/6",
    "revenue": "3/6/4/11",
}
LEAN = {
    "problem": ["problems", "existing alternatives"],
    "solution": ["solutions"],
    "metrics": ["key metrics", "metrics"],
    "value": ["unique value proposition", "value proposition", "uvp", "value"],
    "advantage": ["unfair advantage", "advantage"],
    "channels": ["channel"],
    "segments": ["customer segments", "customers", "early adopters"],
    "costs": ["cost structure", "cost"],
    "revenue": ["revenue streams", "revenues"],
}
LEAN_TITLES = {
    "problem": "Problem",
    "solution": "Solution",
    "metrics": "Key metrics",
    "value": "Unique value proposition",
    "advantage": "Unfair advantage",
    "channels": "Channels",
    "segments": "Customer segments",
    "costs": "Cost structure",
    "revenue": "Revenue streams",
}
LEAN_PLACES = {
    "problem": "1/1/3/3",
    "solution": "1/3/2/5",
    "metrics": "2/3/3/5",
    "value": "1/5/3/7",
    "advantage": "1/7/2/9",
    "channels": "2/7/3/9",
    "segments": "1/9/3/11",
    "costs": "3/1/4/6",
    "revenue": "3/6/4/11",
}
EISENHOWER = {
    "do": [
        "do first",
        "do now",
        "urgent and important",
        "important and urgent",
        "do it",
    ],
    "schedule": [
        "plan",
        "decide",
        "important not urgent",
        "important but not urgent",
        "schedule it",
    ],
    "delegate": ["urgent not important", "urgent but not important", "delegate it"],
    "drop": [
        "eliminate",
        "delete",
        "don't do",
        "dont do",
        "not urgent not important",
        "neither",
    ],
}
EISENHOWER_TITLES = {
    "do": "Do first",
    "schedule": "Schedule",
    "delegate": "Delegate",
    "drop": "Don't do",
}
MOSCOW = {
    "must": ["must have", "must", "m"],
    "should": ["should have", "should", "s"],
    "could": ["could have", "could", "c"],
    "wont": ["won't have", "wont have", "won't", "wont", "will not have", "w"],
}
MOSCOW_TITLES = {
    "must": "Must have",
    "should": "Should have",
    "could": "Could have",
    "wont": "Won't have",
}
PERSONA_KEYS = {"name", "role", "age", "location", "quote", "photo"}
JOURNEY_KEYS = FIGURE_KEYS | {"stages"}
FEELING = {
    "feeling",
    "feelings",
    "emotion",
    "emotions",
    "mood",
    "experience",
    "sentiment",
}
YES = {"yes", "y", "true", "included", "\u2713", "\u2714", "x"}
NO = {"no", "n", "false", "-", "\u2013", "\u2014", "none", "\u2717", "\u2718"}
PARTLY = {"partial", "partly", "some", "limited", "~", "half"}
COMPARE_KEYS = TABLE_PART | {"columns", "highlight"}
PRICING_KEYS = MONEY_KEYS | {"plans", "highlight", "per"}
PROS_KEYS = {"title"}
DECIDE_KEYS = TABLE_PART | {"options", "scale"}
FORCE_KEYS = FIGURE_KEYS | {"change"}
SCORE_KEYS = TABLE_PART
CONTACT_KEYS = {
    "name",
    "role",
    "organisation",
    "organization",
    "address",
    "phone",
    "email",
    "web",
}
TEAM_KEYS = {"columns"}
JOB_KEYS = {"title", "reports-to", "location", "hours", "salary", "contract", "closing"}
INTERVIEW_KEYS = {"candidate", "role", "interviewer", "date", "scale"}
TICK = '<svg class="pl-mk" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.3 5.4 3.9 8 8.8 2" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>'
HALF = '<svg class="pl-mk" viewBox="0 0 10 10" aria-hidden="true"><circle cx="5" cy="5" r="3.9" fill="none" stroke="currentColor" stroke-width="1"/><path d="M5 1.1A3.9 3.9 0 0 0 5 8.9Z" fill="currentColor"/></svg>'


def cell_mark(text_):
    low = text_.strip().lower()
    if low in YES:
        return TICK, "yes"
    if low in NO:
        return '<span class="pl-no">\u2013</span>', "no"
    if low in PARTLY:
        return HALF, "partly"
    return None, ""


def weight_of(text_, place):
    text_ = text_.strip()
    if not text_:
        return None
    return amount(text_, place)


def trim(value):
    value = Decimal(value)
    if value == value.to_integral_value():
        return str(int(value))
    return f"{value.normalize():f}"


@guard
class Kit:
    DIRS = {
        "bmc",
        "business-model-canvas",
        "leancanvas",
        "lean-canvas",
        "eisenhower",
        "priority-matrix",
        "moscow",
        "persona",
        "journeymap",
        "customer-journey",
        "comparison",
        "feature-comparison",
        "pricing",
        "proscons",
        "pros-cons",
        "decisionmatrix",
        "decision-matrix",
        "forcefield",
        "force-field",
        "scorecard",
        "balanced-scorecard",
        "contact",
        "team",
        "jobdesc",
        "job-description",
        "interview",
        "interview-scorecard",
    }

    def plan_groups(self, rest, table_, titles, label):
        found = {}
        for entry in groups(rest, self.report):
            key = canon(entry["name"], table_)
            if key is None:
                known = [*titles.values()]
                self.report.error(
                    entry["ln"].where,
                    f"'{entry['name']}' is not part of the {label}{suggest(entry['name'], known)}",
                )
                continue
            found.setdefault(key, []).extend(entry["items"])
        return found

    def plan_cell(self, title, items, line_, extra=""):
        body = "".join(f"<li>{self.inline(item, line_)}</li>" for item in items)
        listing = f"<ul>{body}</ul>" if body else ""
        return f'<div class="pl-cv-c"{extra}><div class="pl-cv-h">{title}</div>{listing}</div>'

    def plan_canvas(self, body, line, table_, titles, places, kind, label):
        opts, rest = read_block(self, body, line, CANVAS_KEYS)
        found = self.plan_groups(rest, table_, titles, label)
        if not found:
            opts.finish(CANVAS_KEYS)
            return
        boxes = "".join(
            self.plan_cell(
                esc(titles[key]),
                found.get(key, []),
                line,
                f' style="grid-area:{places[key]}"',
            )
            for key in titles
        )
        self.emit_figure(
            opts,
            line,
            f'<div class="pl-canvas pl-{kind}">{boxes}</div>',
            "pl-fig",
            "100%",
        )
        opts.finish(CANVAS_KEYS)

    def dir_bmc(self, args, body, line):
        self.plan_canvas(
            body, line, BMC, BMC_TITLES, BMC_PLACES, "bmc", "business model canvas"
        )

    dir_business_model_canvas = dir_bmc

    def dir_leancanvas(self, args, body, line):
        self.plan_canvas(
            body, line, LEAN, LEAN_TITLES, LEAN_PLACES, "lean", "lean canvas"
        )

    dir_lean_canvas = dir_leancanvas

    def dir_eisenhower(self, args, body, line):
        opts, rest = read_block(self, body, line, CANVAS_KEYS)
        found = self.plan_groups(
            rest, EISENHOWER, EISENHOWER_TITLES, "Eisenhower matrix"
        )
        if not found:
            opts.finish(CANVAS_KEYS)
            return
        cell = {
            key: self.plan_cell(
                esc(EISENHOWER_TITLES[key]),
                found.get(key, []),
                line,
                f' data-q="{key}"',
            )
            for key in EISENHOWER
        }
        inner = (
            '<div class="pl-eis"><div class="pl-eis-x">Urgent</div><div class="pl-eis-x">Not urgent</div>'
            '<div class="pl-eis-y"><span>Important</span></div><div class="pl-eis-y"><span>Not important</span></div>'
            f'<div class="pl-eis-grid">{cell["do"]}{cell["schedule"]}{cell["delegate"]}{cell["drop"]}</div></div>'
        )
        self.emit_figure(opts, line, inner, "pl-fig", "100%")
        opts.finish(CANVAS_KEYS)

    dir_priority_matrix = dir_eisenhower

    def dir_moscow(self, args, body, line):
        opts, rest = read_block(self, body, line, CANVAS_KEYS)
        found = self.plan_groups(rest, MOSCOW, MOSCOW_TITLES, "MoSCoW list")
        if not found:
            opts.finish(CANVAS_KEYS)
            return
        boxes = "".join(
            self.plan_cell(
                f'{esc(MOSCOW_TITLES[key])}<span class="pl-count">{len(found.get(key, []))}</span>',
                found.get(key, []),
                line,
            )
            for key in MOSCOW
        )
        self.emit_figure(
            opts,
            line,
            f'<div class="pl-canvas pl-moscow">{boxes}</div>',
            "pl-fig",
            "100%",
        )
        opts.finish(CANVAS_KEYS)

    def dir_persona(self, args, body, line):
        opts, rest = read_block(self, body, line, PERSONA_KEYS)
        values = {key: (opts.get(key) or "").strip() for key in PERSONA_KEYS}
        opts.finish(PERSONA_KEYS)
        found = groups(rest, self.report)
        if not values["name"] and not found:
            return
        photo = ""
        if values["photo"]:
            where = resolve(values["photo"], self.bases)
            if where is None:
                self.report.error(line.where, f"photo not found: {values['photo']}")
            else:
                photo = f'<img class="pl-ps-photo" src="{where.as_uri()}" alt="">'
        facts = [values[k] for k in ("role", "age", "location") if values[k]]
        if values["age"] and re.fullmatch(r"\d+", values["age"]):
            facts[facts.index(values["age"])] = f"{values['age']} years old"
        meta = " \u00b7 ".join(self.inline(f, line) for f in facts)
        head = (
            f'<div class="pl-ps-head">{photo}<div><div class="pl-ps-name">{self.inline(values["name"], line)}</div>'
            f'<div class="pl-ps-meta">{meta}</div></div></div>'
        )
        quote = (
            f'<div class="pl-ps-quote">\u201c{self.inline(values["quote"], line)}\u201d</div>'
            if values["quote"]
            else ""
        )
        parts = "".join(
            f'<div class="pl-ps-g"><div class="pl-ps-gh">{self.inline(entry["name"], line)}</div>'
            f'<ul>{"".join(f"<li>{self.inline(i, line)}</li>" for i in entry["items"])}</ul></div>'
            for entry in found
        )
        self.emit(
            f'<div class="pl-persona">{head}{quote}<div class="pl-ps-body">{parts}</div></div>'
        )

    def dir_journeymap(self, args, body, line):
        opts, rest = read_block(self, body, line, JOURNEY_KEYS)
        stages = [s.strip() for s in (opts.get("stages") or "").replace("\u060c", ",").split(",") if s.strip()]
        rows = []
        for ln in rest:
            name, colon, content = ln.text.strip().partition(":")
            if not colon or not name.strip():
                self.report.error(
                    ln.where,
                    f"write 'Row: stage one; stage two' (found '{ln.text.strip()[:40]}')",
                )
                continue
            values = [part.strip() for part in content.replace("\u061b", ";").split(";")]
            rows.append({"name": name.strip(), "values": values, "ln": ln})
        if not rows:
            opts.finish(JOURNEY_KEYS)
            return
        count = len(stages) or max(len(r["values"]) for r in rows)
        if not stages:
            stages = [f"Stage {k}" for k in range(1, count + 1)]
        for r in rows:
            if len(r["values"]) > count:
                self.report.error(
                    r["ln"].where,
                    f"'{r['name']}' has {len(r['values'])} parts but there are {count} stages",
                )
                r["values"] = r["values"][:count]
            r["values"] += [""] * (count - len(r["values"]))
            if r["name"].lower() in FEELING:
                scores = []
                for v in r["values"]:
                    if not v:
                        scores.append(None)
                        continue
                    try:
                        score = amount(v)
                    except CalcError:
                        score = None
                    if score is None or not -2 <= score <= 2:
                        self.report.error(
                            r["ln"].where,
                            f"feelings are numbers from -2 (bad) to 2 (good), not '{v}'",
                        )
                        score = None
                    scores.append(score)
                r["scores"] = scores
        show(
            self,
            opts,
            line,
            self.plan_draw_journey(stages, rows, accent_of(self)),
            JOURNEY_KEYS,
        )

    dir_customer_journey = dir_journeymap

    def plan_draw_journey(self, stages, rows, accent):
        label_w = min(
            110, max(70, max(width_of(r["name"], 10, True) for r in rows) + 16)
        )
        col = (WIDTH - label_w) / len(stages)
        deep = shade(accent, 0.35)
        parts = [box(label_w, 0, WIDTH - label_w, 26, tint(accent, 0.86))]
        for k, name in enumerate(stages):
            chunk = wrap(name, col - 8, 10, True)[:2]
            parts.append(
                lines_of_text(
                    label_w + (k + 0.5) * col,
                    16 - 6 * (len(chunk) - 1),
                    chunk,
                    10,
                    12,
                    anchor="middle",
                    weight="bold",
                    fill=deep,
                )
            )
        y = 26.0
        for number, r in enumerate(rows):
            if "scores" in r:
                height = 74.0
                mid = y + height / 2
                parts.append(line(label_w, mid, WIDTH, mid, "#cfcfc8", 0.7, "3 2"))
                parts.append(text(label_w + 3, y + 11, "+2", 7.5, fill=GREY))
                parts.append(
                    text(label_w + 3, y + height - 4, "\u22122", 7.5, fill=GREY)
                )
                points = [
                    (label_w + (k + 0.5) * col, mid - float(s) * 14)
                    for k, s in enumerate(r["scores"])
                    if s is not None
                ]
                if len(points) > 1:
                    route = "M" + " L".join(f"{x:.1f},{yy:.1f}" for x, yy in points)
                    parts.append(path(route, "none", accent, 1.8))
                for (x, yy), s in zip(
                    points, [s for s in r["scores"] if s is not None]
                ):
                    fill = accent if s > 0 else "#ffffff" if s == 0 else INK
                    parts.append(
                        f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="4" fill="{fill}" stroke="{accent if s >= 0 else INK}" stroke-width="1.3"/>'
                    )
            else:
                chunks = [wrap(v, col - 12, 9.5) for v in r["values"]]
                height = max(30.0, 12 + 12 * max(len(c) for c in chunks))
                for k, chunk in enumerate(chunks):
                    if chunk != [""]:
                        parts.append(
                            lines_of_text(label_w + k * col + 6, y + 16, chunk, 9.5, 12)
                        )
            if number % 2 == 0:
                parts.insert(0, box(0, y, WIDTH, height, "#f6f6f3"))
            name = wrap(r["name"], label_w - 12, 10, True)[:3]
            parts.append(
                lines_of_text(
                    6,
                    y + height / 2 + 4 - 6 * (len(name) - 1),
                    name,
                    10,
                    12,
                    weight="bold",
                )
            )
            y += height
            parts.append(line(0, y, WIDTH, y, "#dcdcd6", 0.6))
        for k in range(len(stages) + 1):
            x = label_w + k * col
            parts.append(
                line(x, 26, x, y, "#e2e2dc" if 0 < k < len(stages) else "#bdbdb6", 0.6)
            )
        return canvas(y + 2, parts)

    def dir_comparison(self, args, body, line):
        opts, rest = read_block(self, body, line, COMPARE_KEYS)
        names = [n.strip() for n in (opts.get("columns") or "").replace("\u060c", ",").split(",") if n.strip()]
        star = (opts.get("highlight") or "").strip().lower()
        entries = [cells(ln.text) for ln in rest]
        if not entries:
            opts.finish(COMPARE_KEYS)
            return
        count = max(len(e) - 1 for e in entries)
        if names and len(names) < count:
            self.report.error(
                line.where,
                f"{len(names)} columns are named but a line has {count} values",
            )
        names = (names + [""] * count)[: max(count, len(names))]
        if star and star not in [n.lower() for n in names]:
            self.report.error(
                line.where,
                f"highlight '{opts.get('highlight')}' is not one of the columns",
            )
        lit = [n.lower() == star for n in names]
        used = set()
        rows = []
        for e in entries:
            values = [self.inline(e[0], line)]
            for k in range(len(names)):
                raw = e[k + 1] if k + 1 < len(e) else ""
                mark, kind = cell_mark(raw)
                used.add(kind)
                values.append(mark if mark else self.inline(raw, line))
            rows.append(
                row(
                    values,
                    [""] + ["c pl-hi" if lit[k] else "c" for k in range(len(names))],
                )
            )
        heads = head_row(
            ["", *[self.inline(n, line) for n in names]],
            [""] + ["c pl-hi" if lit[k] else "c" for k in range(len(names))],
        )
        foot = ""
        if "partly" in used:
            foot = f'<div class="src">{TICK} yes \u00b7 {HALF} partly \u00b7 \u2013 no</div>'
        table(self, opts, line, heads, rows, "compare", True, COMPARE_KEYS, foot)

    dir_feature_comparison = dir_comparison

    def dir_pricing(self, args, body, line):
        opts, rest = read_block(self, body, line, PRICING_KEYS)
        money = money_of(self, opts)
        plans = [n.strip() for n in (opts.get("plans") or "").replace("\u060c", ",").split(",") if n.strip()]
        star = (opts.get("highlight") or "").strip().lower()
        per = (opts.get("per") or "").strip()
        opts.finish(PRICING_KEYS)
        entries = [(cells(ln.text), ln) for ln in rest]
        if not plans and not entries:
            return
        if not plans:
            self.report.error(
                line.where, "pricing needs 'plans: Basic, Standard, Premium'"
            )
            return
        if star and star not in [p.lower() for p in plans]:
            self.report.error(
                line.where,
                f"highlight '{opts.get('highlight')}' is not one of the plans",
            )
        lit = [p.lower() == star for p in plans]
        cls = ["c pl-hi" if lit[k] else "c" for k in range(len(plans))]
        price_row, about_row, rows = None, None, []
        for parts, ln in entries:
            if len(parts) - 1 > len(plans):
                self.report.error(
                    ln.where,
                    f"'{parts[0]}' has {len(parts) - 1} values but there are {len(plans)} plans",
                )
                continue
            values = (parts[1:] + [""] * len(plans))[: len(plans)]
            key = parts[0].strip().lower()
            if key in {"price", "cost", "fee"}:
                shown = []
                for v in values:
                    try:
                        number = amount(v, money.locale) if v else None
                    except CalcError:
                        number = None
                    places = (
                        0
                        if number is not None and number == number.to_integral_value()
                        else None
                    )
                    shown.append(
                        esc(money(number, decimals=places))
                        if number is not None
                        else self.inline(v, line)
                    )
                price_row = shown
            elif key in {"for", "about", "description", "best for", "who"}:
                about_row = [self.inline(v, line) for v in values]
            else:
                marks = []
                for v in values:
                    mark, _ = cell_mark(v)
                    marks.append(mark if mark else self.inline(v, line))
                rows.append(row([self.inline(parts[0], line), *marks], ["", *cls]))
        tops = []
        for k, plan in enumerate(plans):
            bits = [f'<div class="pl-pr-name">{self.inline(plan, line)}</div>']
            if price_row:
                tail = (
                    f'<span class="pl-pr-per">per {esc(per)}</span>'
                    if per and price_row[k] and re.search(r"\d", price_row[k])
                    else ""
                )
                bits.append(f'<div class="pl-pr-price">{price_row[k]}{tail}</div>')
            if about_row:
                bits.append(f'<div class="pl-pr-about">{about_row[k]}</div>')
            tops.append(f'<th class="{cls[k]}">{"".join(bits)}</th>')
        head = f'<thead><tr><th></th>{"".join(tops)}</tr></thead>'
        self.emit(
            f'<div class="tbl pl pl-pricing"><table class="data pl-t">{head}<tbody>{"".join(rows)}</tbody></table></div>'
        )

    def dir_proscons(self, args, body, line):
        opts, rest = read_block(self, body, line, PROS_KEYS)
        place = locale_of("", language(self))
        title = (opts.get("title") or "").strip()
        opts.finish(PROS_KEYS)
        sides = {"+": [], "-": []}
        weighted = False
        for ln in rest:
            stripped = ln.text.strip()
            sign = stripped[:1]
            if sign in "\u2212\u2013":
                sign = "-"
            if sign not in sides or len(stripped) < 2:
                self.report.error(
                    ln.where,
                    f"start each line with + for a pro or - for a con (found '{stripped[:40]}')",
                )
                continue
            parts = cells(stripped[1:].strip())
            weight = None
            if len(parts) > 1 and parts[1]:
                try:
                    weight = weight_of(parts[1], place)
                except CalcError:
                    weight = None
                if weight is None or weight < 0:
                    self.report.error(
                        ln.where, f"the weight '{parts[1]}' must be a number like 3"
                    )
                    continue
                weighted = True
            sides[sign].append((parts[0], weight))
        if not sides["+"] and not sides["-"]:
            return
        totals = {
            s: sum((w or Decimal(0) for _, w in items), Decimal(0))
            for s, items in sides.items()
        }

        def column(sign, name):
            items = "".join(
                f'<li><span>{self.inline(t, line)}</span>{f"<b>{trim(w)}</b>" if weighted and w is not None else ""}</li>'
                for t, w in sides[sign]
            )
            score = (
                f'<span class="pl-pc-t">{trim(totals[sign])}</span>' if weighted else ""
            )
            return f'<div class="pl-pc-col pl-pc-{"pro" if sign == "+" else "con"}"><div class="pl-pc-h">{name}{score}</div><ul>{items}</ul></div>'

        verdict = ""
        if weighted:
            a, b = totals["+"], totals["-"]
            if a > b:
                verdict = f"Pros outweigh cons, {trim(a)} to {trim(b)}."
            elif b > a:
                verdict = f"Cons outweigh pros, {trim(b)} to {trim(a)}."
            else:
                verdict = f"Pros and cons are level at {trim(a)} each."
            verdict = f'<div class="pl-pc-v">{esc(verdict)}</div>'
        head = (
            f'<div class="pl-title pl-title-s">{self.inline(title, line)}</div>'
            if title
            else ""
        )
        self.emit(
            f'<div class="pl-proscons">{head}<div class="pl-pc-cols">{column("+", "Pros")}{column("-", "Cons")}</div>{verdict}</div>'
        )

    dir_pros_cons = dir_proscons

    def dir_decisionmatrix(self, args, body, line):
        opts, rest = read_block(self, body, line, DECIDE_KEYS)
        place = locale_of("", language(self))
        names = [n.strip() for n in (opts.get("options") or "").replace("\u060c", ",").split(",") if n.strip()]
        given = (opts.get("scale") or "").strip()
        scale = int(given) if given.isdigit() and int(given) > 0 else None
        if given and scale is None:
            self.report.error(line.where, "scale is the highest score, like 5 or 10")
        if not rest:
            opts.finish(DECIDE_KEYS)
            return
        if len(names) < 2:
            self.report.error(
                line.where,
                "decisionmatrix needs 'options: Hall A, Hall B' (two or more)",
            )
            opts.finish(DECIDE_KEYS)
            return
        criteria = []
        for ln in rest:
            parts = cells(ln.text)
            if len(parts) != len(names) + 2 or not parts[0]:
                self.report.error(
                    ln.where,
                    f"write 'Criterion | weight | {' | '.join('score' for _ in names)}' (one score for each of the {len(names)} options)",
                )
                continue
            try:
                weight = amount(parts[1], place)
                scores = [amount(p, place) for p in parts[2:]]
            except CalcError as error:
                self.report.error(ln.where, f"'{parts[0]}': {error}")
                continue
            if weight is None or None in scores:
                self.report.error(
                    ln.where, f"'{parts[0]}' needs a weight and every score"
                )
                continue
            if scale and any(s < 0 or s > scale for s in scores):
                self.report.error(
                    ln.where, f"scores for '{parts[0]}' must be 0 to {scale}"
                )
                continue
            criteria.append((parts[0], weight, scores))
        if not criteria:
            opts.finish(DECIDE_KEYS)
            return
        totals = [
            sum((w * s[k] for _, w, s in criteria), Decimal(0))
            for k in range(len(names))
        ]
        best = max(totals)
        ranked = sorted(set(totals), reverse=True)
        lit = [t == best for t in totals]
        cls = [""] + ["r"] + ["c pl-hi" if lit[k] else "c" for k in range(len(names))]
        rows = [
            row([self.inline(c, line), esc(trim(w)), *[esc(trim(v)) for v in s]], cls)
            for c, w, s in criteria
        ]
        rows.append(
            row(
                ["Weighted total", "", *[f"<b>{esc(trim(t))}</b>" for t in totals]],
                cls,
                "total",
            )
        )
        if scale:
            top = sum((w for _, w, _ in criteria), Decimal(0)) * scale
            if top:
                rows.append(
                    row(
                        [
                            "Share of the best possible",
                            "",
                            *[esc(f"{(t / top * 100):.0f}%") for t in totals],
                        ],
                        cls,
                    )
                )
        rows.append(row(["Rank", "", *[str(ranked.index(t) + 1) for t in totals]], cls))
        heads = head_row(
            ["Criterion", "Weight", *[self.inline(n, line) for n in names]], cls
        )
        winners = [names[k] for k in range(len(names)) if lit[k]]
        verdict = (
            f"{winners[0]} scores highest."
            if len(winners) == 1
            else f"{' and '.join(winners)} tie for the highest score."
        )
        note = " Scores are out of " + str(scale) + "." if scale else ""
        table(
            self,
            opts,
            line,
            heads,
            rows,
            "decide",
            True,
            DECIDE_KEYS,
            f'<div class="src">{esc(verdict + note)} Weighted total is the sum of weight \u00d7 score.</div>',
        )

    dir_decision_matrix = dir_decisionmatrix

    def dir_forcefield(self, args, body, line):
        opts, rest = read_block(self, body, line, FORCE_KEYS)
        place = locale_of("", language(self))
        change = (opts.get("change") or "").strip()
        sides = {"+": [], "-": []}
        for ln in rest:
            stripped = ln.text.strip()
            sign = "-" if stripped[:1] in "-\u2212\u2013" else stripped[:1]
            if sign not in sides or len(stripped) < 2:
                self.report.error(
                    ln.where,
                    f"start each force with + (for the change) or - (against it), found '{stripped[:40]}'",
                )
                continue
            parts = cells(stripped[1:].strip())
            strength = None
            if len(parts) > 1 and parts[1]:
                try:
                    strength = amount(parts[1], place)
                except CalcError:
                    strength = None
                if strength is None or not 1 <= strength <= 5:
                    self.report.error(
                        ln.where, f"strength must be 1 to 5, not '{parts[1]}'"
                    )
                    continue
            sides[sign].append((parts[0], strength))
        if not sides["+"] and not sides["-"]:
            opts.finish(FORCE_KEYS)
            return
        show(
            self,
            opts,
            line,
            self.plan_draw_forces(change, sides, accent_of(self)),
            FORCE_KEYS,
        )

    dir_force_field = dir_forcefield

    def plan_draw_forces(self, change, sides, accent):
        centre = WIDTH / 2
        unit = 24.0
        reach = unit * 5
        label_w = centre - reach - 22
        deep = shade(accent, 0.3)
        parts = []
        top = 8.0
        if change:
            chunk = wrap(change, 340, 12.5, True)[:2]
            parts.append(
                lines_of_text(
                    centre, top + 12, chunk, 12.5, 15, anchor="middle", weight="bold"
                )
            )
            top += 15 * len(chunk) + 8
        parts.append(
            text(centre - 8, top + 10, "Driving forces", 11, "end", "bold", deep)
        )
        parts.append(
            text(centre + 8, top + 10, "Restraining forces", 11, "start", "bold", GREY)
        )
        top += 20
        heights = {}
        for sign, items in sides.items():
            y = top
            for name, strength in items:
                chunk = wrap(name, label_w - 4, 11)[:3]
                height = max(28.0, 10 + 13 * len(chunk))
                mid = y + height / 2
                size = float(strength or 3) * unit
                if sign == "+":
                    parts.append(
                        lines_of_text(
                            centre - reach - 14,
                            mid + 4 - 6.5 * (len(chunk) - 1),
                            chunk,
                            11,
                            13,
                            anchor="end",
                        )
                    )
                    parts.append(
                        arrow(
                            centre - size - 6,
                            mid,
                            centre - 4,
                            mid,
                            accent,
                            5.5 if strength else 3,
                            9,
                        )
                    )
                    if strength:
                        parts.append(
                            text(
                                centre - size - 12,
                                mid + 3.5,
                                trim(strength),
                                10,
                                "end",
                                fill=deep,
                            )
                        )
                else:
                    parts.append(
                        lines_of_text(
                            centre + reach + 14,
                            mid + 4 - 6.5 * (len(chunk) - 1),
                            chunk,
                            11,
                            13,
                        )
                    )
                    parts.append(
                        arrow(
                            centre + size + 6,
                            mid,
                            centre + 4,
                            mid,
                            "#6f6f6a",
                            5.5 if strength else 3,
                            9,
                        )
                    )
                    if strength:
                        parts.append(
                            text(
                                centre + size + 12,
                                mid + 3.5,
                                trim(strength),
                                10,
                                fill=GREY,
                            )
                        )
                y += height + 6
            heights[sign] = y
        bottom = max(heights.values())
        parts.append(line(centre, top - 4, centre, bottom, INK, 2))
        if any(s for items in sides.values() for _, s in items):
            totals = {
                s: sum((w or 0 for _, w in items), Decimal(0))
                for s, items in sides.items()
            }
            parts.append(
                line(
                    centre - reach - 14,
                    bottom + 6,
                    centre + reach + 14,
                    bottom + 6,
                    "#cfcfc8",
                    0.7,
                )
            )
            parts.append(
                text(
                    centre - 8,
                    bottom + 21,
                    f"Total {trim(totals['+'])}",
                    11,
                    "end",
                    "bold",
                    deep,
                )
            )
            parts.append(
                text(
                    centre + 8,
                    bottom + 21,
                    f"Total {trim(totals['-'])}",
                    11,
                    "start",
                    "bold",
                    GREY,
                )
            )
            bottom += 28
        return canvas(bottom + 4, parts)

    def dir_scorecard(self, args, body, line):
        opts, rest = read_block(self, body, line, SCORE_KEYS)
        rows, count = [], 0
        for ln in rest:
            title = section_of(ln.text)
            if title is not None:
                rows.append(group_row(self.inline(title, line), 4))
                continue
            parts = cells(ln.text, 4)
            if not parts[0] or len(parts) > 4:
                self.report.error(
                    ln.where, "write 'Objective | measure | target | initiative'"
                )
                continue
            count += 1
            rows.append(
                row([self.inline(p, line) for p in parts], ["", "", "pl-nowrap", ""])
            )
        if not count:
            opts.finish(SCORE_KEYS)
            return
        table(
            self,
            opts,
            line,
            head_row(["Objective", "Measure", "Target", "Initiative"]),
            rows,
            "scorecard",
            True,
            SCORE_KEYS,
        )

    dir_balanced_scorecard = dir_scorecard

    def dir_contact(self, args, body, line):
        opts, rest = read_block(self, body, line, CONTACT_KEYS)
        values = {key: (opts.get(key) or "").strip() for key in CONTACT_KEYS}
        opts.finish(CONTACT_KEYS)
        for ln in rest:
            self.report.error(
                ln.where, "contact takes only settings such as 'name: Ana Silva'"
            )
        organisation = values["organisation"] or values["organization"]
        if not any(values.values()):
            return
        lines_ = []
        if values["name"]:
            lines_.append(
                f'<div class="pl-ct-name">{self.inline(values["name"], line)}</div>'
            )
        role = ", ".join(
            self.inline(v, line) for v in (values["role"], organisation) if v
        )
        if role:
            lines_.append(f'<div class="pl-ct-role">{role}</div>')
        if values["address"]:
            lines_.append(
                f'<div>{", ".join(self.inline(p.strip(), line) for p in values["address"].split("|") if p.strip())}</div>'
            )
        reach = [
            self.inline(values[k], line) for k in ("phone", "email", "web") if values[k]
        ]
        if reach:
            lines_.append(
                '<div class="pl-ct-reach">' + " \u00b7 ".join(reach) + "</div>"
            )
        self.emit(f'<div class="pl-contact">{"".join(lines_)}</div>')

    def dir_team(self, args, body, line):
        opts, rest = read_block(self, body, line, TEAM_KEYS)
        given = (opts.get("columns") or "2").strip()
        opts.finish(TEAM_KEYS)
        if given not in {"1", "2", "3"}:
            self.report.error(line.where, "columns must be 1, 2 or 3")
            given = "2"
        people = []
        for ln in rest:
            parts = cells(ln.text)
            if not parts[0]:
                self.report.error(ln.where, "write 'Name | role | email | phone'")
                continue
            extra = "".join(
                f'<div class="pl-tm-x">{self.inline(p, line)}</div>'
                for p in parts[2:]
                if p
            )
            role = (
                f'<div class="pl-tm-role">{self.inline(parts[1], line)}</div>'
                if len(parts) > 1 and parts[1]
                else ""
            )
            people.append(
                f'<div class="pl-tm-p"><div class="pl-tm-name">{self.inline(parts[0], line)}</div>{role}{extra}</div>'
            )
        if people:
            self.emit(
                f'<div class="pl-team" style="--cols:{given}">{"".join(people)}</div>'
            )

    def dir_jobdesc(self, args, body, line):
        opts, rest = read_block(self, body, line, JOB_KEYS)
        place = locale_of("", language(self))
        values = {key: (opts.get(key) or "").strip() for key in JOB_KEYS}
        opts.finish(JOB_KEYS)
        sections, current = [], None
        for ln in rest:
            heading = section_of(ln.text)
            if heading is not None:
                current = {"title": heading, "items": []}
                sections.append(current)
                continue
            if current is None:
                current = {"title": "", "items": []}
                sections.append(current)
            stripped = ln.text.strip()
            bullet = re.match(r"^[-*\u2022]\s+(.*)$", stripped)
            current["items"].append(
                ("li", bullet.group(1)) if bullet else ("p", stripped)
            )
        if not values["title"] and not sections:
            return
        facts = []
        for key, label in (
            ("reports-to", "Reports to"),
            ("location", "Location"),
            ("hours", "Hours"),
            ("contract", "Contract"),
            ("salary", "Salary"),
            ("closing", "Closing date"),
        ):
            if values[key]:
                shown = values[key]
                if key == "closing":
                    day = parse_date(shown, place)
                    shown = format_date(day, place, True) if day else shown
                facts.append(
                    f'<div class="pl-fact"><span>{label}</span><span>{self.inline(shown, line)}</span></div>'
                )
        out = []
        for s in sections:
            blocks, open_list = [], []
            for kind, value in s["items"]:
                if kind == "li":
                    open_list.append(f"<li>{self.inline(value, line)}</li>")
                    continue
                if open_list:
                    blocks.append(f"<ul>{''.join(open_list)}</ul>")
                    open_list = []
                blocks.append(f"<p>{self.inline(value, line)}</p>")
            if open_list:
                blocks.append(f"<ul>{''.join(open_list)}</ul>")
            head = (
                f'<div class="pl-jd-h">{self.inline(s["title"], line)}</div>'
                if s["title"]
                else ""
            )
            out.append(f'<div class="pl-jd-s">{head}{"".join(blocks)}</div>')
        title = (
            f'<div class="pl-title">{self.inline(values["title"], line)}</div>'
            if values["title"]
            else ""
        )
        self.emit(
            f'<div class="pl-job">{title}<div class="pl-facts">{"".join(facts)}</div>{"".join(out)}</div>'
        )

    dir_job_description = dir_jobdesc

    def dir_interview(self, args, body, line):
        opts, rest = read_block(self, body, line, INTERVIEW_KEYS)
        place = locale_of("", language(self))
        values = {key: (opts.get(key) or "").strip() for key in INTERVIEW_KEYS}
        opts.finish(INTERVIEW_KEYS)
        scale = (
            int(values["scale"])
            if values["scale"].isdigit() and 2 <= int(values["scale"]) <= 10
            else 5
        )
        if values["scale"] and str(scale) != values["scale"]:
            self.report.error(line.where, "scale must be a whole number from 2 to 10")
        criteria = []
        for ln in rest:
            parts = cells(ln.text, 4)
            if not parts[0] or len(parts) > 4:
                self.report.error(ln.where, "write 'Criterion | weight | score | note'")
                continue
            try:
                weight = amount(parts[1], place) if parts[1] else Decimal(1)
                score = amount(parts[2], place) if parts[2] else None
            except CalcError as error:
                self.report.error(ln.where, f"'{parts[0]}': {error}")
                continue
            if score is not None and not 0 <= score <= scale:
                self.report.error(
                    ln.where, f"the score for '{parts[0]}' must be 0 to {scale}"
                )
                continue
            criteria.append((parts[0], weight, score, parts[3]))
        if not criteria and not values["candidate"] and not values["role"]:
            return
        facts = []
        for key, label in (
            ("candidate", "Candidate"),
            ("role", "Role"),
            ("interviewer", "Interviewer"),
            ("date", "Date"),
        ):
            value = values[key]
            if key == "date" and value:
                day = parse_date(value, place)
                value = format_date(day, place, True) if day else value
            shown = self.inline(value, line) if value else ""
            facts.append(
                f'<div class="pl-iv-f"><span>{label}</span><span class="pl-iv-w">{shown}</span></div>'
            )
        scored = any(c[2] is not None for c in criteria)
        weighted = any(c[1] != 1 for c in criteria)
        rows = []
        for name, weight, score, note in criteria:
            values_ = [self.inline(name, line)]
            if weighted:
                values_.append(esc(trim(weight)))
            if scored:
                values_.append(esc(trim(score)) if score is not None else "")
                if weighted:
                    values_.append(
                        esc(trim(weight * score)) if score is not None else ""
                    )
                values_.append(self.inline(note, line))
            else:
                boxes = "".join(f"<i>{k}</i>" for k in range(1, scale + 1))
                values_.append(f'<span class="pl-iv-boxes">{boxes}</span>')
                values_.append('<span class="pl-iv-line"></span>')
            rows.append(
                row(
                    values_,
                    [""]
                    + (["c"] if weighted else [])
                    + (["c", "c"] if scored and weighted else ["c"])
                    + [""],
                )
            )
        heads = ["Criterion"] + (["Weight"] if weighted else [])
        heads += (
            (["Score", "Weighted"] if weighted else ["Score"]) + ["Notes"]
            if scored
            else [f"Score (1 to {scale})", "Notes"]
        )
        if scored:
            got = sum((w * s for _, w, s, _ in criteria if s is not None), Decimal(0))
            top = sum((w for _, w, _, _ in criteria), Decimal(0)) * scale
            share = f" ({got / top * 100:.0f}%)" if top else ""
            total = [f"<b>{esc(trim(got))}</b> of {esc(trim(top))}{esc(share)}"]
            fill = len(heads) - 2
            rows.append(
                f'<tr class="total"><td>Total</td><td colspan="{fill}" class="r">{total[0]}</td><td></td></tr>'
            )
        table_html = (
            f'<table class="data pl-t">{head_row(heads, [""] + ["c"] * (len(heads) - 2) + [""])}<tbody>{"".join(rows)}</tbody></table>'
            if rows
            else ""
        )
        tail = (
            ""
            if scored
            else '<div class="pl-iv-sum"><span>Overall</span><span class="pl-iv-w"></span><span>Recommend</span><span class="pl-iv-yn"><i></i>Yes<i></i>No</span></div>'
        )
        self.emit(
            f'<div class="pl-interview"><div class="pl-title">Interview scorecard</div><div class="pl-iv-facts">{"".join(facts)}</div>{table_html}{tail}</div>'
        )

    dir_interview_scorecard = dir_interview
