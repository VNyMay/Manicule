import math
import re

from ..tables import split_row
from .svgcs import INK, MUTE, PAPER, Bad, circle, esc, fit, line, path, rect, svg, text
from .techbase import keys

TEST_KEYS = keys("heads", "summary")
REQ_KEYS = keys("heads", "sort", "summary")
TRACE_KEYS = keys("tests", "mark")
STORY_KEYS = keys("id", "title", "priority", "points")
USECASE_KEYS = keys("system")
DB_KEYS = keys("name", "heads")

PASS = {"pass", "passed", "ok", "yes", "y", "true", "success", "✓", "✔"}
FAIL = {"fail", "failed", "no", "n", "false", "error", "x", "✗", "✘"}
SKIP = {"skip", "skipped", "blocked", "pending", "n/a", "na", "not run", "untested", "todo", "-"}
TEST_HEADS = {
    3: ["Test", "Expected", "Result"],
    4: ["Test", "Expected", "Actual", "Result"],
    5: ["ID", "Test", "Expected", "Actual", "Result"],
    6: ["ID", "Test", "Data", "Expected", "Actual", "Result"],
    7: ["ID", "Test", "Type", "Data", "Expected", "Actual", "Result"],
}
RESULT_WORDS = {"result", "status", "outcome", "pass/fail", "passed", "verdict"}
PRIORITY = {
    "m": "Must", "must": "Must", "must have": "Must", "s": "Should", "should": "Should", "should have": "Should",
    "c": "Could", "could": "Could", "could have": "Could", "w": "Won't", "won't": "Won't", "wont": "Won't",
    "won't have": "Won't", "high": "High", "h": "High", "medium": "Medium", "med": "Medium", "low": "Low", "l": "Low",
    "critical": "Critical",
}
PRIORITY_ORDER = ["Critical", "Must", "High", "Should", "Medium", "Could", "Low", "Won't"]
DONE = {"done", "met", "complete", "completed", "implemented", "yes", "passed", "pass"}


def pipe_rows(job):
    rows = []
    for ln in job.lines:
        cells = split_row(ln.text) if "|" in ln.text else [ln.text.strip()]
        if cells and all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        rows.append((cells, ln.where))
    return rows


def custom_heads(job, size):
    given = [h.strip() for h in re.split(r"\s*,\s*", job.get("heads") or "") if h.strip()]
    if given and len(given) != size:
        raise Bad(f"heads lists {len(given)} names but the rows have {size} cells", job.where)
    return given


def result_cell(value):
    low = value.strip().lower()
    if low in PASS:
        return ('<span class="tres">✓</span> Pass', "tpass"), "pass"
    if low in FAIL:
        return ('<span class="tres">✗</span> <b>Fail</b>', "tfail"), "fail"
    if low in SKIP:
        return (f'<span class="tres">–</span> {value.strip().capitalize() if low != "-" else "Not run"}', "tskip"), "skip"
    return (value, ""), ""


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def build_testcases(job, args):
    rows = pipe_rows(job)
    if not rows:
        raise Bad("testcases needs one test per line, like T1 | Valid login | Opens the dashboard | Opens the dashboard | pass", job.where)
    first = [c.strip().lower() for c in rows[0][0]]
    header = None
    if any(c in RESULT_WORDS for c in first) or first[:1] == ["id"]:
        header = rows[0][0]
        rows = rows[1:]
    size = max([len(r) for r, _ in rows] + [len(header or [])])
    heads = custom_heads(job, size) or header or TEST_HEADS.get(size)
    if not heads:
        raise Bad(f"a test row has {size} cells; write a header row or use 3 to 7 cells", job.where)
    heads = list(heads) + [""] * (size - len(heads))
    low = [h.strip().lower() for h in heads]
    column = next((i for i, h in enumerate(low) if h in RESULT_WORDS), size - 1)
    body, counts = [], {"pass": 0, "fail": 0, "skip": 0}
    for cells, where in rows:
        cells = cells + [""] * (size - len(cells))
        out = []
        for index, cell in enumerate(cells):
            if index == column:
                shown, kind = result_cell(cell)
                if kind:
                    counts[kind] += 1
                    out.append(shown)
                else:
                    out.append(job.inline(cell))
            elif low[index] in {"id", "#", "no", "no."}:
                out.append((job.inline(cell), "tid"))
            else:
                out.append(job.inline(cell))
        body.append(out)
    note = ""
    if job.flag("summary", default=True) and sum(counts.values()):
        parts = [plural(len(body), "test")]
        if counts["pass"]:
            parts.append(f"{counts['pass']} passed")
        if counts["fail"]:
            parts.append(f"{counts['fail']} failed")
        if counts["skip"]:
            parts.append(f"{counts['skip']} not run")
        note = parts[0] + ": " + ", ".join(parts[1:])
    job.table([job.inline(h) for h in heads], body, cls="ttests", note=note, wide=True)


def priority_of(value):
    return PRIORITY.get(value.strip().lower(), value.strip())


def build_requirements(job, args):
    rows = pipe_rows(job)
    if not rows:
        raise Bad("requirements needs one requirement per line, like R1 | Users can log in | must | done", job.where)
    first = [c.strip().lower() for c in rows[0][0]]
    header = None
    if "priority" in first or "requirement" in first or first[:1] == ["id"]:
        header = rows[0][0]
        rows = rows[1:]
    size = max([len(r) for r, _ in rows] + [len(header or [])])
    defaults = {1: ["Requirement"], 2: ["ID", "Requirement"], 3: ["ID", "Requirement", "Priority"], 4: ["ID", "Requirement", "Priority", "Status"], 5: ["ID", "Requirement", "Type", "Priority", "Status"]}
    heads = custom_heads(job, size) or header or defaults.get(size)
    if not heads:
        raise Bad(f"a requirement row has {size} cells; write a header row first", job.where)
    heads = list(heads) + [""] * (size - len(heads))
    low = [h.strip().lower() for h in heads]
    at = low.index("priority") if "priority" in low else None
    state = low.index("status") if "status" in low else None
    items = [(cells + [""] * (size - len(cells))) for cells, _ in rows]
    if at is not None:
        for cells in items:
            cells[at] = priority_of(cells[at])
    sort = (job.get("sort") or "").strip().lower()
    if sort in {"priority", "yes"} and at is not None:
        items.sort(key=lambda c: PRIORITY_ORDER.index(c[at]) if c[at] in PRIORITY_ORDER else len(PRIORITY_ORDER))
    elif sort and sort not in {"no", "none", "priority"}:
        raise Bad("sort can only be: priority", job.where)
    body = []
    counts = {}
    for cells in items:
        out = []
        for index, cell in enumerate(cells):
            if index == at:
                counts[cell] = counts.get(cell, 0) + 1
                strong = cell in {"Must", "High", "Critical"}
                out.append((f"<b>{job.inline(cell)}</b>" if strong else job.inline(cell), "tprio"))
            elif index == state and cell.strip().lower() in DONE:
                out.append(('<span class="tres">✓</span> ' + job.inline(cell.strip().capitalize()), "tpass"))
            elif low[index] in {"id", "#", "ref"}:
                out.append((job.inline(cell), "tid"))
            else:
                out.append(job.inline(cell))
        body.append(out)
    note = ""
    if job.flag("summary", default=True) and counts:
        order = sorted(counts, key=lambda p: PRIORITY_ORDER.index(p) if p in PRIORITY_ORDER else 99)
        note = plural(len(body), "requirement") + ": " + ", ".join(f"{counts[p]} {p.lower()}" for p in order if p)
    job.table([job.inline(h) for h in heads], body, cls="treqs", note=note, wide=True)


def build_traceability(job, args):
    links, order = [], []
    for ln in job.lines:
        name, colon, rest = ln.text.partition(":")
        if not colon or not name.strip():
            raise Bad(f"cannot read '{ln.text.strip()[:40]}' (write a requirement, a colon and its tests, like R1: T1, T2)", ln.where)
        tests = [t.strip() for t in re.split(r"[,;\u060c\u061b]|\s+(?=[A-Z]+[-_]?\d)", rest) if t.strip()]
        links.append((name.strip(), tests))
        for test in tests:
            if test not in order:
                order.append(test)
    if not links:
        raise Bad("traceability needs lines like R1: T1, T2", job.where)
    given = [t.strip() for t in re.split(r"\s*,\s*", job.get("tests") or "") if t.strip()]
    columns = given + [t for t in order if t not in given]
    if len(columns) > 16:
        raise Bad(f"traceability shows up to 16 tests, this has {len(columns)}", job.where)
    mark = job.get("mark") or "●"
    body, covered = [], 0
    for name, tests in links:
        cells = [(job.inline(name), "tid")]
        cells += [(esc(mark) if column in tests else "", "c tmark") for column in columns]
        count = len([t for t in tests if t in columns])
        covered += bool(count)
        cells.append((str(count) if count else "<b>none</b>", "c"))
        body.append(cells)
    unused = [c for c in columns if not any(c in tests for _, tests in links)]
    note = f"{covered} of {plural(len(links), 'requirement')} covered by a test"
    if unused:
        note += "; " + ", ".join(esc(u) for u in unused) + (" covers" if len(unused) == 1 else " cover") + " no requirement"
    heads = [""] + [job.inline(c) for c in columns] + ["Tests"]
    aligns = [""] + ["c"] * (len(columns) + 1)
    job.table(heads, body, aligns=aligns, style="grid", cls="ttrace", note=note, wide=len(columns) > 4)


STORY = re.compile(r"^(as an?|as the|i want|i need|so that|in order to)\b\s*(.*)$", re.I)
GHERKIN = re.compile(r"^(given|when|then|and|but)\b\s*(.*)$", re.I)


def build_userstory(job, args):
    story, scenarios, notes = [], [], []
    for ln in job.lines:
        text = ln.text.strip()
        head = re.match(r"^scenario\s*:?\s*(.*)$", text, re.I)
        if head:
            scenarios.append({"title": head.group(1).strip(), "steps": []})
            continue
        found = STORY.match(text)
        if found and not scenarios:
            story.append((found.group(1), found.group(2)))
            continue
        found = GHERKIN.match(text)
        if found:
            word = found.group(1).capitalize()
            if word == "Given" and (not scenarios or any(w == "Then" for w, _ in scenarios[-1]["steps"])):
                scenarios.append({"title": "", "steps": []})
            if not scenarios:
                scenarios.append({"title": "", "steps": []})
            scenarios[-1]["steps"].append((word, found.group(2)))
            continue
        notes.append(text)
    if not story and not scenarios:
        raise Bad("userstory needs lines like: As a reader / I want ... / So that ...", job.where)
    title = job.get("title") or args.strip()
    ident = job.get("id")
    meta = [job.inline(priority_of(job.get("priority")))] if job.get("priority") else []
    if job.get("points"):
        points = job.get("points").strip()
        meta.append(f"{job.inline(points)} point{'' if points == '1' else 's'}")
    head = ""
    if title or ident or meta:
        head = (
            '<div class="us-head">'
            + (f'<span class="us-id">{job.inline(ident)}</span>' if ident else "")
            + (f'<span class="us-title">{job.inline(title)}</span>' if title else "")
            + (f'<span class="us-meta">{" · ".join(meta)}</span>' if meta else "")
            + "</div>"
        )
    sentence = ""
    if story:
        pieces = []
        for index, (word, rest) in enumerate(story):
            lead = word.capitalize() if index == 0 else re.sub(r"\bi\b", "I", word.lower())
            pieces.append(f"<b>{lead}</b> {job.inline(rest.rstrip(',.'))}")
        sentence = f'<p class="us-text">{", ".join(pieces)}.</p>'
    extra = "".join(f'<p class="us-note">{job.inline(n)}</p>' for n in notes)
    crit = ""
    if scenarios:
        items = []
        for scenario in scenarios:
            title_html = f'<div class="us-sc">{job.inline(scenario["title"])}</div>' if scenario["title"] else ""
            steps = "".join(f'<span class="us-kw">{w}</span><span>{job.inline(t)}</span>' for w, t in scenario["steps"])
            items.append(f'<li>{title_html}<div class="us-steps">{steps}</div></li>')
        crit = f'<div class="us-ac">Acceptance criteria</div><ol class="us-crit">{"".join(items)}</ol>'
    job.compiler.emit(f'<div class="tstory">{head}{sentence}{extra}{crit}</div>')


RELATION = re.compile(r"^(.+?)\s+(includes|include|extends|extend|uses)\s+(.+)$", re.I)


def stick(x, y, name):
    parts = [
        circle(x, y - 26, 8, PAPER, INK, 1.4),
        line(x, y - 18, x, y + 6),
        line(x - 14, y - 9, x + 14, y - 9),
        line(x, y + 6, x - 11, y + 24),
        line(x, y + 6, x + 11, y + 24),
    ]
    rows = wrap_words(name, 14)
    for index, row in enumerate(rows):
        parts.append(text(x, y + 38 + index * 15, row, 13.5))
    return "".join(parts)


def wrap_words(content, room):
    words, rows = content.split(), [""]
    for word in words:
        if rows[-1] and len(rows[-1]) + 1 + len(word) > room:
            rows.append(word)
        else:
            rows[-1] = (rows[-1] + " " + word).strip()
    return rows


def ellipse_edge(cx, cy, rx, ry, px, py):
    dx, dy = px - cx, py - cy
    if dx == 0 and dy == 0:
        return cx, cy
    scale = 1 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    return cx + dx * scale, cy + dy * scale


def spread(wanted, gap, low, high):
    order = sorted(range(len(wanted)), key=lambda i: wanted[i])
    placed = [0.0] * len(wanted)
    last = low - gap
    for i in order:
        placed[i] = max(wanted[i], last + gap)
        last = placed[i]
    overflow = last - high
    if overflow > 0:
        for i in order:
            placed[i] -= overflow
        first = min(placed) if placed else low
        if first < low:
            shift = low - first
            placed = [p + shift for p in placed]
    return placed


def open_head(x, y, angle, size=10):
    a1, a2 = angle + math.pi - 0.45, angle + math.pi + 0.45
    return path(f"M{x + size * math.cos(a1):.1f},{y + size * math.sin(a1):.1f} L{x:.1f},{y:.1f} L{x + size * math.cos(a2):.1f},{y + size * math.sin(a2):.1f}", width=1.2)


def build_usecase(job, args):
    actors, cases, links, relations = [], [], [], []

    def case(name):
        name = name.strip()
        if name and name not in cases:
            cases.append(name)
        return name

    for ln in job.lines:
        raw = ln.text.strip()
        found = RELATION.match(raw)
        if found and ":" not in raw:
            kind = "include" if found.group(2).lower().startswith(("include", "use")) else "extend"
            relations.append((case(found.group(1)), kind, case(found.group(3))))
            continue
        name, colon, rest = raw.partition(":")
        if colon:
            actor = name.strip()
            if actor not in actors:
                actors.append(actor)
            for item in re.split(r"\s*[,;\u060c\u061b]\s*", rest):
                if item.strip():
                    links.append((actor, case(item)))
            continue
        case(raw)
    if not cases:
        raise Bad("usecase needs lines like Member: Borrow a book, Return a book", job.where)
    if len(actors) > 8 or len(cases) > 16:
        raise Bad("a use case diagram shows up to 8 actors and 16 use cases", job.where)
    linked = {c for _, c in links}
    secondary = [c for c in cases if c not in linked and any(c in (a, b) for a, _, b in relations)]
    main = [c for c in cases if c not in secondary]
    if not main:
        main, secondary = secondary, []
    left = actors if secondary else actors[: (len(actors) + 1) // 2]
    right = [] if secondary else actors[(len(actors) + 1) // 2 :]
    rank = {a: i for i, a in enumerate(left + right)}

    def weight(name):
        hits = [rank[a] for a, c in links if c == name and a in rank]
        return sum(hits) / len(hits) if hits else len(rank)

    main.sort(key=weight)
    size = 13.5
    width_of = lambda name: min(190, max(110, max(len(r) for r in wrap_words(name, 22)) * size * 0.56 + 36))
    pitch = 62
    top = 62
    col1 = max([width_of(c) for c in main] + [110])
    col2 = max([width_of(c) for c in secondary] + [0])
    actor_room = 92
    box_left = actor_room + 18 if left else 24
    x1 = box_left + 28 + col1 / 2
    x2 = x1 + col1 / 2 + 60 + col2 / 2 if secondary else None
    box_right = (x2 + col2 / 2 if secondary else x1 + col1 / 2) + 28
    spots = {name: (x1, top + 24 + i * pitch) for i, name in enumerate(main)}
    if secondary:
        wanted = []
        for name in secondary:
            near = [spots[o][1] for a, _, b in relations for o in (a, b) if name in (a, b) and o in spots and o != name]
            wanted.append(sum(near) / len(near) if near else top + 24)
        for name, y in zip(secondary, spread(wanted, pitch, top + 24, top + 24 + max(len(main), len(secondary)) * pitch)):
            spots[name] = (x2, y)
    bottom_case = max(y for _, y in spots.values())
    box_top, box_bottom = 18, bottom_case + 40
    height = box_bottom + 22
    parts = [rect(box_left, box_top, box_right - box_left, box_bottom - box_top, PAPER, INK, 1.4)]
    system = job.get("system") or args.strip()
    if system:
        parts.append(text((box_left + box_right) / 2, box_top + 17, system, 14.5, weight=700))
    actor_spots = {}
    for side, group_ in (("left", left), ("right", right)):
        if not group_:
            continue
        wanted = []
        for actor in group_:
            ys = [spots[c][1] for a, c in links if a == actor]
            wanted.append(sum(ys) / len(ys) if ys else top + 40)
        ys = spread(wanted, 96, box_top + 40, max(box_bottom - 40, box_top + 40))
        x = 46 if side == "left" else box_right + 54
        for actor, y in zip(group_, ys):
            actor_spots[actor] = (x, y)
    for actor, name in links:
        ax, ay = actor_spots[actor]
        cx, cy = spots[name]
        rx, ry = width_of(name) / 2, 21
        hx = ax + 16 if cx > ax else ax - 16
        ex, ey = ellipse_edge(cx, cy, rx, ry, hx, ay - 8)
        parts.append(line(hx, ay - 8, ex, ey, INK, 1.1))
    for source, kind, target in relations:
        sx, sy = spots[source]
        tx, ty = spots[target]
        a = ellipse_edge(sx, sy, width_of(source) / 2, 21, tx, ty)
        b = ellipse_edge(tx, ty, width_of(target) / 2, 21, sx, sy)
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        parts.append(line(a[0], a[1], b[0], b[1], INK, 1.1, "5 4"))
        parts.append(open_head(b[0], b[1], angle))
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        nx, ny = math.sin(angle), -math.cos(angle)
        if ny > 0:
            nx, ny = -nx, -ny
        parts.append(text(mx + nx * 10, my + ny * 10, f"«{kind}»", 11.5, fill=MUTE, italic=True, halo=True))
    for name, (cx, cy) in spots.items():
        rx = width_of(name) / 2
        parts.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="21" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>')
        rows = wrap_words(name, 22)
        for index, row in enumerate(rows):
            parts.append(text(cx, cy + (index - (len(rows) - 1) / 2) * 14.5, row, fit(row, rx * 2 - 14, size)))
    for actor, (x, y) in actor_spots.items():
        parts.append(stick(x, y, actor))
    width = box_right + (96 if right else 18)
    job.figure(svg(width, max(height, max([y + 60 for _, y in actor_spots.values()] + [0])), parts), width)


def key_html(job, value):
    shown = job.esc(value)
    shown = re.sub(r"\b(PK|FK|UK|UNIQUE)\b", r"<b>\1</b>", shown)
    shown = re.sub(r"<b>FK</b>\s*(?:→|->|references|ref)?\s*([\w.]+)", r'<b>FK</b> → <code class="cmd">\1</code>', shown)
    return shown


def build_dbtable(job, args):
    texts = [ln for ln in job.lines]
    cut = next((i for i, ln in enumerate(texts) if re.fullmatch(r"\s*={3,}\s*", ln.text)), None)
    fields = [split_row(ln.text) for ln in (texts if cut is None else texts[:cut])]
    samples = [split_row(ln.text) for ln in ([] if cut is None else texts[cut + 1 :])]
    if not fields:
        raise Bad("dbtable needs one field per line, like id | INTEGER | PK", job.where)
    first = [c.strip().lower() for c in fields[0]]
    header = None
    if first[:1] and first[0] in {"field", "column", "name", "attribute"}:
        header, fields = fields[0], fields[1:]
    size = max([len(f) for f in fields] + [len(header or [])])
    defaults = {1: ["Field"], 2: ["Field", "Type"], 3: ["Field", "Type", "Key"], 4: ["Field", "Type", "Key", "Description"], 5: ["Field", "Type", "Key", "Example", "Description"]}
    heads = custom_heads(job, size) or header or defaults.get(size)
    if not heads:
        raise Bad("a field row has at most 5 cells: field | type | key | example | description", job.where)
    heads = list(heads) + [""] * (size - len(heads))
    low = [h.strip().lower() for h in heads]
    primary = set()
    body = []
    for cells in fields:
        cells = cells + [""] * (size - len(cells))
        out = []
        for index, cell in enumerate(cells):
            if index == 0:
                is_pk = any(re.search(r"\bPK\b|primary", c, re.I) for c in cells[1:])
                if is_pk:
                    primary.add(cell.strip())
                out.append((f'<code class="cmd{" pk" if is_pk else ""}">{job.esc(cell)}</code>', "tfield"))
            elif low[index] in {"type", "data type"}:
                out.append((f'<code class="cmd tdtype">{job.esc(cell)}</code>', ""))
            elif low[index] in {"key", "keys", "constraints", "constraint"}:
                out.append(key_html(job, cell))
            else:
                out.append(job.inline(cell))
        body.append(out)
    name = job.get("name") or args.strip()
    head = [[(f'<code class="cmd">{job.esc(name)}</code>', "tdbname", f' colspan="{size}"')], [job.inline(h) for h in heads]] if name else [job.inline(h) for h in heads]
    note = ""
    if samples:
        names = [cells[0].strip() for cells in fields]
        width = max(len(s) for s in samples)
        if width > len(names):
            raise Bad(f"a sample row has {width} cells but the table has {len(names)} fields", job.where)
        top = "".join(f'<th><code class="cmd{" pk" if n in primary else ""}">{job.esc(n)}</code></th>' for n in names)
        rows = "".join("<tr>" + "".join(f"<td>{job.inline(c)}</td>" for c in s + [""] * (len(names) - len(s))) + "</tr>" for s in samples)
        note = f'<div class="db-sample"><div class="db-label">Sample rows</div><table class="data table-minimal"><thead><tr>{top}</tr></thead><tbody>{rows}</tbody></table></div>'
    job.table(head, body, cls="tdb", wide=size > 3, after=note)
