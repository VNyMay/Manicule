import csv
import io
import json
import re
from decimal import ROUND_HALF_UP, Context, Decimal

from .util import read_text, suggest

NUMBER = re.compile(r"^[-+−]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?%?$|^[-+−]?\.\d+$")
FLOAT = re.compile(r"^[-+−]?[0-9]+(?:\.[0-9]+)?(?:[eE][-+]?[0-9]{1,15})?$")
MOST_PLACES = 30
WRITTEN_OUT = 28


ZERO = re.compile(r"^[-+−]?0+(?:\.0+)?$")
POWER = re.compile(r"^\$([-+−]?\d+(?:\.\d+)?)\s*\\times\s*10\^(?:\{([-−]?\d+)\}|(\d))\$$")
SPACED = re.compile(r"^\$[-+−]?\d+\.\d+(?:\\,\d+)+\$$")


def is_number(text):
    text = text.strip()
    return bool(NUMBER.match(text) or POWER.match(text) or SPACED.match(text))


def plain_power(text):
    found = POWER.match(text.strip())
    return f"{found[1]}e{found[2] or found[3]}".replace("−", "-") if found else None


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


def parse_pipe(lines):
    rows, aligns, header = [], None, True
    for line in lines:
        if not line.strip():
            continue
        cells = split_row(line)
        marks = [c.replace(" ", "") for c in cells if c]
        # a separator row is made of :--, :-:, --: (a lone "-" cell is data, not a separator)
        if marks and all(re.fullmatch(r":?-+:?", m) for m in marks) and any(":" in m or "--" in m for m in marks):
            aligns = [
                "c" if c.startswith(":") and c.endswith(":") else "r" if c.endswith(":") else "l" if c.startswith(":") else ""
                for c in cells
            ]
            continue
        rows.append(cells)
    return rows, aligns


def read_delimited(text, name):
    sample = text[:4096]
    if name.lower().endswith(".tsv"):
        delimiter = "\t"
    else:
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
        except csv.Error:
            delimiter = ","
    return [row for row in csv.reader(io.StringIO(text), delimiter=delimiter) if any(c.strip() for c in row)]


def read_file(path, sheet=None):
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        try:
            import openpyxl
        except ImportError:
            raise RuntimeError("reading .xlsx needs openpyxl (pip install openpyxl); or save the sheet as .csv")
        book = openpyxl.load_workbook(path, data_only=True, read_only=True)
        sheet_obj = book[sheet] if sheet else book.worksheets[0]
        rows = []
        for row in sheet_obj.iter_rows(values_only=True):
            if any(c is not None and str(c).strip() for c in row):
                rows.append(["" if c is None else (str(int(c)) if isinstance(c, float) and c.is_integer() else str(c)) for c in row])
        return rows
    if suffix == ".json":  # a list of flat records: the keys are the header
        records = json.loads(read_text(path))
        if isinstance(records, dict):
            records = [records]
        keys = list(dict.fromkeys(k for r in records for k in r))
        return [keys] + [["" if r.get(k) is None else str(r.get(k)) for k in keys] for r in records]
    return read_delimited(read_text(path), path.name)


def pick_columns(rows, spec, report, where):
    header = rows[0]
    lookup = {name.strip().lower(): i for i, name in enumerate(header)}
    chosen, names = [], []
    for part in re.split(r"\s*\|\s*" if "|" in spec else r"\s*,\s*", spec.strip()):
        if not part:
            continue
        label = None
        if "=" in part:
            part, label = (s.strip() for s in part.split("=", 1))
        key = part.strip().lower()
        if key in lookup:
            index = lookup[key]
        elif key.isdigit() and 1 <= int(key) <= len(header):
            index = int(key) - 1
        else:
            report.error(where, f"no column '{part}' in the table{suggest(key, lookup)}; columns are: {', '.join(header)}")
            continue
        chosen.append(index)
        names.append(label if label is not None else header[index])
    if not chosen:
        return rows
    return [names] + [[row[i] if i < len(row) else "" for i in chosen] for row in rows[1:]]


def pick_rows(rows, spec, report, where):
    body = rows[1:]
    keep = []
    for part in re.split(r"\s*,\s*", spec.strip()):
        match = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)?|(\d+)", part)
        if not match:
            report.error(where, f"bad rows '{part}' (use e.g. 1-10 or 1-5, 8, 12-)")
            return rows
        if match.group(3):
            keep.append((int(match.group(3)), int(match.group(3))))
        else:
            keep.append((int(match.group(1)), int(match.group(2)) if match.group(2) else len(body)))
    picked = [row for n, row in enumerate(body, 1) if any(a <= n <= b for a, b in keep)]
    return [rows[0]] + picked


def number_in(text):
    cell = plain_power(text) or text.strip()
    if not NUMBER.match(cell):
        return None
    cell = re.sub(r",(?=\d{3}(?:\D|$))", "", cell.rstrip("%")).replace(",", ".").replace("−", "-")
    return float(cell) if cell.count(".") < 2 else None


def sort_rows(rows, spec, report, where):
    parts = spec.split()
    name, descending = parts[0].lower(), len(parts) > 1 and parts[1].lower().startswith("desc")
    header = [h.strip().lower() for h in rows[0]]
    if name not in header:
        report.error(where, f"cannot sort by '{parts[0]}': no such column{suggest(name, header)}")
        return rows
    index = header.index(name)

    def key(row):
        value = number_in(row[index])
        return (1, row[index].lower()) if value is None else (0, value)

    return [rows[0]] + sorted(rows[1:], key=key, reverse=descending)


def decimals_map(spec, header, report, where, label=None):
    if spec is None:
        return {}
    out, most = {}, None
    lookup = {h.strip().lower(): i for i, h in enumerate(header)}
    for part in re.split(r"\s*,\s*", spec.strip()):
        if part.isdecimal():
            most = min(MOST_PLACES, int(part))
            continue
        name, _, digits = part.rpartition("=")
        name, digits = name.strip().lower(), digits.strip()
        place = re.fullmatch(r"#(\d+)", name)
        if name in lookup and digits.isdecimal():
            out[lookup[name]] = min(MOST_PLACES, int(digits))
        elif place and digits.isdecimal() and 1 <= int(place[1]) <= len(header):
            out[int(place[1]) - 1] = min(MOST_PLACES, int(digits))
        else:
            report.error(where, f"bad decimals '{part}' (use 4 or column=4, column=2)")
    return out if most is None else {i: most for i in range(len(header)) if i != label} | out


def number_parts(raw):
    front, _, power = raw.lower().partition("e")
    whole, _, part = front.lstrip("-+").partition(".")
    return front[0] if front[0] in "-+" else "", whole, part, int(power or 0)


def round_front(whole, part, digits):
    step = Context(prec=len(whole) + digits + 2, rounding=ROUND_HALF_UP)
    return format(Decimal(f"{whole}.{part}").quantize(Decimal(1).scaleb(-digits), context=step), "f")


def write_out(whole, part, shift):
    if shift >= 0:
        part = part.ljust(shift, "0")
        return whole + part[:shift], part[shift:]
    whole = whole.rjust(1 - shift, "0")
    return whole[:shift], whole[shift:] + part


def as_power(front, shift):
    return rf"${front}\times 10^{{{shift}}}$"


def sci_cell(raw, sig):
    r"""3.3811209e-65 -> $3.38\times 10^{-65}$ (sig = significant digits to keep; 0 keeps them all)."""
    sign, whole, part, shift = number_parts(raw)
    figures = (whole + part).lstrip("0")
    if not figures:
        return "0"
    if sig or "e" not in raw.lower():
        shift += len(figures) - len(part) - 1
        whole, part = figures[0], figures[1:]
    if sig:
        front = round_front(whole, part, sig - 1)
        if front.startswith("10"):
            front, shift = round_front("1", "", sig - 1), shift + 1
    else:
        front = f"{whole}.{part}".rstrip("0").rstrip(".") if part else whole
    return as_power(sign + front, shift)


def round_power(raw, digits):
    sign, whole, part, shift = number_parts(raw)
    front = round_front(whole, part, digits)
    if not front.strip("0."):
        return sci_cell(raw, digits + 1)
    if len(whole.lstrip("0")) < 2 and front.startswith("10"):
        front, shift = round_front("1", "", digits), shift + 1
    return as_power(sign + front, shift)


def round_cell(raw, digits):
    sign, whole, part, shift = number_parts(raw)
    if (whole + part).strip("0"):
        size = shift + len(whole)
        if shift and (size > WRITTEN_OUT or size < -digits):
            return round_power(raw, digits)
        front = round_front(*write_out(whole, part, shift), digits)
        if front.strip("0."):
            return sign + front
        if shift:
            return round_power(raw, digits)
    return round_front("0", "", digits)


def group_digits(raw, size):
    r"""3.4494897427831780981 -> $3.44948\,97427\,83178\,0981$ (long decimals are easier to read in groups)."""
    whole, dot, frac = raw.partition(".")
    if len(frac) <= 6 or "e" in frac.lower():
        return raw
    return "$" + whole + "." + r"\,".join(frac[i:i + size] for i in range(0, len(frac), size)) + "$"


def format_cell(text, digits, thousands, sci=None, group=0):
    power = plain_power(text)
    raw = typed = power or text.strip().replace("−", "-")
    if not FLOAT.match(raw):
        return text
    if sci is not None:
        return sci_cell(raw, sci)
    if power:
        return text if digits is None else round_power(raw, digits)
    if digits is not None:
        raw = round_cell(raw, digits)
        if raw.startswith("$"):
            return raw
    if thousands:
        raw = re.sub(r"^([-+]?)(\d+)", lambda found: found[1] + re.sub(r"\B(?=(\d{3})+$)", ",", found[2]), raw)
    if group > 0:
        if raw.endswith(".0"):  # full-precision tables show 3, not 3.0
            raw = raw[:-2]
        raw = group_digits(raw, group)
    if text.strip().startswith(("-", "−")):
        return raw.replace("-", "−")
    return text if raw == typed else raw


def group_spans(rows, column, first, last, sizes, covered):
    tops, held = set(), None
    for r in range(first, last):
        if (r, column) in covered:
            if held is not None and held + sizes.get((held, column), (1, 1))[0] <= r:
                held = None
            continue
        height, across = sizes.get((r, column), (1, 1))
        label = rows[r][column].strip()
        if across > 1 or not label:
            held = None
            if label:
                tops.add(r)
        elif held is not None and label == rows[held][column].strip():
            sizes[(held, column)] = (r + height - held, 1)
            sizes.pop((r, column), None)
            covered.add((r, column))
        else:
            held = r
            tops.add(r)
    return tops


def widest_words(rows, classes, sizes):
    counts = []
    for i, cls in enumerate(classes):
        longest = 1
        for r, row in enumerate(rows):
            if sizes.get((r, i), (1, 1))[1] > 1:
                continue
            text = re.sub(r"\]\([^)]*\)|(?:https?://|www\.)\S+|\\[A-Za-z]+|[\\*_`$^{}[\]]", "", row[i])
            longest = max([longest, *map(len, [text] if cls and r else re.split(r"[\s-]+", text))])
        counts.append(longest)
    return sum(counts)


def merge_spans(rows, report, where):
    owner = {}
    for r, row in enumerate(rows):
        for c in range(len(row) - 1, -1, -1):
            if row[c].strip() == ">>" and c + 1 < len(row):
                owner[(r, c)] = owner.get((r, c + 1), (r, c + 1))
    for r, row in enumerate(rows):
        for c in range(len(row)):
            if row[c].strip() == "<<" and c > 0:
                owner[(r, c)] = owner.get((r, c - 1), (r, c - 1))
    for r, row in enumerate(rows):
        for c in range(len(row)):
            if row[c].strip() == "^^" and r > 0:
                owner[(r, c)] = owner.get((r - 1, c), (r - 1, c))
    groups = {}
    for cell, target in owner.items():
        groups.setdefault(target, {target}).add(cell)
    cleaned = [["" if c.strip() in {">>", "<<", "^^"} else c for c in row] for row in rows]
    sizes, covered = {}, set()
    for target, members in groups.items():
        top = min(r for r, _ in members)
        left = min(c for _, c in members)
        bottom = max(r for r, _ in members)
        right = max(c for _, c in members)
        box = {(r, c) for r in range(top, bottom + 1) for c in range(left, right + 1)}
        if box != members:
            report.error(where, "merged cells (>> << ^^) must form a rectangle")
            continue
        cleaned[top][left] = rows[target[0]][target[1]]
        sizes[(top, left)] = (bottom - top + 1, right - left + 1)
        covered |= box - {(top, left)}
    return cleaned, sizes, covered
