import re

from .citations import CREDITS, inline_form, read_form
from .styling import style_css

KINDS = {"fig", "tbl", "eq", "code", "sec", "def", "thm", "lem", "prop", "cor", "ex", "rem"}
TOKEN = re.compile(
    r"(?P<esc>\\[\\`*_$#\[\]{}()|~@<>!+.\d\-])"
    r"|(?P<code>(?P<tick>`+)(?P<cbody>.+?)(?<!`)(?P=tick)(?!`))"
    r"|(?P<dm>\$\$(?P<dbody>.+?)\$\$)"
    r"|(?P<im>\$(?=[^\s$])(?P<mbody>(?:\\.|[^$\\])+?)(?<=[^\s\\])\$(?!\d))",
    re.S,
)
REF = re.compile(r"@(" + "|".join(sorted(KINDS)) + r")[:]([A-Za-z][\w-]*)")
CITE = re.compile(
    r"\[((?:-?@(?!(?:fig|tbl|eq|code|sec|def|thm|lem|prop|cor|ex|rem):)[A-Za-z][\w:.-]*)(?:\s*,\s*[^\];@]+?)?"
    r"(?:\s*;\s*-?@[A-Za-z][\w:.-]*(?:\s*,\s*[^\];@]+?)?)*)\]"
)
INNER_CITE = re.compile(CITE.pattern + r"(?![({])")
FORM_CITE = re.compile(CITE.pattern + r'\{((?:\s*(?:sentence|full|title|link|by|adapted|data|courtesy|photo|unlisted|prefix="[^"{}\n\x00]*"))+\s*)\}')
NARRATIVE = re.compile(
    r"(?<![\w@/.])(@(?!(?:fig|tbl|eq|code|sec|def|thm|lem|prop|cor|ex|rem):)[A-Za-z][A-Za-z0-9_-]*\d[A-Za-z0-9_-]*)"
    r"(?: ?\[([^\]@;\x00]+)\](?![({]))?"
)
SPECIAL = {"$": "&#36;", "<": "&lt;", ">": "&gt;"}
NOTE_STYLES = {"chicago-notes"}
UNITS = (
    "%|°C|°F|°|K|nm|µm|μm|mm|cm|m|km|mg|g|kg|µg|μg|ms|s|min|h|mL|ml|L|dm³|cm³|m³|m²|cm²|km²|"
    "mol|mmol|M|mM|J|kJ|MJ|W|kW|MW|N|kN|Pa|kPa|atm|Hz|kHz|MHz|GHz|V|mV|mA|Ω|kΩ|dB|ppm|"
    "KB|MB|GB|TB|kB|bit|bits|bytes|px|USD|EUR|GBP"
)
UNIT_GAP = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)*) (?=(?:" + UNITS + r")(?![\w²³]))")
POWER = re.compile(r"(?<=[A-Za-z0-9)°])\^(-?\d+(?:\.\d+)?)(?![\w^]|\.\d)")
HARD_BREAK = "\x02"


def escape(text):
    return re.sub(r"&(?!#?\w+;)", "&amp;", text).replace("<", "&lt;").replace(">", "&gt;")


def attr(text):
    return escape(text).replace('"', "&quot;")


CHEM = re.compile(r"\\ce\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}")


PLAIN = "\ue000"
LATEX_HINT = re.compile(r"\\[A-Za-z\\{}\[\],;:!|$&#_]|[\^_]\{")


def is_plain(source, mode="auto"):
    if mode == "latex" or not source.strip():
        return False
    return mode == "plain" or not LATEX_HINT.search(source)


def plain_math(source):
    return PLAIN + source.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def clean_math(source, mode="auto"):
    if is_plain(source, mode):
        return plain_math(source)
    parts, last = [], 0
    for match in CHEM.finditer(source):
        parts.append(clean_plain(source[last: match.start()]))
        parts.append(match.group(0).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        last = match.end()
    parts.append(clean_plain(source[last:]))
    return "".join(parts).replace("\\$", "\\text{\\textdollar}")


def clean_plain(source):
    source = source.replace("<=", r"\leq ").replace(">=", r"\geq ").replace("!=", r"\neq ")
    source = source.replace("<-", r"\leftarrow ").replace("->", r"\to ").replace("=>", r"\Rightarrow ")
    return source.replace("<", r"\lt ").replace(">", r"\gt ")


NOTE_REF = re.compile(r"(?<!\\)\[\^([\w-]+)\]")


def note_end(text, start):
    depth = 0
    for k in range(start, len(text)):
        if text[k] == "[":
            depth += 1
        elif text[k] == "]":
            depth -= 1
            if depth == 0:
                return k
    return -1


def next_cite(text, at):
    formed = FORM_CITE.search(text, at)
    while formed and formed.start() > 0 and text[formed.start() - 1] == "\\":
        formed = FORM_CITE.search(text, formed.end())
    bracket = INNER_CITE.search(text, at)
    named = NARRATIVE.search(text, at)
    while bracket and bracket.start() > 0 and text[bracket.start() - 1] == "\\":
        bracket = INNER_CITE.search(text, bracket.end())
    if formed and (not bracket or formed.start() < bracket.start()) and (not named or formed.start() < named.start() + 2):
        if inline_form(read_form(formed.group(2))):
            return next_cite(text, formed.end())
        return formed.start(), formed.end(), formed.group(1), False, formed.group(2)
    if bracket and (not named or bracket.start() <= named.start()):
        return bracket.start(), bracket.end(), bracket.group(1), False, None
    if named:
        raw = named.group(1) + (f", {named.group(2).strip()}" if named.group(2) else "")
        return named.start(), named.end(), raw, True, None
    return None


def outside(spans, spot):
    return not any(start < spot < end for start, end in spans)


def pull_notes(text, doc, where, keep):
    out, at = [], 0
    codes = [found.span() for found in TOKEN.finditer(text) if found.group("code")] if "`" in text else []
    cites = hasattr(doc, "cite_style") and hasattr(doc, "add_cite") and doc.cite_style() in NOTE_STYLES and not getattr(doc, "in_note", False)
    while True:
        ref = next((found for found in NOTE_REF.finditer(text, at) if outside(codes, found.start())), None)
        start = text.find("^[", at)
        while start >= 0 and not outside(codes, start):
            start = text.find("^[", start + 2)
        cite = next_cite(text, at) if cites else None
        first = min([spot for spot in (ref.start() if ref else -1, start, cite[0] if cite else -1) if spot >= 0], default=-1)
        if cite and cite[0] == first:
            out.append(text[at : cite[0]])
            out.append(keep(doc.add_cite(cite[2], cite[3], where, cite[4])))
            at = cite[1]
            continue
        if ref and (start < 0 or ref.start() < start):
            out.append(text[at : ref.start()])
            out.append(keep(doc.note_marker(ref.group(1), None, where)))
            at = ref.end()
            continue
        if start < 0:
            break
        end = note_end(text, start + 1)
        if end < 0 or (start and text[start - 1] == "\\"):
            out.append(text[at : start + 2])
            at = start + 2
            continue
        out.append(text[at:start])
        out.append(keep(doc.note_marker(None, text[start + 2 : end], where)))
        at = end + 1
    out.append(text[at:])
    return "".join(out)


OPENERS = set(" \t\n\r\u00a0([{\u2014\u2013\u00ab\u2018\u201c\u2039/-" + HARD_BREAK)
ELIDED = re.compile(r"(\d\ds?|tis|twas|em|cause|n)\b", re.I)


def curl(text, store=()):
    out, before, at = [], "", 0
    while at < len(text):
        char = text[at]
        if char == "<":
            end = text.find(">", at)
            if end != -1:
                out.append(text[at : end + 1])
                at = end + 1
                continue
        if char in "\x00\x01":
            end = text.find(char, at + 1)
            end = end if end != -1 else at
            held = text[at + 1 : end]
            shown = store[int(held)] if char == "\x00" and held.isdigit() and int(held) < len(store) else "a"
            out.append(text[at : end + 1])
            if not re.fullmatch(r"<[^<>]*>", shown):
                before = shown if len(shown) == 1 else "a"
            at = end + 1
            continue
        if char in "\"'":
            opening = before == "" or before in OPENERS
            following = text[at + 1 : at + 1 + 4]
            if char == '"':
                char = "\u201c" if opening and following[:1] not in ("", " ") else "\u201d"
            elif opening and ELIDED.match(following) and (not re.match(r"\w+'", text[at + 1 : at + 12]) or re.match(r"n'(?!\w)", following, re.I)):
                char = "\u2019"
            else:
                char = "\u2018" if opening and following[:1] not in ("", " ") else "\u2019"
        out.append(char)
        before = char
        at += 1
    return "".join(out)


def render_inline(text, doc=None, where=""):
    store = []

    def keep(html):
        store.append(html)
        return f"\x00{len(store) - 1}\x00"

    def token(match):
        if match.group("esc"):
            char = match.group("esc")[1]
            return keep(SPECIAL.get(char, char))
        if match.group("code"):
            return keep(f'<code class="inline">{escape(match.group("cbody").replace(HARD_BREAK, " ").strip())}</code>')
        mode = doc.cfg.get("math-input", "auto") if doc is not None else "auto"
        body = clean_math(match.group("dbody" if match.group("dm") else "mbody").replace(HARD_BREAK, "\\\\ "), mode)
        if doc is not None and hasattr(doc, "formulas"):
            doc.formulas.append((where, body))
        if match.group("dm"):
            return keep("$$" + body + "$$")
        return keep("$" + body + "$")

    if doc is not None and hasattr(doc, "note_marker"):
        text = pull_notes(text, doc, where, keep)

    text = TOKEN.sub(token, text)
    text = AUTOLINK.sub(lambda match: keep(f'<a class="url" href="{attr(match.group(1))}">{escape(match.group(1))}</a>'), text)
    text = escape(text)

    if doc is not None and hasattr(doc, "add_cite"):
        text = FORM_CITE.sub(lambda match: keep(doc.add_cite(match.group(1), False, where, match.group(2))), text)
        text = INNER_CITE.sub(lambda match: keep(doc.add_cite(match.group(1), False, where)), text)

    def wrap(match):
        if match.group(3) is not None:
            label = re.sub(r"https?://[^\s\x00<>]+", lambda found: keep(found.group(0)), match.group(1))
            link = attr(FRAMED.sub(r"\1", match.group(3)))
            return keep(f'<a class="url" href="{link}">') + label + keep("</a>")
        css = style_css(match.group(2), doc, where)
        return keep(f'<span style="{css}">') + match.group(1) + keep("</span>")

    for _ in range(8):
        text, found = WRAPPED.subn(wrap, text)
        if not found:
            break

    def cite(match):
        return keep(doc.add_cite(match.group(1), False, where))

    def narrative(match):
        raw = match.group(1) + (f", {match.group(2).strip()}" if match.group(2) else "")
        return keep(doc.add_cite(raw, True, where))

    if doc is not None and hasattr(doc, "add_cite"):
        text = CITE.sub(cite, text)
        text = NARRATIVE.sub(narrative, text)

    def bare(match):
        url, trail = match.group(0), ""
        while url and url[-1] in ".,;:)]!?'\"" and not ENTITY_END.search(url):
            url, trail = url[:-1], url[-1] + trail
        return keep(f'<a class="url" href="{url}">{url}</a>') + trail

    text = re.sub(r"(?<![\w/@])https?://(?:(?!&[lg]t;)[^\s\x00<>])+", bare, text)

    text = re.sub(r"\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)_(?=[^\s_])(.+?)(?<=[^\s_])_(?!\w)", r"<em>\1</em>", text)

    text = UNIT_GAP.sub("\\1\u00a0", text)
    text = POWER.sub(lambda match: "<sup>" + match.group(1).replace("-", "\u2212") + "</sup>", text)

    def reference(match):
        kind, ident = match.group(1), match.group(2).rstrip("-")
        dashes = match.group(2)[len(ident) :]
        if doc is not None:
            doc.refs.append((kind, ident, where))
        return f"\x01{kind}:{ident}\x01{dashes}"

    text = REF.sub(reference, text)
    if doc is None or str(doc.cfg.get("smart-quotes", "yes")).strip().lower() not in {"no", "off", "false", "0"}:
        text = curl(text, store)
    text = text.replace("$", SPECIAL["$"]).replace(HARD_BREAK, "<br>")

    for _ in range(4):
        if "\x00" not in text:
            break
        text = re.sub(r"\x00(\d+)\x00", lambda m: store[int(m.group(1))], text)
    return text


ESCAPED = re.compile(r"\\([\\`*_$#\[\]{}()|~@<>!+.\d\-])")
CODE = re.compile(r"(`+)(.+?)(?<!`)\1(?!`)", re.S)
DISPLAY_MATH = re.compile(r"\$\$(.+?)\$\$", re.S)
INLINE_MATH = re.compile(r"\$(?=[^\s$])((?:\\.|[^$\\])+?)(?<=[^\s\\])\$(?!\d)")
TARGET = r"\(\s*((?:\([^()\s]*\)|[^)\s])+)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)"
WRAPPED = re.compile(r"\[([^\[\]\x00]*(?:\x00\d+\x00[^\[\]\x00]*)*)\](?:\{([^{}]*)\}|" + TARGET + ")")
LINKED = re.compile(r"\[([^\[\]]*)\]" + TARGET)
ENTITY_END = re.compile(r"&#?\w+;$")
AUTOLINK = re.compile(r"(?<!\]\()<(https?://[^\s<>\x00]+)>")
FRAMED = re.compile(r"^&lt;(.*)&gt;$")
STYLED = re.compile(r"\[([^\[\]]*)\]\{[^{}]*\}")
TRAILING_ATTRS = re.compile(r"\s+\{[^{}]*\}\s*$")
EMPHASIS = [
    re.compile(r"\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*"),
    re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*"),
    re.compile(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])"),
    re.compile(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)"),
    re.compile(r"(?<!\w)_(?=[^\s_])(.+?)(?<=[^\s_])_(?!\w)"),
]
HELD = re.compile("\x00(\\d+)\x00")
SIZED = re.compile(r"(?:font-family|font-size)\s*:[^;]*;?")


def without_notes(text):
    out, at = [], 0
    while True:
        start = text.find("^[", at)
        if start < 0:
            break
        end = note_end(text, start + 1)
        if end < 0 or (start and text[start - 1] == "\\"):
            out.append(text[at : start + 2])
            at = start + 2
            continue
        out.append(text[at:start].rstrip())
        at = end + 1
    out.append(text[at:])
    return NOTE_REF.sub("", "".join(out))


def credit_lead(text):
    match = FORM_CITE.match(str(text or "").strip())
    return bool(match) and read_form(match.group(2))["kind"] in {*CREDITS, "prefix"}


def cite_name(key, names):
    if key in names:
        return names[key]
    found = re.match(r"([A-Za-z]+?)[-_]?(\d{4}[a-z]?)$", key)
    return f"{found.group(1).capitalize()} ({found.group(2)})" if found else key


def prose_cite(match, names):
    kind = read_form(match.group(3))["kind"]
    keys = re.findall(r"-?@([A-Za-z][\w:.-]*)", match.group(2))
    if kind == "sentence":
        return match.group(1) + " and ".join(cite_name(key, names) for key in keys)
    if kind == "title" and all(f"title:{key}" in names for key in keys):
        return match.group(1) + "; ".join(names[f"title:{key}"] for key in keys)
    return ""


def unref(text, names):
    text = re.sub(r"(\s*)" + FORM_CITE.pattern, lambda match: prose_cite(match, names), text)
    text = re.sub(r"\s*" + CITE.pattern, "", text)
    text = REF.sub(lambda match: names.get(f"{match.group(1)}:{match.group(2)}", ""), text)
    return NARRATIVE.sub(lambda match: cite_name(match.group(1)[1:], names) + (f", {match.group(2).strip()}" if match.group(2) else ""), text)


def display_inline(text, names=None, sized=False):
    text = without_notes(str(text or ""))
    text = DISPLAY_MATH.sub(lambda match: match.group(1).strip(), text)
    text = INLINE_MATH.sub(lambda match: match.group(1), unref(text, names or {}))
    rendered = render_inline(text)
    if not sized:

        def keep(match):
            css = SIZED.sub("", match.group(1)).strip(" ;")
            return f' style="{css}"' if css else ""

        rendered = re.sub(r'\s*style="([^"]*)"', keep, rendered)
        for _ in range(4):
            rendered = re.sub(r"<span>([^<]*)</span>", r"\1", rendered)
    return " ".join(rendered.split())


def plain(text, names=None, math=None):
    held = []

    def hold(value):
        held.append(value)
        return f"\x00{len(held) - 1}\x00"

    def shown(tex):
        if math == "keep":
            return f"${tex}$"
        if math == "text":
            from lib.mathtext import tex_text

            return tex_text(tex)
        return tex

    text = without_notes(str(text or ""))
    if math:
        text = text.replace("\\$", hold("\\$" if math == "keep" else "$"))
        text = CODE.sub(lambda match: hold(match.group(2).strip()), text)
        text = DISPLAY_MATH.sub(lambda match: hold(shown(match.group(1).strip())), text)
        text = INLINE_MATH.sub(lambda match: hold(shown(match.group(1))), text)
    text = ESCAPED.sub(lambda match: hold(match.group(1)), text)
    text = CODE.sub(lambda match: hold(match.group(2).strip()), text)
    text = DISPLAY_MATH.sub(lambda match: hold(match.group(1).strip()), text)
    text = INLINE_MATH.sub(lambda match: hold(match.group(1)), text)
    text = AUTOLINK.sub(r"\1", unref(text, names or {}))
    for _ in range(6):
        before = text
        text = STYLED.sub(r"\1", LINKED.sub(r"\1", text))
        if text == before:
            break
    text = TRAILING_ATTRS.sub("", text)
    for pattern in EMPHASIS:
        text = pattern.sub(r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    for _ in range(4):
        if "\x00" not in text:
            break
        text = HELD.sub(lambda match: held[int(match.group(1))], text)
    return " ".join(text.replace(HARD_BREAK, " ").split())
