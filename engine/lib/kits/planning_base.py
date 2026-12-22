import functools
import html
import re
from decimal import Decimal

from ..util import Options, suggest
from .planning_calc import CalcError, Money, amount, locale_of

COMMENT = re.compile(r"^\s*(%%|//(\s|$))")
SECTION = re.compile(r"^#+\s*(.+?)\s*$")
TABLE_PART = {"caption", "id", "source"}
MONEY_KEYS = {"currency", "locale"}

STATUS = {
    "good": ["on track", "green", "g", "ok", "fine", "healthy"],
    "risk": ["at risk", "amber", "a", "yellow", "y", "watch", "some risk"],
    "bad": ["off track", "red", "r", "late", "blocked", "behind", "critical"],
    "done": ["complete", "completed", "closed", "finished", "resolved", "x", "yes"],
    "todo": ["not started", "open", "new", "to do", "todo", "planned", "", "no"],
    "doing": ["in progress", "started", "ongoing", "underway", "active"],
    "hold": ["on hold", "paused", "waiting", "deferred"],
}
STATUS_WORDS = {
    "good": "On track",
    "risk": "At risk",
    "bad": "Off track",
    "done": "Done",
    "todo": "Not started",
    "doing": "In progress",
    "hold": "On hold",
}
SHAPES = {
    "good": '<circle cx="5" cy="5" r="4.2"/>',
    "risk": '<path d="M5 0.6 9.6 9.2H0.4Z"/>',
    "bad": '<rect x="1" y="1" width="8" height="8"/>',
    "done": '<path d="M1.2 5.4 3.9 8.1 8.9 1.9" fill="none" stroke-width="1.7"/>',
    "todo": '<circle cx="5" cy="5" r="3.9" fill="none" stroke-width="1.1"/>',
    "doing": '<path d="M5 0.9A4.1 4.1 0 0 1 5 9.1Z"/><circle cx="5" cy="5" r="4.1" fill="none" stroke-width="1.1"/>',
    "hold": '<rect x="1.6" y="1" width="2.4" height="8"/><rect x="6" y="1" width="2.4" height="8"/>',
}


def esc(text):
    return html.escape(str(text), quote=False)


def read_block(doc, body, line_, keys):
    doc.ensure_section(line_)
    head, rest = doc.split_options(body, known=keys)
    opts = Options.parse(head, doc.report, line_.where)
    rest = [ln for ln in rest if ln.text.strip() and not COMMENT.match(ln.text)]
    return opts, rest


def cells(text, count=None):
    parts = [part.strip() for part in text.split("|")]
    if count is not None:
        parts = (parts + [""] * count)[:count] if len(parts) <= count else parts
    return parts


def section_of(text):
    match = SECTION.match(text.strip())
    return match.group(1) if match else None


def items_of(text):
    return [part.strip() for part in re.split(r"\s*[;\u061b]\s*", text) if part.strip()]


def canon(word, table):
    key = re.sub(r"[^a-z0-9%' ]+", " ", str(word).lower()).strip()
    key = re.sub(r"\s+", " ", key)
    for name, words in table.items():
        if key == name or key in words:
            return name
    return None


def status_of(word):
    return canon(word, STATUS)


def status_mark(kind, label=None):
    shape = SHAPES[kind]
    word = STATUS_WORDS[kind] if label is None else label
    return (
        f'<span class="pl-st pl-st-{kind}"><svg viewBox="0 0 10 10" aria-hidden="true">'
        f"{shape}</svg>{esc(word)}</span>"
    )


def language(doc):
    from ..parse import page_lang

    return page_lang(doc.cfg)


def money_of(doc, opts):
    where = opts.where
    code = (opts.get("currency") or "").strip()
    wanted = (opts.get("locale") or "").strip()
    place = locale_of(wanted, language(doc))
    if wanted and locale_of(wanted) == "en" and not wanted.lower().startswith("en"):
        doc.report.warn(
            where,
            f"locale '{wanted}' is not known, so numbers use English style "
            "(try en, en-us, de, fr, es, it, nl, pt)",
        )
    if code and len(code) > 4 and not re.fullmatch(r"[A-Za-z]{3}", code):
        doc.report.error(
            where, f"currency should be a code like EUR or a sign like $, not '{code}'"
        )
        code = ""
    return Money(code, place)


def number_in(doc, text, money, where, what):
    try:
        value = amount(text, money.locale)
    except CalcError as error:
        doc.report.error(where, f"{what}: {error}")
        return None
    return value


def table(doc, opts, line_, head, rows, kind, numbered=True, keys=TABLE_PART, foot=""):
    anchor, cap = "", ""
    if numbered:
        anchor, cap, _ = doc.caption("tbl", opts, line_)
    source = doc.source_line(opts, line_) if numbered else ""
    opts.finish(keys)
    breakable = " breakable" if len(rows) > 14 else ""
    ident = f' id="{anchor}"' if anchor else ""
    tag = "figure" if numbered else "div"
    head = local_heads(doc, head)
    doc.emit(
        f'<{tag} class="tbl pl pl-k-{kind}{breakable}"{ident}>{cap}'
        f'<table class="data pl-t">{head}<tbody>{"".join(rows)}</tbody></table>'
        f"{foot}{source}</{tag}>"
    )


def local_heads(doc, head):
    from .script import TERMS, doc_writing, term

    how = doc_writing(doc)
    if how.lang not in TERMS:
        return head
    return re.sub(r"(<th\b[^>]*>)([^<]+)(</th>)", lambda found: found.group(1) + term(how, found.group(2).strip()) + found.group(3), head)


def head_row(names, classes=None):
    classes = classes or [""] * len(names)
    cells_ = "".join(
        f'<th{f" class={chr(34)}{c}{chr(34)}" if c else ""}>{n}</th>'
        for n, c in zip(names, classes)
    )
    return f"<thead><tr>{cells_}</tr></thead>"


def row(values, classes=None, cls=""):
    classes = classes or [""] * len(values)
    cells_ = "".join(
        f'<td{f" class={chr(34)}{c}{chr(34)}" if c else ""}>{v}</td>'
        for v, c in zip(values, classes)
    )
    return f'<tr{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{cells_}</tr>'


def group_row(title, width):
    return f'<tr class="pl-group"><td colspan="{width}">{title}</td></tr>'


def unknown(doc, where, word, known, what):
    doc.report.error(where, f"unknown {what} '{word}'{suggest(word.lower(), known)}")


def zero():
    return Decimal(0)


def skip(doc, markup):
    doc.emit("<!--WC-SKIP-->")
    doc.emit(markup)
    doc.emit("<!--/WC-SKIP-->")


def guard(kit):
    for name in list(vars(kit)):
        if name.startswith("dir_"):
            setattr(kit, name, shielded(getattr(kit, name), name[4:].replace("_", "-")))
    return kit


def shielded(method, name):
    @functools.wraps(method)
    def run(self, args, body, line_):
        try:
            return method(self, args, body, line_)
        except Exception as error:
            self.report.error(
                line_.where,
                f"this {name} block could not be made ({type(error).__name__}: {error})",
            )

    return run
