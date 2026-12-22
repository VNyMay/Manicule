import math
import re
from fractions import Fraction

from . import FIGURE_KEYS
from ..inline import plain_math
from ..util import Options
from .mathstats_draw import SOFT, html_math, mtext, mwidth, new_canvas, span_of, stacked
from .mathstats_expr import MathError, Formula, constant, exact, frac_text, normal_text, num
from .mathstats_stats import emit_table
from .mathstats_draw import finish
from .svgtools import INK, WHITE, begin, fmt, mix


def options_of(compiler, body, line, keys):
    head, rest = compiler.split_options(body, known=keys)
    opts = Options.parse(head, compiler.report, line.where)
    rows = [ln for ln in rest if ln.text.strip() and not ln.text.strip().startswith(("%%", "//"))]
    return opts, rows


def display(compiler, lines, extra=""):
    source = plain_math("\n".join(lines))
    compiler.emit(f'<div class="eq{extra}">$${source}$$</div>')


def tex_display(compiler, tex, extra=""):
    compiler.emit(f'<div class="eq{extra}">$${tex}$$</div>')


def frac_cell(value):
    value = Fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value.numerator)}/{value.denominator}"


MATRIX_KEYS = {"brackets", "show", "places"}
DEF = re.compile(r"^(?P<name>[A-Z])\s*=\s*(?P<body>.*)$")


def parse_cells(text):
    text = text.strip().strip("[]()").strip()
    rows = [r for r in re.split(r"\s*[;\u061b]\s*", text) if r.strip()]
    out = []
    for row in rows:
        cells = [c for c in (re.split(r"\s*,\s*", row) if "," in row else row.split()) if c]
        out.append(cells)
    return out


def to_exact(cells):
    out = []
    for row in cells:
        values = []
        for c in row:
            value = exact(c)
            if value is None:
                found = constant(c)
                if found is None:
                    return None
                value = Fraction(found).limit_denominator(10**6)
            values.append(value)
        out.append(values)
    return out


def mat_text(rows, brackets):
    inner = ",".join("(" + ",".join(frac_cell(v) if isinstance(v, Fraction) else v for v in row) + ")" for row in rows)
    if brackets == "round":
        return f"({inner})"
    inner = ",".join("[" + ",".join(frac_cell(v) if isinstance(v, Fraction) else v for v in row) + "]" for row in rows)
    return f"[{inner}]"


def mat_mul(a, b):
    if len(a[0]) != len(b):
        raise MathError(f"cannot multiply a {len(a)}×{len(a[0])} matrix by a {len(b)}×{len(b[0])} matrix")
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def det(m):
    size = len(m)
    if any(len(row) != size for row in m):
        raise MathError("only a square matrix has a determinant")
    rows = [list(r) for r in m]
    sign, total = 1, Fraction(1)
    for col in range(size):
        pivot = next((r for r in range(col, size) if rows[r][col] != 0), None)
        if pivot is None:
            return Fraction(0)
        if pivot != col:
            rows[col], rows[pivot] = rows[pivot], rows[col]
            sign = -sign
        total *= rows[col][col]
        for r in range(col + 1, size):
            factor = rows[r][col] / rows[col][col]
            rows[r] = [a - factor * b for a, b in zip(rows[r], rows[col])]
    return sign * total


def inverse(m):
    size = len(m)
    if any(len(row) != size for row in m):
        raise MathError("only a square matrix has an inverse")
    rows = [list(r) + [Fraction(int(i == j)) for j in range(size)] for i, r in enumerate(m)]
    for col in range(size):
        pivot = next((r for r in range(col, size) if rows[r][col] != 0), None)
        if pivot is None:
            raise MathError("this matrix has no inverse (its determinant is 0)")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        lead = rows[col][col]
        rows[col] = [v / lead for v in rows[col]]
        for r in range(size):
            if r != col and rows[r][col] != 0:
                factor = rows[r][col]
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[col])]
    return [row[size:] for row in rows]


MAT_TOKEN = re.compile(r"\s*(det|tr|inv|[A-Z]|\d+(?:\.\d+)?(?:/\d+)?|\^|\(|\)|\+|-|\*|T|-1)")


class MatExpr:
    def __init__(self, text, mats):
        self.tokens = [t for t in MAT_TOKEN.findall(text.replace("−", "-").replace("×", "*")) if t.strip()]
        joined = "".join(self.tokens).replace(" ", "")
        if joined != re.sub(r"\s+", "", text.replace("−", "-").replace("×", "*")):
            raise MathError(f"cannot read '{text.strip()[:30]}'")
        self.at, self.mats = 0, mats

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def take(self):
        self.at += 1
        return self.tokens[self.at - 1]

    def run(self):
        value = self.expr()
        if self.peek() is not None:
            raise MathError(f"unexpected '{self.peek()}'")
        return value

    def expr(self):
        value = self.term()
        while self.peek() in {"+", "-"}:
            op = self.take()
            right = self.term()
            value = combine(value, right, op)
        return value

    def term(self):
        value = self.factor()
        while self.peek() is not None and self.peek() not in {"+", "-", ")"}:
            if self.peek() == "*":
                self.take()
            right = self.factor()
            value = product(value, right)
        return value

    def factor(self):
        token = self.take()
        if token is None:
            raise MathError("the expression ends too early")
        if token == "-":
            return scale(self.factor(), Fraction(-1))
        if token in {"det", "tr", "inv"}:
            inner = self.factor()
            if not isinstance(inner, list):
                raise MathError(f"{token} needs a matrix")
            if token == "det":
                return det(inner)
            if token == "inv":
                return inverse(inner)
            if len(inner) != len(inner[0]):
                raise MathError("only a square matrix has a trace")
            return sum(inner[i][i] for i in range(len(inner)))
        if token == "(":
            value = self.expr()
            if self.take() != ")":
                raise MathError("a bracket is not closed")
        elif re.fullmatch(r"\d+(?:\.\d+)?(?:/\d+)?", token):
            value = exact(token)
        elif re.fullmatch(r"[A-Z]", token) and token != "T":
            if token not in self.mats:
                raise MathError(f"matrix '{token}' is not defined yet")
            value = self.mats[token]
        else:
            raise MathError(f"unexpected '{token}'")
        while self.peek() == "^":
            self.take()
            power = self.take()
            if power == "T":
                value = [list(col) for col in zip(*value)]
            elif power == "-":
                if self.take() != "1":
                    raise MathError("only the power -1 (inverse) can be negative")
                value = inverse(value)
            elif power is not None and power.isdigit():
                count = int(power)
                if not isinstance(value, list):
                    value = value**count
                else:
                    if len(value) != len(value[0]):
                        raise MathError("only a square matrix has powers")
                    result = [[Fraction(int(i == j)) for j in range(len(value))] for i in range(len(value))]
                    for _ in range(count):
                        result = mat_mul(result, value)
                    value = result
            else:
                raise MathError("write a power like A^2, A^-1 or A^T")
        return value


def combine(a, b, op):
    sign = 1 if op == "+" else -1
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b) or len(a[0]) != len(b[0]):
            raise MathError("matrices of different sizes cannot be added")
        return [[x + sign * y for x, y in zip(r, s)] for r, s in zip(a, b)]
    if isinstance(a, list) or isinstance(b, list):
        raise MathError("a number cannot be added to a matrix")
    return a + sign * b


def scale(value, k):
    if isinstance(value, list):
        return [[k * v for v in row] for row in value]
    return k * value


def product(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return mat_mul(a, b)
    if isinstance(a, list):
        return scale(a, b)
    if isinstance(b, list):
        return scale(b, a)
    return a * b


def pretty_expr(text):
    t = text.strip().replace("^-1", "^(-1)").replace("−", "-")
    t = re.sub(r"\bdet\s*\(?\s*([A-Z])\s*\)?", r"det(\1)", t)
    t = re.sub(r"\binv\s*\(?\s*([A-Z])\s*\)?", r"\1^(-1)", t)
    t = re.sub(r"\btr\s*\(?\s*([A-Z])\s*\)?", r'"tr"(\1)', t)
    t = t.replace("*", "")
    return t


def draw_matrix(compiler, body, line):
    opts, rows = options_of(compiler, body, line, MATRIX_KEYS)
    report = compiler.report
    compiler.ensure_section(line)
    brackets = (opts.get("brackets") or "square").lower()
    brackets = "round" if brackets.startswith(("round", "paren")) else "square"
    show_defs = opts.flag("show", True)
    mats, out = {}, []
    pending = None
    for ln in rows:
        text = ln.text.strip()
        match = DEF.match(text)
        if match and (match.group("body").strip() == "" or match.group("body").strip().startswith(("[", "(")) or re.fullmatch(r"[-+\d./\s,;]+", match.group("body").strip())):
            name, cells_text = match.group("name"), match.group("body")
            if not cells_text.strip():
                pending = (name, [], ln)
                continue
            cells = parse_cells(cells_text)
            store(report, ln, name, cells, mats, out, brackets, show_defs)
            pending = None
            continue
        if pending and re.fullmatch(r"[-+\w./\s,]+", text) and not re.search(r"\b(det|inv|tr)\b", text) and not re.fullmatch(r"[A-Z]+(\^\S+)?", text):
            pending[1].append([c for c in (re.split(r"\s*,\s*", text) if "," in text else text.split()) if c])
            if ln is rows[-1] or not next_is_row(rows, ln):
                store(report, pending[2], pending[0], pending[1], mats, out, brackets, show_defs)
                pending = None
            continue
        if pending:
            store(report, pending[2], pending[0], pending[1], mats, out, brackets, show_defs)
            pending = None
        try:
            value = MatExpr(text, {k: v for k, v in mats.items() if v is not None}).run()
        except MathError as error:
            report.error(ln.where, f"{error} (write 'A = [1 2; 3 4]' then 'AB', 'det A', 'A^-1' or 'A^T')")
            continue
        except ZeroDivisionError:
            report.error(ln.where, "this needs a division by zero")
            continue
        left = pretty_expr(text)
        if isinstance(value, list):
            if re.search(r"\^\(-1\)|inv", left) and len(value) == len(value[0]):
                base = None
                try:
                    base = det(inverse(value)) if value else None
                except MathError:
                    base = None
                d = 1 / base if base else None
                if d is not None and d.denominator == 1 and abs(d) > 1 and all((v * d).denominator == 1 for row in value for v in row):
                    out.append(f"{left} = 1/{frac_cell(d)} {mat_text([[v * d for v in row] for row in value], brackets)}")
                    continue
            out.append(f"{left} = {mat_text(value, brackets)}")
        else:
            out.append(f"{left} = {frac_cell(value)}")
    if pending:
        store(report, pending[2], pending[0], pending[1], mats, out, brackets, show_defs)
    if not out:
        report.error(line.where, "matrix needs a matrix such as 'A = [1 2; 3 4]'")
        return
    display(compiler, out)
    opts.finish(MATRIX_KEYS)


def next_is_row(rows, ln):
    index = rows.index(ln)
    if index + 1 >= len(rows):
        return False
    text = rows[index + 1].text.strip()
    return bool(re.fullmatch(r"[-+\w./\s,]+", text)) and not DEF.match(text) and not re.search(r"\b(det|inv|tr)\b", text) and not re.fullmatch(r"[A-Z]+(\^\S+)?", text)


def store(report, ln, name, cells, mats, out, brackets, show):
    if not cells or any(len(r) != len(cells[0]) for r in cells):
        report.error(ln.where, f"every row of {name} needs the same number of entries")
        return
    values = to_exact(cells)
    mats[name] = values
    if show:
        out.append(f"{name} = {mat_text(values if values is not None else cells, brackets)}")


SYS_KEYS = {"solve", "brace"}


def linear_parts(text, names):
    left, _, right = text.partition("=")
    try:
        fn = Formula(f"({left}) - ({right})", tuple(names))
    except MathError:
        return None
    zero = [0.0] * len(names)
    base = fn(*zero)
    if base is None:
        return None
    coeffs = []
    for i in range(len(names)):
        probe = list(zero)
        probe[i] = 1.0
        value = fn(*probe)
        if value is None:
            return None
        coeffs.append(value - base)
    test = [1.7, -2.3, 0.6, 3.1][: len(names)]
    value = fn(*test)
    if value is None or abs(value - (base + sum(c * t for c, t in zip(coeffs, test)))) > 1e-8:
        return None
    to = lambda v: Fraction(v).limit_denominator(1000)
    return [to(c) for c in coeffs], to(-base)


def solve(matrix, vector):
    rows = [list(r) + [v] for r, v in zip(matrix, vector)]
    size = len(matrix[0])
    lead_cols, r = [], 0
    for col in range(size):
        pivot = next((i for i in range(r, len(rows)) if rows[i][col] != 0), None)
        if pivot is None:
            continue
        rows[r], rows[pivot] = rows[pivot], rows[r]
        rows[r] = [v / rows[r][col] for v in rows[r]]
        for i in range(len(rows)):
            if i != r and rows[i][col] != 0:
                f = rows[i][col]
                rows[i] = [a - f * b for a, b in zip(rows[i], rows[r])]
        lead_cols.append(col)
        r += 1
    if any(all(v == 0 for v in row[:-1]) and row[-1] != 0 for row in rows):
        return "none"
    if len(lead_cols) < size:
        return "many"
    return [rows[i][-1] for i in range(size)]


def tex_coef(value, first):
    value = Fraction(value)
    magnitude = abs(value)
    if magnitude == 1:
        text = ""
    elif magnitude.denominator == 1:
        text = str(magnitude.numerator)
    else:
        text = f"\\tfrac{{{magnitude.numerator}}}{{{magnitude.denominator}}}"
    return text


def tex_num(value):
    value = Fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    sign = "-" if value < 0 else ""
    return f"{sign}\\frac{{{abs(value.numerator)}}}{{{value.denominator}}}"


def draw_simultaneous(compiler, body, line):
    opts, rows = options_of(compiler, body, line, SYS_KEYS)
    report = compiler.report
    compiler.ensure_section(line)
    texts = [normal_text(ln.text.strip()) for ln in rows]
    names = []
    for text in texts:
        for word in re.findall(r"[A-Za-z]+", text):
            for letter in word:
                if letter not in names and letter not in "e":
                    names.append(letter)
    names = sorted(names, key=lambda n: ("xyzwabcdpqrst".find(n) if n in "xyzwabcdpqrst" else 99, n))
    if not texts:
        report.error(line.where, "simultaneous needs equations such as '2x + y = 5'")
        return
    if len(names) > 6:
        report.error(line.where, "use at most six unknowns, each a single letter")
        return
    system = []
    for ln, text in zip(rows, texts):
        if text.count("=") != 1:
            report.error(ln.where, f"'{text[:40]}' needs exactly one = sign")
            return
        found = linear_parts(text, names)
        if found is None:
            report.error(ln.where, f"'{text[:40]}' is not a linear equation in {', '.join(names)}")
            return
        system.append(found)
    cols = []
    for coeffs, _ in system:
        cells = []
        first = True
        for value, name in zip(coeffs, names):
            if value == 0:
                cells += ["", ""]
                continue
            sign = ("-" if value < 0 else "") if first else ("-" if value < 0 else "+")
            cells += [sign if not first else "", f"{'-' if first and value < 0 else ''}{tex_coef(value, first)}{name}"]
            first = False
        if first:
            cells[-1] = "0"
        cols.append(cells)
    spec = "r" + "cr" * (len(names) - 1) + "cl"
    lines = []
    for cells, (_, rhs) in zip(cols, system):
        parts = cells[1:]
        lines.append(" & ".join(parts) + f" & = & {tex_num(rhs)}")
    body_tex = " \\\\ ".join(lines)
    array = f"\\begin{{array}}{{{spec}}}{body_tex}\\end{{array}}"
    if opts.flag("brace", True) and len(system) > 1:
        array = f"\\left\\{{{array}\\right."
    tex_display(compiler, array, " ms-sys")
    if opts.flag("solve", True):
        result = solve([c for c, _ in system], [r for _, r in system])
        if result == "none":
            text = "\\text{no solution}"
        elif result == "many":
            text = "\\text{infinitely many solutions}"
        else:
            text = ",\\quad ".join(f"{name} = {tex_num(value)}" for name, value in zip(names, result))
        tex_display(compiler, text, " ms-sol")
    opts.finish(SYS_KEYS)


WORK_KEYS = {"numbers", "reasons"}
RELATIONS = ["<=", ">=", "!=", "~~", "=", "<", ">", "≤", "≥", "≠", "≈", "⇒", "=>", "->"]


def split_relation(text):
    depth = 0
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0:
            for rel in RELATIONS:
                if text.startswith(rel, i):
                    return text[:i].strip(), text[i:].strip()
    return None, text.strip()


def draw_working(compiler, body, line):
    opts, rows = options_of(compiler, body, line, WORK_KEYS)
    report = compiler.report
    compiler.ensure_section(line)
    numbered = opts.flag("numbers", False)
    out = []
    count = 0
    for ln in rows:
        maths, bar, reason = ln.text.partition("|")
        maths = maths.strip()
        if not maths:
            report.error(ln.where, "each step needs some maths before the | and the reason")
            continue
        count += 1
        left, right = split_relation(maths)
        lhs = f"$${plain_math(left)}$$" if left else ""
        rhs = f"$${plain_math(right)}$$"
        why = compiler.inline(reason.strip(), ln) if reason.strip() else ""
        number = f'<td class="ms-wn">({count})</td>' if numbered else ""
        out.append(f'<tr>{number}<td class="ms-wl">{lhs}</td><td class="ms-wr">{rhs}</td><td class="ms-wy">{why}</td></tr>')
    if not out:
        report.error(line.where, "working needs steps such as '2x + 3 = 11 | subtract 3'")
        return
    compiler.emit(f'<div class="ms-work"><table>{"".join(out)}</table></div>')
    opts.finish(WORK_KEYS)


LONG_KEYS = FIGURE_KEYS | {"decimals", "answer", "method", "remainder"}
DIVIDE = re.compile(r"^\s*(?P<a>\d+(?:\.\d+)?)\s*(?:÷|/|:|divided by)\s*(?P<b>\d+)\s*$", re.I)
CELL, ROW = 10.5, 19.0


def digits_text(canvas, x_right_col, y, text, left_col, size=14, fill=INK):
    for k, ch in enumerate(text):
        col = x_right_col - (len(text) - 1 - k)
        mtext(canvas, left_col + col * CELL + CELL / 2, y, ch, size, "middle", fill, plain=True)


def draw_longdivision(compiler, body, line):
    opts, rows = begin(compiler, body, line, LONG_KEYS)
    report = compiler.report
    found = None
    for ln in rows:
        found = DIVIDE.match(normal_text(ln.text).replace("÷", "÷"))
        if not found:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write '7345 ÷ 6')")
            return
    if not found:
        report.error(line.where, "longdivision needs a sum such as '7345 ÷ 6'")
        return
    dividend_text, divisor = found.group("a"), int(found.group("b"))
    if divisor == 0:
        report.error(line.where, "you cannot divide by zero")
        return
    places = int(opts.number("decimals", 0))
    whole, _, fraction = dividend_text.partition(".")
    digits = [int(c) for c in whole + fraction]
    point = len(whole)
    extra = max(0, places - len(fraction))
    if places:
        digits += [0] * extra
    short = (opts.get("method") or "long").lower().startswith("short")
    answer = opts.flag("answer", True)
    steps, quotient, current, started = [], {}, 0, False
    for i, d in enumerate(digits):
        current = current * 10 + d
        q = current // divisor
        if not started and q == 0 and i < point - 1:
            continue
        started = True
        quotient[i] = q
        steps.append((i, current, q, q * divisor, current - q * divisor))
        current -= q * divisor
    remainder = current
    if remainder and places and opts.flag("remainder", False) is False and len(digits) - point < places:
        pass
    cols = len(digits)
    divisor_text = str(divisor)
    left_col = 24 + len(divisor_text) * CELL
    tail = f"r {remainder}" if remainder and (not places) and opts.flag("remainder", True) else ("…" if remainder and places else "")
    width = left_col + (cols + 1) * CELL + (mwidth(tail, 13) + 20 if tail else 10) + 20
    if short:
        height = 20 + ROW * 2 + 24
    else:
        height = 20 + ROW * (2 + 2 * sum(1 for s in steps if s[2] > 0) + 1) + 16
    canvas = new_canvas(compiler, max(width, 300), height)
    shift = (canvas.width - width) / 2 if width < 300 else 0
    left_col += shift
    top = 22
    base = top + ROW
    mtext(canvas, left_col - 12, base, divisor_text, 14, "end", INK, plain=True)
    bracket = f"M{fmt(left_col - 6)},{fmt(base + ROW * 0.42)} Q{fmt(left_col + 2)},{fmt(base)} {fmt(left_col - 6)},{fmt(base - ROW * 0.55)} L{fmt(left_col + cols * CELL + 6)},{fmt(base - ROW * 0.55)}"
    canvas.path(bracket, "none", INK, 1.2)
    for k, d in enumerate(digits):
        mtext(canvas, left_col + k * CELL + CELL / 2, base, str(d), 14, "middle", INK, plain=True)
    if fraction or places:
        canvas.circle(left_col + point * CELL, base + 5, 1.2, INK, INK, 0.4)
        if answer:
            canvas.circle(left_col + point * CELL, top + 5, 1.2, INK, INK, 0.4)
    if answer:
        for i, q in quotient.items():
            mtext(canvas, left_col + i * CELL + CELL / 2, top, str(q), 14, "middle", INK, plain=True)
        if tail:
            mtext(canvas, left_col + cols * CELL + 10, top, tail, 14, "start", INK, plain=True)
    if short:
        if answer:
            for i, current_, q, product, rem in steps:
                if i + 1 < cols and rem:
                    mtext(canvas, left_col + (i + 1) * CELL + 2.2, base - 6.5, str(rem), 9, "end", SOFT, plain=True)
        finish(compiler, opts, line, canvas, LONG_KEYS)
        return
    if answer:
        y = base + ROW
        for index, (i, current_, q, product, rem) in enumerate(steps):
            if q == 0:
                continue
            p_text = str(product)
            digits_text(canvas, i, y, p_text, left_col)
            mtext(canvas, left_col + (i - len(p_text) + 1) * CELL - 4, y, "−", 14, "end", INK, plain=True)
            canvas.line(left_col + (i - len(p_text) + 1) * CELL - 2, y + ROW * 0.45, left_col + (i + 1) * CELL, y + ROW * 0.45, INK, 0.9)
            y += ROW
            later = [s for s in steps[index + 1 :] if s[2] > 0]
            if later:
                nxt = later[0]
                shown = str(nxt[1])
                digits_text(canvas, nxt[0], y, shown, left_col)
            else:
                digits_text(canvas, steps[-1][0], y, str(remainder), left_col)
            y += ROW
    finish(compiler, opts, line, canvas, LONG_KEYS)


COL_KEYS = FIGURE_KEYS | {"carries", "answer"}
OPERATOR = re.compile(r"\s*([+\-×x*])\s*")


def draw_columnmethod(compiler, body, line):
    opts, rows = begin(compiler, body, line, COL_KEYS)
    report = compiler.report
    text = " ".join(normal_text(ln.text) for ln in rows).replace("−", "-").strip()
    if not text:
        report.error(line.where, "columnmethod needs a sum such as '456 + 789'")
        return
    parts = OPERATOR.split(text)
    numbers = parts[0::2]
    ops = set(parts[1::2])
    if any(not re.fullmatch(r"\d+(?:\.\d+)?", n.strip()) for n in numbers) or len(numbers) < 2 or len(ops) != 1:
        report.error(line.where, f"cannot read '{text[:40]}' (write '456 + 789', '1203 - 478' or '47 × 23')")
        return
    op = ops.pop()
    op = "×" if op in {"x", "*", "×"} else op
    answer = opts.flag("answer", True)
    carries_on = opts.flag("carries", True)
    if op == "×":
        if len(numbers) != 2 or "." in "".join(numbers):
            report.error(line.where, "column multiplication needs two whole numbers such as '47 × 23'")
            return
        draw_multiply(compiler, opts, line, int(numbers[0]), int(numbers[1]), answer)
        return
    decimals = max(len(n.partition(".")[2]) for n in numbers)
    scaled = [int(round(float(n) * 10**decimals)) for n in numbers]
    if op == "-" and len(numbers) != 2:
        report.error(line.where, "column subtraction needs two numbers")
        return
    result = sum(scaled) if op == "+" else scaled[0] - scaled[1]
    if result < 0:
        report.error(line.where, "put the larger number first for column subtraction")
        return
    texts = [format_scaled(v, decimals) for v in scaled]
    out_text = format_scaled(result, decimals)
    cols = max(len(t) for t in texts + [out_text]) + 1
    canvas = new_canvas(compiler, 300, 40 + ROW * (len(texts) + 2) + 10)
    right = 150 + cols * CELL / 2
    top = 34

    def put(text_, y, size=14, fill=INK):
        for k, ch in enumerate(reversed(text_)):
            mtext(canvas, right - (k + 0.5) * CELL, y, ch, size, "middle", fill, plain=True)

    for index, t in enumerate(texts):
        put(t, top + index * ROW)
    mtext(canvas, right - (cols + 0.5) * CELL, top + (len(texts) - 1) * ROW, "−" if op == "-" else "+", 14, "middle", INK, plain=True)
    line_y = top + (len(texts) - 1) * ROW + ROW * 0.55
    canvas.line(right - cols * CELL - 4, line_y, right + 2, line_y, INK, 1)
    canvas.line(right - cols * CELL - 4, line_y + ROW * 1.15, right + 2, line_y + ROW * 1.15, INK, 1)
    if answer:
        put(out_text, line_y + ROW * 0.6)
    if carries_on and answer and op == "+":
        digits = [str(v).rjust(cols, "0") for v in scaled]
        carry = 0
        for k in range(cols):
            total = sum(int(d[-1 - k]) for d in digits) + carry
            carry = total // 10
            if carry and k + 1 < len(str(result)):
                x = right - (position_of(out_text, k + 1) + 0.5) * CELL
                mtext(canvas, x, line_y + ROW * 1.15 + 9, str(carry), 8.5, "middle", SOFT, plain=True)
    if carries_on and answer and op == "-":
        top_digits = [int(c) for c in str(scaled[0]).rjust(cols, "0")]
        bottom = [int(c) for c in str(scaled[1]).rjust(cols, "0")]
        final = list(top_digits)
        for k in range(cols - 1, -1, -1):
            if final[k] < bottom[k]:
                j = k - 1
                while j >= 0 and final[j] == 0:
                    j -= 1
                if j < 0:
                    break
                final[j] -= 1
                for m in range(j + 1, k):
                    final[m] += 9
                final[k] += 10
        for k in range(cols):
            if final[k] != top_digits[k] and k >= cols - len(texts[0].replace(".", "")):
                pos = cols - 1 - k
                x = right - (position_of(texts[0], pos) + 0.5) * CELL
                canvas.line(x - 3.6, top + 4.5, x + 3.6, top - 5.5, SOFT, 0.9)
                if final[k] or k > cols - len(texts[0].replace(".", "")):
                    mtext(canvas, x, top - 13, str(final[k]), 8.5, "middle", SOFT, plain=True)
    finish(compiler, opts, line, canvas, COL_KEYS)


def position_of(text, digit_index):
    if "." not in text:
        return digit_index
    decimals = len(text.partition(".")[2])
    return digit_index + (1 if digit_index >= decimals else 0)


def format_scaled(value, decimals):
    if not decimals:
        return str(value)
    text = str(value).rjust(decimals + 1, "0")
    return f"{text[:-decimals]}.{text[-decimals:]}"


def draw_multiply(compiler, opts, line, a, b, answer):
    partials = []
    for k, d in enumerate(reversed(str(b))):
        partials.append(str(a * int(d) * 10**k) if a * int(d) else "0" * (k + 1))
    result = str(a * b)
    rows = [str(a), str(b)]
    cols = max(len(t) for t in rows + partials + [result]) + 1
    lines_n = 2 + (len(partials) + 1 if len(str(b)) > 1 else 1)
    canvas = new_canvas(compiler, 300, 30 + ROW * (lines_n + 1))
    right, top = 150 + cols * CELL / 2, 24

    def put(text_, y, fill=INK):
        for k, ch in enumerate(reversed(text_)):
            mtext(canvas, right - (k + 0.5) * CELL, y, ch, 14, "middle", fill, plain=True)

    put(rows[0], top)
    put(rows[1], top + ROW)
    mtext(canvas, right - (cols + 0.5) * CELL, top + ROW, "×", 14, "middle", INK, plain=True)
    y = top + ROW * 1.55
    canvas.line(right - cols * CELL - 4, y, right + 2, y, INK, 1)
    y += ROW * 0.45
    if len(str(b)) > 1:
        for k, p in enumerate(partials):
            if answer:
                put(p, y + ROW * 0.15)
            y += ROW
        if answer:
            mtext(canvas, right - (cols + 0.5) * CELL, y - ROW + ROW * 0.15, "+", 14, "middle", INK, plain=True)
        canvas.line(right - cols * CELL - 4, y - ROW * 0.35, right + 2, y - ROW * 0.35, INK, 1)
        y += ROW * 0.25
    if answer:
        put(result, y)
    canvas.line(right - cols * CELL - 4, y + ROW * 0.55, right + 2, y + ROW * 0.55, INK, 1)
    finish(compiler, opts, line, canvas, COL_KEYS)


TREE_KEYS = FIGURE_KEYS | {"split", "result"}


def prime_factors(n):
    out, p = [], 2
    while p * p <= n:
        while n % p == 0:
            out.append(p)
            n //= p
        p += 1
    if n > 1:
        out.append(n)
    return out


def split_number(n, balanced):
    if balanced:
        for a in range(int(math.isqrt(n)), 1, -1):
            if n % a == 0:
                return a, n // a
        return None
    p = prime_factors(n)[0]
    return (p, n // p) if p != n else None


def build_tree(n, balanced):
    pair = split_number(n, balanced)
    if pair is None:
        return {"n": n, "kids": []}
    return {"n": n, "kids": [build_tree(pair[0], balanced), build_tree(pair[1], balanced)]}


def tree_layout(node, depth, state):
    node["depth"] = depth
    if not node["kids"]:
        node["x"] = state["next"]
        state["next"] += 1
    else:
        for kid in node["kids"]:
            tree_layout(kid, depth + 1, state)
        node["x"] = (node["kids"][0]["x"] + node["kids"][-1]["x"]) / 2
    state["depth"] = max(state["depth"], depth)


def power_text(factors):
    counts = {}
    for f in factors:
        counts[f] = counts.get(f, 0) + 1
    return " × ".join(f"{p}^{c}" if c > 1 else f"{p}" for p, c in sorted(counts.items()))


def draw_factortree(compiler, body, line):
    opts, rows = begin(compiler, body, line, TREE_KEYS)
    report = compiler.report
    numbers = []
    for ln in rows:
        for token in re.findall(r"\S+", ln.text.replace(",", " ")):
            if not token.isdigit() or not 2 <= int(token) <= 10**9:
                report.error(ln.where, f"'{token}' must be a whole number from 2 up")
                continue
            numbers.append(int(token))
    if not numbers:
        report.error(line.where, "factortree needs a number such as 360")
        return
    balanced = (opts.get("split") or "smallest").lower().startswith("bal")
    trees, widths, depth = [], [], 0
    for n in numbers[:4]:
        tree = build_tree(n, balanced)
        state = {"next": 0, "depth": 0}
        tree_layout(tree, 0, state)
        trees.append(tree)
        widths.append(state["next"])
        depth = max(depth, state["depth"])
    gap_x, gap_y = 40, 44
    total = sum(max(w, 2) * gap_x + 40 for w in widths)
    canvas = new_canvas(compiler, max(total + 20, 240), 40 + depth * gap_y + 60)
    offset = (canvas.width - total) / 2 + 20
    for tree, w in zip(trees, widths):

        def draw(node):
            x = offset + node["x"] * gap_x + gap_x / 2
            y = 26 + node["depth"] * gap_y
            for kid in node["kids"]:
                kx = offset + kid["x"] * gap_x + gap_x / 2
                ky = 26 + kid["depth"] * gap_y
                canvas.line(x, y + 9, kx, ky - 10, INK, 1)
                draw(kid)
            text = str(node["n"])
            if not node["kids"] and node["depth"] > 0:
                canvas.circle(x, y, max(10.5, mwidth(text, 12.5) / 2 + 5), "none", canvas.accent, 1.2)
            mtext(canvas, x, y, text, 12.5, "middle", INK, plain=True)

        draw(tree)
        if opts.flag("result", True):
            factors = prime_factors(tree["n"])
            mtext(canvas, offset + max(w, 2) * gap_x / 2, 26 + depth * gap_y + 34, f"{tree['n']} = {power_text(factors)}", 12, "middle", INK)
        offset += max(w, 2) * gap_x + 40
    finish(compiler, opts, line, canvas, TREE_KEYS)


VALUE_KEYS = {"caption", "id", "source", "x", "step", "places", "exact", "layout", "values"}


def draw_valuetable(compiler, body, line):
    opts, rows = options_of(compiler, body, line, VALUE_KEYS)
    report = compiler.report
    span = span_of(opts.get("x")) or (-3.0, 3.0)
    if opts.get("x") and not span_of(opts.get("x")):
        report.error(line.where, "'x' needs a range such as '-3 to 3'")
    step = constant(opts.get("step") or "1") or 1.0
    if step <= 0 or (span[1] - span[0]) / step > 40:
        report.error(line.where, "'step' must be positive and give at most 40 values")
        step = max((span[1] - span[0]) / 10, 1e-9)
    given = [constant(v) for v in re.split(r"\s*,\s*", opts.get("values") or "") if v.strip()]
    xs = [v for v in given if v is not None] or [span[0] + k * step for k in range(int(round((span[1] - span[0]) / step)) + 1)]
    places = int(opts.number("places", 2))
    exact_on = opts.flag("exact", False)
    fns = []
    for ln in rows:
        match = re.match(r"^(?P<head>(?:y|[a-z]\s*\(\s*x\s*\)))\s*=\s*(?P<expr>.+)$", ln.text.strip(), re.I)
        if not match:
            report.error(ln.where, f"cannot read '{ln.text.strip()[:40]}' (write 'y = x^2 - 1')")
            continue
        try:
            fns.append((ln.text.strip(), Formula(match.group("expr"), ("x",))))
        except MathError as error:
            report.error(ln.where, f"{error} (write 'y = x^2 - 1')")
    if not fns:
        report.error(line.where, "valuetable needs a function such as 'y = x^2 - 1'")
        return

    def shown(value):
        if value is None:
            return "–"
        if exact_on:
            fraction = Fraction(value).limit_denominator(100)
            if abs(float(fraction) - value) < 1e-9:
                return html_math(frac_text(fraction).replace("-", "−"))
        return num(value, places)

    vertical = (opts.get("layout") or "across").lower().startswith(("down", "col", "vert"))
    if vertical:
        head = [html_math("x")] + [html_math(name) for name, _ in fns]
        body_rows = [[num(x, 6)] + [shown(fn(x)) for _, fn in fns] for x in xs]
        emit_table(compiler, opts, line, [head], body_rows, ["r"] * len(head))
    else:
        head = [html_math("x")] + [num(x, 6) for x in xs]
        body_rows = [[html_math(name)] + [shown(fn(x)) for x in xs] for name, fn in fns]
        emit_table(compiler, opts, line, [head], body_rows, [""] + ["c"] * len(xs), small=len(xs) > 11)
    opts.finish(VALUE_KEYS)


FORMULA_KEYS = {"columns"}


def draw_formulas(compiler, body, line):
    opts, rows = options_of(compiler, body, line, FORMULA_KEYS)
    report = compiler.report
    compiler.ensure_section(line)
    items = []
    for ln in rows:
        name, colon, formula = ln.text.partition(":")
        if not colon or not formula.strip():
            name, formula = "", ln.text
        items.append((name.strip(), formula.strip()))
    if not items:
        report.error(line.where, "formulas needs lines such as 'Area of a circle: A = pi r^2'")
        return
    columns = int(opts.number("columns", 1))
    columns = 2 if columns >= 2 else 1
    cells = "".join(
        f'<div class="ms-f"><div class="ms-fn">{compiler.inline(name, line) if name else ""}</div><div class="ms-fm">$${plain_math(formula)}$$</div></div>'
        for name, formula in items
    )
    compiler.emit(f'<div class="ms-formulas{" two" if columns == 2 else ""}">{cells}</div>')
    opts.finish(FORMULA_KEYS)


WALL_KEYS = FIGURE_KEYS | {"labels", "shade"}


def draw_fractionwall(compiler, body, line):
    opts, rows = begin(compiler, body, line, WALL_KEYS)
    report = compiler.report
    bars = []
    for ln in rows:
        text = ln.text.strip()
        match = re.fullmatch(r"(\d+)\s*(?:/\s*(\d+))?(?:\s*:\s*(.*))?", text)
        if not match:
            report.error(ln.where, f"cannot read '{text[:40]}' (write '1/4' for quarters or '3/4' to shade three quarters)")
            continue
        top, bottom = int(match.group(1)), int(match.group(2) or 1)
        if bottom < 1 or bottom > 24 or top > bottom:
            report.error(ln.where, f"'{text}' must be a fraction from 0 to 1 with at most 24 parts")
            continue
        bars.append((top, bottom, match.group(3)))
    if not bars:
        report.error(line.where, "fractionwall needs rows such as '1/2' and '1/3'")
        return
    labels_on = opts.flag("labels", True)
    width, height = 400.0, 34.0
    side = max((mwidth(b[2] or "", 11) for b in bars), default=0)
    left = 20 + (side + 12 if side else 0)
    canvas = new_canvas(compiler, left + width + 40, 20 + height * len(bars) + 10)
    tint = mix(canvas.accent, 0.3)
    for row, (top, bottom, name) in enumerate(bars):
        y = 14 + row * height
        part = width / bottom
        shade_count = top if top > 1 else 0
        for k in range(bottom):
            x = left + k * part
            fill = tint if k < shade_count else WHITE
            canvas.rect(x, y, part, height - 4, fill, INK, 1)
            if labels_on and part >= 16:
                if bottom == 1:
                    mtext(canvas, x + part / 2, y + (height - 4) / 2, "1", 12, "middle", INK, plain=True)
                else:
                    stacked(canvas, x + part / 2, y + (height - 4) / 2, "1", str(bottom), 13 if part > 40 else 11 if part > 24 else 9.5)
        if shade_count:
            stacked(canvas, left + width + 16, y + (height - 4) / 2, str(top), str(bottom), 13, canvas.accent)
        if name:
            mtext(canvas, left - 12, y + (height - 4) / 2, name, 11, "end", INK, plain=True)
    finish(compiler, opts, line, canvas, WALL_KEYS)


GRID_KEYS = FIGURE_KEYS | {"type", "from", "to", "columns", "shade", "blank", "size"}


def primes_upto(n):
    sieve = [True] * (n + 1)
    sieve[0:2] = [False, False][: n + 1]
    for p in range(2, int(n**0.5) + 1):
        if sieve[p]:
            sieve[p * p :: p] = [False] * len(sieve[p * p :: p])
    return {i for i, s in enumerate(sieve) if s}


def shade_test(text, top):
    t = (text or "").lower().strip()
    if not t:
        return lambda v: False
    m = re.fullmatch(r"multiples?\s+of\s+(\d+)", t)
    if m:
        k = int(m.group(1))
        return lambda v: k and v % k == 0
    m = re.fullmatch(r"factors?\s+of\s+(\d+)", t)
    if m:
        k = int(m.group(1))
        return lambda v: v and k % v == 0
    if t in {"primes", "prime", "prime numbers"}:
        found = primes_upto(max(top, 2))
        return lambda v: v in found
    if t in {"squares", "square numbers"}:
        return lambda v: v >= 0 and math.isqrt(v) ** 2 == v
    if t in {"even", "evens"}:
        return lambda v: v % 2 == 0
    if t in {"odd", "odds"}:
        return lambda v: v % 2 == 1
    if t in {"cubes", "cube numbers"}:
        return lambda v: v >= 0 and round(v ** (1 / 3)) ** 3 == v
    values = re.findall(r"-?\d+", t)
    if values and re.fullmatch(r"[\d\s,;-]+", t):
        chosen = {int(v) for v in values}
        return lambda v: v in chosen
    return None


def draw_numbergrid(compiler, body, line):
    opts, rows = begin(compiler, body, line, GRID_KEYS)
    report = compiler.report
    for ln in rows:
        report.error(ln.where, "numbergrid has no rows; use the options")
    kind = (opts.get("type") or "hundred").lower()
    if kind not in {"hundred", "times", "multiplication"}:
        report.error(line.where, "'type' must be hundred or times")
        kind = "hundred"
    blank = opts.flag("blank", False)
    test = shade_test(opts.get("shade"), 10000)
    if test is None:
        report.error(line.where, "cannot read 'shade' (write 'multiples of 3', 'primes', 'squares', 'even' or '2, 3, 5')")
        test = lambda v: False
    tint = mix(compiler.cfg.get("accent", "#1f4e79"), 0.28)
    if kind == "hundred":
        start = int(opts.number("from", 1))
        stop = int(opts.number("to", start + 99))
        columns = int(opts.number("columns", 10))
        if stop < start or stop - start > 399 or not 2 <= columns <= 20:
            report.error(line.where, "use at most 400 numbers and 2 to 20 columns")
            return
        count = stop - start + 1
        rows_n = math.ceil(count / columns)
        size = min(34.0, 400 / columns)
        canvas = new_canvas(compiler, columns * size + 40, rows_n * size + 30)
        left, top = 20, 14
        for k in range(count):
            value = start + k
            x, y = left + (k % columns) * size, top + (k // columns) * size
            canvas.rect(x, y, size, size, tint if test(value) else WHITE, "#8a8a8a", 0.7)
            if not blank:
                mtext(canvas, x + size / 2, y + size / 2, str(value), min(12.5, size * 0.38), "middle", INK, plain=True)
        canvas.rect(left, top, columns * size, rows_n * size, "none", INK, 1.2)
    else:
        n = int(opts.number("size", 10))
        if not 2 <= n <= 20:
            report.error(line.where, "'size' must be from 2 to 20")
            n = 10
        size = min(32.0, 400 / (n + 1))
        canvas = new_canvas(compiler, (n + 1) * size + 40, (n + 1) * size + 30)
        left, top = 20, 14
        canvas.rect(left, top, size, size, WHITE, "#8a8a8a", 0.7)
        mtext(canvas, left + size / 2, top + size / 2, "×", 13, "middle", INK, "bold", plain=True)
        for k in range(1, n + 1):
            for x, y in ((left + k * size, top), (left, top + k * size)):
                canvas.rect(x, y, size, size, mix(INK, 0.08), "#8a8a8a", 0.7)
                mtext(canvas, x + size / 2, y + size / 2, str(k), min(12.5, size * 0.4), "middle", INK, "bold", plain=True)
        for i in range(1, n + 1):
            for j in range(1, n + 1):
                value = i * j
                x, y = left + j * size, top + i * size
                canvas.rect(x, y, size, size, tint if test(value) else WHITE, "#8a8a8a", 0.7)
                if not blank:
                    mtext(canvas, x + size / 2, y + size / 2, str(value), min(12, size * 0.38), "middle", INK, plain=True)
        canvas.rect(left, top, (n + 1) * size, (n + 1) * size, "none", INK, 1.2)
        canvas.line(left + size, top, left + size, top + (n + 1) * size, INK, 1.2)
        canvas.line(left, top + size, left + (n + 1) * size, top + size, INK, 1.2)
    finish(compiler, opts, line, canvas, GRID_KEYS)
