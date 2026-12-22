import math
import re

from ..diagrams import q, shaped
from ..util import Options
from . import FIGURE_KEYS
from .diagrams2_draw import (
    GREY,
    INK,
    LINK,
    RULE,
    WHITE,
    Ink,
    Layout,
    Svg,
    items_of,
    nest,
    outline,
    read,
    show,
    split_head,
    walk,
)
from .diagrams2_shapes import (
    draw_arc,
    draw_chain,
    draw_concentric,
    draw_cycle,
    draw_hub,
    draw_ladder,
    draw_levels,
    draw_process,
    draw_quadrants,
    draw_spectrum,
    draw_swimlane,
)

TREE_KEYS = FIGURE_KEYS | {"direction"}
MERMAID_KEYS = FIGURE_KEYS | {"direction", "look"}
HTML_KEYS = FIGURE_KEYS
TCHART_KEYS = FIGURE_KEYS | {"arrow"}
GREEN = "#2e7d6b"
RED = "#a23b3b"
AMBER = "#b7791f"
ROLES = {
    "claim": ("Claim", None),
    "reason": ("Reason", GREEN),
    "objection": ("Objection", RED),
    "rebuttal": ("Rebuttal", AMBER),
    "evidence": ("Evidence", GREY),
}
ROLE_WORDS = {
    "claim": "claim",
    "contention": "claim",
    "thesis": "claim",
    "conclusion": "claim",
    "because": "reason",
    "reason": "reason",
    "support": "reason",
    "supports": "reason",
    "premise": "reason",
    "but": "objection",
    "objection": "objection",
    "against": "objection",
    "counter": "objection",
    "however": "rebuttal",
    "rebuttal": "rebuttal",
    "reply": "rebuttal",
    "evidence": "evidence",
    "example": "evidence",
    "source": "evidence",
    "data": "evidence",
}
TERMINAL = {"end", "stop", "finish", "done"}
GOTO = re.compile(r"^(?:->|=>|→|go\s*(?:back\s*)?to)\s*(.+)$", re.I)
LINK_LINE = re.compile(r"^(.+?)\s+(<->|->|--|-([^>]+?)->)\s+(.+?)(?:\s*:\s*(.+))?$")
LOOKS = {"sketch": "handDrawn", "hand": "handDrawn", "hand-drawn": "handDrawn", "handdrawn": "handDrawn", "clean": "classic", "classic": "classic"}


def direction_of(doc, opts, line, default="down"):
    value = (opts.get("direction") or default).strip().lower()
    table = {"down": False, "td": False, "tb": False, "top": False, "right": True, "lr": True, "across": True}
    if value not in table:
        doc.report.error(line.where, f"direction must be down or right, not '{value}'")
        return False
    return table[value]


def org_node(ink, text, ln):
    name, role = split_head(text)
    if not name:
        return None
    names = ink.wrap(name, 124, 11.5, True)
    roles = ink.wrap(role, 124, 10) if role else []
    width = max(62.0, ink.widest(names, 11.5, True), ink.widest(roles, 10)) + 20
    height = 14 + len(names) * 14.3 + len(roles) * 12.4 + (2 if roles else 0)
    return {"names": names, "roles": roles, "w": width, "h": max(height, 34.0)}


def write_node(svg, ink, node, x, y, w, h, names_size=11.5, role_size=10, fill_roles=GREY):
    total = len(node["names"]) * names_size * 1.24 + len(node["roles"]) * role_size * 1.24 + (2 if node["roles"] else 0)
    cursor = y + (h - total) / 2
    for row in node["names"]:
        svg.text(x + w / 2, cursor + names_size * 0.9, row, names_size, "middle", "bold", INK, ink=ink)
        cursor += names_size * 1.24
    cursor += 2
    for row in node["roles"]:
        svg.text(x + w / 2, cursor + role_size * 0.9, row, role_size, "middle", None, fill_roles, ink=ink)
        cursor += role_size * 1.24


def draw_org(doc, body, line):
    opts, rest = read(doc, body, line, TREE_KEYS)
    ink = Ink(doc)
    across = direction_of(doc, opts, line)
    roots = nest(outline(rest), lambda text, ln: org_node(ink, text, ln))
    if not roots:
        doc.report.error(line.where, "orgchart needs names, with each team indented under its leader")
        return
    layout = Layout(gap=14, rank=30 if not across else 34, horizontal=across)
    layout.run(roots)
    svg = Svg()
    for root in roots:
        for node in walk(root):
            layout.links(svg, node)
    for index, root in enumerate(roots):
        for node in walk(root):
            fill = ink.tint(0.88) if node is root else WHITE
            svg.rect(node["x"], node["y"], node["w"], node["h"], fill, ink.accent, 0.9, 2)
            write_node(svg, ink, node, node["x"], node["y"], node["w"], node["h"])
    show(doc, opts, line, svg, TREE_KEYS)


def person(ink, text):
    match = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", text.strip())
    name, dates = (match.group(1), match.group(2)) if match else (text.strip(), "")
    names = ink.wrap(name, 110, 11, True)
    roles = ink.wrap(dates, 110, 9.5) if dates else []
    width = max(54.0, ink.widest(names, 11, True), ink.widest(roles, 9.5)) + 16
    height = 12 + len(names) * 13.6 + len(roles) * 11.8 + (2 if roles else 0)
    return {"names": names, "roles": roles, "w": width, "h": max(height, 30.0)}


def family_node(ink, text, ln):
    parts = [part for part in re.split(r"\s+(?:\+|=|&)\s+", text.strip()) if part.strip()]
    if not parts:
        return None
    people = [person(ink, part) for part in parts[:2]]
    bond = 22.0
    width = sum(p["w"] for p in people) + bond * (len(people) - 1)
    height = max(p["h"] for p in people)
    pivot = people[0]["w"] + bond / 2 if len(people) == 2 else width / 2
    return {"people": people, "w": width, "h": height, "bond": bond, "pivot": pivot, "extra": len(parts) > 2, "ln": ln}


def draw_family(doc, body, line):
    opts, rest = read(doc, body, line, TREE_KEYS)
    ink = Ink(doc)
    across = direction_of(doc, opts, line)
    roots = nest(outline(rest), lambda text, ln: family_node(ink, text, ln))
    if not roots:
        doc.report.error(line.where, "familytree needs people, like 'Ann (1950) + Bob (1948)' with children indented")
        return
    for root in roots:
        for node in walk(root):
            if node["extra"]:
                doc.report.error(node["ln"].where, "a couple is two people joined by +, like 'Ann (1950) + Bob'")
    layout = Layout(gap=16, rank=34, horizontal=across)
    layout.run(roots)

    def outgoing(node):
        first = node["people"][0]
        if len(node["people"]) == 2:
            if across:
                return node["x"] + node["w"], node["y"] + node["h"] / 2
            return node["x"] + first["w"] + node["bond"] / 2, node["y"] + node["h"] / 2
        return layout.exit(node)

    def incoming(node):
        first = node["people"][0]
        if across:
            return node["x"], node["y"] + node["h"] / 2
        return node["x"] + first["w"] / 2, node["y"] + (node["h"] - first["h"]) / 2

    svg = Svg()
    for root in roots:
        for node in walk(root):
            layout.links(svg, node, outgoing, incoming, LINK, 0.9)
    for root in roots:
        for node in walk(root):
            x = node["x"]
            for k, someone in enumerate(node["people"]):
                y = node["y"] + (node["h"] - someone["h"]) / 2
                fill = ink.tint(0.9) if k == 0 else WHITE
                svg.rect(x, y, someone["w"], someone["h"], fill, ink.accent if k == 0 else RULE, 0.9, 2)
                write_node(svg, ink, someone, x, y, someone["w"], someone["h"], 11, 9.5)
                if k == 0 and len(node["people"]) == 2:
                    mid = node["y"] + node["h"] / 2
                    left, right = x + someone["w"], x + someone["w"] + node["bond"]
                    svg.line(left, mid - 1.6, right, mid - 1.6, INK, 0.9)
                    svg.line(left, mid + 1.6, right, mid + 1.6, INK, 0.9)
                x += someone["w"] + node["bond"]
    show(doc, opts, line, svg, TREE_KEYS)


def argument_node(ink, text, ln, depth):
    raw = text.strip()
    role = None
    if raw[:2] in {"+ ", "- "}:
        role = "reason" if raw[0] == "+" else "objection"
        raw = raw[2:].strip()
    else:
        match = re.match(r"^([A-Za-z]+)\s*:\s*(.+)$", raw)
        if match and match.group(1).lower() in ROLE_WORDS:
            role = ROLE_WORDS[match.group(1).lower()]
            raw = match.group(2).strip()
    role = role or ("claim" if depth == 0 else "reason")
    rows = ink.wrap(raw, 150, 11, role == "claim")
    width = max(96.0, ink.widest(rows, 11, role == "claim") + 20)
    return {"role": role, "rows": rows, "w": width, "h": 30 + len(rows) * 13.6}


def draw_argument(doc, body, line):
    opts, rest = read(doc, body, line, TREE_KEYS)
    ink = Ink(doc)
    across = direction_of(doc, opts, line)
    rows = []
    widths = []
    for ln in rest:
        raw = ln.text.expandtabs(4).rstrip()
        indent = len(raw) - len(raw.lstrip())
        while widths and indent < widths[-1]:
            widths.pop()
        if not widths or indent > widths[-1]:
            widths.append(indent)
        rows.append((len(widths) - 1, raw.strip(), ln))
    roots, stack = [], []
    for depth, text, ln in rows:
        node = argument_node(ink, text, ln, depth)
        node["kids"] = []
        del stack[depth:]
        (stack[-1]["kids"] if stack else roots).append(node)
        stack.append(node)
    if not roots:
        doc.report.error(line.where, "argument needs a claim, then reasons and objections indented under it")
        return
    layout = Layout(gap=14, rank=34, horizontal=across)
    layout.run(roots)
    svg = Svg()
    for root in roots:
        for node in walk(root):
            if node["kids"]:
                layout.links(svg, node, color=LINK)
                ox, oy = layout.exit(node)
                svg.head(ox, oy, math.pi if across else -math.pi / 2, LINK, 6)
    for root in roots:
        for node in walk(root):
            label, color = ROLES[node["role"]]
            x, y, w, h = node["x"], node["y"], node["w"], node["h"]
            claim = node["role"] == "claim"
            stroke = color or ink.deep
            svg.rect(x, y, w, h, ink.tint(0.9) if claim else WHITE, stroke, 0.9 if not claim else 1.2, 2)
            svg.line(x + 0.5, y + 1.2, x + w - 0.5, y + 1.2, stroke, 2.4)
            svg.text(x + 9, y + 15, label, 9.5, "start", None, stroke, True, ink)
            cursor = y + 21
            for row in node["rows"]:
                svg.text(x + 9, cursor + 10, row, 11, "start", "bold" if claim else None, INK, ink=ink)
                cursor += 13.6
    show(doc, opts, line, svg, TREE_KEYS)


def html_groups(doc, rest, line, name, low, high, example):
    boxes = []
    for ln in rest:
        raw = ln.text.rstrip()
        text = raw.strip()
        bullet = re.match(r"^[-*•]\s+(.*)$", text)
        if not bullet and not raw[:1].isspace():
            title, colon, inline = text.partition(":")
            if colon and title.strip() and (not inline.strip() or ";" in inline):
                boxes.append({"title": title.strip(), "items": items_of(inline)})
                continue
        if not boxes:
            doc.report.error(ln.where, f"start with a column title ending in a colon, like '{example}'")
            return None
        boxes[-1]["items"].append(bullet.group(1).strip() if bullet else text)
    if not boxes:
        return None
    if not low <= len(boxes) <= high:
        doc.report.error(line.where, f"{name} needs {low} to {high} columns, not {len(boxes)}")
        return None
    return boxes


def draw_tchart(doc, body, line):
    opts, rest = read(doc, body, line, TCHART_KEYS)
    boxes = html_groups(doc, rest, line, "tchart", 2, 4, "Pros:")
    if boxes is None:
        if not rest:
            doc.report.error(line.where, "tchart needs column titles such as 'Pros:' with points under them")
        return
    arrow = opts.flag("arrow", False)
    if arrow and len(boxes) != 2:
        doc.report.error(line.where, "arrow works with two columns, like 'Before:' and 'After:'")
        arrow = False
    heads = [f'<div class="d2-th">{doc.inline(b["title"], line)}</div>' for b in boxes]
    cols = [
        '<div class="d2-tc"><ul>' + "".join(f"<li>{doc.inline(item, line)}</li>" for item in b["items"]) + "</ul></div>"
        for b in boxes
    ]
    if arrow:
        heads.insert(1, '<div class="d2-th d2-tm"></div>')
        cols.insert(1, f'<div class="d2-tm">{ARROW_SVG}</div>')
    shape = "d2-t d2-ta" if arrow else "d2-t"
    markup = f'<div class="{shape}" style="--n:{len(boxes)}">{"".join(heads)}{"".join(cols)}</div>'
    opts.finish(TCHART_KEYS)
    doc.emit_figure(opts, line, markup, "d2-html d2-tchart", "100%")


def draw_kanban(doc, body, line):
    opts, rest = read(doc, body, line, HTML_KEYS)
    boxes = html_groups(doc, rest, line, "kanban", 2, 6, "To do:")
    if boxes is None:
        if not rest:
            doc.report.error(line.where, "kanban needs column titles such as 'To do:' with cards under them")
        return
    cols = "".join(
        f'<div class="d2-kc"><div class="d2-kh"><span>{doc.inline(b["title"], line)}</span><span class="d2-kn">{len(b["items"])}</span></div>'
        + "".join(f'<div class="d2-card">{doc.inline(item, line)}</div>' for item in b["items"])
        + "</div>"
        for b in boxes
    )
    markup = f'<div class="d2-k" style="--n:{len(boxes)}">{cols}</div>'
    opts.finish(HTML_KEYS)
    doc.emit_figure(opts, line, markup, "d2-html d2-kanban", "100%")


ARROW_SVG = (
    '<svg class="d2-ba-arrow" viewBox="0 0 40 24" aria-hidden="true">'
    '<path d="M2 12 H30" stroke="currentColor" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
    '<path d="M27 4 L38 12 L27 20 Z" fill="currentColor"/></svg>'
)


def look_head(doc, opts, line, source):
    value = opts.get("look")
    if not value:
        return source
    key = value.strip().lower()
    if key not in LOOKS:
        doc.report.error(line.where, f"look must be clean or sketch, not '{value}'")
        return source
    return '%%{init: {"look": "' + LOOKS[key] + '"}}%%\n' + source


def mermaid_direction(doc, opts, line, default):
    value = (opts.get("direction") or default).strip().lower()
    table = {"down": "TD", "td": "TD", "tb": "TD", "right": "LR", "lr": "LR", "across": "LR", "up": "BT", "left": "RL"}
    if value not in table:
        doc.report.error(line.where, f"direction must be down or right, not '{value}'")
        return table[default]
    return table[value]


def flow_items(rest):
    rows = []
    widths = []
    for ln in rest:
        raw = ln.text.expandtabs(4).rstrip()
        indent = len(raw) - len(raw.lstrip())
        while widths and indent < widths[-1]:
            widths.pop()
        if not widths or indent > widths[-1]:
            widths.append(indent)
        rows.append((len(widths) - 1, re.sub(r"^[-*]\s+", "", raw.strip()), ln))
    roots, stack = [], []
    for depth, text, ln in rows:
        item = {"text": text, "kids": [], "ln": ln}
        del stack[depth:]
        (stack[-1]["kids"] if stack else roots).append(item)
        stack.append(item)
    return roots


class FlowBuilder:
    def __init__(self, report):
        self.report = report
        self.nodes, self.edges, self.names, self.jumps = [], [], {}, []

    def node(self, text):
        ident = f"n{len(self.nodes) + 1}"
        self.nodes.append(f"  {ident}{shaped(text)}")
        self.names.setdefault(text.strip().lower().rstrip("?"), ident)
        return ident

    def link(self, exits, target):
        for source, label in exits:
            self.edges.append(f"  {source} -->|{q(label)}| {target}" if label else f"  {source} --> {target}")

    def sequence(self, items):
        first, exits = None, []
        for item in items:
            jump = GOTO.match(item["text"])
            if jump:
                self.jumps.append((list(exits), jump.group(1).strip(), item["ln"]))
                exits = []
                continue
            start, ends = self.step(item)
            if first is None:
                first = start
            self.link(exits, start)
            exits = ends
        return first, exits

    def step(self, item):
        text = item["text"]
        if text.endswith("?") and item["kids"]:
            ident = self.node(text)
            exits, labels = [], []
            for branch in item["kids"]:
                match = re.match(r"^([^:]{1,24}?)\s*:\s*(.*)$", branch["text"])
                label, rest = (match.group(1).strip(), match.group(2).strip()) if match else ("", branch["text"])
                labels.append(label.lower())
                jump = GOTO.match(rest)
                if jump:
                    self.jumps.append(([(ident, label)], jump.group(1).strip(), branch["ln"]))
                    continue
                path = ([{"text": rest, "kids": branch["kids"], "ln": branch["ln"]}] if rest else []) or branch["kids"]
                start, ends = self.sequence(path) if path else (None, [(ident, label)])
                if start is not None:
                    self.link([(ident, label)], start)
                exits += ends
            if len(labels) == 1 and labels[0] in {"yes", "no"}:
                exits.append((ident, "no" if labels[0] == "yes" else "yes"))
            return ident, exits
        ident = self.node(text)
        if text.strip().lower() in TERMINAL and not item["kids"]:
            return ident, []
        if item["kids"]:
            start, ends = self.sequence(item["kids"])
            self.link([(ident, "")], start)
            return ident, ends
        return ident, [(ident, "")]

    def finish(self):
        for exits, target, ln in self.jumps:
            key = target.strip().lower().rstrip("?")
            if key not in self.names:
                self.report.error(ln.where, f"'{target}' is not a step in this flowchart")
                continue
            self.link(exits, self.names[key])


def flowchart_source(doc, opts, line, rest):
    builder = FlowBuilder(doc.report)
    builder.sequence(flow_items(rest))
    builder.finish()
    if not builder.nodes:
        doc.report.error(line.where, "flowchart needs steps, one per line, with yes and no branches indented under a question")
    direction = mermaid_direction(doc, opts, line, "down")
    return f"flowchart {direction}\n" + "\n".join(builder.nodes + builder.edges)


def concept_source(doc, opts, line, rest):
    ids, nodes, edges = {}, [], []

    def node(text):
        key = text.strip().lower()
        if key not in ids:
            ids[key] = f"c{len(ids) + 1}"
            nodes.append(f'  {ids[key]}("{q(text.strip())}")')
        return ids[key]

    for ln in rest:
        text = ln.text.strip()
        match = LINK_LINE.match(text)
        if not match:
            if "->" in text or "--" in text:
                doc.report.error(ln.where, f"cannot read '{text[:50]}' (write 'Plants -> Oxygen: produce')")
                continue
            node(text)
            continue
        left, arrow, inner, right, label = match.groups()
        label = (inner or label or "").strip()
        kind = "<-->" if arrow == "<->" else "---" if arrow == "--" else "-->"
        joined = f"{node(left)} {kind}|{q(label)}| {node(right)}" if label else f"{node(left)} {kind} {node(right)}"
        edges.append(f"  {joined}")
    if not nodes:
        doc.report.error(line.where, "conceptmap needs links such as 'Plants -> Oxygen: produce'")
    direction = mermaid_direction(doc, opts, line, "down")
    return f"flowchart {direction}\n" + "\n".join(nodes + edges)


def block_source(doc, opts, line, rest):
    ids, groups, edges, order = {}, [], [], []

    def node(text):
        key = text.strip().lower()
        if key not in ids:
            ids[key] = f"b{len(ids) + 1}"
            order.append((ids[key], text.strip()))
        return ids[key]

    for ln in rest:
        text = ln.text.strip()
        match = LINK_LINE.match(text)
        if match:
            left, arrow, inner, right, label = match.groups()
            label = (inner or label or "").strip()
            kind = "<-->" if arrow == "<->" else "---" if arrow == "--" else "-->"
            edges.append((left.strip(), kind, right.strip(), label))
            continue
        name, colon, members = text.partition(":")
        if colon and name.strip():
            groups.append((name.strip(), [m.strip() for m in members.replace("\u060c", ",").split(",") if m.strip()]))
            continue
        if "->" in text:
            doc.report.error(ln.where, f"cannot read '{text[:50]}' (write 'Web app -> API: HTTPS')")
            continue
        node(text)
    group_ids = {}
    lines = []
    for index, (name, members) in enumerate(groups):
        ident = f"g{index + 1}"
        group_ids[name.lower()] = ident
        lines.append(f'  subgraph {ident}["{q(name)}"]')
        for member in members:
            lines.append(f'    {node(member)}["{q(member)}"]')
        lines.append("  end")
    for left, kind, right, label in edges:
        a = group_ids.get(left.lower()) or node(left)
        b = group_ids.get(right.lower()) or node(right)
        lines.append(f"  {a} {kind}|{q(label)}| {b}" if label else f"  {a} {kind} {b}")
    loose = [f'  {ident}["{q(text)}"]' for ident, text in order if not any(text.lower() in [m.lower() for m in members] for _, members in groups)]
    if not ids and not groups:
        doc.report.error(line.where, "blockdiagram needs blocks such as 'Backend: API, Worker' and links such as 'API -> Database'")
    direction = mermaid_direction(doc, opts, line, "right")
    return f"flowchart {direction}\n" + "\n".join(loose + lines)


def mermaid_block(doc, body, line, build):
    doc.ensure_section(line)
    head, rest = doc.split_options(body, known=MERMAID_KEYS)
    opts = Options.parse(head, doc.report, line.where)
    kept = [ln for ln in rest if ln.text.strip() and not ln.text.strip().startswith(("%%", "//"))]
    source = build(doc, opts, line, kept)
    doc.diagram(look_head(doc, opts, line, source), opts, line, MERMAID_KEYS)


def raw_mermaid(doc, opts, line, rest):
    source = "\n".join(ln.text.rstrip() for ln in rest).strip()
    if not source:
        doc.report.error(line.where, "mermaid needs Mermaid code, like 'flowchart LR' then 'A --> B'")
    return source


class Kit:
    DIRS = {
        "orgchart",
        "org-chart",
        "hierarchy",
        "familytree",
        "family-tree",
        "argument",
        "argument-map",
        "cycle",
        "process",
        "chevrons",
        "chain",
        "levels",
        "concentric",
        "hub",
        "quadrants",
        "matrix2x2",
        "continuum",
        "ladder",
        "storyarc",
        "plot-arc",
        "swimlane",
        "tchart",
        "t-chart",
        "kanban",
        "flowchart",
        "conceptmap",
        "concept-map",
        "blockdiagram",
        "block-diagram",
        "mermaid",
    }

    def dir_orgchart(self, args, body, line):
        draw_org(self, body, line)

    dir_org_chart = dir_orgchart
    dir_hierarchy = dir_orgchart

    def dir_familytree(self, args, body, line):
        draw_family(self, body, line)

    dir_family_tree = dir_familytree

    def dir_argument(self, args, body, line):
        draw_argument(self, body, line)

    dir_argument_map = dir_argument

    def dir_cycle(self, args, body, line):
        draw_cycle(self, body, line)

    def dir_process(self, args, body, line):
        draw_process(self, body, line)

    dir_chevrons = dir_process

    def dir_chain(self, args, body, line):
        draw_chain(self, body, line)

    def dir_levels(self, args, body, line):
        draw_levels(self, body, line)

    def dir_concentric(self, args, body, line):
        draw_concentric(self, body, line)

    def dir_hub(self, args, body, line):
        draw_hub(self, body, line)

    def dir_quadrants(self, args, body, line):
        draw_quadrants(self, body, line)

    dir_matrix2x2 = dir_quadrants

    def dir_continuum(self, args, body, line):
        draw_spectrum(self, body, line)

    def dir_ladder(self, args, body, line):
        draw_ladder(self, body, line)

    def dir_storyarc(self, args, body, line):
        draw_arc(self, body, line)

    dir_plot_arc = dir_storyarc

    def dir_swimlane(self, args, body, line):
        draw_swimlane(self, body, line)

    def dir_tchart(self, args, body, line):
        draw_tchart(self, body, line)

    dir_t_chart = dir_tchart

    def dir_kanban(self, args, body, line):
        draw_kanban(self, body, line)

    def dir_flowchart(self, args, body, line):
        mermaid_block(self, body, line, flowchart_source)

    def dir_conceptmap(self, args, body, line):
        mermaid_block(self, body, line, concept_source)

    dir_concept_map = dir_conceptmap

    def dir_blockdiagram(self, args, body, line):
        mermaid_block(self, body, line, block_source)

    dir_block_diagram = dir_blockdiagram

    def dir_mermaid(self, args, body, line):
        mermaid_block(self, body, line, raw_mermaid)
