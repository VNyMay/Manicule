import re

from .svgcs import WIDTH, Bad
from .techbase import keys

try:
    from re import _constants as RC
    from re import _parser as RP
except ImportError:
    import sre_constants as RC
    import sre_parse as RP

REGEX_KEYS = keys("flags")
GRAMMAR_KEYS = keys()
ROW = 600
CATEGORIES = {
    "CATEGORY_DIGIT": "digit",
    "CATEGORY_NOT_DIGIT": "not a digit",
    "CATEGORY_WORD": "word character",
    "CATEGORY_NOT_WORD": "not a word character",
    "CATEGORY_SPACE": "space",
    "CATEGORY_NOT_SPACE": "not a space",
}
ANCHORS = {
    "AT_BEGINNING": "start",
    "AT_BEGINNING_LINE": "start of line",
    "AT_BEGINNING_STRING": "start of text",
    "AT_END": "end",
    "AT_END_LINE": "end of line",
    "AT_END_STRING": "end of text",
    "AT_BOUNDARY": "word boundary",
    "AT_NON_BOUNDARY": "not a word boundary",
}
SHOWN = {" ": "space", "\t": "tab", "\n": "new line", "\r": "return"}


def library():
    try:
        import railroad
    except ImportError:
        raise Bad("this diagram needs the railroad-diagrams package (run: pip install \"railroad-diagrams<4\")") from None
    return railroad


def char(code):
    text = chr(code)
    return SHOWN.get(text, text)


def listed(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " or " + parts[-1]


def describe_set(items):
    negate, words, chars = False, [], []
    for op, value in items:
        name = str(op)
        if name == "NEGATE":
            negate = True
        elif name == "LITERAL":
            (words if chr(value) in SHOWN else chars).append(char(value))
        elif name == "RANGE":
            words.append(f"{char(value[0])}–{char(value[1])}")
        elif name == "CATEGORY":
            words.append(CATEGORIES.get(str(value), str(value).lower()))
        else:
            words.append(str(value))
    parts = words + ([" ".join(chars)] if len(chars) > 1 and words else chars)
    text = listed(parts)
    return f"not {text}" if negate else text


def repeat_node(rr, low, high, node, lazy):
    many = high == RC.MAXREPEAT
    tail = " (fewest)" if lazy else ""
    if (low, high) == (0, 1):
        return rr.Optional(node)
    if low == 0 and many:
        return rr.ZeroOrMore(node, rr.Comment("fewest") if lazy else None)
    if low == 1 and many:
        return rr.OneOrMore(node, rr.Comment("fewest") if lazy else None)
    if many:
        return rr.OneOrMore(node, rr.Comment(f"{low} or more times{tail}"))
    if low == high:
        return rr.OneOrMore(node, rr.Comment(f"{low} times{tail}"))
    if low == 0:
        return rr.Optional(rr.OneOrMore(node, rr.Comment(f"up to {high} times{tail}")))
    return rr.OneOrMore(node, rr.Comment(f"{low} to {high} times{tail}"))


def regex_node(rr, pattern, names):
    items, text = [], ""

    def flush():
        nonlocal text
        if text:
            items.append(rr.NonTerminal(SHOWN[text], cls="special") if text in SHOWN else rr.Terminal(text))
            text = ""

    for op, value in pattern:
        name = str(op)
        if name == "LITERAL":
            if chr(value) in SHOWN and text:
                flush()
            text += chr(value)
            if chr(value) in SHOWN:
                flush()
            continue
        flush()
        if name == "NOT_LITERAL":
            items.append(rr.NonTerminal(f"not {char(value)}"))
        elif name == "ANY":
            items.append(rr.NonTerminal("any character"))
        elif name == "IN":
            items.append(rr.NonTerminal(describe_set(value)))
        elif name in {"MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT"}:
            low, high, inner = value
            items.append(repeat_node(rr, low, high, regex_node(rr, inner, names), name == "MIN_REPEAT"))
        elif name == "SUBPATTERN":
            group, inner = value[0], value[-1]
            node = regex_node(rr, inner, names)
            items.append(rr.Group(node, names.get(group, f"group {group}")) if group else node)
        elif name == "BRANCH":
            items.append(rr.Choice(0, *[regex_node(rr, alt, names) for alt in value[1]]))
        elif name == "AT":
            items.append(rr.NonTerminal(ANCHORS.get(str(value), str(value).lower()), cls="anchor"))
        elif name == "GROUPREF":
            items.append(rr.NonTerminal(f"same as {names.get(value, f'group {value}')}"))
        elif name in {"ASSERT", "ASSERT_NOT"}:
            way, inner = value
            label = ("not " if name == "ASSERT_NOT" else "") + ("followed by" if way == 1 else "preceded by")
            items.append(rr.Group(regex_node(rr, inner, names), label))
        elif name == "ATOMIC_GROUP":
            items.append(rr.Group(regex_node(rr, value, names), "atomic"))
        else:
            items.append(rr.NonTerminal(name.lower().replace("_", " ")))
    flush()
    if not items:
        return rr.Skip()
    return items[0] if len(items) == 1 else rr.Sequence(*items)


def wrapped(rr, node):
    if not isinstance(node, rr.Sequence) or node.width <= ROW:
        return node
    rows, current, width = [], [], 0
    for item in node.items:
        size = item.width + (20 if item.needsSpace else 0)
        if current and width + size > ROW:
            rows.append(current)
            current, width = [], 0
        current.append(item)
        width += size
    rows.append(current)
    if len(rows) == 1:
        return node
    return rr.Stack(*[rr.Sequence(*row) for row in rows])


def svg_of(rr, node):
    diagram = rr.Diagram(node)
    diagram.format(14, 16, 14, 16)
    out = []
    diagram.writeSvg(out.append)
    markup = "".join(out)
    width = float(diagram.attrs["width"])
    height = float(diagram.attrs["height"])
    markup = re.sub(r'^<svg[^>]*>', f'<svg class="railroad-diagram" viewBox="0 0 {width:g} {height:g}" role="img">', markup, count=1)
    return markup, width


def scaled(markup, width):
    share = min(100.0, width / WIDTH * 86.0)
    return markup.replace("<svg ", f'<svg style="width:{share:.1f}%;height:auto;display:block;margin:0 auto" ', 1)


def build_regex(job, args):
    rr = library()
    source = "".join(ln.text.strip() for ln in job.lines) or args.strip()
    if source.startswith("/") and source.rfind("/") > 0:
        cut = source.rfind("/")
        source, given = source[1:cut], source[cut + 1 :]
    else:
        given = ""
    if not source:
        raise Bad("regex needs a pattern, like ^[a-z]+@[a-z]+\\.com$", job.where)
    flags = 0
    for letter in (job.get("flags") or given or "").lower():
        if letter in "imsx":
            flags |= {"i": re.I, "m": re.M, "s": re.S, "x": re.X}[letter]
        elif letter.strip() and letter not in "gu":
            raise Bad(f"unknown regex flag '{letter}' (use i, m, s or x)", job.where)
    try:
        parsed = RP.parse(source, flags)
    except re.error as error:
        raise Bad(f"the pattern has a mistake: {error}", job.where) from None
    state = getattr(parsed, "state", None) or getattr(parsed, "pattern", None)
    names = {number: name for name, number in (getattr(state, "groupdict", {}) or {}).items()}
    markup, width = svg_of(rr, wrapped(rr, regex_node(rr, parsed, names)))
    job.free_figure(f'<div class="rr">{scaled(markup, width)}<div class="rr-src"><code>{job.esc(source)}</code></div></div>', "trail")


TOKEN = re.compile(r"\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|::=|:=|\.\.\.|\.\.|[A-Za-z_][\w-]*|[=|\[\]{}()?*+,;.:<>]|\S)")
START = re.compile(r"^\s*<?([A-Za-z_][\w-]*)>?\s*(::=|:=|=|:)(?!:)")


class Grammar:
    def __init__(self, rr, tokens, where):
        self.rr, self.tokens, self.at, self.where = rr, tokens, 0, where

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def take(self):
        self.at += 1
        return self.tokens[self.at - 1]

    def expect(self, mark):
        if self.peek() != mark:
            raise Bad(f"expected '{mark}' but found '{self.peek() or 'the end'}'", self.where)
        self.take()

    def choice(self):
        options = [self.sequence()]
        while self.peek() in {"|", "/"}:
            self.take()
            options.append(self.sequence())
        return options[0] if len(options) == 1 else self.rr.Choice(0, *options)

    def sequence(self):
        items = []
        while self.peek() is not None and self.peek() not in {"|", "/", ")", "]", "}"}:
            if self.peek() == ",":
                self.take()
                continue
            items.append(self.postfix())
        if not items:
            return self.rr.Skip()
        return items[0] if len(items) == 1 else self.rr.Sequence(*items)

    def postfix(self):
        node = self.atom()
        while self.peek() in {"?", "*", "+"}:
            mark = self.take()
            node = {"?": self.rr.Optional, "*": self.rr.ZeroOrMore, "+": self.rr.OneOrMore}[mark](node)
        return node

    def atom(self):
        token = self.take()
        if token[0] in "\"'":
            text = token[1:-1].replace("\\" + token[0], token[0])
            if self.peek() in {"..", "..."} and self.at + 1 < len(self.tokens) and self.tokens[self.at + 1][0] in "\"'":
                self.take()
                last = self.take()[1:-1]
                return self.rr.NonTerminal(f"{text}–{last}", cls="range")
            return self.rr.Terminal(text)
        if token == "(":
            node = self.choice()
            self.expect(")")
            return node
        if token == "[":
            node = self.choice()
            self.expect("]")
            return self.rr.Optional(node)
        if token == "{":
            node = self.choice()
            self.expect("}")
            return self.rr.ZeroOrMore(node)
        if token == "<" and self.at + 1 < len(self.tokens) and self.tokens[self.at + 1] == ">":
            name = self.take()
            self.take()
            return self.rr.NonTerminal(name)
        if re.fullmatch(r"[A-Za-z_][\w-]*", token):
            return self.rr.NonTerminal(token)
        if token in {"...", ".."}:
            return self.rr.Comment("…")
        raise Bad(f"cannot read '{token}' in the grammar (write names, \"text\", |, [ ], {{ }} and ( ))", self.where)


def grammar_rules(lines, where):
    rules = []
    for ln in lines:
        found = START.match(ln.text)
        if found:
            rules.append([found.group(1), ln.text[found.end() :], ln.where])
        elif rules:
            rules[-1][1] += " " + ln.text
        else:
            raise Bad(f"start each rule with its name and =, like number = digit {{ digit }} (found '{ln.text.strip()[:40]}')", ln.where)
    return rules


def build_grammar(job, args):
    rr = library()
    rules = grammar_rules(job.lines, job.where)
    if not rules:
        raise Bad("grammar needs rules, like number = digit { digit } ;", job.where)
    parts = []
    for name, body, where in rules:
        body = re.sub(r"[;.]\s*$", "", body.strip())
        tokens = [t.strip() for t in TOKEN.findall(body) if t.strip()]
        reader = Grammar(rr, tokens, where)
        node = reader.choice()
        if reader.peek() is not None:
            raise Bad(f"unexpected '{reader.peek()}' in rule {name}", where)
        markup, width = svg_of(rr, wrapped(rr, node))
        parts.append(f'<div class="rr-rule"><div class="rr-name">{job.esc(name)}</div>{scaled(markup, width)}</div>')
    job.free_figure(f'<div class="rr rr-grammar">{"".join(parts)}</div>', "trail")
