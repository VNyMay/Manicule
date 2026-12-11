import ast
import math
import re
from fractions import Fraction

from .svgtools import clean


def sec(x):
    return 1 / math.cos(x)


def csc(x):
    return 1 / math.sin(x)


def cot(x):
    return math.cos(x) / math.sin(x)


def cbrt(x):
    return math.copysign(abs(x) ** (1 / 3), x)


def sign(x):
    return (x > 0) - (x < 0)


def factorial(x):
    if x < 0 and float(x).is_integer():
        raise ValueError("factorial of a negative integer")
    return math.gamma(x + 1)


def power(base, exponent):
    if base < 0 and not float(exponent).is_integer():
        ratio = Fraction(exponent).limit_denominator(15)
        if abs(float(ratio) - exponent) < 1e-12 and ratio.denominator % 2:
            magnitude = abs(base) ** exponent
            return -magnitude if ratio.numerator % 2 else magnitude
        raise ValueError("no real power")
    return base**exponent


def log(x, base=None):
    if base is None:
        return math.log10(x)
    return math.log(x) / math.log(base)


def nroot(n, x):
    return power(x, 1 / n)


FUNCTIONS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "sec": sec,
    "csc": csc,
    "cosec": csc,
    "cot": cot,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "arcsin": math.asin,
    "arccos": math.acos,
    "arctan": math.atan,
    "sinh": math.sinh,
    "cosh": math.cosh,
    "tanh": math.tanh,
    "sqrt": math.sqrt,
    "cbrt": cbrt,
    "root": nroot,
    "abs": abs,
    "ln": math.log,
    "log": log,
    "exp": math.exp,
    "floor": math.floor,
    "ceil": math.ceil,
    "round": round,
    "sign": sign,
    "sgn": sign,
    "min": min,
    "max": max,
    "fact": factorial,
}
TRIG = {"sin", "cos", "tan", "sec", "csc", "cosec", "cot"}
INVERSE = {"asin", "acos", "atan", "arcsin", "arccos", "arctan"}
CONSTANTS = {"pi": math.pi, "e": math.e}
GREEK = {
    "alpha": "α",
    "beta": "β",
    "gamma": "γ",
    "delta": "δ",
    "theta": "θ",
    "lambda": "λ",
    "mu": "μ",
    "sigma": "σ",
    "phi": "φ",
    "omega": "ω",
    "pi": "π",
    "tau": "τ",
    "rho": "ρ",
}
UNICODE = {
    "π": "pi",
    "θ": "theta",
    "²": "^2",
    "³": "^3",
    "√": "sqrt",
    "×": "*",
    "·": "*",
    "÷": "/",
    "−": "-",
    "–": "-",
    "**": "^",
}
NUMBER = re.compile(r"\d+(?:\.\d*)?|\.\d+")


class MathError(ValueError):
    pass


def normal_text(text):
    text = clean(text)
    for old, new in UNICODE.items():
        text = text.replace(old, new)
    return text


def lex(text, variables, users=()):
    words = sorted(
        set(FUNCTIONS) | set(CONSTANTS) | set(variables) | set(users) | {"theta"},
        key=len,
        reverse=True,
    )
    out, i = [], 0
    text = normal_text(text)
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        found = NUMBER.match(text, i)
        if found:
            out.append(("num", found.group()))
            i = found.end()
            continue
        if ch.isalpha():
            j = i
            while j < len(text) and text[j].isalpha():
                j += 1
            run, k = text[i:j], 0
            while k < len(run):
                word = next((w for w in words if run.startswith(w, k)), None)
                if word is None:
                    letter = run[k]
                    raise MathError(f"'{letter}' is not known here")
                if word in FUNCTIONS:
                    kind = "func"
                elif word in users:
                    kind = "user"
                elif word in CONSTANTS and word not in variables:
                    kind = "const"
                else:
                    kind = "var"
                out.append((kind, word))
                k += len(word)
            i = j
            if out[-1] == ("func", "log") and i < len(text) and text[i] == "_":
                base = NUMBER.match(text, i + 1)
                if not base:
                    raise MathError("write a log base like log_2(x)")
                out[-1] = ("func", f"log_{base.group()}")
                i = base.end()
            continue
        if ch in "+-*/^(),|!":
            out.append(("op", ch))
            i += 1
            continue
        if ch in "[]{}":
            out.append(("op", "(" if ch in "[{" else ")"))
            i += 1
            continue
        raise MathError(f"cannot use '{ch}' in a formula")
    return out


class Parser:
    def __init__(self, tokens):
        self.tokens, self.at, self.bars = tokens, 0, 0

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else (None, None)

    def take(self):
        token = self.peek()
        self.at += 1
        return token

    def expect(self, value):
        kind, got = self.take()
        if got != value:
            raise MathError(f"expected '{value}'" + (f" before '{got}'" if got else " at the end"))

    def parse(self):
        if not self.tokens:
            raise MathError("the formula is empty")
        result = self.expr()
        if self.at < len(self.tokens):
            raise MathError(f"cannot read the formula at '{self.peek()[1]}'")
        return result

    def expr(self):
        result = self.term()
        while self.peek()[1] in {"+", "-"}:
            op = self.take()[1]
            result = f"({result} {op} {self.term()})"
        return result

    def starts_atom(self):
        kind, value = self.peek()
        if kind in {"num", "var", "const", "func", "user"}:
            return True
        if value == "(":
            return True
        return value == "|" and self.bars == 0

    def term(self, stop_at_func=False):
        result = self.unary(stop_at_func)
        while True:
            kind, value = self.peek()
            if value in {"*", "/"}:
                self.take()
                right = self.unary(stop_at_func)
                result = f"({result} {value} {right})"
            elif self.starts_atom() and not (stop_at_func and kind == "func"):
                result = f"({result} * {self.unary(stop_at_func)})"
            else:
                return result

    def unary(self, stop_at_func=False):
        if self.peek()[1] == "-":
            self.take()
            return f"(-{self.unary(stop_at_func)})"
        if self.peek()[1] == "+":
            self.take()
            return self.unary(stop_at_func)
        return self.power(stop_at_func)

    def power(self, stop_at_func=False):
        base = self.postfix()
        if self.peek()[1] == "^":
            self.take()
            exponent = self.unary(stop_at_func)
            return f"_pow({base}, {exponent})"
        return base

    def postfix(self):
        result = self.atom()
        while self.peek()[1] == "!":
            self.take()
            result = f"fact({result})"
        return result

    def args(self):
        self.expect("(")
        items = [self.expr()]
        while self.peek()[1] == ",":
            self.take()
            items.append(self.expr())
        self.expect(")")
        return items

    def atom(self):
        kind, value = self.take()
        if kind == "num":
            return value
        if kind in {"var", "const"}:
            return value
        if kind == "user":
            return f"{value}({', '.join(self.args())})"
        if kind == "func":
            exponent = None
            if self.peek()[1] == "^":
                self.take()
                exponent = self.postfix()
            if self.peek()[1] == "(":
                items = self.args()
            else:
                items = [self.term(stop_at_func=True)]
            if value.startswith("log_"):
                call = f"log({items[0]}, {value[4:]})"
            else:
                call = f"{value}({', '.join(items)})"
            return f"_pow({call}, {exponent})" if exponent else call
        if value == "(":
            inner = self.expr()
            self.expect(")")
            return f"({inner})"
        if value == "|":
            self.bars += 1
            inner = self.expr()
            self.bars -= 1
            self.expect("|")
            return f"abs({inner})"
        if value is None:
            raise MathError("the formula ends too early")
        raise MathError(f"cannot read the formula at '{value}'")


ALLOWED = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.USub,
    ast.UAdd,
)


def degree_wrap(name, fn):
    if name in TRIG:
        return lambda x: fn(math.radians(x))
    if name in INVERSE:
        return lambda x: math.degrees(fn(x))
    return fn


class Formula:
    def __init__(self, text, variables=("x",), users=None, degrees=False):
        self.text = text.strip()
        self.variables = tuple(variables)
        users = users or {}
        try:
            source = Parser(lex(text, self.variables, users)).parse()
            tree = ast.parse(source, mode="eval")
        except MathError:
            raise
        except (SyntaxError, RecursionError):
            raise MathError(f"cannot read the formula '{text.strip()[:40]}'") from None
        known = set(FUNCTIONS) | set(CONSTANTS) | set(self.variables) | set(users) | {"_pow"}
        for node in ast.walk(tree):
            if not isinstance(node, ALLOWED):
                raise MathError(f"cannot read the formula '{text.strip()[:40]}'")
            if isinstance(node, ast.Name) and node.id not in known:
                raise MathError(f"'{node.id}' is not known here")
            if isinstance(node, ast.Constant) and not isinstance(node.value, (int, float)):
                raise MathError("only numbers are allowed")
        space = {"__builtins__": {}, "_pow": power, **CONSTANTS}
        for name, fn in FUNCTIONS.items():
            space[name] = degree_wrap(name, fn) if degrees else fn
        for name, user in users.items():
            space[name] = user.raw
        self.code = compile(tree, "<formula>", "eval")
        self.space = space
        self.uses = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}

    def raw(self, *values):
        return eval(self.code, self.space, dict(zip(self.variables, values)))

    def __call__(self, *values):
        try:
            value = self.raw(*values)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return None
        if isinstance(value, complex) or value is None:
            return None
        value = float(value)
        return value if math.isfinite(value) else None


def constant(text):
    try:
        value = Formula(text, ())()
    except MathError:
        return None
    return value


def exact(text):
    text = normal_text(text).strip()
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?", text.replace(" ", "")):
        top, _, bottom = text.replace(" ", "").partition("/")
        try:
            value = Fraction(top) / Fraction(bottom or 1)
        except ZeroDivisionError:
            return None
        return value
    return None


def bisect(fn, a, b, fa=None, steps=80):
    fa = fn(a) if fa is None else fa
    fb = fn(b)
    if fa is None or fb is None:
        return None
    for _ in range(steps):
        mid = (a + b) / 2
        fm = fn(mid)
        if fm is None:
            return None
        if fm == 0:
            return mid
        if (fm < 0) == (fa < 0):
            a, fa = mid, fm
        else:
            b, fb = mid, fm
    return (a + b) / 2


def slope(fn, x, h=None):
    h = h or 1e-5 * max(1.0, abs(x))
    a, b = fn(x - h), fn(x + h)
    if a is None or b is None:
        a, b = fn(x), fn(x + h)
        if a is None or b is None:
            return None
        return (b - a) / h
    return (b - a) / (2 * h)


def simpson(fn, a, b, count=2000):
    if a == b:
        return 0.0
    count += count % 2
    step = (b - a) / count
    total = 0.0
    for i in range(count + 1):
        value = fn(a + i * step)
        if value is None:
            return None
        weight = 1 if i in (0, count) else (4 if i % 2 else 2)
        total += weight * value
    return total * step / 3


def snap(value, scale=1.0):
    for digits in range(0, 8):
        rounded = round(value, digits)
        if abs(rounded - value) < 1e-9 * max(1.0, scale):
            return rounded
    return value


def sig(value, figures=3):
    if value == 0 or not math.isfinite(value):
        return 0.0 if value == 0 else value
    digits = figures - 1 - math.floor(math.log10(abs(value)))
    return round(value, max(digits, 0)) if digits >= 0 else round(value, digits)


def num(value, places=3, figures=None):
    if value is None:
        return "?"
    value = snap(value)
    if figures:
        value = sig(value, figures)
        if abs(value) >= 10 ** figures:
            places = 0
    text = f"{value:.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in {"-0", ""}:
        text = "0"
    return text.replace("-", "−")


def plain_num(value, places=3):
    return num(value, places).replace("−", "-")


def frac_text(value, limit=1000):
    fraction = value if isinstance(value, Fraction) else Fraction(value).limit_denominator(limit)
    if fraction.denominator == 1:
        return str(fraction.numerator)
    return f"{fraction.numerator}/{fraction.denominator}"


PI_NAMES = {1: "π", 2: "2π", 3: "3π", 4: "4π"}


def pi_label(value, denominator=12, tolerance=1e-9):
    ratio = Fraction(value / math.pi).limit_denominator(denominator)
    if abs(float(ratio) * math.pi - value) > tolerance * max(1.0, abs(value)):
        return num(value)
    if ratio == 0:
        return "0"
    top, bottom = ratio.numerator, ratio.denominator
    sign_text = "−" if top < 0 else ""
    top = abs(top)
    head = "π" if top == 1 else f"{top}π"
    return sign_text + (head if bottom == 1 else f"{head}/{bottom}")
