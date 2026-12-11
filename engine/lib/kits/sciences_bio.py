import math
import re

from . import FIGURE_KEYS
from .sciences_base import choice, finish, new_canvas, start
from .svgtools import (
    GREY,
    INK,
    WHITE,
    Plane,
    clean,
    fmt,
    mix,
    nice_ticks,
    number,
    numbers,
    shown,
    split_items,
    text_width,
)

CLADE_KEYS = FIGURE_KEYS | {"traits"}


def clade_tree(doc, rows):
    roots, stack = [], []
    for ln in rows:
        raw = ln.text.expandtabs(4)
        indent = len(raw) - len(raw.lstrip())
        name, _, trait = raw.strip().lstrip("-*+ ").partition("|")
        node = {"name": name.strip(), "trait": trait.strip(), "kids": []}
        while stack and stack[-1][0] >= indent:
            stack.pop()
        (stack[-1][1]["kids"] if stack else roots).append(node)
        stack.append((indent, node))
    return roots


def clade_layout(node, depth, leaves):
    node["depth"] = depth
    if not node["kids"]:
        node["y"] = len(leaves)
        leaves.append(node)
        return
    for kid in node["kids"]:
        clade_layout(kid, depth + 1, leaves)
    node["y"] = (node["kids"][0]["y"] + node["kids"][-1]["y"]) / 2


def clade_nodes(node):
    yield node
    for kid in node["kids"]:
        yield from clade_nodes(kid)


def draw_cladogram(doc, body, line):
    opts, rows = start(doc, body, line, CLADE_KEYS)
    roots = clade_tree(doc, rows)
    if not roots:
        doc.report.error(
            line.where,
            "cladogram needs an indented list of groups, like 'Vertebrates', then '  Fish' under it",
        )
        return
    root = roots[0] if len(roots) == 1 else {"name": "", "trait": "", "kids": roots}
    leaves = []
    clade_layout(root, 0, leaves)
    if len(leaves) < 2:
        doc.report.error(
            line.where, "a cladogram needs at least two groups at the tips"
        )
        return
    nodes = list(clade_nodes(root))
    depth = max(n["depth"] for n in nodes)
    label_w = max(text_width(leaf["name"], 11.5) for leaf in leaves) + 12
    pitch = 30.0
    width = 480.0
    show_traits = opts.flag("traits", True)
    stub = (
        min(
            110.0,
            max(
                text_width(root["name"], 9),
                text_width(root["trait"], 9.5) if show_traits else 0,
            )
            + 14,
        )
        if (root["name"] or root["trait"])
        else 0
    )
    tip_x = width - label_w - 10
    base_x = 16 + stub
    step = (tip_x - base_x) / max(depth, 1)
    canvas = new_canvas(doc, width, len(leaves) * pitch + 30)

    def at(node):
        x = tip_x if not node["kids"] else base_x + node["depth"] * step
        return x, 20 + node["y"] * pitch

    for node in nodes:
        x, y = at(node)
        if node["kids"]:
            ys = [at(kid)[1] for kid in node["kids"]]
            canvas.line(x, min(ys), x, max(ys), INK, 1.6)
            for kid in node["kids"]:
                kx, ky = at(kid)
                canvas.line(x, ky, kx, ky, INK, 1.6)
                if kid["trait"] and show_traits:
                    mx = x + min(step / 2, (kx - x) / 2)
                    canvas.line(mx, ky - 5, mx, ky + 5, canvas.accent, 2.4)
                    canvas.text(
                        mx, ky - 11, kid["trait"], 9, fill=canvas.accent, halo=True
                    )
                if kid["kids"] and kid["name"]:
                    canvas.text(
                        kx - 4,
                        ky + 11,
                        kid["name"],
                        8.5,
                        "end",
                        fill="#555",
                        italic=True,
                        halo=True,
                    )
        else:
            canvas.text(x + 6, y, node["name"], 11.5, "start")
    if stub:
        rx, ry = at(root)
        canvas.line(rx - stub, ry, rx, ry, INK, 1.6)
        if root["name"]:
            canvas.text(
                rx - 4, ry + 11, root["name"], 8.5, "end", fill="#555", italic=True
            )
        if root["trait"] and show_traits:
            mx = rx - stub / 2
            canvas.line(mx, ry - 5, mx, ry + 5, canvas.accent, 2.4)
            canvas.text(mx, ry - 11, root["trait"], 9, fill=canvas.accent, halo=True)
    finish(doc, opts, line, canvas, CLADE_KEYS)


BASES = "UCAG"
THREE = {
    "A": "Ala",
    "R": "Arg",
    "N": "Asn",
    "D": "Asp",
    "C": "Cys",
    "Q": "Gln",
    "E": "Glu",
    "G": "Gly",
    "H": "His",
    "I": "Ile",
    "L": "Leu",
    "K": "Lys",
    "M": "Met",
    "F": "Phe",
    "P": "Pro",
    "S": "Ser",
    "T": "Thr",
    "W": "Trp",
    "Y": "Tyr",
    "V": "Val",
    "*": "Stop",
}
NAMES = {
    "A": "alanine",
    "R": "arginine",
    "N": "asparagine",
    "D": "aspartic acid",
    "C": "cysteine",
    "Q": "glutamine",
    "E": "glutamic acid",
    "G": "glycine",
    "H": "histidine",
    "I": "isoleucine",
    "L": "leucine",
    "K": "lysine",
    "M": "methionine",
    "F": "phenylalanine",
    "P": "proline",
    "S": "serine",
    "T": "threonine",
    "W": "tryptophan",
    "Y": "tyrosine",
    "V": "valine",
    "*": "stop",
}


def amino(codon):
    codon = codon.upper().replace("T", "U")
    if len(codon) != 3 or any(b not in BASES for b in codon):
        return None
    index = (
        BASES.index(codon[0]) * 16 + BASES.index(codon[1]) * 4 + BASES.index(codon[2])
    )
    return "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"[index]


CODON_KEYS = FIGURE_KEYS | {"type", "letters", "highlight"}


def draw_codons(doc, body, line):
    opts, _ = start(doc, body, line, CODON_KEYS)
    dna = choice(doc, opts, "type", ["mrna", "rna", "dna"], "mrna", line) == "dna"
    letters = choice(doc, opts, "letters", ["three", "one", "names"], "three", line)
    marked = {
        c.strip().upper().replace("T", "U")
        for c in split_items(opts.get("highlight") or "", ",; ")
    }
    bad = [c for c in marked if amino(c) is None]
    if bad:
        doc.report.error(line.where, f"'{bad[0]}' is not a codon (three of U, C, A, G)")
    cell_w, cell_h = 104.0, 64.0
    left, top = 40.0, 36.0
    canvas = new_canvas(doc, left + 4 * cell_w + 34, top + 4 * cell_h + 8)
    show = (lambda b: b.replace("U", "T")) if dna else (lambda b: b)
    canvas.text(left + 2 * cell_w, 10, "second base", 9.5, fill="#555", italic=True)
    canvas.text(
        12, top + 2 * cell_h, "first base", 9.5, fill="#555", italic=True, angle=-90
    )
    canvas.text(
        left + 4 * cell_w + 24,
        top + 2 * cell_h,
        "third base",
        9.5,
        fill="#555",
        italic=True,
        angle=90,
    )
    for i, first in enumerate(BASES):
        canvas.text(left - 12, top + (i + 0.5) * cell_h, show(first), 13, weight="bold")
        for j, second in enumerate(BASES):
            if i == 0:
                canvas.text(
                    left + (j + 0.5) * cell_w, top - 11, show(second), 13, weight="bold"
                )
            x, y = left + j * cell_w, top + i * cell_h
            canvas.rect(x, y, cell_w, cell_h, WHITE, INK, 1)
            for k, third in enumerate(BASES):
                codon = first + second + third
                aa = amino(codon)
                text_y = y + 9 + k * 15
                hit = codon in marked
                if hit:
                    canvas.rect(
                        x + 2,
                        text_y - 7,
                        cell_w - 4,
                        14,
                        mix(canvas.accent, 0.3),
                        "none",
                        0,
                    )
                label = {
                    "three": THREE[aa],
                    "one": aa if aa != "*" else "Stop",
                    "names": NAMES[aa],
                }[letters]
                start_mark = codon == "AUG"
                weight = "bold" if aa == "*" or start_mark or hit else None
                canvas.text(x + 8, text_y, show(codon), 10, "start", weight=weight)
                canvas.text(
                    x + 40,
                    text_y,
                    label + (" (start)" if start_mark and letters != "names" else ""),
                    9.5 if letters != "names" else 8.5,
                    "start",
                    fill=canvas.accent if aa == "*" or start_mark else INK,
                    weight=weight,
                )
                if j == 3:
                    canvas.text(
                        left + 4 * cell_w + 10, text_y, show(third), 9, fill="#555"
                    )
    canvas.rect(left, top, 4 * cell_w, 4 * cell_h, "none", INK, 1.6)
    finish(doc, opts, line, canvas, CODON_KEYS)


PROTEIN_KEYS = FIGURE_KEYS | {"dna", "mrna", "strand", "letters", "start", "coding"}
COMPLEMENT = {"A": "T", "T": "A", "G": "C", "C": "G"}


def draw_protein(doc, args, body, line):
    opts, rows = start(doc, body, line, PROTEIN_KEYS)
    given = (
        opts.get("dna")
        or opts.get("mrna")
        or args.strip()
        or "".join(ln.text for ln in rows)
    )
    sequence = re.sub(r"[^A-Za-z]", "", given or "").upper()
    if not sequence:
        doc.report.error(
            line.where, "protein needs a DNA or mRNA sequence, like 'dna: TACGGCATG'"
        )
        return
    is_rna = bool(opts.get("mrna")) or "U" in sequence
    if any(b not in ("ACGU" if is_rna else "ACGT") for b in sequence):
        doc.report.error(
            line.where, "a sequence uses only A, C, G and " + ("U" if is_rna else "T")
        )
        return
    strand = choice(doc, opts, "strand", ["template", "coding"], "template", line)
    if is_rna:
        mrna = sequence
        coding = mrna.replace("U", "T")
        template = "".join(COMPLEMENT[b] for b in coding)
    elif strand == "template":
        template = sequence
        coding = "".join(COMPLEMENT[b] for b in template)
        mrna = coding.replace("T", "U")
    else:
        coding = sequence
        template = "".join(COMPLEMENT[b] for b in coding)
        mrna = coding.replace("T", "U")
    begin_at = 0
    if choice(doc, opts, "start", ["first", "aug"], "first", line) == "aug":
        found = mrna.find("AUG")
        if found < 0:
            doc.report.error(line.where, "there is no AUG start codon in the sequence")
            return
        begin_at = found
    letters = choice(doc, opts, "letters", ["three", "one"], "three", line)
    codons = [mrna[i : i + 3] for i in range(begin_at, len(mrna) - 2, 3)]
    chain = []
    for codon in codons:
        aa = amino(codon)
        chain.append(aa)
        if aa == "*":
            break
    per_row = 8
    box = 16.0
    rows_n = math.ceil(len(chain) / per_row)
    block_h = 132.0
    canvas = new_canvas(doc, 124 + per_row * (3 * box + 8), rows_n * block_h + 10)
    names = [
        ("DNA template", "3′", "5′", template),
        ("DNA coding", "5′", "3′", coding),
        ("mRNA", "5′", "3′", mrna),
    ]
    for r in range(rows_n):
        top = 12 + r * block_h
        first = r * per_row
        part = range(first, min(first + per_row, len(chain)))
        for k, (label, head, tail, strand_text) in enumerate(names):
            y = top + k * 22
            canvas.text(78, y, label, 9.5, "end", fill="#555")
            if part:
                canvas.text(96, y, head, 9, "end", fill="#555")
                last_x = 104 + (len(part) - 1) * (3 * box + 8) + 3 * box
                canvas.text(last_x + 5, y, tail, 9, "start", fill="#555")
            for slot, c in enumerate(part):
                x0 = 104 + slot * (3 * box + 8)
                start_i = begin_at + 3 * c
                for b in range(3):
                    base = strand_text[start_i + b]
                    fill = mix(canvas.accent, 0.22) if k == 2 else WHITE
                    canvas.rect(
                        x0 + b * box, y - 8, box, 16, fill, INK if k == 2 else GREY, 0.8
                    )
                    canvas.text(
                        x0 + b * box + box / 2,
                        y,
                        base,
                        10,
                        weight="bold" if k == 2 else None,
                    )
        y = top + 3 * 22 + 6
        for slot, c in enumerate(part):
            x0 = 104 + slot * (3 * box + 8) + 1.5 * box
            canvas.line(x0, top + 2 * 22 + 9, x0, y + 2, GREY, 0.8)
            aa = chain[c]
            text = THREE[aa] if letters == "three" else (aa if aa != "*" else "Stop")
            canvas.circle(
                x0, y + 16, 15, mix(canvas.accent, 0.5) if aa != "*" else WHITE, INK, 1
            )
            canvas.text(x0, y + 16, text, 9 if len(text) > 3 else 10, weight="bold")
            if slot and chain[c - 1] != "*" and aa != "*":
                canvas.line(x0 - 3 * box - 8 + 15, y + 16, x0 - 15, y + 16, INK, 1.4)
        canvas.text(78, y + 16, "Protein", 9.5, "end", fill="#555")
    finish(doc, opts, line, canvas, PROTEIN_KEYS)


CELL_KEYS = FIGURE_KEYS | {"durations", "unit", "phases"}
CELL_DEFAULT = [("G1", 11.0), ("S", 8.0), ("G2", 4.0), ("M", 1.0)]
CELL_NAMES = {
    "G1": "G₁ (growth)",
    "S": "S (DNA replication)",
    "G2": "G₂ (growth)",
    "M": "M (mitosis)",
}


def ring_segment(cx, cy, r1, r2, a1, a2):
    def pt(r, a):
        return cx + r * math.sin(a), cy - r * math.cos(a)

    large = 1 if a2 - a1 > math.pi else 0
    (x1, y1), (x2, y2) = pt(r2, a1), pt(r2, a2)
    (x3, y3), (x4, y4) = pt(r1, a2), pt(r1, a1)
    return (
        f"M{fmt(x1)},{fmt(y1)} A{fmt(r2)},{fmt(r2)} 0 {large} 1 {fmt(x2)},{fmt(y2)} "
        f"L{fmt(x3)},{fmt(y3)} A{fmt(r1)},{fmt(r1)} 0 {large} 0 {fmt(x4)},{fmt(y4)} Z"
    )


def draw_cellcycle(doc, body, line):
    opts, rows = start(doc, body, line, CELL_KEYS)
    phases = []
    text = (
        opts.get("durations") or opts.get("phases") or ", ".join(ln.text for ln in rows)
    )
    for piece in split_items(text or "", ",;"):
        name, _, value = (
            piece.strip().rpartition(" ") if ":" not in piece else piece.partition(":")
        )
        amount = number(value)
        if amount is None or amount <= 0 or not name.strip():
            doc.report.error(line.where, f"cannot read '{piece}' (write 'G1: 11 h')")
            continue
        phases.append((name.strip().rstrip(":"), amount))
    unit = (opts.get("unit") or "h").strip()
    if not phases:
        phases = CELL_DEFAULT
    total = sum(v for _, v in phases)
    canvas = new_canvas(doc, 440, 300)
    cx, cy, r1, r2 = 220.0, 150.0, 70.0, 108.0
    angle = 0.0
    shades = [0.18, 0.32, 0.18, 0.6, 0.32, 0.18]
    for index, (name, value) in enumerate(phases):
        share = value / total * 2 * math.pi
        canvas.path(
            ring_segment(cx, cy, r1, r2, angle, angle + share),
            mix(canvas.accent, shades[index % len(shades)]),
            INK,
            1.2,
        )
        mid = angle + share / 2
        lx, ly = cx + (r2 + 16) * math.sin(mid), cy - (r2 + 16) * math.cos(mid)
        anchor = (
            "start"
            if math.sin(mid) > 0.2
            else "end" if math.sin(mid) < -0.2 else "middle"
        )
        label = (
            CELL_NAMES.get(name.upper(), name)
            if not rows and not opts.get("durations")
            else name
        )
        canvas.text(lx, ly, label, 10.5, anchor, weight="bold")
        canvas.text(lx, ly + 13, f"{shown(value)} {unit}", 9.5, anchor, fill="#555")
        angle += share
    inner = r1 - 14
    canvas.arc(cx, cy, inner, math.radians(70), math.radians(-200), GREY, 1.2)
    tip = math.radians(-200)
    tx, ty = cx + inner * math.cos(tip), cy - inner * math.sin(tip)
    canvas.head(tx, ty, math.sin(tip), math.cos(tip), 7, GREY)
    canvas.text(cx, cy - 6, "cell cycle", 11, weight="bold")
    canvas.text(cx, cy + 10, f"{shown(total)} {unit}", 10, fill="#555")
    finish(doc, opts, line, canvas, CELL_KEYS, cap=78.0)


CYCLE_KEYS = FIGURE_KEYS | {"carbons", "labels"}
KREBS = [
    ("citrate", 6),
    ("isocitrate", 6),
    ("α-ketoglutarate", 5),
    ("succinyl-CoA", 4),
    ("succinate", 4),
    ("fumarate", 4),
    ("malate", 4),
    ("oxaloacetate", 4),
]
KREBS_SIDE = {
    1: [("out", "CO₂"), ("out", "NADH")],
    2: [("out", "CO₂"), ("out", "NADH")],
    3: [("out", "ATP (GTP)")],
    4: [("out", "FADH₂")],
    5: [("in", "H₂O")],
    6: [("out", "NADH")],
}
CALVIN = [("RuBP", 5), ("glycerate 3-phosphate", 3), ("triose phosphate", 3)]
CALVIN_SIDE = {
    0: [("in", "CO₂"), ("note", "rubisco")],
    1: [("in", "ATP"), ("in", "NADPH")],
    2: [("in", "ATP"), ("out", "sugars")],
}


def draw_cycle(doc, opts, line, steps, side, entry, title, keys):
    carbons = opts.flag("carbons", True)
    count = len(steps)
    canvas = new_canvas(doc, 480, 360)
    cx, cy, radius = 240.0, 188.0, 118.0 if count > 4 else 96.0
    spots = []
    for index in range(count):
        a = 2 * math.pi * index / count
        spots.append((cx + radius * math.sin(a), cy - radius * math.cos(a), a))
    for index in range(count):
        x1, y1, a1 = spots[index]
        x2, y2, a2 = spots[(index + 1) % count]
        a2 = a2 if index + 1 < count else 2 * math.pi
        gap = 0.2 if count > 4 else 0.32
        start_a, end_a = a1 + gap, a2 - gap
        sx, sy = cx + radius * math.sin(start_a), cy - radius * math.cos(start_a)
        ex, ey = cx + radius * math.sin(end_a), cy - radius * math.cos(end_a)
        canvas.path(
            f"M{fmt(sx)},{fmt(sy)} A{fmt(radius)},{fmt(radius)} 0 0 1 {fmt(ex)},{fmt(ey)}",
            "none",
            INK,
            1.5,
        )
        canvas.head(ex, ey, math.cos(end_a), math.sin(end_a), 7, INK)
        mid = (start_a + end_a) / 2
        items = side.get(index, [])
        movers = [item for item in items if item[0] != "note"]
        for kind, label in items:
            if kind == "note":
                where = mid
            else:
                k = movers.index((kind, label))
                where = start_a + (end_a - start_a) * (k + 1) / (len(movers) + 1)
            dx, dy = math.sin(where), -math.cos(where)
            px, py = cx + radius * dx, cy + radius * dy
            far = (px + dx * 30, py + dy * 30)
            if kind == "out":
                canvas.path(
                    f"M{fmt(px)},{fmt(py)} Q{fmt(px + dx * 16)},{fmt(py + dy * 16)} {fmt(far[0])},{fmt(far[1])}",
                    "none",
                    canvas.accent,
                    1.2,
                )
                canvas.head(far[0], far[1], dx, dy, 6, canvas.accent)
                colour = canvas.accent
            elif kind == "in":
                canvas.path(
                    f"M{fmt(far[0])},{fmt(far[1])} L{fmt(px + dx * 4)},{fmt(py + dy * 4)}",
                    "none",
                    INK,
                    1.2,
                )
                canvas.head(px + dx * 3, py + dy * 3, -dx, -dy, 6, INK)
                colour = INK
            else:
                colour = "#555"
            anchor = "start" if dx > 0.25 else "end" if dx < -0.25 else "middle"
            tx, ty = far[0] + dx * 6, far[1] + dy * 9
            if kind == "note":
                tx, ty = px - dx * 22, py - dy * 22
                anchor = "middle"
            canvas.text(
                tx,
                ty,
                label,
                9.5,
                anchor,
                fill=colour,
                italic=kind == "note",
                weight="bold" if kind != "note" else None,
                halo=True,
            )
    for (x, y, _), (name, carbon) in zip(spots, steps):
        text = name + (f" ({carbon}C)" if carbons else "")
        w = text_width(text, 10) + 14
        canvas.rect(x - w / 2, y - 11, w, 22, WHITE, INK, 1.1)
        canvas.text(x, y, text, 10, weight="bold")
    if entry:
        x, y, _ = spots[0]
        canvas.arrow(x, 18, x, y - 13, INK, 1.5, 7)
        canvas.text(x + 6, 22, entry, 10, "start", weight="bold")
    canvas.text(cx, cy, title, 12, fill="#555", italic=True)
    finish(doc, opts, line, canvas, keys)


def draw_krebs(doc, body, line):
    opts, _ = start(doc, body, line, CYCLE_KEYS)
    draw_cycle(
        doc,
        opts,
        line,
        KREBS,
        KREBS_SIDE,
        "acetyl-CoA (2C)" if opts.flag("carbons", True) else "acetyl-CoA",
        "Krebs cycle",
        CYCLE_KEYS,
    )


def draw_calvin(doc, body, line):
    opts, _ = start(doc, body, line, CYCLE_KEYS)
    draw_cycle(doc, opts, line, CALVIN, CALVIN_SIDE, "", "Calvin cycle", CYCLE_KEYS)


KEY_KEYS = FIGURE_KEYS | {"style"}
COUPLET = re.compile(
    r"^\s*(\d+)\s*([a-zA-Z])?[.)]?\s+(.+?)\s*(?:->|→|\.{3,}|…)\s*(.+?)\s*$"
)


def draw_dichotomouskey(doc, body, line):
    opts, rows = start(doc, body, line, KEY_KEYS)
    items = []
    for ln in rows:
        match = COUPLET.match(clean(ln.text))
        if not match:
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write '1a Has wings -> 2' or '1b No wings -> Spider')",
            )
            continue
        items.append(
            {
                "n": int(match.group(1)),
                "letter": (match.group(2) or "").lower(),
                "text": match.group(3),
                "to": match.group(4),
                "ln": ln,
            }
        )
    if not items:
        doc.report.error(
            line.where,
            "dichotomouskey needs couplets, like '1a Has wings -> 2' and '1b No wings -> Spider'",
        )
        return
    groups = {}
    for item in items:
        groups.setdefault(item["n"], []).append(item)
    for n, pair in groups.items():
        if len(pair) != 2:
            doc.report.error(
                pair[0]["ln"].where, f"step {n} needs exactly two choices (a and b)"
            )
            return
        for index, item in enumerate(pair):
            item["letter"] = item["letter"] or "ab"[index]
            if item["to"].isdigit() and int(item["to"]) not in groups:
                doc.report.error(item["ln"].where, f"step {item['to']} does not exist")
                return
    style = choice(doc, opts, "style", ["key", "tree"], "key", line)
    if style == "key":
        draw_key_list(doc, opts, line, groups)
    else:
        draw_key_tree(doc, opts, line, groups)


def draw_key_list(doc, opts, line, groups):
    rows = [item for n in sorted(groups) for item in groups[n]]
    canvas = new_canvas(doc, 480, len(rows) * 20 + len(groups) * 6 + 10)
    y = 14.0
    last = None
    for item in rows:
        if last is not None and item["n"] != last:
            y += 6
        last = item["n"]
        canvas.text(10, y, f"{item['n']}{item['letter']}", 10.5, "start", weight="bold")
        canvas.text(40, y, item["text"], 10.5, "start")
        target = f"go to {item['to']}" if item["to"].isdigit() else item["to"]
        end_x = 470 - text_width(target, 10.5)
        dots_from = 40 + text_width(item["text"], 10.5) + 6
        if end_x - dots_from > 8:
            canvas.line(dots_from, y + 3, end_x - 6, y + 3, GREY, 1, "1 3")
        canvas.text(
            470,
            y,
            target,
            10.5,
            "end",
            weight=None if item["to"].isdigit() else "bold",
            italic=not item["to"].isdigit(),
        )
        y += 20
    finish(doc, opts, line, canvas, KEY_KEYS)


def draw_key_tree(doc, opts, line, groups):
    first = min(groups)
    leaves = []

    def walk(n, depth):
        node = {"n": n, "depth": depth, "kids": []}
        for item in groups[n]:
            if item["to"].isdigit():
                child = walk(int(item["to"]), depth + 1)
            else:
                child = {"leaf": item["to"], "depth": depth + 1, "y": len(leaves)}
                leaves.append(child)
            child["edge"] = item["text"]
            node["kids"].append(child)
        node["y"] = sum(k["y"] for k in node["kids"]) / len(node["kids"])
        return node

    try:
        root = walk(first, 0)
    except RecursionError:
        doc.report.error(line.where, "the key loops back on itself")
        return
    depth = max(item["depth"] for item in all_nodes(root))
    pitch = 34.0
    canvas = new_canvas(doc, 480, len(leaves) * pitch + 20)
    step = 330 / max(depth, 1)

    def at(node):
        return 20 + node["depth"] * step, 18 + node["y"] * pitch

    for node in all_nodes(root):
        x, y = at(node)
        for kid in node.get("kids", []):
            kx, ky = at(kid)
            canvas.path(
                f"M{fmt(x)},{fmt(y)} L{fmt(x + 12)},{fmt(ky)} L{fmt(kx)},{fmt(ky)}",
                "none",
                INK,
                1.2,
            )
            canvas.text(x + 16, ky - 6, kid["edge"], 9, "start", fill="#555", halo=True)
        if "leaf" in node:
            canvas.text(
                x + 4, y + 4, node["leaf"], 11, "start", weight="bold", italic=True
            )
        else:
            canvas.circle(x, y, 9, mix(canvas.accent, 0.4), INK, 1)
            canvas.text(x, y, str(node["n"]), 9, weight="bold")
    finish(doc, opts, line, canvas, KEY_KEYS)


def all_nodes(node):
    yield node
    for kid in node.get("kids", []):
        yield from all_nodes(kid)


ENZYME_KEYS = FIGURE_KEYS | {"against", "optimum", "vmax", "km", "inhibitor", "labels"}


def draw_enzyme(doc, body, line):
    opts, _ = start(doc, body, line, ENZYME_KEYS)
    against = choice(
        doc, opts, "against", ["temperature", "ph", "substrate"], "temperature", line
    )
    canvas = new_canvas(doc, 480, 270)
    labels = opts.flag("labels", True)
    if against == "substrate":
        vmax = opts.number("vmax", 1.0) or 1.0
        km = opts.number("km", 1.0) or 1.0
        smax = km * 10
        plane = Plane(canvas, (62, 24, 446, 222), (0, smax), (0, vmax * 1.18))
        left, top, right, bottom = plane.box
        canvas.arrow(left, bottom, left, top - 8, INK, 1.3, 7)
        canvas.arrow(left, bottom, right + 8, bottom, INK, 1.3, 7)
        xs = [smax * i / 300 for i in range(301)]
        curve = lambda s, v, k: v * s / (k + s)
        data = "M" + " L".join(
            f"{fmt(plane.px(s))},{fmt(plane.py(curve(s, vmax, km)))}" for s in xs
        )
        canvas.path(data, "none", canvas.accent, 2.4)
        canvas.line(left, plane.py(vmax), right, plane.py(vmax), GREY, 1, "5 4")
        canvas.text(right, plane.py(vmax) - 8, "V_{max}", 10.5, "end", weight="bold")
        if labels:
            canvas.line(
                left,
                plane.py(vmax / 2),
                plane.px(km),
                plane.py(vmax / 2),
                GREY,
                0.9,
                "3 3",
            )
            canvas.line(
                plane.px(km), plane.py(vmax / 2), plane.px(km), bottom, GREY, 0.9, "3 3"
            )
            canvas.text(
                left + 4, plane.py(vmax / 2) - 8, "½V_{max}", 9.5, "start", halo=True
            )
            canvas.text(plane.px(km), bottom + 12, "K_{m}", 10, weight="bold")
        inhibitor = (opts.get("inhibitor") or "").lower()
        if inhibitor:
            if inhibitor.startswith("non"):
                v2, k2, name = vmax / 2, km, "non-competitive inhibitor"
            elif inhibitor.startswith("comp"):
                v2, k2, name = vmax, km * 3, "competitive inhibitor"
            else:
                doc.report.error(
                    line.where, "inhibitor must be competitive or non-competitive"
                )
                return
            data = "M" + " L".join(
                f"{fmt(plane.px(s))},{fmt(plane.py(curve(s, v2, k2)))}" for s in xs
            )
            canvas.path(data, "none", INK, 1.8, "6 4")
            s_label = smax * 0.72
            canvas.text(
                plane.px(s_label),
                plane.py(curve(s_label, v2, k2)) + 14,
                f"with {name}",
                10,
                fill="#333",
                halo=True,
            )
            canvas.text(
                plane.px(s_label),
                plane.py(curve(s_label, vmax, km)) - 10,
                "no inhibitor",
                10,
                fill=canvas.accent,
                halo=True,
            )
        canvas.text((left + right) / 2, 252, "Substrate concentration", 11, italic=True)
    else:
        if against == "temperature":
            optimum = opts.number("optimum", 37.0)
            span = (0.0, max(70.0, optimum + 30))

            def shape(t):
                return 2 ** ((t - optimum) / 10) / (
                    1 + math.exp((t - optimum - 6.5) / 2.2)
                )

            peak = max(range(-400, 400), key=lambda i: shape(optimum + i / 20))
            shift = peak / 20
            rate = lambda t: shape(t + shift)
            xlabel = "Temperature / °C"
        else:
            optimum = opts.number("optimum", 7.0)
            if not 0 < optimum < 14:
                doc.report.error(line.where, "a pH optimum is between 0 and 14")
                return
            span = (0.0, 14.0)
            rate = lambda p: math.exp(-((p - optimum) ** 2) / (2 * 1.3**2))
            xlabel = "pH"
        xs = [span[0] + (span[1] - span[0]) * i / 400 for i in range(401)]
        ys = [rate(x) for x in xs]
        top_v = max(ys)
        plane = Plane(canvas, (62, 24, 446, 222), span, (0, top_v * 1.2))
        left, top, right, bottom = plane.box
        canvas.arrow(left, bottom, left, top - 8, INK, 1.3, 7)
        canvas.arrow(left, bottom, right + 8, bottom, INK, 1.3, 7)
        ticks = (
            nice_ticks(span[0], span[1], 7)
            if against == "temperature"
            else list(range(0, 15, 2))
        )
        for value in ticks:
            x = plane.px(value)
            canvas.line(x, bottom, x, bottom + 4, INK, 1)
            canvas.text(x, bottom + 13, shown(value), 9.5)
        data = "M" + " L".join(
            f"{fmt(plane.px(x))},{fmt(plane.py(max(y, 0)))}" for x, y in zip(xs, ys)
        )
        canvas.path(data, "none", canvas.accent, 2.4)
        best = xs[ys.index(top_v)]
        canvas.line(
            plane.px(best), plane.py(top_v), plane.px(best), bottom, GREY, 1, "4 3"
        )
        canvas.text(
            plane.px(best),
            plane.py(top_v) - 10,
            (
                f"optimum {shown(optimum)} °C"
                if against == "temperature"
                else f"optimum pH {shown(optimum)}"
            ),
            10.5,
            weight="bold",
        )
        if labels and against == "temperature":
            x_fall = best + 7
            canvas.text(
                plane.px(x_fall) + 8,
                plane.py(rate(x_fall)),
                "enzyme denatures",
                10,
                "start",
                fill="#555",
                italic=True,
                halo=True,
            )
            x_rise = best - 18
            canvas.text(
                plane.px(x_rise) - 6,
                plane.py(rate(x_rise)) - 12,
                "more collisions",
                10,
                "end",
                fill="#555",
                italic=True,
                halo=True,
            )
        canvas.text((left + right) / 2, 252, xlabel, 11, italic=True)
    canvas.text(26, 124, "Rate of reaction", 11, italic=True, angle=-90)
    finish(doc, opts, line, canvas, ENZYME_KEYS)


GROWTH_KEYS = FIGURE_KEYS | {
    "type",
    "k",
    "capacity",
    "r",
    "rate",
    "start",
    "n0",
    "time",
    "labels",
    "unit",
}


def draw_popgrowth(doc, body, line):
    opts, _ = start(doc, body, line, GROWTH_KEYS)
    kind = choice(
        doc,
        opts,
        "type",
        ["logistic", "exponential", "both", "bacteria"],
        "logistic",
        line,
    )
    capacity = number(opts.get("k") or opts.get("capacity") or "1000") or 1000.0
    r = number(opts.get("r") or opts.get("rate") or "0.5") or 0.5
    n0 = number(opts.get("start") or opts.get("n0") or "") or capacity / 100
    if capacity <= 0 or r <= 0 or n0 <= 0 or n0 >= capacity:
        doc.report.error(
            line.where,
            "the carrying capacity, rate and starting size must be above zero, and the start below the capacity",
        )
        return
    span = number(opts.get("time") or "") or (
        2 * math.log((capacity - n0) / n0) / r if kind != "bacteria" else 24
    )
    labels = opts.flag("labels", True)
    unit = (opts.get("unit") or "").strip()
    canvas = new_canvas(doc, 480, 270)
    logistic = lambda t: capacity / (1 + (capacity - n0) / n0 * math.exp(-r * t))
    exponential = lambda t: n0 * math.exp(r * t)
    if kind == "bacteria":
        plane = Plane(canvas, (62, 24, 446, 222), (0, 1), (0, 1.15))
        left, top, right, bottom = plane.box
        canvas.arrow(left, bottom, left, top - 8, INK, 1.3, 7)
        canvas.arrow(left, bottom, right + 8, bottom, INK, 1.3, 7)
        data = f"M{fmt(plane.px(0))},{fmt(plane.py(0.12))} C{fmt(plane.px(0.12))},{fmt(plane.py(0.12))} {fmt(plane.px(0.16))},{fmt(plane.py(0.13))} {fmt(plane.px(0.24))},{fmt(plane.py(0.22))} "
        data += f"L{fmt(plane.px(0.5))},{fmt(plane.py(0.88))} C{fmt(plane.px(0.55))},{fmt(plane.py(0.96))} {fmt(plane.px(0.6))},{fmt(plane.py(0.98))} {fmt(plane.px(0.68))},{fmt(plane.py(0.98))} "
        data += f"L{fmt(plane.px(0.76))},{fmt(plane.py(0.98))} C{fmt(plane.px(0.84))},{fmt(plane.py(0.98))} {fmt(plane.px(0.88))},{fmt(plane.py(0.85))} {fmt(plane.px(1.0))},{fmt(plane.py(0.5))}"
        canvas.path(data, "none", canvas.accent, 2.4)
        for a, b, name in (
            (0, 0.22, "lag"),
            (0.22, 0.52, "log (exponential)"),
            (0.52, 0.8, "stationary"),
            (0.8, 1.0, "death"),
        ):
            if b < 1:
                canvas.line(
                    plane.px(b), top + 10, plane.px(b), bottom, GREY, 0.8, "3 3"
                )
            if labels:
                canvas.text(plane.px((a + b) / 2), top + 4, name, 10, weight="bold")
        canvas.text((left + right) / 2, 252, "Time", 11, italic=True)
        canvas.text(26, 124, "log number of cells", 11, italic=True, angle=-90)
        finish(doc, opts, line, canvas, GROWTH_KEYS)
        return
    xs = [span * i / 300 for i in range(301)]
    top_n = capacity * 1.18
    plane = Plane(canvas, (62, 24, 446, 222), (0, span), (0, top_n))
    plane.axes(
        "", "", False, False, nice_ticks(0, span, 6), nice_ticks(0, top_n, 5), size=9.5
    )
    left, top, right, bottom = plane.box
    clip = plane.clip()
    if kind in {"logistic", "both"}:
        data = "M" + " L".join(
            f"{fmt(plane.px(t))},{fmt(plane.py(logistic(t)))}" for t in xs
        )
        canvas.path(data, "none", canvas.accent, 2.4)
        canvas.line(left, plane.py(capacity), right, plane.py(capacity), GREY, 1, "5 4")
        canvas.text(
            right,
            plane.py(capacity) - 8,
            f"carrying capacity K = {shown(capacity)}",
            10,
            "end",
            weight="bold",
        )
        if labels and kind == "logistic":
            t_mid = math.log((capacity - n0) / n0) / r
            canvas.text(
                plane.px(t_mid * 0.55) - 4,
                plane.py(logistic(t_mid * 0.55)) - 4,
                "exponential growth",
                10,
                "end",
                fill="#555",
                italic=True,
                halo=True,
            )
            canvas.text(
                plane.px(t_mid * 1.2) + 8,
                plane.py(logistic(t_mid * 1.2)) + 6,
                "transitional",
                10,
                "start",
                fill="#555",
                italic=True,
                halo=True,
            )
            canvas.text(
                plane.px(t_mid * 1.75),
                plane.py(capacity) + 16,
                "plateau",
                10,
                fill="#555",
                italic=True,
                halo=True,
            )
    if kind in {"exponential", "both"}:
        data = "M" + " L".join(
            f"{fmt(plane.px(t))},{fmt(plane.py(exponential(t)))}"
            for t in xs
            if exponential(t) < top_n * 1.5
        )
        canvas.path(
            data,
            "none",
            INK if kind == "both" else canvas.accent,
            2.2,
            "6 4" if kind == "both" else None,
            extra=clip,
        )
        if kind == "both":
            t_label = math.log(capacity * 0.9 / n0) / r
            canvas.text(
                plane.px(t_label) - 8,
                plane.py(capacity * 0.9),
                "exponential (J-curve)",
                10,
                "end",
                halo=True,
            )
            t_mid = math.log((capacity - n0) / n0) / r
            canvas.text(
                plane.px(t_mid * 1.5),
                plane.py(logistic(t_mid * 1.5)) + 16,
                "logistic (S-curve)",
                10,
                fill=canvas.accent,
                halo=True,
            )
    canvas.text(
        (left + right) / 2, 252, f"Time / {unit}" if unit else "Time", 11, italic=True
    )
    canvas.text(26, 124, "Population size", 11, italic=True, angle=-90)
    finish(doc, opts, line, canvas, GROWTH_KEYS)


GEL_KEYS = FIGURE_KEYS | {"ladder", "unit", "labels"}
LADDERS = {
    "100": [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1200, 1500],
    "1kb": [250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 8000, 10000],
}


def draw_gel(doc, body, line):
    opts, rows = start(doc, body, line, GEL_KEYS)
    lanes = []
    for ln in rows:
        name, colon, rest = ln.text.partition(":")
        sizes = numbers(rest) if colon else []
        if not colon or not name.strip() or any(s <= 0 for s in sizes):
            doc.report.error(
                ln.where,
                f"cannot read '{ln.text.strip()[:40]}' (write 'Sample A: 500, 1200' in base pairs)",
            )
            continue
        lanes.append((name.strip(), sizes))
    ladder_text = (opts.get("ladder") or "100 bp").lower().replace(" ", "")
    ladder = None
    if ladder_text not in {"no", "none", "off"}:
        key = (
            "1kb"
            if ladder_text.startswith("1kb") or ladder_text.startswith("1000")
            else "100"
        )
        ladder = LADDERS[key]
        lanes.insert(0, ("Ladder", ladder))
    if len(lanes) < 1 or not any(s for _, s in lanes):
        doc.report.error(
            line.where, "gel needs lanes with band sizes, like 'Sample A: 500, 1200'"
        )
        return
    sizes = [s for _, ss in lanes for s in ss]
    big, small = max(sizes) * 1.25, min(sizes) * 0.8
    pitch = max(56.0, max(text_width(n, 9.5) for n, _ in lanes) + 14)
    width = 70 + pitch * len(lanes) + 20
    canvas = new_canvas(doc, max(width, 260), 300)
    gel_x, gel_y, gel_w, gel_h = 60.0, 30.0, pitch * len(lanes) + 20, 250.0
    canvas.rect(gel_x, gel_y, gel_w, gel_h, "#eef0f2", INK, 1.2)
    canvas.text(gel_x - 8, gel_y + 12, "−", 14, "end", weight="bold")
    canvas.text(gel_x - 8, gel_y + gel_h - 8, "+", 14, "end", weight="bold")

    def y_of(size):
        return (
            gel_y
            + 20
            + (math.log10(big) - math.log10(size))
            / (math.log10(big) - math.log10(small))
            * (gel_h - 34)
        )

    unit = (opts.get("unit") or "bp").strip()
    for index, (name, bands) in enumerate(lanes):
        x = gel_x + 10 + pitch * (index + 0.5)
        canvas.rect(x - pitch * 0.32, gel_y + 6, pitch * 0.64, 7, WHITE, INK, 0.9)
        canvas.text(
            x, gel_y - 10, name, 9.5, weight="bold" if index == 0 and ladder else None
        )
        for size in bands:
            y = y_of(size)
            canvas.rect(
                x - pitch * 0.3,
                y - 2.4,
                pitch * 0.6,
                4.8,
                INK if not (ladder and index == 0) else "#555",
                "none",
                0,
                radius=1.5,
            )
            if index == 0 and ladder:
                canvas.text(gel_x - 6, y, f"{shown(size)}", 8.5, "end", fill="#555")
            elif opts.flag("labels", False):
                canvas.text(
                    x + pitch * 0.32, y - 6, shown(size), 8, "start", fill="#555"
                )
    if ladder:
        canvas.text(gel_x - 6, gel_y + gel_h + 12, unit, 8.5, "end", fill="#555")
    finish(doc, opts, line, canvas, GEL_KEYS, cap=70.0)
