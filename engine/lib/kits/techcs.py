import heapq
import html
import ipaddress
import itertools
import math
import re
import struct

from .cs import ExpressionError, evaluate, names, parse_expression
from .svgcs import INK, LINE, MUTE, PAPER, SOFT, Bad, arrow, circle, esc, fit, head, line, path, rect, svg, text, tint
from .techbase import keys

KMAP_KEYS = keys("vars", "form", "groups", "indices", "zeros", "result")
AUTOMATON_KEYS = keys("start", "accept", "final", "layout", "table")
TAPE_KEYS = keys("head", "state", "ends", "blank")
MEMORY_KEYS = keys()
BITFIELD_KEYS = keys("bits", "numbers")
ARITH_KEYS = keys("base", "bits", "method", "decimal")
FLOAT_KEYS = keys("format", "precision")
TRIE_KEYS = keys("compact", "highlight")
HUFFMAN_KEYS = keys("show", "bits")
DP_KEYS = keys("problem", "capacity", "amount", "arrows")
COMPLEXITY_KEYS = keys("highlight")
SCHED_KEYS = keys("algorithm", "quantum")
PAGING_KEYS = keys("algorithm", "frames")
SUBNET_KEYS = keys("split")

LOOPS = ["#a3261c", "#2f7d3c", "#b35c1e", "#6b3fa0", "#1f7a8c", "#8a6d00", "#555555"]
CODE = "var(--cfont, 'JetBrains Mono'), 'JetBrains Mono', Consolas, monospace"


def numbers_in(text):
    return [int(n) for n in re.findall(r"\d+", text)]


def gray(bits):
    return [i ^ (i >> 1) for i in range(1 << bits)]


def combine(a, b):
    (va, ma), (vb, mb) = a, b
    if ma != mb:
        return None
    diff = va ^ vb
    if diff and diff & (diff - 1) == 0:
        return (va & ~diff, ma | diff)
    return None


def prime_implicants(terms):
    current = {(t, 0) for t in terms}
    primes = set()
    while current:
        merged, used = set(), set()
        items = sorted(current)
        for a, b in itertools.combinations(items, 2):
            joined = combine(a, b)
            if joined:
                merged.add(joined)
                used.add(a)
                used.add(b)
        primes |= current - used
        current = merged
    return primes


def covers(implicant, term):
    value, mask = implicant
    return term & ~mask == value & ~mask


def literal_count(implicant, size):
    return size - bin(implicant[1]).count("1")


def minimal_cover(primes, needed, size):
    primes = sorted(primes, key=lambda p: (literal_count(p, size), p))
    chosen, left = [], set(needed)
    for term in needed:
        hits = [p for p in primes if covers(p, term)]
        if len(hits) == 1 and hits[0] not in chosen:
            chosen.append(hits[0])
    for p in chosen:
        left -= {t for t in left if covers(p, t)}
    rest = [p for p in primes if p not in chosen and any(covers(p, t) for t in left)]
    if not left:
        return chosen
    for count in range(1, len(rest) + 1):
        best = None
        for combo in itertools.combinations(rest, count):
            if all(any(covers(p, t) for p in combo) for t in left):
                cost = sum(literal_count(p, size) for p in combo)
                if best is None or cost < best[0]:
                    best = (cost, combo)
        if best:
            return chosen + list(best[1])
        if count >= 8:
            break
    while left:
        pick = max(rest, key=lambda p: (len([t for t in left if covers(p, t)]), -literal_count(p, size)))
        chosen.append(pick)
        left -= {t for t in left if covers(pick, t)}
    return chosen


def read_kmap(job):
    ones, dont, zeros, expression, given = set(), set(), None, None, []
    for ln in job.lines:
        raw = ln.text.strip()
        low = raw.lower()
        found = re.match(r"^(m|minterms?|ones?|d|dc|don'?t ?cares?|x|M|maxterms?|zeros?)\s*(?:\(|:|=)\s*(.*?)\)?\s*$", raw)
        if found and re.fullmatch(r"[\d,\s]*", found.group(2)):
            word = found.group(1)
            values = set(numbers_in(found.group(2)))
            if word in {"M", "maxterms", "maxterm", "zeros", "zero"}:
                zeros = (zeros or set()) | values
            elif word.lower() in {"d", "dc", "x"} or "care" in word.lower():
                dont |= values
            else:
                ones |= values
            continue
        if re.fullmatch(r"[01xX\-](\s*[01xX\-])+", raw):
            given = [c for c in raw if c in "01xX-"]
            continue
        if expression is None:
            expression = re.sub(r"^\s*\w+\s*=\s*(?!=)", "", raw) if re.match(r"^\s*\w+\s*=[^=]", raw) else raw
            if low.startswith("f(") or low.startswith("f ="):
                expression = raw.split("=", 1)[-1]
            continue
        raise Bad(f"cannot read '{raw[:40]}' (write m(0, 2, 5) for the ones, d(1) for don't cares, or an expression)", ln.where)
    return ones, dont, zeros, expression, given


def build_kmap(job, args):
    ones, dont, zeros, expression, given = read_kmap(job)
    names_given = [v.strip() for v in re.split(r"[,\s]+", job.get("vars") or "") if v.strip()]
    if expression:
        try:
            tree = parse_expression(expression)
        except ExpressionError as error:
            raise Bad(f"{error} in '{expression[:40]}' (write things like A AND NOT B OR C)", job.where) from None
        variables = names_given or names(tree, [])
        found = names(tree, [])
        missing = [v for v in found if v not in variables]
        if missing:
            raise Bad(f"the expression uses {', '.join(missing)} which is not in vars", job.where)
        size = len(variables)
        if not 2 <= size <= 4:
            raise Bad(f"a Karnaugh map takes 2 to 4 variables, this has {size}", job.where)
        for index in range(1 << size):
            values = {v: bool(index >> (size - 1 - k) & 1) for k, v in enumerate(variables)}
            if evaluate(tree, values):
                ones.add(index)
    elif given:
        size = int(math.log2(len(given))) if len(given) in (4, 8, 16) else 0
        if not size:
            raise Bad("a list of outputs must have 4, 8 or 16 values", job.where)
        variables = names_given or list("ABCD"[:size])
        ones = {i for i, c in enumerate(given) if c == "1"}
        dont = {i for i, c in enumerate(given) if c in "xX-"}
    else:
        if zeros is not None and not ones:
            top = max(zeros | dont | {3})
        else:
            top = max(ones | dont | (zeros or set()) | {3})
        size = len(names_given) or max(2, (top).bit_length())
        if not 2 <= size <= 4:
            raise Bad(f"a Karnaugh map takes 2 to 4 variables (minterm {top} needs {top.bit_length()})", job.where)
        variables = names_given or list("ABCD"[:size])
        if len(variables) != size:
            raise Bad(f"vars lists {len(variables)} names but the map needs {size}", job.where)
        if zeros is not None:
            ones = set(range(1 << size)) - zeros - dont
    if not ones and not dont and zeros is None and not expression and not given:
        raise Bad("kmap needs the ones, like m(0, 2, 5, 7), or an expression like A AND NOT B", job.where)
    total = 1 << size
    bad = [t for t in ones | dont if t >= total]
    if bad:
        raise Bad(f"minterm {bad[0]} is too big for {size} variables (0 to {total - 1})", job.where)
    if ones & dont:
        raise Bad(f"{sorted(ones & dont)[0]} is both a one and a don't care", job.where)
    form = (job.get("form") or "sop").strip().lower()
    if form not in {"sop", "pos"}:
        raise Bad("form must be sop (sum of products) or pos (product of sums)", job.where)
    target = ones if form == "sop" else set(range(total)) - ones - dont
    groups = minimal_cover(prime_implicants(target | dont), target, size) if target and len(target | dont) < total else []
    full = len(target | dont) == total and bool(target)
    row_bits = size // 2
    col_bits = size - row_bits
    rows, cols = gray(row_bits), gray(col_bits)
    cell = 48
    left, top = 74, 62
    width = left + len(cols) * cell + 24
    height = top + len(rows) * cell + 16
    parts = []
    row_name = "".join(variables[:row_bits])
    col_name = "".join(variables[row_bits:])
    parts.append(line(left - 44, top - 40, left, top, INK, 1))
    parts.append(text(left - 30, top - 10, row_name, 14, italic=True))
    parts.append(text(left - 6, top - 36, col_name, 14, "end", italic=True))
    for c, code in enumerate(cols):
        parts.append(text(left + c * cell + cell / 2, top - 12, format(code, f"0{col_bits}b"), 13.5, fill=INK))
    for r, code in enumerate(rows):
        parts.append(text(left - 12, top + r * cell + cell / 2, format(code, f"0{row_bits}b"), 13.5, "end"))
    show_index = job.flag("indices", default=True)
    indices = []
    show_zeros = job.flag("zeros", default=True)
    for r, rcode in enumerate(rows):
        for c, ccode in enumerate(cols):
            term = (rcode << col_bits) | ccode
            x, y = left + c * cell, top + r * cell
            parts.append(rect(x, y, cell, cell, PAPER, INK, 1))
            value = "1" if term in ones else "X" if term in dont else ("0" if show_zeros else "")
            key = "1" if form == "sop" else "0"
            parts.append(text(x + cell / 2, y + cell / 2 + 1, value, 17, fill=MUTE if value not in {key, "X"} else INK, weight=700 if value == key else None))
            if show_index:
                indices.append(text(x + cell - 4, y + cell - 7, term, 9, "end", fill=MUTE, halo=True))
    parts.append(rect(left, top, cell * len(cols), cell * len(rows), "none", INK, 1.8))
    if job.flag("groups", default=True) and groups and not full:
        clip = f"kc{id(job) % 100000}{len(groups)}"
        parts.append(f'<clipPath id="{clip}"><rect x="{left - 5}" y="{top - 5}" width="{cell * len(cols) + 10}" height="{cell * len(rows) + 10}"/></clipPath>')
        for index, group in enumerate(groups):
            colour = job.accent if index == 0 else LOOPS[(index - 1) % len(LOOPS)]
            inset = 4 + (index % 3) * 3.5
            members = [t for t in range(total) if covers(group, t)]
            rset = sorted({r for r, rc in enumerate(rows) for t in members if t >> col_bits == rc})
            cset = sorted({c for c, cc in enumerate(cols) for t in members if t & ((1 << col_bits) - 1) == cc})
            for r0, r1, open_r in segments(rset, len(rows)):
                for c0, c1, open_c in segments(cset, len(cols)):
                    x0 = left + c0 * cell + inset - (cell if "low" in open_c else 0)
                    x1 = left + (c1 + 1) * cell - inset + (cell if "high" in open_c else 0)
                    y0 = top + r0 * cell + inset - (cell if "low" in open_r else 0)
                    y1 = top + (r1 + 1) * cell - inset + (cell if "high" in open_r else 0)
                    parts.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="13" fill="none" stroke="{colour}" stroke-width="2.2" clip-path="url(#{clip})"/>')
    parts.extend(indices)
    result = ""
    if job.flag("result", default=True):
        result = f'<div class="km-result"><i>F</i> = {expression_html(groups, variables, form, full, bool(target))}</div>'
    job.figure(svg(width, height, parts), width, result)


def segments(indices, size):
    if len(indices) == size:
        return [(0, size - 1, ())]
    runs, start = [], None
    for i in indices:
        if start is None:
            start = prev = i
        elif i == prev + 1:
            prev = i
        else:
            runs.append((start, prev))
            start = prev = i
    runs.append((start, prev))
    if len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == size - 1:
        return [(runs[-1][0], size - 1, ("high",)), (0, runs[0][1], ("low",))]
    return [(a, b, ()) for a, b in runs]


def expression_html(groups, variables, form, full, any_target):
    size = len(variables)
    if full:
        return "1" if form == "sop" else "0"
    if not any_target:
        return "0" if form == "sop" else "1"
    terms = []
    for index, (value, mask) in enumerate(groups):
        colour = "var(--accent)" if index == 0 else LOOPS[(index - 1) % len(LOOPS)]
        literals = []
        for k, name in enumerate(variables):
            bit = 1 << (size - 1 - k)
            if mask & bit:
                continue
            positive = bool(value & bit) if form == "sop" else not value & bit
            shown = f"<i>{html.escape(name)}</i>"
            literals.append(shown if positive else f'<span class="ov">{shown}</span>')
        if form == "sop":
            body = "".join(literals) or "1"
        else:
            body = "(" + " + ".join(literals) + ")" if len(literals) > 1 else (literals[0] if literals else "0")
        terms.append(f'<span class="km-term" style="border-color:{colour}">{body}</span>')
    return " + ".join(terms) if form == "sop" else "".join(terms)


ARROW_WORDS = re.compile(r"^(.+?)\s*(?:->|→)\s*(.+?)\s*(?::\s*(.*))?$")


def state_label(name, x, y, size=15):
    found = re.fullmatch(r"([A-Za-z]+)_?(\d+)", name)
    if found:
        body = f'<tspan font-style="italic">{esc(found.group(1))}</tspan><tspan font-size="{size * 0.68:.1f}" dy="{size * 0.3:.1f}">{esc(found.group(2))}</tspan>'
    else:
        body = esc(name)
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{fit(name, 34, size):.1f}" text-anchor="middle" dominant-baseline="central" fill="{INK}">{body}</text>'


def symbol(text_):
    word = text_.strip()
    return "ε" if word.lower() in {"eps", "epsilon", "e", "ε", "λ", "lambda"} and len(word) > 0 and word.lower() != "e" or word in {"ε", "λ"} else word


def curve_point(p0, p1, p2, p3, t):
    u = 1 - t
    return (
        u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
        u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1],
    )


def build_automaton(job, args):
    edges, order = {}, []
    for ln in job.lines:
        found = ARROW_WORDS.match(ln.text.strip())
        if not found:
            raise Bad(f"cannot read '{ln.text.strip()[:40]}' (write q0 -> q1 : a)", ln.where)
        source, target, labels = found.group(1).strip(), found.group(2).strip(), found.group(3) or ""
        for name in (source, target):
            if name not in order:
                order.append(name)
        bucket = edges.setdefault((source, target), [])
        for item in [symbol(x) for x in re.split(r"\s*[,|\u060c]\s*", labels) if x.strip()]:
            if item not in bucket:
                bucket.append(item)
    if not order:
        raise Bad("automaton needs transitions like q0 -> q1 : a", job.where)
    start = (job.get("start") or order[0]).strip()
    accept = [a.strip() for a in re.split(r"[,\s]+", job.get("accept", "final") or "") if a.strip()]
    for name in [start] + accept:
        if name not in order:
            raise Bad(f"state {name} has no transitions", job.where)
    order.remove(start)
    order.insert(0, start)
    if len(order) > 12:
        raise Bad(f"an automaton shows up to 12 states, this has {len(order)}", job.where)
    layout = (job.get("layout") or ("line" if len(order) <= 6 else "circle")).strip().lower()
    if layout not in {"line", "circle"}:
        raise Bad("layout must be line or circle", job.where)
    radius = 21
    parts, spots = [], {}
    widest = max([len(", ".join(v)) for v in edges.values()] + [1])
    if layout == "line":
        gap = max(112, widest * 8 + 40)
        loops_up = any(a == b for a, b in edges)
        spans_up = max([order.index(b) - order.index(a) for a, b in edges if order.index(b) > order.index(a) + 1] + [0])
        spans_down = max([order.index(a) - order.index(b) for a, b in edges if order.index(b) < order.index(a)] + [0])
        above = 22 + max(70 if loops_up else 12, 30 + 26 + (spans_up - 1) * 30 if spans_up else 0)
        below = 22 + (30 + 26 + (spans_down - 1) * 30 if spans_down else 0)
        y = above + radius
        for i, name in enumerate(order):
            spots[name] = (70 + i * gap, y)
        width = 70 + (len(order) - 1) * gap + radius + 40
        height = y + radius + below
    else:
        ring = max(110, len(order) * 26)
        cx = cy = ring + 70
        for i, name in enumerate(order):
            angle = math.pi + 2 * math.pi * i / len(order)
            spots[name] = (cx + ring * math.cos(angle), cy + ring * math.sin(angle))
        width = height = 2 * cx
    for (source, target), labels in edges.items():
        label = ", ".join(labels)
        sx, sy = spots[source]
        tx, ty = spots[target]
        if source == target:
            if layout == "line":
                out_angle = -math.pi / 2
            else:
                out_angle = math.atan2(sy - height / 2, sx - width / 2)
            a1, a2 = out_angle - 0.42, out_angle + 0.42
            p0 = (sx + radius * math.cos(a1), sy + radius * math.sin(a1))
            p3 = (sx + radius * math.cos(a2), sy + radius * math.sin(a2))
            reach = 44
            p1 = (sx + (radius + reach) * math.cos(a1 - 0.12), sy + (radius + reach) * math.sin(a1 - 0.12))
            p2 = (sx + (radius + reach) * math.cos(a2 + 0.12), sy + (radius + reach) * math.sin(a2 + 0.12))
            parts.append(path(f"M{p0[0]:.1f},{p0[1]:.1f} C{p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} {p3[0]:.1f},{p3[1]:.1f}", width=1.3))
            parts.append(head(p3[0], p3[1], math.atan2(p3[1] - p2[1], p3[0] - p2[0]), 9))
            ax, ay = curve_point(p0, p1, p2, p3, 0.5)
            lx, ly = ax + 11 * math.cos(out_angle), ay + 11 * math.sin(out_angle)
            parts.append(text(lx, ly, label, 14, italic=True, halo=True))
            continue
        both = (target, source) in edges
        if layout == "line":
            i, j = order.index(source), order.index(target)
            if j == i + 1 and not (both and False):
                p0 = (sx + radius, sy)
                p3 = (tx - radius, ty)
                bend = -16 if both else 0
                if bend:
                    p0 = (sx + radius * math.cos(-0.5), sy + radius * math.sin(-0.5))
                    p3 = (tx - radius * math.cos(-0.5), ty + radius * math.sin(-0.5))
                p1 = (p0[0] + (p3[0] - p0[0]) / 3, p0[1] + bend)
                p2 = (p0[0] + 2 * (p3[0] - p0[0]) / 3, p3[1] + bend)
            else:
                up = j > i
                span = abs(j - i)
                tilt = 0.6 + 0.28 * min(span - 1, 3)
                depth = 26 + (span - 1) * 30
                if up:
                    p0 = (sx + radius * math.cos(tilt), sy - radius * math.sin(tilt))
                    p3 = (tx - radius * math.cos(tilt), ty - radius * math.sin(tilt))
                    lift = -depth * 1.3
                else:
                    p0 = (sx - radius * math.cos(tilt), sy + radius * math.sin(tilt))
                    p3 = (tx + radius * math.cos(tilt), ty + radius * math.sin(tilt))
                    lift = depth * 1.3
                p1 = (p0[0] + (p3[0] - p0[0]) * 0.15, p0[1] + lift)
                p2 = (p3[0] - (p3[0] - p0[0]) * 0.15, p3[1] + lift)
        else:
            dx, dy = tx - sx, ty - sy
            dist = math.hypot(dx, dy)
            nx, ny = -dy / dist, dx / dist
            bend = 22 if both else 8
            angle = math.atan2(dy, dx)
            off = 0.32 if both else 0.0
            p0 = (sx + radius * math.cos(angle - off), sy + radius * math.sin(angle - off))
            p3 = (tx - radius * math.cos(angle + off), ty - radius * math.sin(angle + off))
            p1 = (p0[0] + dx / 3 - nx * bend, p0[1] + dy / 3 - ny * bend)
            p2 = (p0[0] + 2 * dx / 3 - nx * bend, p0[1] + 2 * dy / 3 - ny * bend)
        parts.append(path(f"M{p0[0]:.1f},{p0[1]:.1f} C{p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} {p3[0]:.1f},{p3[1]:.1f}", width=1.3))
        parts.append(head(p3[0], p3[1], math.atan2(p3[1] - p2[1], p3[0] - p2[0]), 9))
        mx, my = curve_point(p0, p1, p2, p3, 0.5)
        tangent = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        nx, ny = math.sin(tangent), -math.cos(tangent)
        if layout == "line":
            ny_sign = -1 if my <= sy else 1
            parts.append(text(mx, my + ny_sign * (9 if ny_sign < 0 else 11), label, 14, italic=True, halo=True))
        else:
            parts.append(text(mx + nx * 11, my + ny * 11, label, 14, italic=True, halo=True))
    for name in order:
        x, y = spots[name]
        parts.append(circle(x, y, radius, PAPER, INK, 1.4))
        if name in accept:
            parts.append(circle(x, y, radius - 4.5, "none", INK, 1.2))
        parts.append(state_label(name, x, y))
    sx, sy = spots[start]
    if layout == "line":
        parts.append(arrow(sx - radius - 38, sy, sx - radius - 1, sy, INK, 1.3, 9))
    else:
        parts.append(arrow(sx - radius - 38, sy, sx - radius - 1, sy, INK, 1.3, 9))
    table = ""
    if job.flag("table"):
        table = automaton_table(job, order, edges, start, accept)
    job.figure(svg(width, height, parts), width, table)


def automaton_table(job, order, edges, start, accept):
    symbols = []
    for labels in edges.values():
        for item in labels:
            if item not in symbols:
                symbols.append(item)
    symbols.sort(key=lambda s: (s == "ε", s))
    nfa = any(len([t for (s, t), labels in edges.items() if s == a and sym in labels]) > 1 for a in order for sym in symbols) or "ε" in symbols
    head_ = "".join(f"<th class=\"c\"><i>{esc(s)}</i></th>" for s in symbols)
    rows = []
    for name in order:
        mark = ("→" if name == start else "") + ("*" if name in accept else "")
        cells = []
        for sym in symbols:
            targets = [t for (s, t), labels in edges.items() if s == name and sym in labels]
            shown = ", ".join(esc(t) for t in targets)
            cells.append(f'<td class="c">{"{" + shown + "}" if nfa and targets else shown or ("∅" if nfa else "–")}</td>')
        rows.append(f'<tr><td class="c tmark">{mark}</td><td>{esc(name)}</td>{"".join(cells)}</tr>')
    return f'<table class="data table-grid tfa"><thead><tr><th></th><th>State</th>{head_}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


BLANKS = {"_", "⊔", "␣", "b", "B", "#"}


def build_tape(job, args):
    rows = []
    for ln in job.lines:
        raw = ln.text.strip()
        state = None
        found = re.match(r"^([^:\s]+)\s*:\s*(.*)$", raw)
        if found:
            state, raw = found.group(1), found.group(2)
        cells, at = [], None
        for token in re.findall(r"\[[^\]]*\]|\S", raw) if " " not in raw.strip() else re.findall(r"\[[^\]]*\]|\S+", raw):
            if token.startswith("["):
                at = len(cells)
                token = token[1:-1].strip() or "_"
            cells.append(token)
        if not cells:
            raise Bad("tape needs cells, like 1 0 [1] 1 _", ln.where)
        rows.append((state, cells, at))
    if not rows:
        raise Bad("tape needs cells, like q1: 1 0 [1] 1 _", job.where)
    if len(rows) == 1:
        state, cells, at = rows[0]
        if at is None and job.get("head"):
            at = int(job.number("head", default=1)) - 1
            if not 0 <= at < len(cells):
                raise Bad(f"head must be between 1 and {len(cells)}", job.where)
        rows[0] = (state or job.get("state"), cells, at)
    blank = job.get("blank") or ""
    ends = job.flag("ends", default=True)
    size = 34
    widest = max(len(c) for _, c, _ in rows)
    single = len(rows) == 1
    label_room = 0 if single or not any(s for s, _, _ in rows) else 46
    left = 18 + label_room + (size if ends else 0)
    pitch = 78
    first_top = 30 + (24 if single and rows[0][0] and rows[0][2] is not None else 0)
    parts = []
    for r, (state, cells, at) in enumerate(rows):
        top = first_top + r * pitch
        if ends:
            right = left + len(cells) * size
            parts.append(text(left - size / 2, top + size / 2, "\u2026", 16, fill=MUTE))
            parts.append(text(right + size / 2, top + size / 2, "\u2026", 16, fill=MUTE))
            for y in (top, top + size):
                parts.append(line(left - size * 0.7, y, left, y, INK, 1.2))
                parts.append(line(right, y, right + size * 0.7, y, INK, 1.2))
        for c, value in enumerate(cells):
            x = left + c * size
            on = c == at
            parts.append(rect(x, top, size, size, tint(job.accent, 0.16) if on else PAPER, INK, 1.2))
            shown = blank if value in BLANKS else value
            if shown:
                parts.append(f'<text x="{x + size / 2:.1f}" y="{top + size / 2 + 1:.1f}" font-size="{fit(shown, size - 6, 16):.1f}" text-anchor="middle" dominant-baseline="central" fill="{INK}" font-family="{CODE}">{esc(shown)}</text>')
        if at is not None:
            x = left + at * size + size / 2
            parts.append(f'<polygon points="{x - 7:.1f},{top - 14:.1f} {x + 7:.1f},{top - 14:.1f} {x:.1f},{top - 3:.1f}" fill="{job.accent}"/>')
            if state and single:
                parts.append(state_label(state, x, top - 27, 14))
        if state and not single:
            parts.append(state_label(state, 18 + label_room / 2, top + size / 2, 14))
    width = left + widest * size + (size if ends else 0) + 18
    height = first_top + (len(rows) - 1) * pitch + size + 14
    job.figure(svg(width, height, parts), width)


def build_memory(job, args):
    rows, group = [], None
    for ln in job.lines:
        raw = ln.text.strip()
        if raw.startswith("#"):
            name = raw.lstrip("#").strip()
            group = None if name.lower() in {"end", ""} else {"name": name, "rows": []}
            if group:
                rows.append(("group", group))
            continue
        cells = [c.strip() for c in raw.split("|")] if "|" in raw else [raw]
        if len(cells) == 1:
            address, label, note = "", cells[0], ""
        elif len(cells) == 2:
            address, label, note = cells[0], cells[1], ""
        else:
            address, label, note = cells[0], cells[1], " | ".join(cells[2:])
        rows.append(("row", {"address": address, "label": label, "note": note, "group": group}))
    cells = [item for kind, item in rows if kind == "row"]
    if cells and cells[0]["address"].lower() in {"address", "addr"}:
        cells = cells[1:]
    if not cells:
        raise Bad("memory needs one row per line, like 0x1000 | Code", job.where)
    address_room = max([len(c["address"]) for c in cells] + [0]) * 8.4 + (16 if any(c["address"] for c in cells) else 0)
    left = 16 + address_room
    box = 230
    notes = [c["note"] for c in cells if c["note"].lower() not in {"up", "down", ""}]
    note_room = max([len(n) for n in notes] + [0]) * 7.2 + (20 if notes else 0)
    groups = [item for kind, item in rows if kind == "group"]
    group_room = (max(len(g["name"]) for g in groups) * 7.4 + 34) if groups else 0
    y = 14
    parts = []
    spans = {}
    for item in cells:
        label = item["label"]
        gap = label in {"...", "…", ""}
        high = 24 if gap else 32
        marked = label.startswith("*")
        label = label.lstrip("*").strip()
        fill = tint(job.accent, 0.16) if marked else (SOFT if gap else PAPER)
        if gap:
            parts.append(rect(left, y, box, high, fill, "none", 0))
            parts.append(line(left, y, left, y + high, INK, 1.4, "3 3"))
            parts.append(line(left + box, y, left + box, y + high, INK, 1.4, "3 3"))
        else:
            parts.append(rect(left, y, box, high, fill, INK, 1.4))
            parts.append(text(left + box / 2, y + high / 2, label, fit(label, box - 40, 14.5), weight=700 if marked else None))
        if item["address"]:
            parts.append(f'<text x="{left - 9:.1f}" y="{y + 0.5:.1f}" font-size="11.5" text-anchor="end" dominant-baseline="central" fill="{MUTE}" font-family="{CODE}">{esc(item["address"])}</text>')
        note = item["note"]
        if note.lower() in {"up", "down"}:
            ax = left + box - 18
            if note.lower() == "down":
                parts.append(arrow(ax, y + 6, ax, y + high - 5, INK, 1.3, 7))
            else:
                parts.append(arrow(ax, y + high - 6, ax, y + 5, INK, 1.3, 7))
        elif note:
            parts.append(text(left + box + 12, y + high / 2, note, 12.5, "start", fill=MUTE, italic=True))
        if item["group"] is not None:
            key = id(item["group"])
            spans.setdefault(key, [item["group"]["name"], y, y + high])
            spans[key][2] = y + high
        y += high
    parts.append(line(left, 14, left + box, 14, INK, 1.4))
    gx = left + box + note_room + 14
    for name, y0, y1 in spans.values():
        parts.append(path(f"M{gx:.1f},{y0 + 2:.1f} h6 V{y1 - 2:.1f} h-6", width=1.2))
        parts.append(text(gx + 12, (y0 + y1) / 2, name, 13, "start", italic=True))
    width = gx + (group_room if groups else 0) + 10
    job.figure(svg(width, y + 14, parts), width)


def read_fields(job):
    fields = []
    for ln in job.lines:
        raw = ln.text.strip()
        found = re.match(r"^(.*?)\s*(?::|\()\s*(\d+)\s*\)?\s*(?:=\s*(\S+))?\s*$", raw)
        if not found:
            raise Bad(f"cannot read '{raw[:40]}' (write a field name and its width in bits, like Version: 4)", ln.where)
        name, width, value = found.group(1).strip(), int(found.group(2)), found.group(3)
        if width < 1:
            raise Bad(f"{name} must be at least 1 bit wide", ln.where)
        bits = None
        if value is not None:
            if re.fullmatch(r"[01]+", value) and len(value) == width:
                bits = value
            else:
                try:
                    number = int(value, 0)
                except ValueError:
                    raise Bad(f"cannot read the value '{value}' of {name} (write bits like 0101, or a number like 5 or 0x1F)", ln.where) from None
                if not 0 <= number < 1 << width:
                    raise Bad(f"{value} does not fit in the {width} bits of {name}", ln.where)
                bits = format(number, f"0{width}b")
        fields.append({"name": name, "width": width, "bits": bits})
    return fields


def build_bitfield(job, args):
    fields = read_fields(job)
    if not fields:
        raise Bad("bitfield needs fields like Version: 4", job.where)
    total = sum(f["width"] for f in fields)
    per_row = int(job.number("bits", default=32 if total > 32 else total))
    if not 1 <= per_row <= 64:
        raise Bad("bits must be between 1 and 64", job.where)
    numbering = (job.get("numbers") or ("lsb" if per_row >= 32 or total > per_row else "msb")).strip().lower()
    if numbering not in {"msb", "lsb", "none"}:
        raise Bad("numbers must be msb (highest bit first), lsb (bit 0 first) or none", job.where)
    unit = min(36.0, 600.0 / per_row)
    valued = any(f["bits"] for f in fields)
    pieces, position = [], 0
    for f in fields:
        left_ = f["width"]
        start = 0
        while left_ > 0:
            row, col = divmod(position, per_row)
            take = min(left_, per_row - col)
            pieces.append({"field": f, "row": row, "col": col, "width": take, "from": start})
            position += take
            start += take
            left_ -= take
    rows = (total + per_row - 1) // per_row
    vertical = 0
    for p in pieces:
        name = p["field"]["name"]
        if len(name) * 7.4 > p["width"] * unit - 4 and p["width"] * unit < 30:
            vertical = max(vertical, len(name) * 7.2 + 12)
    name_band = max(34.0, min(96.0, vertical))
    bit_band = 22 if valued else 0
    row_high = name_band + bit_band
    left, top = 16, 28 if numbering != "none" else 10
    parts = []
    if numbering != "none":
        step = 1 if unit >= 13 else 2 if unit >= 8 else 4
        for k in range(per_row):
            number = k if numbering == "lsb" else per_row - 1 - k
            if number % step and k not in (0, per_row - 1):
                continue
            parts.append(text(left + k * unit + unit / 2, top - 11, number, min(11, unit * 0.62 + 2), fill=MUTE))
    for r in range(rows):
        y = top + r * row_high
        used = sum(p["width"] for p in pieces if p["row"] == r)
        parts.append(rect(left, y, used * unit, row_high, PAPER, INK, 1.4))
        for k in range(1, used):
            parts.append(line(left + k * unit, y + row_high - (bit_band or 5), left + k * unit, y + row_high, LINE, 0.6))
    for p in pieces:
        f = p["field"]
        x = left + p["col"] * unit
        y = top + p["row"] * row_high
        w = p["width"] * unit
        reserved = f["name"].lower() in {"reserved", "-", "res", "unused", "rsvd"}
        if reserved:
            parts.append(rect(x, y, w, row_high, SOFT, "none", 0))
        parts.append(line(x, y, x, y + row_high, INK, 1.4))
        name = f["name"] if p["from"] == 0 else f["name"] + " (cont.)"
        if len(name) * 7.4 > w - 4 and w < 30:
            cx, cy = x + w / 2, y + name_band / 2
            parts.append(f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="12" text-anchor="middle" dominant-baseline="central" transform="rotate(-90 {cx:.1f} {cy:.1f})" fill="{MUTE if reserved else INK}">{esc(name)}</text>')
        else:
            parts.append(text(x + w / 2, y + name_band / 2, name, fit(name, w - 6, 13.5), fill=MUTE if reserved else INK, italic=reserved))
        if f["bits"]:
            for k in range(p["width"]):
                bit = f["bits"][p["from"] + k]
                parts.append(f'<text x="{x + k * unit + unit / 2:.1f}" y="{y + name_band + bit_band / 2:.1f}" font-size="{min(13.0, unit * 0.7):.1f}" text-anchor="middle" dominant-baseline="central" fill="{INK}" font-family="{CODE}">{bit}</text>')
        if valued:
            parts.append(line(x, y + name_band, x + w, y + name_band, LINE, 0.6))
    width = left + per_row * unit + 16
    height = top + rows * row_high + 12
    job.figure(svg(width, height, parts), width)


DIGITS = "0123456789ABCDEF"
BASES = {"2": 2, "binary": 2, "bin": 2, "8": 8, "octal": 8, "oct": 8, "10": 10, "decimal": 10, "denary": 10, "16": 16, "hex": 16, "hexadecimal": 16}


def to_digits(value, base, size=0):
    out = ""
    while value:
        value, rest = divmod(value, base)
        out = DIGITS[rest] + out
    return (out or "0").rjust(size, "0")


def read_operand(raw, base, where):
    word = raw.strip().replace("_", "").replace(" ", "")
    for prefix, b in (("0b", 2), ("0x", 16), ("0o", 8)):
        if word.lower().startswith(prefix):
            word, base = word[2:], b
            break
    try:
        return int(word, base), base, len(word.lstrip("+"))
    except ValueError:
        raise Bad(f"'{raw.strip()}' is not a base {base} number", where) from None


def digits_right(content, columns):
    return [""] * (columns - len(content)) + list(content)


def build_binarith(job, args):
    raw = " ".join(ln.text.strip() for ln in job.lines)
    found = re.match(r"^\s*(\S+)\s+([+\-*x\u00d7\u2212])\s+(\S+)\s*$", raw) or re.match(r"^(.+?)([+\-*\u00d7\u2212])(.+)$", raw)
    if not found:
        raise Bad("binarith needs a sum like 0110 + 0111, 1010 - 0011 or 101 x 11", job.where)
    base = BASES.get((job.get("base") or "2").strip().lower())
    if base is None:
        raise Bad("base must be 2, 8, 10 or 16", job.where)
    a, base_a, typed_a = read_operand(found.group(1), base, job.where)
    b, base_b, typed_b = read_operand(found.group(3), base, job.where)
    base = base_a if base_a != base else base_b
    op = {"x": "*", "\u00d7": "*", "\u2212": "-"}.get(found.group(2), found.group(2))
    bits = int(job.number("bits", default=0))
    if bits and base != 2:
        raise Bad("bits only works with binary numbers", job.where)
    if bits and (a >= 1 << bits or b >= 1 << bits):
        raise Bad(f"the numbers do not fit in {bits} bits", job.where)
    method = (job.get("method") or ("twos" if op == "-" and bits else "borrow")).strip().lower()
    decimal = job.flag("decimal", default=base != 10)
    rows, note = [], ""
    if op == "+" or (op == "-" and method in {"twos", "complement"}):
        if op == "-" and not bits:
            raise Bad("two's complement subtraction needs bits, like bits: 8", job.where)
        other = ((1 << bits) - b) % (1 << bits) if op == "-" else b
        size = bits or max(len(to_digits(a, base)), len(to_digits(other, base)), typed_a, typed_b)
        carry_in = [0]
        for k in range(size):
            total = (a // base**k) % base + (other // base**k) % base + carry_in[k]
            carry_in.append(1 if total >= base else 0)
        out = carry_in[size] == 1
        columns = size + (1 if out else 0)
        carries = [""] * columns
        for k in range(1, size + 1):
            if carry_in[k] and k < columns:
                carries[columns - 1 - k] = "1"
        rows.append({"kind": "small", "label": "carry", "digits": carries})
        rows.append({"kind": "num", "sign": "", "digits": digits_right(to_digits(a, base, size), columns), "value": a})
        shown_b = to_digits(other, base, size)
        rows.append({"kind": "num", "sign": "+", "digits": digits_right(shown_b, columns), "value": other if op == "+" else None, "side": f"two's complement of {b}" if op == "-" else ""})
        total = a + other
        if bits and out:
            kept = total % (1 << bits)
            digits_ = ["1"] + list(to_digits(kept, 2, bits))
            rows.append({"kind": "result", "digits": digits_, "value": kept, "dropped": True})
            note = f"The carry out of bit {bits - 1} does not fit in {bits} bits and is dropped."
            total = kept
        else:
            rows.append({"kind": "result", "digits": digits_right(to_digits(total, base, size), columns), "value": total})
        if op == "-":
            signed = total - (1 << bits) if total >= 1 << (bits - 1) else total
            rows[-1]["value"] = signed
            note = (note + " " if note else "") + f"Read as a signed {bits}-bit number the answer is {signed}."
        elif bits and not out and total >= 1 << (bits - 1) and a < 1 << (bits - 1) and b < 1 << (bits - 1):
            note = f"As signed {bits}-bit numbers this overflows: two positives give a negative."
    elif op == "-":
        if a < b:
            raise Bad("the first number is smaller; swap them, or set bits to use two's complement", job.where)
        size = max(len(to_digits(a, base)), len(to_digits(b, base)), typed_a, typed_b)
        borrow, marks = 0, [""] * size
        for k in range(size):
            value = (a // base**k) % base - (b // base**k) % base - borrow
            borrow = 1 if value < 0 else 0
            if borrow and k + 1 < size:
                marks[size - 2 - k] = "1"
        rows.append({"kind": "small", "label": "borrow", "digits": marks})
        rows.append({"kind": "num", "sign": "", "digits": list(to_digits(a, base, size)), "value": a})
        rows.append({"kind": "num", "sign": "\u2212", "digits": list(to_digits(b, base, size)), "value": b})
        rows.append({"kind": "result", "digits": list(to_digits(a - b, base, size)), "value": a - b})
    else:
        da, db = to_digits(a, base), to_digits(b, base)
        product = a * b
        columns = max(len(to_digits(product, base)), len(da) + len(db) - 1, len(db))
        rows.append({"kind": "num", "sign": "", "digits": digits_right(da, columns), "value": a})
        rows.append({"kind": "num", "sign": "\u00d7", "digits": digits_right(db, columns), "value": b})
        partials = []
        for k, digit in enumerate(reversed(db)):
            part = a * int(digit, base)
            body = to_digits(part, base) if part else "0" * len(da)
            cells = digits_right(body, columns - k) + [""] * k
            partials.append({"kind": "num", "sign": "+" if k else "", "digits": cells, "value": None, "rule": k == 0})
        if len(partials) > 1:
            rows.extend(partials)
        rows.append({"kind": "result", "digits": digits_right(to_digits(product, base), columns), "value": product})
    columns = max(len(r["digits"]) for r in rows)
    cell, left = 22, 62
    parts, y = [], 18
    for row in rows:
        small = row["kind"] == "small"
        high = 20 if small else 30
        if row["kind"] == "result" or row.get("rule"):
            parts.append(line(left - 24, y + 1, left + columns * cell + 4, y + 1, INK, 1.3))
            y += 5
        offset = columns - len(row["digits"])
        for k, digit in enumerate(row["digits"]):
            if not str(digit).strip():
                continue
            x = left + (k + offset) * cell + cell / 2
            if small:
                parts.append(f'<text x="{x - 4:.1f}" y="{y + high / 2:.1f}" font-size="12" text-anchor="middle" dominant-baseline="central" fill="{job.accent}" font-family="{CODE}">{esc(digit)}</text>')
                continue
            dropped = row.get("dropped") and k == 0
            weight = ' font-weight="700"' if row["kind"] == "result" and not dropped else ""
            colour = MUTE if dropped else INK
            parts.append(f'<text x="{x:.1f}" y="{y + high / 2:.1f}" font-size="18" text-anchor="middle" dominant-baseline="central" fill="{colour}" font-family="{CODE}"{weight}>{esc(digit)}</text>')
            if dropped:
                parts.append(line(x - 7, y + high / 2 + 6, x + 7, y + high / 2 - 6, MUTE, 1.2))
        if small:
            parts.append(text(left - 16, y + high / 2, row["label"], 11, "end", fill=job.accent, italic=True))
        elif row.get("sign"):
            parts.append(text(left - 14, y + high / 2, row["sign"], 17))
        if decimal and not small:
            side = row.get("side") or (f"= {row['value']}".replace("-", "\u2212") if row.get("value") is not None else "")
            if side:
                parts.append(text(left + columns * cell + 16, y + high / 2, side, 13, "start", fill=MUTE, italic=bool(row.get("side"))))
        y += high
    longest = max([len(r.get("side") or "") for r in rows] + [8])
    width = left + columns * cell + (24 + longest * 6.6 if decimal else 20)
    note = note.replace(" -", " \u2212")
    after = f'<div class="ar-note">{html.escape(note)}</div>' if note else ""
    job.figure(svg(width, y + 10, parts), width, after)


FORMATS = {"half": (16, 5, 10, ">e"), "single": (32, 8, 23, ">f"), "float": (32, 8, 23, ">f"), "32": (32, 8, 23, ">f"), "double": (64, 11, 52, ">d"), "64": (64, 11, 52, ">d"), "16": (16, 5, 10, ">e")}


def superscript(number):
    return str(number).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))


def scientific(number):
    mantissa, exponent = f"{number:.3g}".split("e") if "e" in f"{number:.3g}" else (f"{number:.3g}", None)
    return f"{mantissa} \u00d7 10{superscript(int(exponent))}" if exponent else mantissa


def build_float(job, args):
    raw = " ".join(ln.text.strip() for ln in job.lines) or args.strip()
    if not raw:
        raise Bad("ieee754 needs a number, like -6.25 or 0.1", job.where)
    fmt = (job.get("format", "precision") or "single").strip().lower()
    if fmt not in FORMATS:
        raise Bad("format must be half, single or double", job.where)
    total, exp_bits, frac_bits, code = FORMATS[fmt]
    word = raw.replace(" ", "").replace("_", "")
    if re.fullmatch(r"[01]+", word) and len(word) == total:
        pattern = int(word, 2)
        value = struct.unpack(code, pattern.to_bytes(total // 8, "big"))[0]
    elif word.lower().startswith("0x"):
        try:
            pattern = int(word, 16)
        except ValueError:
            raise Bad(f"'{raw}' is not a hexadecimal bit pattern", job.where) from None
        if pattern >= 1 << total:
            raise Bad(f"0x{word[2:]} has more than {total} bits", job.where)
        value = struct.unpack(code, pattern.to_bytes(total // 8, "big"))[0]
    else:
        try:
            value = float(word.replace("−", "-"))
        except ValueError:
            raise Bad(f"'{raw}' is not a number", job.where) from None
        try:
            packed = struct.pack(code, value)
        except (OverflowError, struct.error):
            raise Bad(f"{raw} is too big for {fmt} precision", job.where) from None
        pattern = int.from_bytes(packed, "big")
        value = struct.unpack(code, packed)[0]
    bits = format(pattern, f"0{total}b")
    sign, exponent, fraction = bits[0], bits[1 : 1 + exp_bits], bits[1 + exp_bits :]
    bias = (1 << (exp_bits - 1)) - 1
    unit = min(18.0, 600.0 / total)
    left, top = 16, 40
    high = 30
    parts = []
    spans = [("sign", 0, 1, tint(job.accent, 0.28)), (f"exponent ({exp_bits} bits)", 1, 1 + exp_bits, tint(job.accent, 0.12)), (f"fraction ({frac_bits} bits)", 1 + exp_bits, total, PAPER)]
    for label, a, b, fill in spans:
        x0, x1 = left + a * unit, left + b * unit
        parts.append(rect(x0, top, x1 - x0, high, fill, "none", 0))
        parts.append(path(f"M{x0 + 1:.1f},{top - 8:.1f} V{top - 13:.1f} H{x1 - 1:.1f} V{top - 8:.1f}", width=1))
        parts.append(text((x0 + x1) / 2, top - 23, label if (x1 - x0) > len(label) * 6.3 else label.split(" ")[0], 12.5, italic=True))
    for k, bit in enumerate(bits):
        x = left + k * unit
        parts.append(rect(x, top, unit, high, "none", LINE if k not in (1, 1 + exp_bits) else INK, 0.6 if k not in (1, 1 + exp_bits) else 1.4))
        parts.append(f'<text x="{x + unit / 2:.1f}" y="{top + high / 2 + 1:.1f}" font-size="{min(15.0, unit * 0.82):.1f}" text-anchor="middle" dominant-baseline="central" fill="{INK}" font-family="{CODE}">{bit}</text>')
    parts.append(rect(left, top, total * unit, high, "none", INK, 1.4))
    for k in (0, total - 1):
        parts.append(text(left + k * unit + unit / 2, top + high + 11, total - 1 - k, 10, fill=MUTE))
    e = int(exponent, 2)
    f = int(fraction, 2)
    rows = [("Sign", f"{sign} → {'negative' if sign == '1' else 'positive'}")]
    if e == (1 << exp_bits) - 1:
        rows.append(("Exponent", f"{exponent} (all ones)"))
        rows.append(("Value", "NaN (not a number)" if f else ("−" if sign == "1" else "+") + "∞"))
    elif e == 0:
        rows.append(("Exponent", f"{exponent} (all zeros: {'zero' if not f else 'subnormal'})"))
        if f:
            significand = f / (1 << frac_bits)
            rows.append(("Significand", f"0.{fraction.rstrip('0') or '0'}₂ = {significand:.10g}"))
            rows.append(("Value", f"{'−' if sign == '1' else ''}{significand:.10g} × 2{superscript(1 - bias)} = {value:.10g}"))
        else:
            rows.append(("Value", f"{'−' if sign == '1' else ''}0"))
    else:
        significand = 1 + f / (1 << frac_bits)
        shown_frac = fraction.rstrip("0") or "0"
        rows.append(("Exponent", f"{exponent}₂ = {e}; {e} − {bias} = {e - bias}"))
        rows.append(("Significand", f"1.{shown_frac}₂ = {significand:.12g}"))
        rows.append(("Value", f"{'−' if sign == '1' else ''}{significand:.12g} × 2{superscript(e - bias)} = {value:.12g}"))
    typed = None
    try:
        typed = float(word.replace("−", "-")) if not word.lower().startswith("0x") and not re.fullmatch(r"[01]+", word) else None
    except ValueError:
        typed = None
    if typed is not None and math.isfinite(typed) and math.isfinite(value) and typed != value:
        rows.append(("Stored", f"{value:.17g} (off by {scientific(abs(value - typed))})"))
    table = "".join(f'<tr><td class="fl-key">{html.escape(k)}</td><td>{html.escape(v.replace("-", chr(8722)))}</td></tr>' for k, v in rows)
    width = left + total * unit + 16
    job.figure(svg(width, top + high + 20, parts), width, f'<table class="fl-work">{table}</table>')


def tidy(node, depth=0, counter=None):
    counter = counter if counter is not None else [0]
    node["depth"] = depth
    if not node["kids"]:
        node["x"] = counter[0]
        counter[0] += node.get("span", 1)
        return
    for kid in node["kids"]:
        tidy(kid, depth + 1, counter)
    node["x"] = (node["kids"][0]["x"] + node["kids"][-1]["x"]) / 2


def walk(node):
    yield node
    for kid in node["kids"]:
        yield from walk(kid)


def build_trie(job, args):
    found = []
    for ln in job.lines:
        found.extend(w.strip() for w in re.split(r"[,\s]+", ln.text) if w.strip())
    if not found:
        raise Bad("trie needs words, like car, cart, cat, dog", job.where)
    root = {"label": "", "kids": [], "end": False}
    for word_ in found:
        node = root
        for letter in word_:
            nxt = next((k for k in node["kids"] if k["label"] == letter), None)
            if nxt is None:
                nxt = {"label": letter, "kids": [], "end": False}
                node["kids"].append(nxt)
                node["kids"].sort(key=lambda k: k["label"])
            node = nxt
        node["end"] = True
    if job.flag("compact"):
        def squash(node):
            for kid in node["kids"]:
                while len(kid["kids"]) == 1 and not kid["end"]:
                    only = kid["kids"][0]
                    kid["label"] += only["label"]
                    kid["kids"] = only["kids"]
                    kid["end"] = only["end"]
                squash(kid)
        squash(root)
    target = (job.get("highlight") or "").strip()
    lit = set()
    if target:
        node, rest = root, target
        lit.add(id(root))
        while rest:
            nxt = next((k for k in node["kids"] if rest.startswith(k["label"])), None)
            if nxt is None:
                raise Bad(f"'{target}' is not in the trie", job.where)
            lit.add(id(nxt))
            rest = rest[len(nxt["label"]) :]
            node = nxt
    for node in walk(root):
        node["span"] = max(1, len(node["label"]) * 0.45) if job.flag("compact") else 1
    tidy(root)
    leaves = [n for n in walk(root) if not n["kids"]]
    count = sum(n["span"] for n in leaves)
    if count > 30:
        raise Bad("the trie is too wide to print (up to about 30 leaves)", job.where)
    pitch = 44
    levels = max(n["depth"] for n in walk(root))
    gap = 62
    x0, y0 = 30, 28
    parts = []
    for node in walk(root):
        for kid in node["kids"]:
            on = id(kid) in lit and id(node) in lit
            parts.append(line(x0 + node["x"] * pitch, y0 + node["depth"] * gap, x0 + kid["x"] * pitch, y0 + kid["depth"] * gap, job.accent if on else INK, 2.4 if on else 1.2))
    for node in walk(root):
        x, y = x0 + node["x"] * pitch, y0 + node["depth"] * gap
        on = id(node) in lit
        if node is root:
            parts.append(circle(x, y, 6, INK, INK, 1))
            continue
        label = node["label"]
        w = max(30, len(label) * 9.5 + 14)
        stroke = job.accent if on else INK
        fill = tint(job.accent, 0.16) if on else PAPER
        if len(label) == 1:
            parts.append(circle(x, y, 15, fill, stroke, 2.2 if on else 1.3))
            if node["end"]:
                parts.append(circle(x, y, 11.5, "none", stroke, 1.1))
        else:
            parts.append(rect(x - w / 2, y - 15, w, 30, fill, stroke, 2.2 if on else 1.3, 15))
            if node["end"]:
                parts.append(rect(x - w / 2 + 3.5, y - 11.5, w - 7, 23, "none", stroke, 1.1, 11.5))
        parts.append(f'<text x="{x:.1f}" y="{y + 1:.1f}" font-size="15" text-anchor="middle" dominant-baseline="central" fill="{INK}" font-family="{CODE}">{esc(label)}</text>')
    width = x0 * 2 + (count - 1) * pitch
    height = y0 + levels * gap + 24
    job.figure(svg(max(width, 120), height, parts), max(width, 120))


def huffman_input(job):
    lines = [ln.text.strip() for ln in job.lines]
    joined = ", ".join(lines)
    pairs = re.findall(r"('(?:[^']|'')'|\"[^\"]\"|\S+?)\s*:\s*(\d+)", joined)
    if pairs and re.fullmatch(r"(\s*,?\s*('[^']*'|\"[^\"]*\"|\S+?)\s*:\s*\d+\s*,?)+\s*", joined):
        counts = {}
        for symbol_, count in pairs:
            symbol_ = symbol_.strip("'\"") if len(symbol_) > 2 and symbol_[0] in "'\"" else symbol_
            symbol_ = " " if symbol_.lower() == "space" else symbol_
            counts[symbol_] = counts.get(symbol_, 0) + int(count)
        return counts, None
    source = "\n".join(ln.text for ln in job.raw).strip("\n")
    counts = {}
    for ch in source:
        if ch in "\r":
            continue
        counts[ch] = counts.get(ch, 0) + 1
    return counts, source


def shown_symbol(ch):
    return {" ": "␣", "\n": "↵", "\t": "⇥"}.get(ch, ch)


def build_huffman(job, args):
    counts, source = huffman_input(job)
    if len(counts) < 2:
        raise Bad("huffman needs at least two different symbols (type a message, or A: 5, B: 2)", job.where)
    if len(counts) > 26:
        raise Bad(f"huffman shows up to 26 symbols, this has {len(counts)}", job.where)
    order = itertools.count()
    queue = [(n, next(order), {"symbol": s, "weight": n, "kids": []}) for s, n in sorted(counts.items(), key=lambda kv: (kv[1], kv[0]))]
    heapq.heapify(queue)
    while len(queue) > 1:
        n1, _, a = heapq.heappop(queue)
        n2, _, b = heapq.heappop(queue)
        heapq.heappush(queue, (n1 + n2, next(order), {"symbol": None, "weight": n1 + n2, "kids": [a, b]}))
    root = queue[0][2]
    codes = {}

    def assign(node, prefix):
        if node["symbol"] is not None:
            codes[node["symbol"]] = prefix or "0"
            return
        assign(node["kids"][0], prefix + "0")
        assign(node["kids"][1], prefix + "1")

    assign(root, "")
    show = (job.get("show") or "both").strip().lower()
    if show not in {"both", "tree", "table"}:
        raise Bad("show must be both, tree or table", job.where)
    fixed = int(job.number("bits", default=8))
    rows = sorted(counts, key=lambda s: (-counts[s], len(codes[s]), s))
    total = sum(counts[s] * len(codes[s]) for s in rows)
    plain_bits = sum(counts.values()) * fixed
    body = "".join(
        f'<tr><td class="c"><code class="cmd">{esc(shown_symbol(s))}</code></td><td class="r">{counts[s]}</td><td><code class="cmd">{codes[s]}</code></td><td class="r">{counts[s] * len(codes[s])}</td></tr>'
        for s in rows
    )
    saving = f"{(1 - total / plain_bits) * 100:.0f}%" if plain_bits else ""
    table = (
        '<table class="data table-classic thuff"><thead><tr><th class="c">Symbol</th><th class="r">Count</th><th>Code</th><th class="r">Bits</th></tr></thead>'
        f'<tbody>{body}<tr class="total"><td>Total</td><td class="r">{sum(counts.values())}</td><td></td><td class="r">{total}</td></tr></tbody></table>'
        f'<div class="src">{total} bits, against {plain_bits} with {fixed}-bit codes ({saving} smaller)</div>'
    )
    if show == "table":
        job.free_figure(f'<div class="huff-only">{table}</div>', "thuffman")
        return
    tidy(root)
    pitch, gap, x0, y0 = 50, 58, 34, 24
    leaves = [n for n in walk(root) if not n["kids"]]
    levels = max(n["depth"] for n in walk(root))
    parts = []
    for node in walk(root):
        for index, kid in enumerate(node["kids"]):
            ax, ay = x0 + node["x"] * pitch, y0 + node["depth"] * gap
            bx, by = x0 + kid["x"] * pitch, y0 + kid["depth"] * gap
            parts.append(line(ax, ay, bx, by, INK, 1.2))
            mx, my = (ax + bx) / 2, (ay + by) / 2
            parts.append(text(mx + (-9 if index == 0 else 9), my - 4, str(index), 12.5, fill=job.accent, weight=700, halo=True))
    for node in walk(root):
        x, y = x0 + node["x"] * pitch, y0 + node["depth"] * gap
        if node["kids"]:
            parts.append(circle(x, y, 15, PAPER, INK, 1.3))
            parts.append(text(x, y + 1, node["weight"], fit(node["weight"], 24, 13)))
        else:
            label = shown_symbol(node["symbol"])
            parts.append(rect(x - 19, y - 15, 38, 30, SOFT, INK, 1.3))
            parts.append(f'<text x="{x:.1f}" y="{y - 4:.1f}" font-size="14" text-anchor="middle" dominant-baseline="central" fill="{INK}" font-family="{CODE}" font-weight="700">{esc(label)}</text>')
            parts.append(text(x, y + 8.5, node["weight"], 10, fill=MUTE))
    width = x0 * 2 + (len(leaves) - 1) * pitch
    height = y0 + levels * gap + 24
    job.figure(svg(width, height, parts), width, table if show == "both" else "")


def dp_lcs(a, b):
    m, n = len(a), len(b)
    table = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            table[i][j] = table[i - 1][j - 1] + 1 if a[i - 1] == b[j - 1] else max(table[i - 1][j], table[i][j - 1])
    path_, i, j, out = set(), m, n, []
    arrows = {}
    while i > 0 and j > 0:
        path_.add((i, j))
        if a[i - 1] == b[j - 1]:
            out.append(a[i - 1])
            arrows[(i, j)] = "↖"
            i, j = i - 1, j - 1
        elif table[i - 1][j] >= table[i][j - 1]:
            arrows[(i, j)] = "↑"
            i -= 1
        else:
            arrows[(i, j)] = "←"
            j -= 1
    word_ = "".join(reversed(out))
    return table, path_, arrows, f"Longest common subsequence: <b>{esc(word_) or '(none)'}</b>, length {len(word_)}"


def dp_edit(a, b):
    m, n = len(a), len(b)
    table = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        table[i][0] = i
    for j in range(n + 1):
        table[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            table[i][j] = min(table[i - 1][j] + 1, table[i][j - 1] + 1, table[i - 1][j - 1] + cost)
    path_, steps, arrows = {(m, n)}, [], {}
    i, j = m, n
    while i > 0 or j > 0:
        if i > 0 and j > 0 and table[i][j] == table[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            if a[i - 1] != b[j - 1]:
                steps.append(f"change {esc(a[i - 1])} to {esc(b[j - 1])}")
            arrows[(i, j)] = "↖"
            i, j = i - 1, j - 1
        elif i > 0 and table[i][j] == table[i - 1][j] + 1:
            steps.append(f"delete {esc(a[i - 1])}")
            arrows[(i, j)] = "↑"
            i -= 1
        else:
            steps.append(f"insert {esc(b[j - 1])}")
            arrows[(i, j)] = "←"
            j -= 1
        path_.add((i, j))
    steps.reverse()
    detail = (": " + ", ".join(steps)) if steps else ""
    return table, path_, arrows, f"Edit distance <b>{table[m][n]}</b>{detail}"


def build_dptable(job, args):
    problem = (job.get("problem") or "lcs").strip().lower().replace(" ", "")
    problem = {"levenshtein": "edit", "editdistance": "edit", "knapsack": "knapsack", "coins": "coins", "coinchange": "coins", "change": "coins"}.get(problem, problem)
    if problem in {"lcs", "edit"}:
        strings = [ln.text.strip() for ln in job.lines]
        if len(strings) != 2:
            raise Bad(f"{problem} needs two lines, one word or string on each", job.where)
        a, b = strings
        if len(a) > 16 or len(b) > 16:
            raise Bad("each string can have up to 16 characters", job.where)
        table, path_, arrows, result = (dp_lcs if problem == "lcs" else dp_edit)(a, b)
        show_arrows = job.flag("arrows", default=problem == "lcs")
        head_ = ["", "ε"] + [f"<b>{esc(c)}</b>" for c in b]
        rows = []
        for i in range(len(a) + 1):
            cells = [(f"<b>{esc(a[i - 1])}</b>" if i else "ε", "c dphead")]
            for j in range(len(b) + 1):
                mark = arrows.get((i, j), "") if show_arrows else ""
                on = (i, j) in path_
                shown = f'<span class="dparr">{mark}</span>{table[i][j]}' if mark else str(table[i][j])
                cells.append((f"<b>{shown}</b>" if on else shown, "c dppath" if on else "c"))
            rows.append(cells)
        job.table(head_, rows, aligns=["c"] * (len(b) + 2), style="grid", cls="tdp", note=result, wide=len(b) > 6)
        return
    if problem == "knapsack":
        capacity = int(job.number("capacity", default=0))
        if not 1 <= capacity <= 20:
            raise Bad("knapsack needs capacity: a whole number from 1 to 20", job.where)
        items = []
        for ln in job.lines:
            found = re.match(r"^(.*?)\s*:?\s*(\d+)\s*[, ]\s*(\d+)\s*$", ln.text.strip())
            if not found:
                raise Bad(f"cannot read '{ln.text.strip()[:40]}' (write an item, its weight and its value, like Map: 2, 3)", ln.where)
            items.append((found.group(1).strip() or f"Item {len(items) + 1}", int(found.group(2)), int(found.group(3))))
        if not items or len(items) > 12:
            raise Bad("knapsack takes 1 to 12 items", job.where)
        n = len(items)
        table = [[0] * (capacity + 1) for _ in range(n + 1)]
        for i in range(1, n + 1):
            _, w, v = items[i - 1]
            for c in range(capacity + 1):
                table[i][c] = table[i - 1][c]
                if w <= c:
                    table[i][c] = max(table[i][c], table[i - 1][c - w] + v)
        chosen, c, path_ = [], capacity, set()
        for i in range(n, 0, -1):
            path_.add((i, c))
            if table[i][c] != table[i - 1][c]:
                chosen.append(items[i - 1][0])
                c -= items[i - 1][1]
        path_.add((0, c))
        head_ = ["Item", "<i>w</i>", "<i>v</i>"] + [str(c) for c in range(capacity + 1)]
        rows = []
        for i in range(n + 1):
            label = esc(items[i - 1][0]) if i else "none"
            cells = [(label, "dphead"), str(items[i - 1][1]) if i else "", str(items[i - 1][2]) if i else ""]
            for c in range(capacity + 1):
                on = (i, c) in path_
                cells.append((f"<b>{table[i][c]}</b>" if on else str(table[i][c]), "c dppath" if on else "c"))
            rows.append(cells)
        result = f"Best value <b>{table[n][capacity]}</b> with " + (", ".join(esc(x) for x in reversed(chosen)) or "nothing")
        job.table(head_, rows, aligns=["", "c", "c"] + ["c"] * (capacity + 1), style="grid", cls="tdp", note=result, wide=True)
        return
    if problem == "coins":
        amount = int(job.number("amount", default=0))
        if not 1 <= amount <= 24:
            raise Bad("coins needs amount: a whole number from 1 to 24", job.where)
        coins = sorted({int(c) for ln in job.lines for c in re.findall(r"\d+", ln.text)})
        if not coins or 0 in coins:
            raise Bad("coins needs the coin values, like 1, 2, 5", job.where)
        best = [0] + [math.inf] * amount
        last = [0] * (amount + 1)
        for value in range(1, amount + 1):
            for coin in coins:
                if coin <= value and best[value - coin] + 1 < best[value]:
                    best[value] = best[value - coin] + 1
                    last[value] = coin
        if best[amount] == math.inf:
            raise Bad(f"{amount} cannot be made from these coins", job.where)
        used, value, path_ = [], amount, set()
        while value:
            path_.add(value)
            used.append(last[value])
            value -= last[value]
        path_.add(0)
        head_ = ["Amount"] + [str(v) for v in range(amount + 1)]
        coins_row = [("Coins", "dphead")] + [((f"<b>{best[v]}</b>" if v in path_ else str(best[v])) if best[v] != math.inf else "∞", "c dppath" if v in path_ else "c") for v in range(amount + 1)]
        last_row = [("Last coin", "dphead")] + [(str(last[v]) if v and best[v] != math.inf else "–", "c") for v in range(amount + 1)]
        result = f"{amount} = " + " + ".join(str(c) for c in sorted(used, reverse=True)) + f" ({len(used)} coin{'s' if len(used) != 1 else ''})"
        job.table(head_, [coins_row, last_row], aligns=[""] + ["c"] * (amount + 1), style="grid", cls="tdp", note=result, wide=True)
        return
    raise Bad("problem must be one of: lcs, edit, knapsack, coins", job.where)


SORTS = {
    "bubble sort": ("n", "n^2", "n^2", "1", True),
    "insertion sort": ("n", "n^2", "n^2", "1", True),
    "selection sort": ("n^2", "n^2", "n^2", "1", False),
    "merge sort": ("n log n", "n log n", "n log n", "n", True),
    "quick sort": ("n log n", "n log n", "n^2", "log n", False),
    "quicksort": ("n log n", "n log n", "n^2", "log n", False),
    "heap sort": ("n log n", "n log n", "n log n", "1", False),
    "heapsort": ("n log n", "n log n", "n log n", "1", False),
    "counting sort": ("n + k", "n + k", "n + k", "k", True),
    "radix sort": ("nk", "nk", "nk", "n + k", True),
    "bucket sort": ("n + k", "n + k", "n^2", "n", True),
    "tim sort": ("n", "n log n", "n log n", "n", True),
    "timsort": ("n", "n log n", "n log n", "n", True),
}
SEARCHES = {
    "linear search": ("1", "n", "n", "1"),
    "binary search": ("1", "log n", "log n", "1"),
    "jump search": ("1", "√n", "√n", "1"),
    "interpolation search": ("1", "log log n", "n", "1"),
    "hash table lookup": ("1", "1", "n", "n"),
    "binary search tree search": ("1", "log n", "n", "n"),
    "bst search": ("1", "log n", "n", "n"),
    "breadth-first search": ("V + E", "V + E", "V + E", "V"),
    "bfs": ("V + E", "V + E", "V + E", "V"),
    "depth-first search": ("V + E", "V + E", "V + E", "V"),
    "dfs": ("V + E", "V + E", "V + E", "V"),
    "dijkstra": ("(V + E) log V", "(V + E) log V", "(V + E) log V", "V"),
    "bellman-ford": ("E", "VE", "VE", "V"),
    "floyd-warshall": ("V^3", "V^3", "V^3", "V^2"),
    "prim": ("E log V", "E log V", "E log V", "V"),
    "kruskal": ("E log E", "E log E", "E log E", "V"),
    "topological sort": ("V + E", "V + E", "V + E", "V"),
}


def big_o(value):
    value = value.strip()
    if not value or value in {"-", "–"}:
        return "–"
    shown = html.escape(value)
    shown = re.sub(r"(?<![A-Za-z])([nkVEm]+)(?![A-Za-z])", r"<i>\1</i>", shown)
    shown = re.sub(r"\^\(?(\d+)\)?", lambda m: superscript(m.group(1)), shown)
    shown = re.sub(r"\^\(?([\w/.<>]+)\)?", lambda m: "<sup>" + m.group(1) + "</sup>", shown)
    shown = shown.replace("sqrt ", "√").replace("sqrt", "√")
    return f"<i>O</i>({shown})"


def build_complexity(job, args):
    rows, stable_known = [], True
    for ln in job.lines:
        raw = ln.text.strip()
        name, colon, given = raw.partition(":")
        key = name.strip().lower()
        if colon:
            values = [v.strip() for v in given.replace("\u060c", ",").split(",")]
            if not 1 <= len(values) <= 5:
                raise Bad("write up to five values after the colon: best, average, worst, space, stable", ln.where)
            values += [""] * (5 - len(values))
            stable = values[4].lower() in {"yes", "y", "true", "stable"} if values[4] else None
            rows.append((name.strip(), values[:4], stable))
            if stable is None:
                stable_known = False
            continue
        if key in SORTS:
            best, avg, worst, space, stable = SORTS[key]
            rows.append((name.strip(), [best, avg, worst, space], stable))
        elif key in SEARCHES or key + " search" in SEARCHES:
            found = SEARCHES.get(key) or SEARCHES[key + " search"]
            rows.append((name.strip(), list(found), None))
            stable_known = False
        else:
            known = sorted(set(SORTS) | set(SEARCHES))
            import difflib

            hint = difflib.get_close_matches(key, known, n=1, cutoff=0.5)
            tip = f" (did you mean '{hint[0]}'?)" if hint else " (or give the values, like My sort: n, n^2, n^2, 1)"
            raise Bad(f"'{name.strip()}' is not a known algorithm{tip}", ln.where)
    if not rows:
        raise Bad("complexity needs algorithm names, like merge sort", job.where)
    with_stable = stable_known and all(s is not None for _, _, s in rows)
    heads = ["Algorithm", "Best", "Average", "Worst", "Space"] + (["Stable"] if with_stable else [])
    marked = {w.strip().lower() for w in re.split(r"\s*,\s*", job.get("highlight") or "") if w.strip()}
    body = []
    for name, values, stable in rows:
        on = name.lower() in marked
        cells = [job.inline(f"**{name}**" if on else name)] + [(big_o(v), "c") for v in values]
        if with_stable:
            cells.append(("Yes" if stable else "No", "c"))
        body.append(("tmarked", cells) if on else cells)
    job.table(heads, body, aligns=["", "c", "c", "c", "c", "c"], cls="tcomplex", wide=True)


def read_processes(job):
    rows = []
    for ln in job.lines:
        cells = [c.strip() for c in re.split(r"\s*\|\s*|\s*,\s*|\s+", ln.text.strip().strip("|")) if c.strip()]
        if len(cells) >= 3 and not any(re.fullmatch(r"-?\d+(\.\d+)?", c) for c in cells[1:3]):
            continue
        if len(cells) < 3:
            raise Bad(f"cannot read '{ln.text.strip()[:40]}' (write a name, arrival time and burst time, like P1 | 0 | 5)", ln.where)
        try:
            arrival, burst = int(cells[1]), int(cells[2])
            priority = int(cells[3]) if len(cells) > 3 else None
        except ValueError:
            raise Bad(f"times must be whole numbers in '{ln.text.strip()[:40]}'", ln.where) from None
        if burst <= 0 or arrival < 0:
            raise Bad(f"{cells[0]} needs a burst above 0 and an arrival of 0 or more", ln.where)
        rows.append({"name": cells[0], "arrival": arrival, "burst": burst, "priority": priority})
    return rows


def schedule(procs, algorithm, quantum):
    time, segments_, left = 0, [], {p["name"]: p["burst"] for p in procs}
    done, first = {}, {}
    ready, arrived = [], set()
    order = sorted(procs, key=lambda p: (p["arrival"], procs.index(p)))

    def admit(now):
        for p in order:
            if p["name"] not in arrived and p["arrival"] <= now:
                arrived.add(p["name"])
                ready.append(p)

    def push(name, start, end):
        if segments_ and segments_[-1][0] == name and segments_[-1][2] == start:
            segments_[-1] = (name, segments_[-1][1], end)
        else:
            segments_.append((name, start, end))

    admit(0)
    while len(done) < len(procs):
        if not ready:
            upcoming = min(p["arrival"] for p in procs if p["name"] not in arrived)
            push(None, time, upcoming)
            time = upcoming
            admit(time)
            continue
        if algorithm == "fcfs":
            current = ready.pop(0)
            run_for = left[current["name"]]
        elif algorithm in {"sjf", "priority"}:
            key = (lambda p: (left[p["name"]], p["arrival"])) if algorithm == "sjf" else (lambda p: (p["priority"], p["arrival"]))
            current = min(ready, key=key)
            ready.remove(current)
            run_for = left[current["name"]]
        elif algorithm in {"srtf", "ppriority"}:
            key = (lambda p: (left[p["name"]], p["arrival"])) if algorithm == "srtf" else (lambda p: (p["priority"], p["arrival"]))
            current = min(ready, key=key)
            ready.remove(current)
            future = [p["arrival"] for p in procs if p["name"] not in arrived]
            run_for = min([left[current["name"]]] + [a - time for a in future if a > time])
        else:
            current = ready.pop(0)
            run_for = min(quantum, left[current["name"]])
        name = current["name"]
        first.setdefault(name, time)
        push(name, time, time + run_for)
        time += run_for
        left[name] -= run_for
        admit(time)
        if left[name] == 0:
            done[name] = time
        else:
            ready.append(current)
    return segments_, done, first


ALGORITHMS = {
    "fcfs": "fcfs", "fifo": "fcfs", "first come first served": "fcfs", "sjf": "sjf", "shortest job first": "sjf",
    "srtf": "srtf", "srt": "srtf", "shortest remaining time": "srtf", "priority": "priority", "ppriority": "ppriority",
    "preemptive priority": "ppriority", "rr": "rr", "round robin": "rr", "round-robin": "rr",
}


def build_scheduling(job, args):
    procs = read_processes(job)
    if not procs:
        raise Bad("scheduling needs processes like P1 | 0 | 5", job.where)
    if len(procs) > 12:
        raise Bad("scheduling shows up to 12 processes", job.where)
    algorithm = ALGORITHMS.get((job.get("algorithm") or "fcfs").strip().lower())
    if algorithm is None:
        raise Bad("algorithm must be one of: fcfs, sjf, srtf, priority, ppriority, rr", job.where)
    if algorithm in {"priority", "ppriority"} and any(p["priority"] is None for p in procs):
        raise Bad("priority scheduling needs a fourth number for each process (lower runs first)", job.where)
    quantum = int(job.number("quantum", default=2))
    if quantum < 1:
        raise Bad("quantum must be 1 or more", job.where)
    segments_, done, first = schedule(procs, algorithm, quantum)
    end = segments_[-1][2]
    if end > 200:
        raise Bad("the schedule is too long to draw (up to 200 time units)", job.where)
    unit = min(36.0, 600.0 / end)
    left, top, high = 16, 14, 40
    shades = {p["name"]: tint(job.accent, [0.1, 0.22, 0.34][i % 3]) for i, p in enumerate(procs)}
    parts = []
    marks = {0}
    for name, a, b in segments_:
        x, w = left + a * unit, (b - a) * unit
        fill = SOFT if name is None else shades[name]
        parts.append(rect(x, top, w, high, fill, INK, 1.3))
        label = "idle" if name is None else name
        if w > 10:
            parts.append(text(x + w / 2, top + high / 2, label, fit(label, w - 4, 14), italic=name is None, fill=MUTE if name is None else INK))
        marks.add(b)
    for t in sorted(marks):
        parts.append(line(left + t * unit, top + high, left + t * unit, top + high + 4, INK, 1))
        parts.append(text(left + t * unit, top + high + 14, t, 11.5, fill=INK))
    width = left * 2 + end * unit
    show_priority = algorithm in {"priority", "ppriority"}
    heads = ["Process", "Arrival", "Burst"] + (["Priority"] if show_priority else []) + ["Finish", "Turnaround", "Waiting", "Response"]
    body = []
    turns, waits, responses = [], [], []
    for p in procs:
        turn = done[p["name"]] - p["arrival"]
        wait = turn - p["burst"]
        response = first[p["name"]] - p["arrival"]
        turns.append(turn)
        waits.append(wait)
        responses.append(response)
        cells = [p["name"], p["arrival"], p["burst"]] + ([p["priority"]] if show_priority else []) + [done[p["name"]], turn, wait, response]
        body.append("".join(f'<td class="{"" if i == 0 else "r"}">{esc(c)}</td>' for i, c in enumerate(cells)))
    count = len(procs)
    blanks = "<td></td>" * (3 + (1 if show_priority else 0))
    average = f'<tr class="total"><td>Average</td>{blanks}<td class="r">{sum(turns) / count:.2f}</td><td class="r">{sum(waits) / count:.2f}</td><td class="r">{sum(responses) / count:.2f}</td></tr>'
    head_html = "".join(f'<th class="{"" if i == 0 else "r"}">{h}</th>' for i, h in enumerate(heads))
    table = f'<table class="data table-classic tsched"><thead><tr>{head_html}</tr></thead><tbody>{"".join(f"<tr>{r}</tr>" for r in body)}{average}</tbody></table>'
    name = {"fcfs": "First come, first served", "sjf": "Shortest job first", "srtf": "Shortest remaining time first", "priority": "Priority", "ppriority": "Preemptive priority", "rr": f"Round robin, quantum {quantum}"}[algorithm]
    job.figure(svg(width, top + high + 24, parts), width, f'<div class="sched-name">{name}</div>{table}')


def build_paging(job, args):
    refs = []
    for ln in job.lines:
        refs.extend(x for x in re.split(r"[,\s]+", ln.text.strip()) if x)
    if not refs:
        raise Bad("paging needs a reference string, like 7 0 1 2 0 3 0 4", job.where)
    if len(refs) > 30:
        raise Bad(f"paging shows up to 30 references, this has {len(refs)}", job.where)
    frames = int(job.number("frames", default=3))
    if not 1 <= frames <= 8:
        raise Bad("frames must be between 1 and 8", job.where)
    algorithm = (job.get("algorithm") or "fifo").strip().lower()
    algorithm = {"opt": "optimal", "min": "optimal", "belady": "optimal", "least recently used": "lru", "first in first out": "fifo"}.get(algorithm, algorithm)
    if algorithm not in {"fifo", "lru", "optimal"}:
        raise Bad("algorithm must be fifo, lru or optimal", job.where)
    slots = [None] * frames
    loaded, used = {}, {}
    columns, faults = [], 0
    for t, page in enumerate(refs):
        hit = page in slots
        changed = None
        if hit:
            used[page] = t
        else:
            faults += 1
            if None in slots:
                changed = slots.index(None)
            elif algorithm == "fifo":
                changed = min(range(frames), key=lambda k: loaded[slots[k]])
            elif algorithm == "lru":
                changed = min(range(frames), key=lambda k: used[slots[k]])
            else:
                def next_use(k):
                    later = refs[t + 1 :]
                    return later.index(slots[k]) if slots[k] in later else math.inf
                changed = max(range(frames), key=lambda k: (next_use(k), -loaded[slots[k]]))
            slots[changed] = page
            loaded[page] = t
            used[page] = t
        columns.append((list(slots), changed, hit))
    head_ = ["Reference"] + [f"<b>{esc(r)}</b>" for r in refs]
    rows = []
    for k in range(frames):
        cells = [(f"Frame {k + 1}", "dphead")]
        for slots_, changed, _ in columns:
            value = slots_[k]
            on = changed == k
            cells.append((f"<b>{esc(value)}</b>" if on else (esc(value) if value is not None else ""), "c dppath" if on else "c"))
        rows.append(cells)
    rows.append(("first", [("Fault", "dphead")] + [("" if hit else "<b>F</b>", "c pgfault") for _, _, hit in columns]))
    hits = len(refs) - faults
    note = f"{len(refs)} references: {faults} faults, {hits} hits (hit ratio {hits / len(refs) * 100:.0f}%)"
    job.table(head_, rows, aligns=[""] + ["c"] * len(refs), style="grid", cls="tpaging", note=note, wide=True)


def dotted_binary(value, prefix):
    bits = format(value, "032b")
    out = []
    for k, bit in enumerate(bits):
        if k and k % 8 == 0:
            out.append(".")
        if k == prefix:
            out.append('<span class="sn-cut"></span>')
        out.append(f'<span class="sn-net">{bit}</span>' if k < prefix else bit)
    return f'<code class="cmd sn-bits">{"".join(out)}</code>'


def read_network(raw, where):
    text_ = raw.strip()
    parts = text_.split()
    try:
        if len(parts) == 2 and "." in parts[1]:
            iface = ipaddress.ip_interface(f"{parts[0]}/{parts[1]}")
        else:
            iface = ipaddress.ip_interface(text_)
    except ValueError as error:
        raise Bad(f"cannot read the address '{text_}' ({error})", where) from None
    return iface


def build_subnet(job, args):
    entries = [read_network(ln.text, ln.where) for ln in job.lines]
    if not entries:
        raise Bad("subnet needs an address, like 192.168.10.77/26", job.where)
    split = job.get("split")
    if split:
        if len(entries) != 1:
            raise Bad("split works on one network at a time", job.where)
        count = int(job.number("split", default=2))
        if count < 2 or count & (count - 1):
            raise Bad("split must be a power of two, like 2, 4 or 8", job.where)
        net = entries[0].network
        extra = count.bit_length() - 1
        if net.prefixlen + extra > net.max_prefixlen:
            raise Bad(f"/{net.prefixlen} cannot be split into {count}", job.where)
        if count > 64:
            raise Bad("split shows up to 64 subnets", job.where)
        heads = ["Subnet", "Network", "First host", "Last host", "Broadcast", "Hosts"]
        body = []
        for index, sub in enumerate(net.subnets(prefixlen_diff=extra), 1):
            first = str(sub.network_address + 1) if sub.num_addresses > 2 else str(sub.network_address)
            last = str(sub.broadcast_address - 1) if sub.num_addresses > 2 else str(sub.broadcast_address)
            usable = sub.num_addresses - 2 if sub.num_addresses > 2 else sub.num_addresses
            body.append([str(index), (f'<code class="cmd">{sub}</code>', ""), first, last, str(sub.broadcast_address), (f"{usable:,}", "r")])
        job.table(heads, body, cls="tsubnet", wide=True, note=f"{net} split into {count} subnets of /{net.prefixlen + extra}")
        return
    rows = []
    v4 = all(e.version == 4 for e in entries)
    labels = ["Address", "Prefix", "Subnet mask", "Wildcard mask", "Network", "Broadcast", "First host", "Last host", "Usable hosts"] if v4 else ["Address", "Prefix", "Network", "First address", "Last address", "Addresses"]
    if v4:
        labels += ["Address in binary", "Mask in binary"]
    columns = []
    for e in entries:
        net = e.network
        if v4:
            usable = net.num_addresses - 2 if net.num_addresses > 2 else net.num_addresses
            first = net.network_address + (1 if net.num_addresses > 2 else 0)
            last = net.broadcast_address - (1 if net.num_addresses > 2 else 0)
            columns.append([
                f'<code class="cmd">{e.ip}</code>', f"/{net.prefixlen}", f'<code class="cmd">{net.netmask}</code>', f'<code class="cmd">{net.hostmask}</code>',
                f'<code class="cmd">{net.network_address}</code>', f'<code class="cmd">{net.broadcast_address}</code>',
                f'<code class="cmd">{first}</code>', f'<code class="cmd">{last}</code>', f"{usable:,}",
                dotted_binary(int(e.ip), net.prefixlen), dotted_binary(int(net.netmask), net.prefixlen),
            ])
        else:
            columns.append([f'<code class="cmd">{e.ip}</code>', f"/{net.prefixlen}", f'<code class="cmd">{net}</code>', f'<code class="cmd">{net.network_address}</code>', f'<code class="cmd">{net.broadcast_address}</code>', f"{net.num_addresses:,}"])
    for k, label in enumerate(labels):
        rows.append([(label, "dphead")] + [col[k] for col in columns])
    heads = [""] + [f"Network {i}" for i in range(1, len(entries) + 1)] if len(entries) > 1 else []
    note = "Network bits are in bold." if v4 else ""
    if heads:
        job.table(heads, rows, cls="tsubnet", note=note, wide=True)
    else:
        job.table([], rows, cls="tsubnet nohead", note=note, wide=False)
