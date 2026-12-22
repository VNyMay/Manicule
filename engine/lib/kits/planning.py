import calendar
import math
import re
from datetime import date
from decimal import Decimal

from . import FIGURE_KEYS
from .drawing import (
    GREY,
    INK,
    PALETTE,
    WIDTH,
    accent_of,
    box,
    canvas,
    circle,
    line,
    lines_of_text,
    polygon,
    shade,
    show,
    text,
    tint,
    width_of,
    wrap,
)
from .planning_base import (
    guard,
    STATUS_WORDS,
    TABLE_PART,
    canon,
    cells,
    esc,
    head_row,
    language,
    read_block,
    row,
    section_of,
    skip,
    status_mark,
    status_of,
    table,
)
from .script import doc_writing, term
from .planning_calc import (
    DAY_INDEX,
    DAYS,
    MONTHS,
    CalcError,
    amount,
    format_clock,
    format_date,
    format_duration,
    locale_of,
    month_label,
    parse_clock,
    parse_date,
    parse_duration,
    parse_month,
)

CAL_KEYS = {"month", "start", "title"}
TIME = r"\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm|a|p)?"
SLOT = re.compile(rf"^(.+?)\s+({TIME})\s*(?:-|\u2013|to)\s*({TIME})\s*:\s*(.+)$", re.I)
TIMETABLE_KEYS = {"columns", "step", "title", "clock"}
AGENDA_KEYS = {"title", "date", "start", "place", "clock"}
BREAK = re.compile(r"^(break|lunch|coffee|tea|interval|recess|refreshments)\b", re.I)
MILESTONE_KEYS = FIGURE_KEYS | {"today"}
ROADMAP_KEYS = FIGURE_KEYS | {"periods"}
QUARTERS = ["Q1", "Q2", "Q3", "Q4"]
SPAN = re.compile(r"^(.+?)\s*(?:-|\u2013|to|until)\s*(.+)$", re.I)
STATUS_KEYS = TABLE_PART
MINUTES_KEYS = {
    "title",
    "date",
    "time",
    "place",
    "chair",
    "present",
    "apologies",
    "absent",
    "next",
}
ACTION = re.compile(r"^action\s*:\s*(.*)$", re.I)
DECISION = re.compile(r"^(?:decision|decided|agreed|resolved)\s*:\s*(.*)$", re.I)
ACTION_KEYS = TABLE_PART | {"as-of", "sort"}
RACI_KEYS = TABLE_PART | {"roles"}
RACI_WORDS = {
    "R": "Responsible",
    "A": "Accountable",
    "C": "Consulted",
    "I": "Informed",
}
RISK_KEYS = TABLE_PART | {"scale", "sort"}
MATRIX_KEYS = FIGURE_KEYS | {"scale"}
LIKELY = {
    5: {
        1: ["rare", "very unlikely", "very low"],
        2: ["unlikely", "low"],
        3: ["possible", "medium", "moderate"],
        4: ["likely", "high", "probable"],
        5: ["almost certain", "certain", "very likely", "very high"],
    },
    3: {1: ["low", "unlikely"], 2: ["medium", "possible"], 3: ["high", "likely"]},
}
IMPACT = {
    5: {
        1: ["negligible", "insignificant", "very low"],
        2: ["minor", "low"],
        3: ["moderate", "medium"],
        4: ["major", "high"],
        5: ["severe", "catastrophic", "critical", "very high", "extreme"],
    },
    3: {1: ["low", "minor"], 2: ["medium", "moderate"], 3: ["high", "major"]},
}
LEVELS = {
    5: [(4, "Low"), (9, "Medium"), (16, "High"), (25, "Very high")],
    3: [(2, "Low"), (4, "Medium"), (9, "High")],
}
ISSUE_KEYS = TABLE_PART
LOG_KEYS = {"title"}
OKR_KEYS = {"title"}
KPI_KEYS = {"period", "title"}
PRIORITY = {
    "high": ["h", "urgent", "critical", "1"],
    "medium": ["m", "med", "normal", "2"],
    "low": ["l", "minor", "3"],
}


def day_name(index, length=3, place="en"):
    from .script import DAYS as LOCAL

    local = LOCAL.get(str(place).split("-")[0])
    return local[index] if local else DAYS[index][:length]


def nice_month(year, month, place="en"):
    return f"{month_label(month, place, True)} {year}"


def clock_style(opts, place):
    value = (opts.get("clock") or "").strip().lower()
    if value in {"12", "12h", "am/pm"}:
        return True
    if value in {"24", "24h"}:
        return False
    return place == "en-us"


def place_of(doc):
    return locale_of("", language(doc))


def risk_level(score, scale):
    for top, name in LEVELS[scale]:
        if score <= top:
            return name
    return LEVELS[scale][-1][1]


def risk_value(word, table, scale):
    word = word.strip()
    if re.fullmatch(r"\d+", word):
        value = int(word)
        return value if 1 <= value <= scale else None
    found = canon(word, {str(k): v for k, v in table[scale].items()})
    return int(found) if found else None


def progress(start, target, now):
    if target == start:
        return Decimal(1) if now >= target else Decimal(0)
    share = (now - start) / (target - start)
    return max(Decimal(0), min(Decimal(1), share))


def percent_text(share):
    return f"{int((share * 100).to_integral_value())}%"


@guard
class Kit:
    DIRS = {
        "calendar",
        "month-calendar",
        "timetable",
        "schedule-grid",
        "agenda",
        "milestones",
        "roadmap",
        "status",
        "project-status",
        "rag",
        "minutes",
        "meeting-minutes",
        "actions",
        "action-list",
        "raci",
        "risks",
        "risk-register",
        "riskmatrix",
        "risk-matrix",
        "issues",
        "issue-log",
        "versions",
        "version-history",
        "decisions",
        "decision-log",
        "okr",
        "okrs",
        "kpi",
        "kpis",
    }

    def dir_calendar(self, args, body, line):
        opts, rest = read_block(self, body, line, CAL_KEYS)
        given = (opts.get("month") or args or "").strip()
        title = (opts.get("title") or "").strip()
        start = (opts.get("start") or "").strip().lower()
        opts.finish(CAL_KEYS)
        if not given and not rest:
            return
        month = parse_month(given) if given else None
        if month is None:
            self.report.error(
                line.where,
                (
                    f"calendar needs 'month: March 2027' (or 2027-03), not '{given}'"
                    if given
                    else "calendar needs 'month: March 2027'"
                ),
            )
            return
        year, number = month
        place = place_of(self)
        first = (
            6 if (start in {"sunday", "sun"} or (not start and place == "en-us")) else 0
        )
        if start and start not in {"sunday", "sun", "monday", "mon"}:
            self.report.error(line.where, "start must be monday or sunday")
        days = calendar.monthrange(year, number)[1]
        events = {}
        for ln in rest:
            key, colon, what = ln.text.strip().partition(":")
            if not colon or not what.strip():
                self.report.error(
                    ln.where,
                    f"write 'day: event', like '12: Spring fair' (found '{ln.text.strip()[:40]}')",
                )
                continue
            span = self.plan_days(key.strip(), year, number, days, ln)
            if span is None:
                continue
            for day in range(span[0], span[1] + 1):
                events.setdefault(day, []).append((what.strip(), day != span[0]))
        weeks = calendar.Calendar(firstweekday=first).monthdayscalendar(year, number)
        heads = "".join(f"<th>{day_name((first + k) % 7, 3, place)}</th>" for k in range(7))
        body_rows = []
        for week in weeks:
            tds = []
            for k, day in enumerate(week):
                weekend = (first + k) % 7 >= 5
                cls = ["pl-wknd"] if weekend else []
                if not day:
                    tds.append(f'<td class="{" ".join(cls + ["pl-out"])}"></td>')
                    continue
                notes = "".join(
                    f'<div class="pl-cal-e{" pl-cont" if cont else ""}">{self.inline(text_, line)}</div>'
                    for text_, cont in events.get(day, [])
                )
                tds.append(
                    f'<td{f" class={chr(34)}{chr(32).join(cls)}{chr(34)}" if cls else ""}><div class="pl-cal-d">{day}</div>{notes}</td>'
                )
            body_rows.append(f"<tr>{''.join(tds)}</tr>")
        name = self.inline(title, line) if title else esc(nice_month(year, number, place))
        skip(
            self,
            f'<div class="pl-cal"><div class="pl-cal-title">{name}</div><table class="pl-cal-grid rows-{len(weeks)}">'
            f'<thead><tr>{heads}</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>',
        )

    dir_month_calendar = dir_calendar

    def plan_days(self, key, year, number, days, ln):
        found = re.fullmatch(r"(\d{1,2})(?:\s*(?:-|\u2013|to)\s*(\d{1,2}))?", key)
        if found:
            first = int(found.group(1))
            last = int(found.group(2) or first)
        else:
            parts = [part.strip() for part in re.split(r"\s+(?:-|\u2013|to)\s+", key)]
            stamps = [
                parse_date(part if re.search(r"\d{4}", part) else f"{part} {year}")
                for part in parts
            ]
            if not 1 <= len(stamps) <= 2 or None in stamps:
                self.report.error(
                    ln.where,
                    f"cannot read the day '{key}' (write 12, 12-14 or 12 March {year})",
                )
                return None
            if any((s.year, s.month) != (year, number) for s in stamps):
                self.report.error(
                    ln.where, f"'{key}' is not in {nice_month(year, number)}"
                )
                return None
            first, last = stamps[0].day, stamps[-1].day
        if not 1 <= first <= days or not 1 <= last <= days:
            self.report.error(
                ln.where,
                f"{nice_month(year, number)} has no day {max(first, last) if max(first, last) > days else min(first, last)}",
            )
            return None
        if last < first:
            self.report.error(ln.where, f"'{key}' ends before it starts")
            return None
        return first, last

    def dir_timetable(self, args, body, line):
        opts, rest = read_block(self, body, line, TIMETABLE_KEYS)
        place = place_of(self)
        twelve = clock_style(opts, place)
        names = [n.strip() for n in (opts.get("columns") or "").replace("\u060c", ",").split(",") if n.strip()]
        step_text = (opts.get("step") or "").strip()
        title = (opts.get("title") or "").strip()
        opts.finish(TIMETABLE_KEYS)
        entries, seen = [], []
        for ln in rest:
            found = SLOT.match(ln.text.strip())
            if not found:
                self.report.error(
                    ln.where,
                    f"write 'Mon 09:00-10:30: Maths' (found '{ln.text.strip()[:40]}')",
                )
                continue
            start, end = parse_clock(found.group(2)), parse_clock(found.group(3))
            if start is None or end is None or end <= start:
                self.report.error(
                    ln.where,
                    f"the times '{found.group(2)}-{found.group(3)}' must be a start and a later end, like 09:00-10:30",
                )
                continue
            what = cells(found.group(4))
            for col in [c.strip() for c in found.group(1).replace("\u060c", ",").split(",") if c.strip()]:
                entries.append(
                    {
                        "col": col,
                        "start": start,
                        "end": end,
                        "what": what[0],
                        "note": " | ".join(what[1:]),
                        "ln": ln,
                    }
                )
                if col.lower() not in [s.lower() for s in seen]:
                    seen.append(col)
        if not entries:
            return
        columns = names or seen
        if not names and all(c.lower() in DAY_INDEX for c in seen):
            columns = sorted(seen, key=lambda c: DAY_INDEX[c.lower()])

        def slot_of(col):
            low = col.lower()
            for k, name in enumerate(columns):
                if name.lower() == low or (
                    low in DAY_INDEX
                    and name.lower() in DAY_INDEX
                    and DAY_INDEX[low] == DAY_INDEX[name.lower()]
                ):
                    return k
            return None

        placed = []
        for entry in entries:
            k = slot_of(entry["col"])
            if k is None:
                self.report.error(
                    entry["ln"].where,
                    f"'{entry['col']}' is not one of the columns ({', '.join(columns)})",
                )
                continue
            clash = next(
                (
                    p
                    for p in placed
                    if p["k"] == k
                    and p["start"] < entry["end"]
                    and entry["start"] < p["end"]
                ),
                None,
            )
            if clash:
                self.report.error(
                    entry["ln"].where,
                    f"'{entry['what']}' overlaps '{clash['what']}' on {columns[k]}",
                )
                continue
            placed.append({**entry, "k": k})
        if not placed:
            return
        origin = min(p["start"] for p in placed)
        finish = max(p["end"] for p in placed)
        if step_text:
            step = parse_duration(step_text)
            if not step or step < 5:
                self.report.error(line.where, "step is the minutes in one row, like 30")
                step = None
        else:
            step = None
        if step is None:
            step = 0
            for p in placed:
                step = math.gcd(step, p["start"] - origin, p["end"] - origin)
            step = max(step or 60, 5)
            if step > 60 and step % 60 == 0:
                step = 60
        count = math.ceil((finish - origin) / step)
        if count > 72:
            self.report.error(
                line.where,
                f"the day is split into {count} rows; set 'step: 30' or a larger step",
            )
            return
        starts = {}
        for p in placed:
            if (p["start"] - origin) % step or (p["end"] - origin) % step:
                self.report.warn(
                    p["ln"].where,
                    f"'{p['what']}' does not line up with {step}-minute rows, so it is rounded",
                )
            first = (p["start"] - origin) // step
            span = max(1, math.ceil((p["end"] - origin) / step) - first)
            starts[(first, p["k"])] = (p, span)
        covered = set()
        for (first, k), (p, span) in starts.items():
            for r in range(first + 1, first + span):
                covered.add((r, k))
        heads = "<th></th>" + "".join(
            f"<th>{self.inline(c, line)}</th>" for c in columns
        )
        body_rows = []
        for r in range(count):
            at = origin + r * step
            label = (
                format_clock(at, twelve)
                if (at % 60 == 0 or step >= 30 or r == 0)
                else ""
            )
            tds = [f'<td class="pl-tt-time">{esc(label)}</td>']
            for k in range(len(columns)):
                if (r, k) in covered:
                    continue
                if (r, k) in starts:
                    p, span = starts[(r, k)]
                    when = f"{format_clock(p['start'], twelve)}\u2013{format_clock(p['end'], twelve)}"
                    note = (
                        f'<div class="pl-tt-note">{self.inline(p["note"], line)}</div>'
                        if p["note"]
                        else ""
                    )
                    tds.append(
                        f'<td class="pl-tt-on" rowspan="{span}"><div class="pl-tt-what">{self.inline(p["what"], line)}</div>'
                        f'{note}<div class="pl-tt-when">{esc(when)}</div></td>'
                    )
                else:
                    tds.append("<td></td>")
            body_rows.append(
                f'<tr{" class=" + chr(34) + "pl-hour" + chr(34) if at % 60 == 0 and r else ""}>{"".join(tds)}</tr>'
            )
        head = (
            f'<div class="pl-title">{self.inline(title, line)}</div>' if title else ""
        )
        skip(
            self,
            f'<div class="pl-tt" style="--cols:{len(columns)}">{head}<table class="pl-tt-grid">'
            f'<thead><tr>{heads}</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>',
        )

    dir_schedule_grid = dir_timetable

    def dir_agenda(self, args, body, line):
        opts, rest = read_block(self, body, line, AGENDA_KEYS)
        place = place_of(self)
        twelve = clock_style(opts, place)
        start_text = (opts.get("start") or "").strip()
        start = parse_clock(start_text) if start_text else None
        if start_text and start is None:
            self.report.error(
                line.where,
                f"start must be a time like 18:30 or 6:30pm (not '{start_text}')",
            )
        title = (opts.get("title") or "").strip()
        when = (opts.get("date") or "").strip()
        venue = (opts.get("place") or "").strip()
        opts.finish(AGENDA_KEYS)
        items = []
        for ln in rest:
            parts = cells(ln.text)
            if not parts[0]:
                self.report.error(ln.where, "each agenda line starts with the item")
                continue
            minutes, lead = None, ""
            rest_parts = parts[1:]
            if rest_parts and rest_parts[0]:
                minutes = parse_duration(rest_parts[0])
                if minutes is None:
                    if len(rest_parts) > 1:
                        self.report.error(
                            ln.where,
                            f"'{rest_parts[0]}' is not a length of time (write 10 or 1h 30)",
                        )
                        continue
                    lead = rest_parts[0]
                else:
                    lead = " | ".join(rest_parts[1:])
            elif len(rest_parts) > 1:
                lead = " | ".join(rest_parts[1:])
            items.append(
                {
                    "name": parts[0],
                    "minutes": minutes,
                    "lead": lead,
                    "pause": bool(BREAK.match(parts[0])),
                }
            )
        if not items and not title:
            return
        timed = start is not None
        at, number, rows = start, 0, []
        total = sum(i["minutes"] or 0 for i in items)
        for item in items:
            clock = format_clock(at, twelve) if timed else ""
            if not item["pause"]:
                number += 1
            mark = "" if item["pause"] else str(number)
            length = format_duration(item["minutes"]) if item["minutes"] else ""
            cls = "pl-pause" if item["pause"] else ""
            rows.append(
                row(
                    [
                        esc(clock),
                        mark,
                        self.inline(item["name"], line),
                        self.inline(item["lead"], line),
                        esc(length),
                    ],
                    ["pl-ag-time", "pl-ag-no", "", "pl-ag-lead", "r pl-ag-len"],
                    cls,
                )
            )
            if timed and item["minutes"]:
                at += item["minutes"]
        if timed and items:
            rows.append(
                row(
                    [esc(format_clock(at, twelve)), "", "Close", "", ""],
                    ["pl-ag-time", "pl-ag-no", "", "", ""],
                    "pl-ag-end",
                )
            )
        elif total:
            rows.append(
                row(
                    ["", "", "Total", "", esc(format_duration(total))],
                    ["", "", "", "", "r"],
                    "pl-ag-end",
                )
            )
        bits = []
        if when:
            day = parse_date(when, place)
            bits.append(
                esc(format_date(day, place, True)) if day else self.inline(when, line)
            )
        if timed and items:
            bits.append(
                esc(f"{format_clock(start, twelve)}\u2013{format_clock(at, twelve)}")
            )
        elif timed:
            bits.append(esc(format_clock(start, twelve)))
        if venue:
            bits.append(self.inline(venue, line))
        head = (
            f'<div class="pl-title">{self.inline(title, line)}</div>' if title else ""
        )
        dot = " \u00b7 "
        sub = f'<div class="pl-sub-line">{dot.join(bits)}</div>' if bits else ""
        table_html = (
            f'<table class="pl-ag-t"><tbody>{"".join(rows)}</tbody></table>'
            if rows
            else ""
        )
        skip(self, f'<div class="pl-agenda">{head}{sub}{table_html}</div>')

    def dir_milestones(self, args, body, line):
        opts, rest = read_block(self, body, line, MILESTONE_KEYS)
        place = place_of(self)
        marks = []
        for ln in rest:
            when, colon, what = ln.text.strip().partition(":")
            day = parse_date(when, place) if colon else None
            if not colon or day is None or not what.strip():
                self.report.error(
                    ln.where,
                    f"write 'date: milestone', like '2027-03-15: Pilot starts' (found '{ln.text.strip()[:40]}')",
                )
                continue
            marks.append((day, what.strip()))
        today = None
        if (opts.get("today") or "").strip():
            today = parse_date(opts.get("today"), place)
            if today is None:
                self.report.error(
                    line.where, f"cannot read the date '{opts.get('today')}' for today"
                )
        if not marks:
            opts.finish(MILESTONE_KEYS)
            return
        marks.sort(key=lambda m: m[0])
        markup = self.plan_draw_milestones(marks, today, accent_of(self), place)
        show(self, opts, line, markup, MILESTONE_KEYS)

    def plan_draw_milestones(self, marks, today, accent, place):
        left, right = 18.0, WIDTH - 18
        first = min([m[0] for m in marks] + ([today] if today else []))
        last = max([m[0] for m in marks] + ([today] if today else []))
        span = max((last - first).days, 1)
        pad = max(2, round(span * 0.03))
        low = first.toordinal() - pad
        high = last.toordinal() + pad

        def px(day):
            return left + (day.toordinal() - low) / (high - low) * (right - left)

        label_w, size = 108.0, 11
        sides = {1: [], -1: []}
        placed = []
        for k, (day, what) in enumerate(marks):
            x = px(day)
            side = 1 if k % 2 == 0 else -1
            level = 0
            while any(
                abs(x - other) < label_w + 6 and lv == level
                for other, lv in sides[side]
            ):
                level += 1
            sides[side].append((x, level))
            placed.append((day, what, x, side, level))
        rows_up = max([lv for _, lv in sides[1]] + [-1]) + 1
        rows_down = max([lv for _, lv in sides[-1]] + [-1]) + 1
        block = 50.0
        mid = 22 + rows_up * block
        parts = []
        deep = shade(accent, 0.3)
        parts.append(line(left, mid, right, mid, INK, 1.3))
        months = []
        cursor = date(first.year, first.month, 1)
        while cursor.toordinal() <= high:
            if cursor.toordinal() >= low:
                months.append(cursor)
            cursor = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
        every = max(1, math.ceil(len(months) / 12))
        for k, month in enumerate(months):
            x = px(month)
            parts.append(line(x, mid - 3, x, mid + 3, INK, 0.9))
            ahead = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
            centre = (x + px(ahead)) / 2
            if k % every == 0 and left + 8 < centre < right - 8:
                name = month_label(month.month, place) + (
                    f" {month.year}" if month.month == 1 or k == 0 else ""
                )
                parts.append(text(centre, mid + 14, name, 9, "middle", fill=GREY))
        if today:
            x = px(today)
            parts.append(line(x, 6, x, mid + 20 + rows_down * block, deep, 0.9, "3 2"))
            parts.append(text(x, 4, term(doc_writing(self), "Today"), 9.5, "middle", "bold", deep))
        for day, what, x, side, level in placed:
            done = today is not None and day <= today
            reach = 16 + level * block
            if side > 0:
                tip = mid - reach
                parts.append(line(x, mid - 6, x, tip + 2, GREY, 0.7))
                base = tip - 4
            else:
                tip = mid + 18 + reach
                parts.append(line(x, mid + 6, x, tip - 12, GREY, 0.7))
                base = tip
            anchor = "start"
            tx = x + 3
            if x + label_w > right + 10:
                anchor, tx = "end", x - 3
            chunk = wrap(what, label_w, size)[:2]
            stamp = format_date(day, place)
            if side > 0:
                top = base - 13 * (len(chunk)) - 2
                parts.append(text(tx, top, stamp, 9, anchor, fill=GREY))
                parts.append(
                    lines_of_text(tx, top + 13, chunk, size, 13, anchor=anchor)
                )
            else:
                parts.append(text(tx, base, stamp, 9, anchor, fill=GREY))
                parts.append(
                    lines_of_text(tx, base + 13, chunk, size, 13, anchor=anchor)
                )
            fill = accent if done or today is None else "#ffffff"
            parts.append(
                polygon(
                    [(x, mid - 6), (x + 6, mid), (x, mid + 6), (x - 6, mid)],
                    fill,
                    accent,
                    1.4,
                )
            )
        height = mid + 26 + rows_down * block
        return canvas(height, parts)

    def dir_roadmap(self, args, body, line):
        opts, rest = read_block(self, body, line, ROADMAP_KEYS)
        names = [n.strip() for n in (opts.get("periods") or "").replace("\u060c", ",").split(",") if n.strip()]
        lanes, current, raw = [], None, []
        for ln in rest:
            title = section_of(ln.text)
            if title is not None:
                current = {"name": title, "items": []}
                lanes.append(current)
                continue
            name, colon, spec = ln.text.strip().rpartition(":")
            if not colon or not name.strip() or not spec.strip():
                self.report.error(
                    ln.where, f"write 'Item: Q1-Q2' (found '{ln.text.strip()[:40]}')"
                )
                continue
            if current is None:
                current = {"name": "", "items": []}
                lanes.append(current)
            item = {"name": name.strip(), "spec": spec.strip(), "ln": ln}
            current["items"].append(item)
            raw.append(item)
        if not raw:
            opts.finish(ROADMAP_KEYS)
            return
        if not names:
            tokens = [
                t.strip()
                for i in raw
                for t in (
                    SPAN.match(i["spec"]).groups()
                    if SPAN.match(i["spec"])
                    else [i["spec"]]
                )
            ]
            if all(t.upper() in QUARTERS for t in tokens):
                names = QUARTERS[:]
            elif all(t.lower()[:3] in {m.lower()[:3] for m in MONTHS} for t in tokens):
                used = [
                    [m.lower()[:3] for m in MONTHS].index(t.lower()[:3]) for t in tokens
                ]
                names = [
                    m[:3] for m in MONTHS[min(used) : max(max(used) + 1, min(used) + 3)]
                ]
            elif all(t.isdigit() for t in tokens):
                names = [str(k) for k in range(1, max(int(t) for t in tokens) + 1)]
        index = {n.lower(): k for k, n in enumerate(names)}
        for k, n in enumerate(names):
            index.setdefault(n.lower()[:3], k)
            short = n.split()[0].lower()
            index.setdefault(short, k)
        good = []
        for item in raw:
            match = SPAN.match(item["spec"])
            ends = [g.strip() for g in match.groups()] if match else [item["spec"]]
            spots = [index.get(e.lower(), index.get(e.lower()[:3])) for e in ends]
            if None in spots:
                self.report.error(
                    item["ln"].where,
                    f"cannot place '{item['spec']}' (use the periods: {', '.join(names) or 'Q1, Q2, Q3, Q4'})",
                )
                continue
            if spots[-1] < spots[0]:
                self.report.error(
                    item["ln"].where, f"'{item['name']}' ends before it starts"
                )
                continue
            item["from"], item["to"] = spots[0], spots[-1]
            good.append(item)
        for lane in lanes:
            lane["items"] = [i for i in lane["items"] if i in good]
        lanes = [lane for lane in lanes if lane["items"]]
        if not lanes:
            opts.finish(ROADMAP_KEYS)
            return
        show(
            self,
            opts,
            line,
            self.plan_draw_roadmap(lanes, names, accent_of(self)),
            ROADMAP_KEYS,
        )

    def plan_draw_roadmap(self, lanes, names, accent):
        label_w = 0.0
        if any(lane["name"] for lane in lanes):
            label_w = min(
                132,
                max(70, max(width_of(lane["name"], 10.5, True) for lane in lanes) + 18),
            )
        chart_x = label_w
        cell = (WIDTH - chart_x) / len(names)
        deep = shade(accent, 0.35)
        palette = [accent, *PALETTE[1:]]
        parts = [box(chart_x, 0, WIDTH - chart_x, 22, tint(accent, 0.86))]
        for k, name in enumerate(names):
            parts.append(
                text(chart_x + (k + 0.5) * cell, 15, name, 10, "middle", "bold", deep)
            )
        y = 22.0
        grid_top = y
        bars = []
        for number, lane in enumerate(lanes):
            tracks = []
            for item in lane["items"]:
                slot = next(
                    (
                        t
                        for t, used in enumerate(tracks)
                        if all(item["from"] > b or item["to"] < a for a, b in used)
                    ),
                    None,
                )
                if slot is None:
                    tracks.append([])
                    slot = len(tracks) - 1
                tracks[slot].append((item["from"], item["to"]))
                item["track"] = slot
            height = 8 + 24 * len(tracks)
            colour = palette[number % len(palette)]
            if number % 2:
                parts.append(box(0, y, WIDTH, height, "#f6f6f3"))
            if lane["name"]:
                chunk = wrap(lane["name"], label_w - 14, 10.5, True)[:3]
                parts.append(
                    lines_of_text(
                        8,
                        y + height / 2 + 4 - 6.5 * (len(chunk) - 1),
                        chunk,
                        10.5,
                        13,
                        weight="bold",
                        fill=shade(colour, 0.15),
                    )
                )
            for item in lane["items"]:
                x0 = chart_x + item["from"] * cell + 3
                x1 = chart_x + (item["to"] + 1) * cell - 3
                top = y + 6 + item["track"] * 24
                bars.append(box(x0, top, x1 - x0, 18, colour, r=3))
                room = x1 - x0 - 10
                label = item["name"]
                while label and width_of(label, 9.5) > room:
                    label = label[:-2].rstrip() + "\u2026" if len(label) > 2 else ""
                if label:
                    bars.append(
                        text(
                            x0 + 5,
                            top + 12.5,
                            label,
                            9.5,
                            fill="#ffffff",
                            weight="bold",
                        )
                    )
            y += height
            parts.append(line(0, y, WIDTH, y, "#dcdcd6", 0.6))
        grid = [
            line(chart_x + k * cell, grid_top, chart_x + k * cell, y, "#e2e2dc", 0.6)
            for k in range(len(names) + 1)
        ]
        if chart_x:
            grid.append(line(chart_x, 0, chart_x, y, "#bdbdb6", 0.8))
        return canvas(y + 2, parts + grid + bars)

    def dir_status(self, args, body, line):
        opts, rest = read_block(self, body, line, STATUS_KEYS)
        entries = []
        for ln in rest:
            parts = cells(ln.text, 4)
            if not parts[0] or len(parts) > 4:
                self.report.error(
                    ln.where, "write 'Workstream | status | notes | owner'"
                )
                continue
            kind = status_of(parts[1])
            if kind is None:
                self.report.error(
                    ln.where,
                    f"'{parts[1]}' is not a status (use on track, at risk, off track, done, not started, in progress or on hold)",
                )
                continue
            entries.append((parts, kind))
        if not entries:
            opts.finish(STATUS_KEYS)
            return
        owners = any(p[3] for p, _ in entries)
        heads = ["Workstream", "Status", "Notes"] + (["Owner"] if owners else [])
        rows = []
        for parts, kind in entries:
            values = [
                self.inline(parts[0], line),
                status_mark(kind),
                self.inline(parts[2], line),
            ]
            if owners:
                values.append(self.inline(parts[3], line))
            rows.append(row(values, ["", "pl-nowrap", "", ""]))
        counts = {}
        for _, kind in entries:
            counts[kind] = counts.get(kind, 0) + 1
        order = ["done", "good", "doing", "risk", "bad", "hold", "todo"]
        summary = ", ".join(
            f"{counts[k]} {STATUS_WORDS[k].lower()}" for k in order if k in counts
        )
        foot = f'<div class="src">{len(entries)} in all: {esc(summary)}.</div>'
        table(
            self, opts, line, head_row(heads), rows, "status", True, STATUS_KEYS, foot
        )

    dir_project_status = dir_status
    dir_rag = dir_status

    def dir_minutes(self, args, body, line):
        opts, rest = read_block(self, body, line, MINUTES_KEYS)
        place = place_of(self)
        facts = []
        for key, label in (
            ("date", "Date"),
            ("time", "Time"),
            ("place", "Place"),
            ("chair", "Chair"),
            ("present", "Present"),
            ("apologies", "Apologies"),
            ("absent", "Absent"),
        ):
            value = (opts.get(key) or "").strip()
            if not value:
                continue
            if key == "date":
                day = parse_date(value, place)
                shown = (
                    esc(format_date(day, place, True))
                    if day
                    else self.inline(value, line)
                )
            else:
                shown = self.inline(value, line)
            facts.append(
                f'<div class="pl-fact"><span>{label}</span><span>{shown}</span></div>'
            )
        title = (opts.get("title") or "").strip()
        following = (opts.get("next") or "").strip()
        opts.finish(MINUTES_KEYS)
        items, actions, current = [], [], None
        for ln in rest:
            heading = section_of(ln.text)
            if heading is not None:
                current = {"title": heading, "parts": []}
                items.append(current)
                continue
            if current is None:
                current = {"title": "", "parts": []}
                items.append(current)
            stripped = ln.text.strip()
            act = ACTION.match(stripped)
            dec = DECISION.match(stripped)
            if act:
                parts = cells(act.group(1))
                if len(parts) == 1:
                    owner, task, due = "", parts[0], ""
                else:
                    owner, task, due = (parts + ["", ""])[:3]
                ref = f"{len(items)}.{sum(1 for p in current['parts'] if p[0] == 'action') + 1}"
                current["parts"].append(("action", (owner, task, due, ref)))
                actions.append((ref, owner, task, due))
            elif dec:
                current["parts"].append(("decision", dec.group(1)))
            else:
                current["parts"].append(("text", stripped))
        if not facts and not items and not title:
            return
        out = []
        for number, item in enumerate(items, 1):
            inner = []
            for kind, value in item["parts"]:
                if kind == "text":
                    inner.append(f"<p>{self.inline(value, line)}</p>")
                elif kind == "decision":
                    inner.append(
                        f'<p class="pl-mn-dec"><span class="pl-mn-tag">Decision</span>{self.inline(value, line)}</p>'
                    )
                else:
                    owner, task, due, ref = value
                    who = f" <b>{self.inline(owner, line)}</b>" if owner else ""
                    by = (
                        f' <span class="pl-muted">by {self.plan_due(due, place, line)}</span>'
                        if due
                        else ""
                    )
                    inner.append(
                        f'<p class="pl-mn-act"><span class="pl-mn-tag">Action</span>{self.inline(task, line)}{"," if who else ""}{who}{by}</p>'
                    )
            head = (
                f'<div class="pl-mn-h"><span class="pl-mn-n">{number}</span>{self.inline(item["title"], line)}</div>'
                if item["title"]
                else ""
            )
            out.append(
                f'<div class="pl-mn-item">{head}<div class="pl-mn-body">{"".join(inner)}</div></div>'
            )
        summary = ""
        if actions:
            rows = "".join(
                row(
                    [
                        esc(ref),
                        self.inline(task, line),
                        self.inline(owner, line),
                        self.plan_due(due, place, line) if due else "",
                    ],
                    ["pl-nowrap", "", "", "pl-nowrap"],
                )
                for ref, owner, task, due in actions
            )
            summary = (
                f'<div class="pl-mn-actions"><div class="pl-mn-st">Actions</div><table class="data pl-t">'
                f'{head_row(["Item", "Action", "Owner", "Due"])}<tbody>{rows}</tbody></table></div>'
            )
        tail = (
            f'<p class="pl-mn-next"><b>Next meeting:</b> {self.inline(following, line)}</p>'
            if following
            else ""
        )
        head = f'<div class="pl-title">{self.inline(title, line) if title else "Minutes"}</div>'
        self.emit(
            f'<div class="pl-minutes">{head}<div class="pl-facts">{"".join(facts)}</div>{"".join(out)}{summary}{tail}</div>'
        )

    dir_meeting_minutes = dir_minutes

    def plan_due(self, text_, place, line):
        day = parse_date(text_, place)
        return esc(format_date(day, place)) if day else self.inline(text_, line)

    def dir_actions(self, args, body, line):
        opts, rest = read_block(self, body, line, ACTION_KEYS)
        place = place_of(self)
        as_of = None
        if (opts.get("as-of") or "").strip():
            as_of = parse_date(opts.get("as-of"), place)
            if as_of is None:
                self.report.error(
                    line.where,
                    f"cannot read the date '{opts.get('as-of')}' (write it like 1 April 2027)",
                )
        order = (opts.get("sort") or "").strip().lower()
        if order and order not in {"due", "owner", "no"}:
            self.report.error(line.where, "sort must be due or owner")
            order = ""
        entries = []
        for ln in rest:
            parts = cells(ln.text, 4)
            if not parts[0] or len(parts) > 4:
                self.report.error(ln.where, "write 'Action | owner | due | status'")
                continue
            due = parse_date(parts[2], place) if parts[2] else None
            kind = status_of(parts[3])
            if kind is None:
                self.report.error(
                    ln.where,
                    f"'{parts[3]}' is not a status (use done, open, in progress or on hold)",
                )
                continue
            entries.append(
                {"parts": parts, "due": due, "kind": kind, "n": len(entries) + 1}
            )
        if not entries:
            opts.finish(ACTION_KEYS)
            return
        if order == "due":
            entries.sort(key=lambda e: (e["due"] is None, e["due"] or date.max))
        elif order == "owner":
            entries.sort(key=lambda e: e["parts"][1].lower())
        rows, late = [], 0
        for e in entries:
            parts, kind = e["parts"], e["kind"]
            overdue = (
                as_of is not None
                and e["due"] is not None
                and e["due"] < as_of
                and kind != "done"
            )
            late += overdue
            due = (
                esc(format_date(e["due"], place))
                if e["due"]
                else self.inline(parts[2], line)
            )
            if kind == "done":
                state = status_mark("done")
            elif overdue:
                state = status_mark("bad", "Overdue")
            else:
                state = status_mark(
                    kind, parts[3].strip().capitalize() if parts[3].strip() else "Open"
                )
            rows.append(
                row(
                    [
                        str(e["n"]),
                        self.inline(parts[0], line),
                        self.inline(parts[1], line),
                        due,
                        state,
                    ],
                    ["pl-ag-no", "", "", "pl-nowrap", "pl-nowrap"],
                    "pl-late" if overdue else "",
                )
            )
        done = sum(1 for e in entries if e["kind"] == "done")
        bits = [f"{done} of {len(entries)} done"]
        if as_of:
            bits.append(f"{late} overdue at {format_date(as_of, place)}")
        foot = f'<div class="src">{esc(", ".join(bits))}.</div>'
        table(
            self,
            opts,
            line,
            head_row(["No.", "Action", "Owner", "Due", "Status"]),
            rows,
            "actions",
            True,
            ACTION_KEYS,
            foot,
        )

    dir_action_list = dir_actions

    def dir_raci(self, args, body, line):
        opts, rest = read_block(self, body, line, RACI_KEYS)
        roles = [r.strip() for r in (opts.get("roles") or "").replace("\u060c", ",").split(",") if r.strip()]
        if not rest:
            opts.finish(RACI_KEYS)
            return
        if not roles:
            self.report.error(
                line.where,
                "raci needs 'roles: Lead, Designer, Client' (the column names)",
            )
            opts.finish(RACI_KEYS)
            return
        rows = []
        for ln in rest:
            parts = cells(ln.text)
            if not parts[0]:
                self.report.error(ln.where, "each line starts with the task")
                continue
            marks = parts[1:]
            if len(marks) > len(roles):
                self.report.error(
                    ln.where,
                    f"'{parts[0]}' has {len(marks)} letters but there are {len(roles)} roles",
                )
                continue
            marks += [""] * (len(roles) - len(marks))
            letters = []
            bad = False
            for mark in marks:
                found = re.sub(r"[\s,/+]", "", mark.upper())
                if any(ch not in RACI_WORDS for ch in found):
                    self.report.error(ln.where, f"'{mark}' is not R, A, C or I")
                    bad = True
                letters.append("".join(ch for ch in "RACI" if ch in found))
            if bad:
                continue
            owners = sum("A" in m for m in letters)
            if owners != 1:
                self.report.warn(
                    ln.where,
                    f"'{parts[0]}' should have exactly one A (Accountable), not {owners}",
                )
            if not any("R" in m for m in letters):
                self.report.warn(ln.where, f"'{parts[0]}' has no one Responsible (R)")
            shown = [
                (
                    f'<span class="pl-rl{" pl-rl-a" if "A" in m else ""}">{m}</span>'
                    if m
                    else ""
                )
                for m in letters
            ]
            rows.append(
                row([self.inline(parts[0], line), *shown], [""] + ["c"] * len(roles))
            )
        if not rows:
            opts.finish(RACI_KEYS)
            return
        heads = head_row(
            ["Task", *[self.inline(r, line) for r in roles]], [""] + ["c"] * len(roles)
        )
        legend = " \u00b7 ".join(f"<b>{k}</b> {v}" for k, v in RACI_WORDS.items())
        table(
            self,
            opts,
            line,
            heads,
            rows,
            "raci",
            True,
            RACI_KEYS,
            f'<div class="src">{legend}</div>',
        )

    def plan_risks(self, rest, scale):
        risks = []
        for ln in rest:
            parts = cells(ln.text, 5)
            if not parts[0] or len(parts) > 5:
                self.report.error(
                    ln.where, "write 'Risk | likelihood | impact | owner | response'"
                )
                continue
            chance = risk_value(parts[1], LIKELY, scale)
            impact = risk_value(parts[2], IMPACT, scale)
            if chance is None or impact is None:
                bad = parts[1] if chance is None else parts[2]
                what = "likelihood" if chance is None else "impact"
                self.report.error(
                    ln.where,
                    f"the {what} '{bad}' must be 1 to {scale}"
                    + (
                        " or a word like likely or major"
                        if scale == 5
                        else " or low, medium, high"
                    ),
                )
                continue
            risks.append(
                {
                    "id": f"R{len(risks) + 1}",
                    "name": parts[0],
                    "chance": chance,
                    "impact": impact,
                    "score": chance * impact,
                    "owner": parts[3],
                    "plan": parts[4],
                }
            )
        return risks

    def plan_scale(self, opts, line):
        given = (opts.get("scale") or "5").strip()
        if given not in {"3", "5"}:
            self.report.error(line.where, "scale must be 3 or 5")
            return 5
        return int(given)

    def dir_risks(self, args, body, line):
        opts, rest = read_block(self, body, line, RISK_KEYS)
        scale = self.plan_scale(opts, line)
        ordered = opts.flag("sort")
        risks = self.plan_risks(rest, scale)
        if not risks:
            opts.finish(RISK_KEYS)
            return
        if ordered:
            risks = sorted(risks, key=lambda r: -r["score"])
        owners = any(r["owner"] for r in risks)
        plans = any(r["plan"] for r in risks)
        heads = (
            ["ID", "Risk", "L", "I", "Score", "Rating"]
            + (["Owner"] if owners else [])
            + (["Response"] if plans else [])
        )
        classes = ["pl-nowrap", "", "c", "c", "c", "pl-nowrap", "", ""]
        rows = []
        steps = [top for top, _ in LEVELS[scale]]
        for r in risks:
            level = risk_level(r["score"], scale)
            depth = [name for _, name in LEVELS[scale]].index(level)
            mark = f'<span class="pl-lvl pl-lvl-{depth + (4 - len(steps))}"><i></i>{level}</span>'
            values = [
                r["id"],
                self.inline(r["name"], line),
                str(r["chance"]),
                str(r["impact"]),
                f"<b>{r['score']}</b>",
                mark,
            ]
            values += [self.inline(r["owner"], line)] if owners else []
            values += [self.inline(r["plan"], line)] if plans else []
            rows.append(row(values, classes[: len(values)]))
        foot = f'<div class="src">L likelihood, I impact, each 1 to {scale}; score L \u00d7 I.</div>'
        table(
            self,
            opts,
            line,
            head_row(heads, classes[: len(heads)]),
            rows,
            "risks",
            True,
            RISK_KEYS,
            foot,
        )

    dir_risk_register = dir_risks

    def dir_riskmatrix(self, args, body, line):
        opts, rest = read_block(self, body, line, MATRIX_KEYS)
        scale = self.plan_scale(opts, line)
        risks = self.plan_risks(rest, scale)
        if not risks:
            opts.finish(MATRIX_KEYS)
            return
        show(
            self,
            opts,
            line,
            self.plan_draw_matrix(risks, scale, accent_of(self)),
            MATRIX_KEYS,
        )

    dir_risk_matrix = dir_riskmatrix

    def plan_draw_matrix(self, risks, scale, accent):
        left, top = 104.0, 8.0
        size = min(64.0, (WIDTH - left - 150) / scale)
        grid = size * scale
        names_x = left + grid + 22
        parts = []
        shades = [0.9, 0.72, 0.5, 0.22] if scale == 5 else [0.86, 0.6, 0.25]
        names = [n for _, n in LEVELS[scale]]
        for i in range(scale):
            for c in range(scale):
                chance, impact = scale - i, c + 1
                depth = names.index(risk_level(chance * impact, scale))
                fill = tint(accent, shades[depth])
                parts.append(
                    box(
                        left + c * size,
                        top + i * size,
                        size,
                        size,
                        fill,
                        "#ffffff",
                        1.2,
                    )
                )
        parts.append(box(left, top, grid, grid, "none", INK, 1))
        words = {
            5: (
                ["Rare", "Unlikely", "Possible", "Likely", "Almost certain"],
                ["Negligible", "Minor", "Moderate", "Major", "Severe"],
            ),
            3: (["Low", "Medium", "High"], ["Low", "Medium", "High"]),
        }[scale]
        for k in range(scale):
            y = top + (scale - k - 0.5) * size
            parts.append(text(left - 6, y + 3.5, str(k + 1), 9.5, "end", fill=GREY))
            side = wrap(words[0][k], left - 40, 8.5)
            parts.append(
                lines_of_text(
                    left - 18,
                    y + 3 - 5 * (len(side) - 1),
                    side,
                    8.5,
                    10,
                    anchor="end",
                    fill=GREY,
                )
            )
            x = left + (k + 0.5) * size
            parts.append(text(x, top + grid + 13, str(k + 1), 9.5, "middle", fill=GREY))
            chunk = wrap(words[1][k], size - 4, 8.5)
            parts.append(
                lines_of_text(
                    x, top + grid + 25, chunk, 8.5, 10, anchor="middle", fill=GREY
                )
            )
        cy = top + grid / 2
        parts.append(
            text(
                14,
                cy,
                "Likelihood",
                11,
                "middle",
                "bold",
                transform=f"rotate(-90 14 {cy:.1f})",
            )
        )
        parts.append(
            text(left + grid / 2, top + grid + 50, "Impact", 11, "middle", "bold")
        )
        cellmap = {}
        for r in risks:
            cellmap.setdefault((r["chance"], r["impact"]), []).append(r)
        for (chance, impact), group in cellmap.items():
            x0 = left + (impact - 1) * size
            y0 = top + (scale - chance) * size
            depth = names.index(risk_level(chance * impact, scale))
            dark = shades[depth] < 0.45
            per = max(1, int((size - 6) // 22))
            for k, r in enumerate(group[: per * per]):
                gx = x0 + 6 + (k % per) * 22 + 9
                gy = y0 + 6 + (k // per) * 18 + 8
                parts.append(circle(gx, gy, 8.5, "#ffffff" if dark else INK, "none"))
                parts.append(
                    text(
                        gx,
                        gy + 3.2,
                        r["id"],
                        8,
                        "middle",
                        "bold",
                        INK if dark else "#ffffff",
                    )
                )
        y = top + 10
        parts.append(text(names_x, y, "Risks", 10.5, weight="bold"))
        y += 15
        for r in risks:
            chunk = wrap(f"{r['id']}  {r['name']}", WIDTH - names_x - 2, 9.5)[:2]
            parts.append(lines_of_text(names_x, y, chunk, 9.5, 11.5))
            y += 11.5 * len(chunk) + 3
        legend_y = max(y + 8, top + grid - 40)
        for depth, name in enumerate(names):
            ly = legend_y + depth * 13
            parts.append(
                box(names_x, ly - 8, 10, 10, tint(accent, shades[depth]), INK, 0.4)
            )
            parts.append(text(names_x + 15, ly, name, 9, fill=GREY))
        height = max(top + grid + 58, legend_y + len(names) * 13 + 4)
        return canvas(height, parts)

    def dir_issues(self, args, body, line):
        opts, rest = read_block(self, body, line, ISSUE_KEYS)
        place = place_of(self)
        entries = []
        for ln in rest:
            parts = cells(ln.text, 5)
            if not parts[0] or len(parts) > 5:
                self.report.error(
                    ln.where, "write 'Issue | priority | owner | raised | status'"
                )
                continue
            level = canon(parts[1], PRIORITY) if parts[1] else ""
            if level is None:
                self.report.error(
                    ln.where, f"priority '{parts[1]}' must be high, medium or low"
                )
                continue
            kind = status_of(parts[4])
            if kind is None:
                self.report.error(
                    ln.where,
                    f"'{parts[4]}' is not a status (use open, in progress, on hold or closed)",
                )
                continue
            entries.append((parts, level, kind))
        if not entries:
            opts.finish(ISSUE_KEYS)
            return
        rows = []
        for k, (parts, level, kind) in enumerate(entries, 1):
            raised = parse_date(parts[3], place) if parts[3] else None
            when = (
                esc(format_date(raised, place))
                if raised
                else self.inline(parts[3], line)
            )
            word = parts[4].strip().capitalize() or "Open"
            state = status_mark(kind, word)
            prio = (
                f'<span class="pl-prio pl-prio-{level}">{level.capitalize()}</span>'
                if level
                else ""
            )
            rows.append(
                row(
                    [
                        f"I{k}",
                        self.inline(parts[0], line),
                        prio,
                        self.inline(parts[2], line),
                        when,
                        state,
                    ],
                    ["pl-nowrap", "", "", "", "pl-nowrap", "pl-nowrap"],
                )
            )
        open_count = sum(1 for _, _, kind in entries if kind != "done")
        foot = f'<div class="src">{open_count} of {len(entries)} still open.</div>'
        table(
            self,
            opts,
            line,
            head_row(["ID", "Issue", "Priority", "Owner", "Raised", "Status"]),
            rows,
            "issues",
            True,
            ISSUE_KEYS,
            foot,
        )

    dir_issue_log = dir_issues

    def dir_versions(self, args, body, line):
        opts, rest = read_block(self, body, line, LOG_KEYS)
        place = place_of(self)
        title = (opts.get("title") or "").strip()
        opts.finish(LOG_KEYS)
        rows = []
        for ln in rest:
            parts = cells(ln.text, 4)
            if not parts[0] or len(parts) > 4:
                self.report.error(ln.where, "write 'Version | date | changes | by'")
                continue
            day = parse_date(parts[1], place) if parts[1] else None
            when = esc(format_date(day, place)) if day else self.inline(parts[1], line)
            rows.append(
                row(
                    [
                        self.inline(parts[0], line),
                        when,
                        self.inline(parts[2], line),
                        self.inline(parts[3], line),
                    ],
                    ["pl-nowrap", "pl-nowrap", "", ""],
                )
            )
        if not rows:
            return
        head = (
            f'<div class="pl-title pl-title-s">{self.inline(title, line)}</div>'
            if title
            else ""
        )
        self.emit(
            f'<div class="pl-log">{head}<table class="data pl-t">{head_row(["Version", "Date", "Changes", "By"])}<tbody>{"".join(rows)}</tbody></table></div>'
        )

    dir_version_history = dir_versions

    def dir_decisions(self, args, body, line):
        opts, rest = read_block(self, body, line, TABLE_PART)
        place = place_of(self)
        rows = []
        for ln in rest:
            parts = cells(ln.text, 4)
            if not parts[1] or len(parts) > 4:
                self.report.error(
                    ln.where, "write 'Date | decision | made by | reason'"
                )
                continue
            day = parse_date(parts[0], place) if parts[0] else None
            when = esc(format_date(day, place)) if day else self.inline(parts[0], line)
            rows.append(
                row(
                    [
                        f"D{len(rows) + 1}",
                        when,
                        self.inline(parts[1], line),
                        self.inline(parts[2], line),
                        self.inline(parts[3], line),
                    ],
                    ["pl-nowrap", "pl-nowrap", "", "", ""],
                )
            )
        if not rows:
            opts.finish(TABLE_PART)
            return
        table(
            self,
            opts,
            line,
            head_row(["No.", "Date", "Decision", "Made by", "Reason"]),
            rows,
            "decisions",
            True,
            TABLE_PART,
        )

    dir_decision_log = dir_decisions

    def dir_okr(self, args, body, line):
        opts, rest = read_block(self, body, line, OKR_KEYS)
        place = place_of(self)
        title = (opts.get("title") or "").strip()
        opts.finish(OKR_KEYS)
        objectives, current = [], None
        for ln in rest:
            heading = section_of(ln.text)
            if heading is not None:
                current = {"name": heading, "krs": []}
                objectives.append(current)
                continue
            if current is None:
                self.report.error(
                    ln.where, "start with an objective line such as '# Grow membership'"
                )
                continue
            parts = cells(ln.text)
            try:
                if len(parts) == 2:
                    value = amount(parts[1], place)
                    value = value if "%" in parts[1] or value <= 1 else value / 100
                    kr = {
                        "name": parts[0],
                        "share": max(Decimal(0), min(Decimal(1), value)),
                        "from": "",
                        "to": "",
                        "now": "",
                    }
                elif len(parts) == 4:
                    start, target, now = (amount(p, place) for p in parts[1:])
                    kr = {
                        "name": parts[0],
                        "share": progress(start, target, now),
                        "from": parts[1],
                        "to": parts[2],
                        "now": parts[3],
                    }
                else:
                    raise CalcError("")
            except (CalcError, TypeError):
                self.report.error(
                    ln.where,
                    "write 'Key result | start | target | now' or 'Key result | 60%'",
                )
                continue
            current["krs"].append(kr)
        objectives = [o for o in objectives if o["krs"]]
        if not objectives:
            return
        rows = []
        numbers = any(kr["to"] for o in objectives for kr in o["krs"])
        width = 5 if numbers else 2
        for k, o in enumerate(objectives, 1):
            score = sum((kr["share"] for kr in o["krs"]), Decimal(0)) / len(o["krs"])
            rows.append(
                f'<tr class="pl-okr-o"><td colspan="{width - 1}"><span class="pl-okr-n">O{k}</span>{self.inline(o["name"], line)}</td><td class="r">{percent_text(score)}</td></tr>'
            )
            for kr in o["krs"]:
                bar = f'<span class="pl-bar"><i style="width:{float(kr["share"]) * 100:.1f}%"></i></span>{percent_text(kr["share"])}'
                values = [self.inline(kr["name"], line)]
                if numbers:
                    values += [esc(kr["from"]), esc(kr["to"]), esc(kr["now"])]
                rows.append(
                    row(values + [bar], [""] + ["r"] * (width - 2) + ["pl-prog"])
                )
        heads = (
            ["Key result", "Start", "Target", "Now", "Progress"]
            if numbers
            else ["Key result", "Progress"]
        )
        head = (
            f'<div class="pl-title pl-title-s">{self.inline(title, line)}</div>'
            if title
            else ""
        )
        self.emit(
            f'<div class="pl-okr">{head}<table class="data pl-t">{head_row(heads, [""] + ["r"] * (width - 2) + ["r"])}<tbody>{"".join(rows)}</tbody></table></div>'
        )

    dir_okrs = dir_okr

    def dir_kpi(self, args, body, line):
        opts, rest = read_block(self, body, line, KPI_KEYS)
        place = place_of(self)
        period = (opts.get("period") or "").strip()
        title = (opts.get("title") or "").strip()
        opts.finish(KPI_KEYS)
        tiles = []
        for ln in rest:
            parts = cells(ln.text, 4)
            if not parts[0] or not parts[1] or len(parts) > 4:
                self.report.error(
                    ln.where,
                    "write 'Name | value | previous value | lower' (the last two are optional)",
                )
                continue
            better = parts[3].strip().lower() or "higher"
            if better not in {"higher", "lower"}:
                self.report.error(
                    ln.where,
                    f"the last part says which way is better: higher or lower (not '{parts[3]}')",
                )
                continue
            change = ""
            if parts[2]:
                try:
                    now, before = amount(parts[1], place), amount(parts[2], place)
                except CalcError:
                    self.report.error(
                        ln.where,
                        f"'{parts[1]}' and '{parts[2]}' must both be numbers to show the change",
                    )
                    continue
                change = self.plan_change(
                    now,
                    before,
                    "%" in parts[1] and "%" in parts[2],
                    better,
                    period,
                    place,
                )
            tiles.append(
                f'<div class="pl-kpi-i"><div class="pl-kpi-v">{esc(parts[1])}</div><div class="pl-kpi-l">{self.inline(parts[0], line)}</div>{change}</div>'
            )
        if not tiles:
            return
        head = (
            f'<div class="pl-title pl-title-s">{self.inline(title, line)}</div>'
            if title
            else ""
        )
        skip(
            self,
            f'<div class="pl-kpi" style="--n:{min(len(tiles), 4)}">{head}<div class="pl-kpi-row">{"".join(tiles)}</div></div>',
        )

    dir_kpis = dir_kpi

    def plan_change(self, now, before, points, better, period, place):
        gap = now - before
        if points:
            size = abs(gap) * 100
            shown = (
                f"{size.normalize():f} pts"
                if size != size.to_integral_value()
                else f"{int(size)} pts"
            )
        elif before == 0:
            shown = "new" if now else "no change"
        else:
            share = abs(gap) / abs(before) * 100
            shown = f"{share:.1f}%" if share < 10 else f"{share.to_integral_value()}%"
        if gap == 0:
            mark, cls = "", "pl-same"
            shown = "no change"
        else:
            up = gap > 0
            good = up if better == "higher" else not up
            mark = (
                '<svg viewBox="0 0 10 10" aria-hidden="true"><path d="M5 1 9.5 9H0.5Z"/></svg>'
                if up
                else '<svg viewBox="0 0 10 10" aria-hidden="true"><path d="M5 9 9.5 1H0.5Z"/></svg>'
            )
            cls = "pl-good" if good else "pl-bad"
        if place != "en" and "." in shown:
            from .planning_calc import LOCALES

            shown = shown.replace(".", LOCALES[place]["point"])
        tail = f" {esc(period)}" if period else ""
        return f'<div class="pl-kpi-c {cls}">{mark}{esc(shown)}{tail}</div>'
