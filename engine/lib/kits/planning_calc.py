import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MINUS = "-\u2212\u2013"
NBSP = "\u00a0"
THIN = "\u202f"

LOCALES = {
    "en": {"group": ",", "point": ".", "after": False, "space": "", "dates": "en"},
    "en-us": {"group": ",", "point": ".", "after": False, "space": "", "dates": "us"},
    "en-in": {
        "group": ",",
        "point": ".",
        "after": False,
        "space": "",
        "dates": "en",
        "india": True,
    },
    "de": {"group": ".", "point": ",", "after": True, "space": NBSP, "dates": "dot"},
    "de-ch": {
        "group": "\u2019",
        "point": ".",
        "after": False,
        "space": NBSP,
        "dates": "dot",
    },
    "fr": {"group": THIN, "point": ",", "after": True, "space": NBSP, "dates": "slash"},
    "fr-ch": {
        "group": THIN,
        "point": ",",
        "after": True,
        "space": NBSP,
        "dates": "dot",
    },
    "es": {
        "group": ".",
        "point": ",",
        "after": True,
        "space": NBSP,
        "dates": "slash",
        "least": 5,
    },
    "it": {"group": ".", "point": ",", "after": True, "space": NBSP, "dates": "slash"},
    "ar": {"group": ",", "point": ".", "after": False, "space": "", "dates": "ar"},
    "nl": {"group": ".", "point": ",", "after": False, "space": NBSP, "dates": "dash"},
    "pt": {
        "group": NBSP,
        "point": ",",
        "after": True,
        "space": NBSP,
        "dates": "slash",
        "least": 5,
    },
    "pt-br": {
        "group": ".",
        "point": ",",
        "after": False,
        "space": NBSP,
        "dates": "slash",
    },
    "sv": {"group": NBSP, "point": ",", "after": True, "space": NBSP, "dates": "iso"},
    "da": {"group": ".", "point": ",", "after": True, "space": NBSP, "dates": "dot"},
    "nb": {"group": NBSP, "point": ",", "after": True, "space": NBSP, "dates": "dot"},
    "pl": {
        "group": NBSP,
        "point": ",",
        "after": True,
        "space": NBSP,
        "dates": "dot",
        "least": 5,
    },
    "tr": {"group": ".", "point": ",", "after": False, "space": "", "dates": "dot"},
    "ru": {"group": NBSP, "point": ",", "after": True, "space": NBSP, "dates": "dot"},
    "ja": {"group": ",", "point": ".", "after": False, "space": "", "dates": "iso"},
    "zh": {"group": ",", "point": ".", "after": False, "space": "", "dates": "iso"},
    "ko": {"group": ",", "point": ".", "after": False, "space": "", "dates": "iso"},
}
REGIONS = {"us": "en-us", "in": "en-in", "ch": "de-ch", "br": "pt-br"}

CURRENCIES = {
    "USD": "$",
    "EUR": "\u20ac",
    "GBP": "\u00a3",
    "JPY": "\u00a5",
    "CNY": "CN\u00a5",
    "INR": "\u20b9",
    "KRW": "\u20a9",
    "AUD": "A$",
    "CAD": "CA$",
    "NZD": "NZ$",
    "HKD": "HK$",
    "SGD": "S$",
    "MXN": "MX$",
    "BRL": "R$",
    "CHF": "CHF",
    "SEK": "kr",
    "NOK": "kr",
    "DKK": "kr",
    "PLN": "z\u0142",
    "TRY": "\u20ba",
    "RUB": "\u20bd",
    "ZAR": "R",
    "NGN": "\u20a6",
    "ILS": "\u20aa",
    "PHP": "\u20b1",
    "THB": "\u0e3f",
    "VND": "\u20ab",
    "UAH": "\u20b4",
}
WORD_CURRENCIES = {"CHF", "SEK", "NOK", "DKK", "PLN"}
DIGITS = {
    "JPY": 0,
    "KRW": 0,
    "VND": 0,
    "ISK": 0,
    "CLP": 0,
    "BHD": 3,
    "KWD": 3,
    "OMR": 3,
    "JOD": 3,
    "TND": 3,
}
SYMBOLS = {
    "$": "USD",
    "\u20ac": "EUR",
    "\u00a3": "GBP",
    "\u00a5": "JPY",
    "\u20b9": "INR",
}

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTH_INDEX = {name.lower(): k + 1 for k, name in enumerate(MONTHS)} | {
    name[:3].lower(): k + 1 for k, name in enumerate(MONTHS)
}
MONTH_INDEX["sept"] = 9
DAY_INDEX = {name.lower(): k for k, name in enumerate(DAYS)} | {
    name[:3].lower(): k for k, name in enumerate(DAYS)
}
DAY_INDEX |= {"tues": 1, "thur": 3, "thurs": 3}

TOKEN = re.compile(
    r"\s*(?:(\d{1,3}(?:[ '\u2019\u00a0\u202f]\d{3})+(?:[.,]\d+)?|\d[\d.,]*\d|\d)"
    r"\s*([kKmM%](?![A-Za-z]))?|([-+*/()x\u00d7]))"
)
CLEAN = re.compile(
    r"[$\u20ac\u00a3\u00a5\u20b9\u20a9\u20ba\u20bd\u20a6\u20aa\u20b1\u0e3f\u20ab\u20b4]|\b[A-Z]{3}\b"
)


class CalcError(ValueError):
    pass


def locale_of(value, language="en"):
    key = (value or language or "en").strip().lower().replace("_", "-")
    if key in LOCALES:
        return key
    if key in REGIONS:
        return REGIONS[key]
    base = key.split("-")[0]
    return base if base in LOCALES else "en"


class Money:
    def __init__(self, currency="", locale="en", decimals=None):
        self.locale = locale_of(locale)
        self.rules = LOCALES[self.locale]
        code = (currency or "").strip()
        upper = code.upper()
        if upper in ("", "NONE", "NO"):
            self.code, self.symbol = "", ""
        elif upper in CURRENCIES or re.fullmatch(r"[A-Z]{3}", upper):
            self.code, self.symbol = upper, CURRENCIES.get(upper, upper)
        else:
            self.code, self.symbol = SYMBOLS.get(code, ""), code
        self.word = self.symbol in WORD_CURRENCIES or (
            self.code and self.symbol == self.code
        )
        digits = DIGITS.get(self.code, 2)
        self.decimals = digits if decimals is None else decimals

    def quantum(self):
        return Decimal(1).scaleb(-self.decimals)

    def round(self, value):
        return Decimal(value).quantize(self.quantum(), rounding=ROUND_HALF_UP)

    def number(self, value, decimals=None):
        places = self.decimals if decimals is None else decimals
        value = Decimal(value).quantize(
            Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP
        )
        whole, _, part = f"{abs(value):f}".partition(".")
        grouped = group_digits(whole, self.rules)
        body = grouped + (self.rules["point"] + part if part else "")
        return body, value < 0

    def plain(self, value, decimals=None, brackets=False):
        body, negative = self.number(value, decimals)
        if not negative:
            return body
        return f"({body})" if brackets else f"\u2212{body}"

    def attach(self, body):
        if not self.symbol:
            return body
        gap = NBSP if self.word else self.rules["space"]
        if self.rules["after"]:
            return f"{body}{gap or NBSP}{self.symbol}"
        return f"{self.symbol}{gap}{body}"

    def __call__(self, value, brackets=False, decimals=None):
        body, negative = self.number(value, decimals)
        body = self.attach(body)
        if not negative:
            return body
        return f"({body})" if brackets else f"\u2212{body}"

    def span(self, low, high, decimals=None):
        return self.attach(
            f"{self.plain(low, decimals)}\u2013{self.plain(high, decimals)}"
        )

    def parse(self, text):
        return amount(text, self.locale)


def group_digits(whole, rules):
    least = rules.get("least", 4)
    if len(whole) < least:
        return whole
    if rules.get("india") and len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        pairs = []
        while len(head) > 2:
            pairs.insert(0, head[-2:])
            head = head[:-2]
        if head:
            pairs.insert(0, head)
        return rules["group"].join(pairs + [tail])
    parts = []
    while len(whole) > 3:
        parts.insert(0, whole[-3:])
        whole = whole[:-3]
    parts.insert(0, whole)
    return rules["group"].join(parts)


def read_number(token, locale):
    rules = LOCALES[locale_of(locale)]
    text = re.sub(r"[\s'\u2019\u00a0\u202f]", "", token)
    comma, dot = text.count(","), text.count(".")
    if comma and dot:
        point = "," if text.rfind(",") > text.rfind(".") else "."
    elif comma or dot:
        mark = "," if comma else "."
        tail = text.rsplit(mark, 1)[1]
        many = text.count(mark) > 1
        if many or (len(tail) == 3 and mark != rules["point"]):
            point = None
        elif len(tail) == 3 and mark == rules["point"] and mark == ",":
            point = ","
        else:
            point = mark
    else:
        point = None
    if point:
        other = "." if point == "," else ","
        head, _, tail = text.rpartition(point)
        head = head.replace(other, "")
        if point in head:
            raise CalcError(f"cannot read the number '{token.strip()}'")
        text = f"{head}.{tail}"
    else:
        text = text.replace(",", "").replace(".", "")
    try:
        return Decimal(text)
    except InvalidOperation:
        raise CalcError(f"cannot read the number '{token.strip()}'") from None


def tokens(text, locale):
    source = CLEAN.sub(" ", text)
    for sign in MINUS:
        source = source.replace(sign, "-")
    out, at = [], 0
    while at < len(source):
        if source[at].isspace():
            at += 1
            continue
        match = TOKEN.match(source, at)
        if not match or match.end() == at:
            raise CalcError(f"cannot read '{text.strip()}' as an amount")
        number, suffix, op = match.groups()
        if number is not None:
            value = read_number(number.strip(), locale)
            scale = {"k": 1000, "m": 1000000}.get((suffix or "").lower())
            out.append(("n", value * scale if scale else value))
            if suffix == "%":
                out.append(("%", None))
        else:
            out.append(("o", "*" if op in "x\u00d7" else op))
        at = match.end()
    return out


class Parser:
    def __init__(self, items, text):
        self.items, self.at, self.text = items, 0, text

    def peek(self):
        return self.items[self.at] if self.at < len(self.items) else (None, None)

    def take(self):
        item = self.peek()
        self.at += 1
        return item

    def expression(self):
        value = self.term()
        while self.peek() in (("o", "+"), ("o", "-")):
            _, op = self.take()
            right = self.term()
            value = value + right if op == "+" else value - right
        return value

    def term(self):
        value = self.factor()
        while self.peek() in (("o", "*"), ("o", "/")):
            _, op = self.take()
            right = self.factor()
            if op == "/" and right == 0:
                raise CalcError(f"'{self.text.strip()}' divides by zero")
            value = value * right if op == "*" else value / right
        return value

    def factor(self):
        kind, value = self.take()
        if (kind, value) == ("o", "-"):
            return -self.factor()
        if (kind, value) == ("o", "+"):
            return self.factor()
        if (kind, value) == ("o", "("):
            inner = self.expression()
            if self.take() != ("o", ")"):
                raise CalcError(f"a bracket is not closed in '{self.text.strip()}'")
            return self.percent(inner)
        if kind == "n":
            return self.percent(value)
        raise CalcError(f"cannot read '{self.text.strip()}' as an amount")

    def percent(self, value):
        if self.peek()[0] == "%":
            self.take()
            return value / 100
        return value


def amount(text, locale="en"):
    text = str(text or "").strip()
    if not text:
        return None
    whole = re.fullmatch(r"\((.*)\)", text)
    if whole and not re.search(r"[-+*/()x\u00d7]", whole.group(1)):
        inner = amount(whole.group(1), locale)
        return -inner if inner is not None else None
    items = tokens(text, locale)
    if not items:
        raise CalcError(f"cannot read '{text}' as an amount")
    parser = Parser(items, text)
    value = parser.expression()
    if parser.at != len(items):
        raise CalcError(f"cannot read '{text}' as an amount")
    return value


def percent(text, locale="en"):
    text = str(text or "").strip()
    if not text:
        return None
    value = amount(text.rstrip("%").strip(), locale)
    return value


def plain_number(value):
    value = Decimal(value)
    if value == value.to_integral_value():
        return f"{value.quantize(Decimal(1)):f}"
    return f"{value.normalize():f}"


def parse_date(text, locale="en", today=None):
    text = str(text or "").strip().rstrip(".")
    if not text:
        return None
    low = text.lower()
    if low == "today":
        return today or date.today()
    try:
        match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
        if match:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        match = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})", text)
        if match:
            a, b, year = (int(g) for g in match.groups())
            year += 2000 if year < 100 else 0
            if locale_of(locale) == "en-us":
                a, b = b, a
            return date(year, b, a)
        words = re.findall(r"[A-Za-z]+|\d+", low)
        months = [w for w in words if w in MONTH_INDEX]
        numbers = [int(w) for w in words if w.isdigit()]
        if len(months) == 1 and len(numbers) == 2:
            day, year = numbers if numbers[0] <= 31 else numbers[::-1]
            if year < 100:
                year += 2000
            return date(year, MONTH_INDEX[months[0]], day)
    except ValueError:
        return None
    return None


def parse_month(text, today=None):
    text = str(text or "").strip()
    match = re.fullmatch(r"(\d{4})-(\d{1,2})", text)
    if match and 1 <= int(match.group(2)) <= 12:
        return int(match.group(1)), int(match.group(2))
    words = re.findall(r"[A-Za-z]+|\d+", text.lower())
    months = [w for w in words if w in MONTH_INDEX]
    years = [int(w) for w in words if w.isdigit() and len(w) == 4]
    if len(months) == 1 and len(years) <= 1 and len(words) == len(months) + len(years):
        year = years[0] if years else (today or date.today()).year
        return year, MONTH_INDEX[months[0]]
    return None


def month_label(month, locale="en", long=False):
    from .script import MONTHS as NAMES

    local = NAMES.get(locale_of(locale).split("-")[0])
    if local:
        return local[month - 1]
    return MONTHS[month - 1] if long else MONTHS[month - 1][:3]


def format_date(day, locale="en", long=False):
    style = LOCALES[locale_of(locale)]["dates"]
    if style == "ar":
        return f"{day.day} {month_label(day.month, locale)} {day.year}"
    if style == "en":
        name = MONTHS[day.month - 1] if long else MONTHS[day.month - 1][:3]
        return f"{day.day} {name} {day.year}"
    if style == "us":
        name = MONTHS[day.month - 1] if long else MONTHS[day.month - 1][:3]
        return f"{name} {day.day}, {day.year}"
    if style == "dot":
        return f"{day.day:02d}.{day.month:02d}.{day.year}"
    if style == "slash":
        return f"{day.day:02d}/{day.month:02d}/{day.year}"
    if style == "dash":
        return f"{day.day:02d}-{day.month:02d}-{day.year}"
    return day.isoformat()


def due_date(text, start, locale="en"):
    text = str(text or "").strip()
    if not text:
        return None
    match = re.fullmatch(r"(?:net\s*)?(\d+)\s*(?:days?|d)?", text, re.I)
    if match and start:
        return start + timedelta(days=int(match.group(1)))
    return parse_date(text, locale)


def parse_clock(text):
    text = str(text or "").strip().lower().replace(".", ":")
    match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a|p)?", text)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2) or 0)
    half = match.group(3)
    if half is None and match.group(2) is None:
        return None
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half.startswith("p") else 0)
    if hour > 24 or minute > 59 or (hour == 24 and minute):
        return None
    return hour * 60 + minute


def format_clock(minutes, twelve=False):
    minutes %= 24 * 60
    hour, minute = divmod(minutes, 60)
    if not twelve:
        return f"{hour:02d}:{minute:02d}"
    half = "am" if hour < 12 else "pm"
    return f"{hour % 12 or 12}:{minute:02d}\u2009{half}"


def parse_duration(text):
    text = str(text or "").strip().lower()
    if not text:
        return None
    if re.fullmatch(r"\d+", text):
        return int(text)
    match = re.fullmatch(r"(\d+):(\d{2})", text)
    if match:
        return int(match.group(1)) * 60 + int(match.group(2))
    match = re.fullmatch(
        r"(?:(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hours?))?\s*(?:(\d+)\s*(?:m|min|mins|minutes?)?)?",
        text,
    )
    if match and (match.group(1) or match.group(2)):
        hours = Decimal(match.group(1) or 0)
        return int(hours * 60) + int(match.group(2) or 0)
    return None


def format_duration(minutes):
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} h {rest:02d}" if rest else f"{hours} h"


def loan_schedule(principal, rate, count, per_year=12, round_to=Decimal("0.01")):
    principal = Decimal(principal)
    step = Decimal(rate) / 100 / per_year
    if step == 0:
        payment = (principal / count).quantize(round_to, rounding=ROUND_HALF_UP)
    else:
        payment = principal * step / (1 - (1 + step) ** -count)
        payment = payment.quantize(round_to, rounding=ROUND_HALF_UP)
    rows, balance = [], principal
    for number in range(1, count + 1):
        interest = (balance * step).quantize(round_to, rounding=ROUND_HALF_UP)
        paid = payment
        part = paid - interest
        if number == count or part > balance:
            part = balance
            paid = part + interest
        balance -= part
        rows.append(
            {
                "number": number,
                "payment": paid,
                "interest": interest,
                "principal": part,
                "balance": balance,
            }
        )
        if balance <= 0:
            break
    return payment, rows


def tax_split(lines, rate_default):
    groups, subtotal = {}, Decimal(0)
    for line in lines:
        net = line["net"]
        rate = line["rate"] if line["rate"] is not None else rate_default
        subtotal += net
        if rate is not None:
            groups[rate] = groups.get(rate, Decimal(0)) + net
    return subtotal, groups
