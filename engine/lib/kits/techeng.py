import math
import re

from ..tables import split_row
from .svgcs import INK, LINE, MUTE, PAPER, SOFT, Bad, arrow, circle, esc, fit, line, path, rect, svg, text, tint
from .techbase import keys

TIMING_KEYS = keys("scale", "ticks")
PINOUT_KEYS = keys("package", "pins", "name")
BOM_KEYS = keys("currency", "heads")
RESISTOR_KEYS = keys("bands")
LOOP_WORDS = {"reference", "input", "controller", "actuator", "plant", "process", "system", "sensor", "feedback", "output", "disturbance", "error", "signal", "loop", "measured"}
LOOP_KEYS = keys(*LOOP_WORDS)

DATA_FILLS = {"=": 0.14, "2": 0.0, "3": 0.26, "4": 0.07, "5": 0.38, "6": 0.2, "7": 0.1, "8": 0.3, "9": 0.05}
WAVE = re.compile(r"^[pPnNlLhH01xXzZ=2-9.|ud]+$")


def wave_runs(wave):
    periods, last, serial = [], None, 0
    for char in wave:
        if char in ".|":
            if last is None:
                last = ("x", serial)
            periods.append((last, char == "|"))
            continue
        kind = {"p": "clkp", "P": "clkp", "n": "clkn", "N": "clkn", "l": "lo", "L": "lo", "0": "lo", "d": "lo", "h": "hi", "H": "hi", "1": "hi", "u": "hi", "x": "x", "X": "x", "z": "z", "Z": "z"}.get(char, "data")
        serial += 1
        last = (kind if kind != "data" else f"data{char}", serial)
        periods.append((last, False))
    return periods


def build_timing(job, args):
    lanes = []
    for ln in job.lines:
        raw = ln.text.strip()
        if raw.startswith("#"):
            lanes.append({"group": raw.lstrip("#").strip()})
            continue
        name, colon, rest = raw.partition(":")
        if not colon:
            raise Bad(f"cannot read '{raw[:40]}' (write a signal name, a colon and its wave, like clk: p.....)", ln.where)
        tokens = rest.split()
        if not tokens or not WAVE.match(tokens[0]):
            raise Bad(f"'{rest.strip()[:30]}' is not a wave (use p n 0 1 x z = . and |)", ln.where)
        labels = [w.strip() for w in re.split(r"\s*,\s*|\s+", " ".join(tokens[1:])) if w.strip()]
        lanes.append({"name": name.strip(), "wave": tokens[0], "labels": labels, "where": ln.where})
    signals = [lane for lane in lanes if "wave" in lane]
    if not signals:
        raise Bad("timing needs signals like clk: p.......", job.where)
    length = max(len(lane["wave"]) for lane in signals)
    if length > 48:
        raise Bad(f"a timing diagram shows up to 48 periods, this has {length}", job.where)
    scale = job.number("scale", default=1.0) or 1.0
    period = max(12.0, min(48.0, 30.0 * scale, 560.0 / length))
    name_room = max(len(lane.get("name", "")) for lane in signals) * 7.6 + 18
    left = 14 + name_room
    lane_high, swing = 36, 20
    ticks = job.flag("ticks")
    top = 26 if ticks else 10
    parts, defs = [], []
    hatch = f"hx{abs(hash(job.where)) % 100000}"
    defs.append(f'<pattern id="{hatch}" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" stroke="{MUTE}" stroke-width="0.9"/></pattern>')
    y = top
    gaps = []
    for lane in lanes:
        if "group" in lane:
            parts.append(text(14, y + 10, lane["group"], 12.5, "start", fill=MUTE, italic=True))
            y += 20
            continue
        hi, lo = y + (lane_high - swing) / 2, y + (lane_high + swing) / 2
        mid = (hi + lo) / 2
        parts.append(text(left - 12, mid, lane["name"], 13.5, "end"))
        periods = wave_runs(lane["wave"])
        runs = []
        for index, (state, gap) in enumerate(periods):
            if gap:
                gaps.append((left + index * period, hi, lo))
            kind = state[0]
            if kind.startswith("clk"):
                runs.append({"kind": kind, "start": index, "end": index + 1})
            elif runs and runs[-1]["kind"] == kind and runs[-1]["id"] == state[1]:
                runs[-1]["end"] = index + 1
            else:
                runs.append({"kind": kind, "start": index, "end": index + 1, "id": state[1]})
        labels = list(lane["labels"])
        slew = min(4.0, period * 0.18)
        prev_end = None
        for at, run in enumerate(runs):
            kind = run["kind"]
            x0, x1 = left + run["start"] * period, left + run["end"] * period
            nxt = runs[at + 1]["kind"] if at + 1 < len(runs) else None
            level = {"hi": hi, "lo": lo, "z": mid}.get(kind)
            if kind.startswith("clk"):
                first, second = (hi, lo) if kind == "clkp" else (lo, hi)
                start_y = prev_end if prev_end is not None else second
                half = x0 + period / 2
                d = f"M{x0:.1f},{start_y:.1f} L{x0 + slew * 0.5:.1f},{first:.1f} L{half:.1f},{first:.1f} L{half + slew * 0.5:.1f},{second:.1f} L{x1:.1f},{second:.1f}"
                parts.append(path(d, width=1.4))
                prev_end = second
                continue
            if level is not None:
                if prev_end is None or abs(prev_end - level) < 0.1:
                    d = f"M{x0:.1f},{level:.1f} L{x1:.1f},{level:.1f}"
                else:
                    d = f"M{x0:.1f},{prev_end:.1f} L{x0 + slew:.1f},{level:.1f} L{x1:.1f},{level:.1f}"
                parts.append(path(d, width=1.4, dash="3 2" if kind == "z" else None))
                prev_end = level
                continue
            enter = prev_end if prev_end is not None else mid
            box_next = nxt is not None and not nxt.startswith("clk") and nxt not in {"hi", "lo", "z"}
            end_y = mid if box_next or nxt is None else {"hi": hi, "lo": lo, "z": mid}.get(nxt, mid)
            ex = x1 if nxt is not None else x1
            pts = [(x0, enter), (x0 + slew, hi), (ex - (slew if nxt is not None else 0), hi), (ex, end_y if nxt is not None else hi)]
            low_pts = [(ex, end_y if nxt is not None else lo), (ex - (slew if nxt is not None else 0), lo), (x0 + slew, lo), (x0, enter)]
            outline = pts + low_pts[1:]
            shape = " ".join(f"{px:.1f},{py:.1f}" for px, py in outline)
            if kind == "x":
                fill = f"url(#{hatch})"
            else:
                fill = tint(job.accent, DATA_FILLS.get(kind[-1], 0.14)) if DATA_FILLS.get(kind[-1], 0.14) else PAPER
            parts.append(f'<polygon points="{shape}" fill="{fill}" stroke="none"/>')
            parts.append(path("M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts), width=1.4))
            parts.append(path("M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in low_pts), width=1.4))
            if kind.startswith("data"):
                label = labels.pop(0) if labels else ""
                if label:
                    room = x1 - x0 - 2 * slew - 2
                    parts.append(text((x0 + x1) / 2, mid + 0.5, label, fit(label, room, 13), fill=INK))
            prev_end = end_y if nxt is not None else mid
        y += lane_high
    if ticks:
        for k in range(length + 1):
            x = left + k * period
            parts.insert(0, line(x, top - 4, x, y, LINE, 0.6, "2 3"))
            if k < length:
                parts.append(text(x + period / 2, top - 12, k, 10.5, fill=MUTE))
    for x, hi, lo in gaps:
        parts.append(f'<path d="M{x - 3:.1f},{lo + 4:.1f} l6,{-(lo - hi) - 8:.1f}" stroke="{PAPER}" stroke-width="5"/>')
        parts.append(line(x - 5, lo + 4, x + 1, hi - 4, INK, 1))
        parts.append(line(x - 1, lo + 4, x + 5, hi - 4, INK, 1))
    width = left + length * period + 14
    job.figure(svg(width, y + 8, [f"<defs>{''.join(defs)}</defs>", *parts]), width)


def pin_name(name):
    low = name.startswith(("!", "~", "/")) and len(name) > 1
    return (name[1:] if low else name), low


def pin_text(x, y, name, anchor, accent):
    shown, low = pin_name(name)
    marked = shown.startswith("*")
    shown = shown.lstrip("*").strip()
    deco = ' text-decoration="overline"' if low else ""
    fill = accent if marked else INK
    weight = ' font-weight="700"' if marked else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="13" text-anchor="{anchor}" dominant-baseline="central" fill="{fill}"{deco}{weight}>{esc(shown)}</text>'


def read_pins(job):
    pins, number = {}, 0
    for ln in job.lines:
        raw = ln.text.strip()
        found = re.match(r"^(\d+)\s*[:|.)]\s*(.*)$", raw)
        if found:
            number = int(found.group(1))
            pins[number] = found.group(2).strip()
        else:
            for item in [x.strip() for x in raw.replace("\u060c", ",").split(",")] if "," in raw else [raw]:
                number += 1
                pins[number] = item
    return pins


def build_pinout(job, args):
    pins = read_pins(job)
    if not pins:
        raise Bad("pinout needs pin names, like 1: VCC", job.where)
    count = int(job.number("pins", default=max(pins)))
    package = (job.get("package") or "dip").strip().lower()
    if package not in {"dip", "header"}:
        raise Bad("package must be dip or header", job.where)
    if count % 2 or count < 4 or count > 64:
        raise Bad("a chip or header needs an even number of pins from 4 to 64", job.where)
    if max(pins) > count:
        raise Bad(f"pin {max(pins)} is more than the {count} pins", job.where)
    half = count // 2
    longest = max([len(pin_name(n)[0]) for n in pins.values()] + [3]) * 7.4 + 14
    pitch = 24
    name = job.get("name") or args.strip()
    parts = []
    if package == "dip":
        body_w = 92
        left = 16 + longest + 18
        top = 18
        body_h = half * pitch + 14
        parts.append(rect(left, top, body_w, body_h, PAPER, INK, 1.5))
        parts.append(path(f"M{left + body_w / 2 - 10:.1f},{top:.1f} A10,10 0 0 0 {left + body_w / 2 + 10:.1f},{top:.1f}", width=1.3))
        parts.append(circle(left + 12, top + 12, 2.6, INK, INK, 1))
        for k in range(half):
            y = top + 7 + k * pitch + pitch / 2
            n_left, n_right = k + 1, count - k
            parts.append(rect(left - 14, y - 4, 14, 8, SOFT, INK, 1.1))
            parts.append(rect(left + body_w, y - 4, 14, 8, SOFT, INK, 1.1))
            parts.append(text(left + 9, y, n_left, 10.5, "start", fill=MUTE))
            parts.append(text(left + body_w - 9, y, n_right, 10.5, "end", fill=MUTE))
            if pins.get(n_left):
                parts.append(pin_text(left - 22, y, pins[n_left], "end", job.accent))
            if pins.get(n_right):
                parts.append(pin_text(left + body_w + 22, y, pins[n_right], "start", job.accent))
        if name:
            cx, cy = left + body_w / 2, top + body_h / 2
            size = fit(name, body_h - 30, 14)
            parts.append(f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="{size:.1f}" text-anchor="middle" dominant-baseline="central" transform="rotate(-90 {cx:.1f} {cy:.1f})" fill="{INK}" font-weight="700">{esc(name)}</text>')
        width = left + body_w + 22 + longest + 12
        height = top + body_h + 14
    else:
        body_w = 56
        left = 16 + longest + 14
        top = 30 if name else 14
        body_h = half * pitch + 10
        parts.append(rect(left, top, body_w, body_h, SOFT, INK, 1.4))
        if name:
            parts.append(text(left + body_w / 2, top - 14, name, 13.5, weight=700))
        for k in range(half):
            y = top + 5 + k * pitch + pitch / 2
            n_left, n_right = 2 * k + 1, 2 * k + 2
            for n, x in ((n_left, left + 16), (n_right, left + body_w - 16)):
                if n == 1:
                    parts.append(rect(x - 6, y - 6, 12, 12, PAPER, INK, 1.2))
                else:
                    parts.append(circle(x, y, 6, PAPER, INK, 1.2))
            parts.append(text(left - 8, y, n_left, 10.5, "end", fill=MUTE))
            parts.append(text(left + body_w + 8, y, n_right, 10.5, "start", fill=MUTE))
            if pins.get(n_left):
                parts.append(pin_text(left - 30, y, pins[n_left], "end", job.accent))
            if pins.get(n_right):
                parts.append(pin_text(left + body_w + 30, y, pins[n_right], "start", job.accent))
        width = left + body_w + 30 + longest + 12
        height = top + body_h + 12
    job.figure(svg(width, height, parts), width)


def money(value):
    return f"{value:,.2f}"


def number_of(cell):
    cleaned = re.sub(r"[^\d.\-]", "", cell.replace(",", ""))
    try:
        return float(cleaned) if cleaned not in {"", "-", "."} else None
    except ValueError:
        return None


def count_refs(refs):
    total = 0
    for part in re.split(r"[,\s]+", refs.strip()):
        found = re.fullmatch(r"([A-Za-z]+)(\d+)\s*[-–]\s*(?:[A-Za-z]+)?(\d+)", part)
        if found:
            total += abs(int(found.group(3)) - int(found.group(2))) + 1
        elif part:
            total += 1
    return total


def build_bom(job, args):
    rows = []
    for ln in job.lines:
        cells = split_row(ln.text) if "|" in ln.text else [c.strip() for c in ln.text.replace("\u060c", ",").split(",")]
        if all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        rows.append(cells)
    if not rows:
        raise Bad("bom needs one part per line, like R1, R2 | Resistor 10 kΩ | 2 | 0.05", job.where)
    first = [c.strip().lower() for c in rows[0]]
    header = None
    if any(word in first for word in ("qty", "quantity", "part", "item", "ref", "reference", "description")):
        header, rows = rows[0], rows[1:]
    size = max([len(r) for r in rows] + [len(header or [])])
    defaults = {2: ["Part", "Qty"], 3: ["Part", "Qty", "Unit cost"], 4: ["Ref", "Part", "Qty", "Unit cost"], 5: ["Ref", "Part", "Part number", "Qty", "Unit cost"], 6: ["Ref", "Part", "Part number", "Supplier", "Qty", "Unit cost"]}
    given = [h.strip() for h in re.split(r"\s*,\s*", job.get("heads") or "") if h.strip()]
    heads = given or header or defaults.get(size)
    if not heads or len(heads) != size:
        raise Bad(f"a row has {size} cells; write a header row like Ref | Part | Qty | Unit cost", job.where)
    low = [h.strip().lower() for h in heads]
    qty = next((i for i, h in enumerate(low) if h in {"qty", "quantity", "count", "number"}), None)
    cost = next((i for i, h in enumerate(low) if "cost" in h or "price" in h), None)
    ref = next((i for i, h in enumerate(low) if h in {"ref", "refs", "reference", "references", "designator"}), None)
    currency = job.get("currency") or ""
    body, total_cost, total_qty = [], 0.0, 0
    for cells in rows:
        cells = cells + [""] * (size - len(cells))
        if qty is not None and not cells[qty].strip() and ref is not None and cells[ref].strip():
            cells[qty] = str(count_refs(cells[ref]))
        out = []
        for index, cell in enumerate(cells):
            if index == qty:
                out.append((esc(cell), "r"))
            elif index == cost:
                value = number_of(cell)
                out.append((f"{esc(currency)}{money(value)}" if value is not None else esc(cell), "r"))
            elif index == ref:
                out.append((esc(cell), "tid"))
            else:
                out.append(job.inline(cell))
        if qty is not None and cost is not None:
            amount, each = number_of(cells[qty]), number_of(cells[cost])
            line_total = amount * each if amount is not None and each is not None else None
            if line_total is not None:
                total_cost += line_total
            out.append((f"{esc(currency)}{money(line_total)}" if line_total is not None else "", "r"))
        if qty is not None and number_of(cells[qty]) is not None:
            total_qty += number_of(cells[qty])
        body.append(out)
    heads_html = [job.inline(h) for h in heads]
    aligns = ["r" if i in (qty, cost) else "" for i in range(size)]
    foot = None
    if qty is not None and cost is not None:
        heads_html.append("Cost")
        aligns.append("r")
        foot = ["<b>Total</b>"] + [""] * (size)
        foot[qty] = (f"{total_qty:g}", "r")
        foot[-1] = (f"<b>{esc(currency)}{money(total_cost)}</b>", "r")
    job.table(heads_html, body, aligns=aligns, cls="tbom", foot=foot, wide=True)


COLOURS = [
    ("black", "#1b1b1b"), ("brown", "#7a4a1d"), ("red", "#c62828"), ("orange", "#ef6c00"), ("yellow", "#f2cf1d"),
    ("green", "#2e7d32"), ("blue", "#1f5fbf"), ("violet", "#7b1fa2"), ("grey", "#8a8a8a"), ("white", "#ffffff"),
]
MULTIPLIER_EXTRA = {"gold": (-1, "#c9a227"), "silver": (-2, "#b8b8b8")}
TOLERANCE = {"brown": 1, "red": 2, "green": 0.5, "blue": 0.25, "violet": 0.1, "grey": 0.05, "gold": 5, "silver": 10}
NAMES = {name: i for i, (name, _) in enumerate(COLOURS)}
HEX = dict(COLOURS) | {k: v[1] for k, v in MULTIPLIER_EXTRA.items()}
ALIASES = {"gray": "grey", "purple": "violet"}


def ohms(text_):
    raw = text_.strip().replace("Ω", "").replace("ohms", "").replace("ohm", "").replace(" ", "")
    found = re.fullmatch(r"(\d*)([RKMG])(\d*)", raw, re.I)
    if found and (found.group(1) or found.group(3)):
        number = float(f"{found.group(1) or 0}.{found.group(3) or 0}")
        return number * {"r": 1, "k": 1e3, "m": 1e6, "g": 1e9}[found.group(2).lower()]
    found = re.fullmatch(r"(\d+(?:\.\d+)?)([kKmMgGrR]?)", raw)
    if not found:
        return None
    return float(found.group(1)) * {"": 1, "r": 1, "k": 1e3, "m": 1e6, "g": 1e9}[found.group(2).lower()]


def pretty_ohms(value):
    for unit, size in (("GΩ", 1e9), ("MΩ", 1e6), ("kΩ", 1e3)):
        if value >= size:
            return f"{value / size:g} {unit}"
    return f"{value:g} Ω"


def resistor_bands(raw, wanted, where):
    words_ = [ALIASES.get(w, w) for w in raw.lower().replace(",", " ").split()]
    if len(words_) >= 3 and all(w in HEX or w == "none" for w in words_):
        digits_count = 3 if len(words_) >= 5 else 2
        digits = words_[:digits_count]
        if any(d not in NAMES for d in digits):
            raise Bad(f"the first {digits_count} bands must be digit colours", where)
        multiplier = words_[digits_count]
        power = NAMES[multiplier] if multiplier in NAMES else MULTIPLIER_EXTRA[multiplier][0] if multiplier in MULTIPLIER_EXTRA else None
        if power is None:
            raise Bad(f"'{multiplier}' cannot be a multiplier band", where)
        tolerance_word = words_[digits_count + 1] if len(words_) > digits_count + 1 else "none"
        value = int("".join(str(NAMES[d]) for d in digits)) * 10**power
        tolerance = TOLERANCE.get(tolerance_word, 20)
        return digits + [multiplier] + ([tolerance_word] if tolerance_word != "none" else []), value, tolerance, digits_count
    found = re.match(r"^(.*?)(?:\s*(?:±|\+/-)?\s*(\d+(?:\.\d+)?)\s*%)?\s*$", raw.strip())
    value = ohms(found.group(1)) if found else None
    if value is None or value <= 0:
        raise Bad(f"cannot read '{raw.strip()}' (write a value like 4.7k 5%, or band colours like yellow violet red gold)", where)
    tolerance = float(found.group(2)) if found.group(2) else 5.0
    digits_count = wanted or (3 if tolerance < 2 else 2)
    exponent = math.floor(math.log10(value)) - (digits_count - 1)
    significand = value / 10**exponent
    if abs(significand - round(significand)) > 1e-6:
        if wanted:
            raise Bad(f"{pretty_ohms(value)} needs more digits than {digits_count + 2} bands can show", where)
        digits_count = 3
        exponent = math.floor(math.log10(value)) - 2
        significand = value / 10**exponent
        if abs(significand - round(significand)) > 1e-6:
            raise Bad(f"{pretty_ohms(value)} cannot be shown with colour bands", where)
    if exponent < -2 or exponent > 9:
        raise Bad(f"{pretty_ohms(value)} is outside what colour bands can show", where)
    digits = [COLOURS[int(d)][0] for d in str(int(round(significand))).rjust(digits_count, "0")]
    multiplier = COLOURS[exponent][0] if exponent >= 0 else ("gold" if exponent == -1 else "silver")
    tolerance_word = next((k for k, v in TOLERANCE.items() if v == tolerance), None)
    if tolerance_word is None and tolerance != 20:
        raise Bad(f"±{tolerance:g}% has no tolerance colour (use 1, 2, 5, 10 or 20)", where)
    return digits + [multiplier] + ([tolerance_word] if tolerance_word else []), value, tolerance, digits_count


FACTORS = {-2: "0.01", -1: "0.1", 0: "1", 1: "10", 2: "100", 3: "1k", 4: "10k", 5: "100k", 6: "1M", 7: "10M", 8: "100M", 9: "1G"}


def build_resistor(job, args):
    wanted = job.get("bands")
    wanted = {"4": 2, "5": 3, "": None, None: None}.get(wanted.strip() if wanted else None)
    items = [resistor_bands(ln.text, wanted, ln.where) for ln in job.lines]
    if not items:
        raise Bad("resistor needs a value like 4.7k 5%", job.where)
    if len(items) > 6:
        raise Bad("resistor shows up to 6 resistors", job.where)
    parts, y = [], 16
    width = 430
    for bands, value, tolerance, digits_count in items:
        cy = y + 34
        bx, bw, bh = 125, 180, 40
        parts.append(text(width / 2, y + 2, f"{pretty_ohms(value)} \u00b1{tolerance:g}%", 15, weight=700))
        parts.append(line(40, cy, bx, cy, "#7a7a74", 2.4))
        parts.append(line(bx + bw, cy, width - 40, cy, "#7a7a74", 2.4))
        parts.append(rect(bx, cy - bh / 2, bw, bh, "#e8dcc0", INK, 1.3, 14))
        spots = [bx + 34 + k * 24 for k in range(digits_count + 1)] + [bx + bw - 30]
        for k, colour in enumerate(bands):
            if k < digits_count:
                meaning = str(NAMES[colour])
            elif k == digits_count:
                power = NAMES[colour] if colour in NAMES else MULTIPLIER_EXTRA[colour][0]
                meaning = "\u00d7" + FACTORS[power]
            else:
                meaning = f"\u00b1{TOLERANCE[colour]:g}%"
            x = spots[k]
            light = colour in {"white", "yellow"}
            parts.append(rect(x - 6, cy - bh / 2, 12, bh, HEX[colour], INK if light else "none", 0.8 if light else 0))
            label_x = bx + bw / 2 + (k - (len(bands) - 1) / 2) * 62
            ly = cy + bh / 2 + 30
            parts.append(path(f"M{x:.1f},{cy + bh / 2 + 2:.1f} V{cy + bh / 2 + 8:.1f} L{label_x:.1f},{ly - 10:.1f}", stroke=MUTE, width=0.7))
            parts.append(text(label_x, ly, colour, 11.5, fill=INK))
            parts.append(text(label_x, ly + 14, meaning, 11.5, fill=MUTE))
        y += 140
    job.figure(svg(width, y - 10, parts), width)


def loop_options(job):
    values = {}
    for ln in job.lines:
        key, colon, value = ln.text.partition(":")
        if not colon or key.strip().lower() not in LOOP_WORDS:
            raise Bad(f"cannot read '{ln.text.strip()[:40]}' (write lines like controller: PID)", ln.where)
        values[key.strip().lower()] = value.strip()
    for key in LOOP_WORDS:
        if job.get(key) is not None:
            values[key] = job.get(key)
    return values


def block(parts, x, y, label, accent=False):
    w = max(86, len(label) * 7.6 + 26)
    parts.append(rect(x, y - 21, w, 42, PAPER, INK, 1.4))
    parts.append(text(x + w / 2, y, label, fit(label, w - 10, 14)))
    return w


def build_controlloop(job, args):
    v = loop_options(job)
    if not any(v.get(k) for k in ("controller", "plant", "process", "system", "actuator", "sensor")):
        raise Bad("controlloop needs at least a controller or a plant, like controller: PID", job.where)
    controller = v.get("controller") or "Controller"
    plant = v.get("plant") or v.get("process") or v.get("system") or "Plant"
    actuator = v.get("actuator")
    sensor = v.get("sensor") or v.get("feedback")
    reference = v.get("reference") or v.get("input") or "r"
    output = v.get("output") or "y"
    error = v.get("error") or "e"
    signal = v.get("signal") or "u"
    disturbance = v.get("disturbance")
    closed = (v.get("loop") or "closed").strip().lower() != "open"
    parts = []
    y = 46 if disturbance else 30
    ref_w = len(reference) * 7.2 + 8
    x = 10 + ref_w
    parts.append(text(10, y, reference, 13.5, "start", italic=len(reference) <= 2))
    if closed:
        parts.append(arrow(x + 4, y, x + 42, y, INK, 1.3, 8))
        sx = x + 54
        parts.append(circle(sx, y, 12, PAPER, INK, 1.3))
        parts.append(line(sx - 8.5, y - 8.5, sx + 8.5, y + 8.5, INK, 1))
        parts.append(line(sx - 8.5, y + 8.5, sx + 8.5, y - 8.5, INK, 1))
        parts.append(text(sx - 20, y - 12, "+", 13))
        parts.append(text(sx - 12, y + 24, "−", 15))
        x = sx + 12
        parts.append(arrow(x, y, x + 46, y, INK, 1.3, 8))
        parts.append(text(x + 22, y - 10, error, 13, italic=True))
        x += 46
    else:
        parts.append(arrow(x + 4, y, x + 46, y, INK, 1.3, 8))
        x += 46
        sx = None
    w = block(parts, x, y, controller)
    x += w
    parts.append(arrow(x, y, x + 46, y, INK, 1.3, 8))
    parts.append(text(x + 22, y - 10, signal, 13, italic=True))
    x += 46
    if actuator:
        w = block(parts, x, y, actuator)
        x += w
        parts.append(arrow(x, y, x + 40, y, INK, 1.3, 8))
        x += 40
    if disturbance:
        dx = x + 12
        parts.append(circle(dx, y, 12, PAPER, INK, 1.3))
        parts.append(line(dx - 8.5, y - 8.5, dx + 8.5, y + 8.5, INK, 1))
        parts.append(line(dx - 8.5, y + 8.5, dx + 8.5, y - 8.5, INK, 1))
        parts.append(arrow(dx, y - 40, dx, y - 13, INK, 1.3, 8))
        parts.append(text(dx + 8, y - 36, disturbance, 13, "start", italic=len(disturbance) <= 2))
        parts.append(text(dx - 18, y - 12, "+", 13))
        parts.append(text(dx + 17, y + 20, "+", 13))
        x = dx + 12
        parts.append(arrow(x, y, x + 34, y, INK, 1.3, 8))
        x += 34
    w = block(parts, x, y, plant)
    x += w
    tap = x + 30
    parts.append(arrow(x, y, tap + 46, y, INK, 1.3, 8))
    parts.append(text(tap + 52, y, output, 13.5, "start", italic=len(output) <= 2))
    width = tap + 60 + len(output) * 7.4
    height = y + 30
    if closed:
        parts.append(circle(tap, y, 2.6, INK, INK, 1))
        fy = y + 72
        if sensor:
            sw = max(86, len(sensor) * 7.6 + 26)
            mid = (sx + tap) / 2
            parts.append(path(f"M{tap:.1f},{y:.1f} V{fy:.1f} H{mid + sw / 2 + 8:.1f}", width=1.3))
            parts.append(arrow(mid + sw / 2 + 9, fy, mid + sw / 2 + 1, fy, INK, 1.3, 8))
            block(parts, mid - sw / 2, fy, sensor)
            parts.append(path(f"M{mid - sw / 2:.1f},{fy:.1f} H{sx:.1f} V{y + 20:.1f}", width=1.3))
            measured = v.get("measured")
            if measured:
                parts.append(text(mid - sw / 2 - 30, fy - 10, measured, 13, italic=len(measured) <= 3))
        else:
            parts.append(path(f"M{tap:.1f},{y:.1f} V{fy:.1f} H{sx:.1f} V{y + 20:.1f}", width=1.3))
        parts.append(arrow(sx, y + 22, sx, y + 13, INK, 1.3, 8))
        height = fy + 30
    job.figure(svg(width, height, parts), width)
