import re

from ..util import Options, css_length
from .drawing import COMMENT
from .humanities_svg import choice, esc, key_value, options

GROUP = re.compile(r"^#+\s*(.*)$")
FIGURE = re.compile(r"^(.*?)\s*\(([^()]*\d[^()]*)\)\s*$")
METERS = {
    "iambic": "x/",
    "trochaic": "/x",
    "anapestic": "xx/",
    "dactylic": "/xx",
    "spondaic": "//",
    "amphibrachic": "x/x",
    "none": "",
}
MARK_LINE = re.compile(r"^[xXuU/\\|\s-]+$")
CHORD = re.compile(r"\[([^\]]+)\]")
THEREFORE = {"symbol": "∴ ", "word": "Therefore, ", "none": ""}
CONCLUSION = re.compile(r"^(?:(?:c\d*|conclusion)\s*:|∴)\s*", re.I)
PREMISE = re.compile(r"^(?:p\d+|premise\s*\d*)\s*[:.]\s*", re.I)


def body_lines(rest):
    lines = [ln for ln in rest if not COMMENT.match(ln.text)]
    while lines and not lines[0].text.strip():
        lines.pop(0)
    while lines and not lines[-1].text.strip():
        lines.pop()
    return lines


def floated(doc, opts, line_, default):
    wrap = (opts.get("wrap") or "").strip().lower()
    if wrap not in {"", "left", "right", "no"}:
        doc.report.error(line_.where, f"wrap must be 'left', 'right' or 'no', not '{wrap}'")
        wrap = ""
    wrap = "" if wrap == "no" else wrap
    width = css_length(opts.get("width") or (default if wrap else "100%"), doc.report, line_.where) or default
    return (f" hm-wrap hm-wrap-{wrap}", f' style="width:{width}"') if wrap else ("", f' style="width:{width}"' if opts.get("width") else "")


def extract(doc, body, line_):
    keys = {"label", "from", "date"}
    doc.ensure_section(line_)
    head, rest = doc.split_options(body, known=keys)
    opts = Options.parse(head, doc.report, line_.where)
    label = (opts.get("label") or "").strip()
    origin = (opts.get("from") or "").strip()
    when = (opts.get("date") or "").strip()
    opts.finish(keys)
    if not "".join(ln.text for ln in rest).strip():
        doc.report.error(line_.where, "extract needs the text of the source after the options")
        return
    inner = doc.sub_html(rest, line_)
    tag = f'<span class="hm-ex-label">{doc.inline(label, line_)}</span>' if label else ""
    told = ", ".join(part for part in (origin, when) if part)
    prov = f'<span class="hm-ex-from">{doc.inline(told, line_)}</span>' if told else ""
    top = f'<div class="hm-ex-head">{tag}{prov}</div>' if tag or prov else ""
    doc.emit(f'<div class="hm-extract">{top}<div class="hm-ex-text">{inner}</div></div>')


def keypeople(doc, body, line_):
    opts, rest = options(doc, body, line_, {"title"})
    title = (opts.get("title") or "").strip()
    opts.finish({"title"})
    rows = []
    for ln in rest:
        stripped = ln.text.strip()
        heading = GROUP.match(stripped)
        if heading:
            rows.append(f'<div class="hm-kf-group">{doc.inline(heading.group(1), line_)}</div>')
            continue
        name, about = key_value(stripped)
        if name is None:
            name, about = stripped, ""
        found = FIGURE.match(name)
        person, dates = (found.group(1), found.group(2)) if found else (name, "")
        dates = re.sub(r"(?<=\d)\s*-\s*(?=\d|$)", "–", dates)
        when = f'<span class="hm-kf-dates">{doc.inline(dates, line_)}</span>' if dates else ""
        rows.append(
            f'<div class="hm-kf-row"><div class="hm-kf-who"><span class="hm-kf-name">{doc.inline(person, line_)}</span>{when}</div>'
            f'<div class="hm-kf-what">{doc.inline(about, line_)}</div></div>'
        )
    if not rows:
        doc.report.error(line_.where, "keypeople needs lines like 'Emmeline Pankhurst (1858-1928): founded the WSPU'")
        return
    top = f'<div class="hm-kf-title">{doc.inline(title, line_)}</div>' if title else ""
    doc.emit(f'<div class="hm-figures">{top}{"".join(rows)}</div>')


def closereading(doc, body, line_):
    keys = {"numbers", "start", "title", "by"}
    opts, rest = options(doc, body, line_, keys)
    every = int(opts.number("numbers", 5) or 0)
    start = int(opts.number("start", 1) or 1)
    title, by = (opts.get("title") or "").strip(), (opts.get("by") or "").strip()
    opts.finish(keys)
    lines = body_lines([ln for ln in body if ln in rest or not ln.text.strip()])
    rows, count, noted = [], start - 1, False
    for ln in lines:
        if not ln.text.strip():
            rows.append('<div class="hm-cr-gap"></div>')
            continue
        passage, _, note = ln.text.partition("||")
        count += 1
        shown = count if every and (count % every == 0 or count == start and every == 1) else ""
        noted = noted or bool(note.strip())
        indent = len(passage.replace("\t", "    ")) - len(passage.replace("\t", "    ").lstrip())
        pad = f' style="padding-left:{indent / 2:g}em"' if indent else ""
        rows.append(
            f'<div class="hm-cr-row"><span class="hm-cr-n">{shown}</span><span class="hm-cr-line"{pad}>{doc.inline(passage.strip(), line_)}</span>'
            f'<span class="hm-cr-note">{doc.inline(note.strip(), line_)}</span></div>'
        )
    if not any("hm-cr-row" in row for row in rows):
        doc.report.error(line_.where, "closereading needs the passage, one line per line, with notes after ||")
        return
    head = f'<div class="hm-cr-title">{doc.inline(title, line_)}</div>' if title else ""
    tail = f'<div class="hm-cr-by">{doc.inline(by, line_)}</div>' if by else ""
    doc.emit(f'<div class="hm-reading{" hm-noted" if noted else ""}">{head}{"".join(rows)}{tail}</div>')


def syllables_of(text_):
    out = []
    for token in re.split(r"(\s+)", text_.strip()):
        if not token or token.isspace():
            continue
        if token in {"|", "||"}:
            out.append(("bar", token))
            continue
        parts = [part for part in re.split(r"(?<=[^\s-])-(?=[^\s-])", token) if part]
        for index, part in enumerate(parts):
            out.append(("syl", part, index == len(parts) - 1))
    return out


def scansion(doc, body, line_):
    keys = {"meter", "feet", "rhyme", "marks", "title", "by"}
    opts, rest = options(doc, body, line_, keys)
    meter = choice(doc, opts, "meter", tuple(METERS), "iambic", line_.where)
    feet = opts.flag("feet", True)
    style = choice(doc, opts, "marks", ("breve", "cross"), "breve", line_.where)
    rhyme = (opts.get("rhyme") or "").replace(" ", "")
    title, by = (opts.get("title") or "").strip(), (opts.get("by") or "").strip()
    opts.finish(keys)
    weak, strong = ("˘", "/") if style == "breve" else ("×", "/")
    verses, pending = [], None
    for ln in rest:
        stripped = ln.text.strip()
        if MARK_LINE.match(stripped) and pending is not None and pending["marks"] is None and re.search(r"[xXuU/]", stripped):
            pending["marks"] = stripped
            continue
        pending = {"text": stripped, "marks": None, "where": ln.where}
        verses.append(pending)
    if not verses:
        doc.report.error(line_.where, "scansion needs lines of verse, with syllables split by hyphens, like 'Shall I com-pare thee'")
        return
    pattern = METERS[meter]
    rows = []
    for number, verse in enumerate(verses):
        units = syllables_of(verse["text"])
        count = sum(1 for unit in units if unit[0] == "syl")
        marks = None
        if verse["marks"] is not None:
            marks = ["/" if ch == "/" else "\\" if ch == "\\" else "x" for ch in "".join(verse["marks"]) if ch in "xXuU/\\"]
            if len(marks) != count:
                doc.report.error(verse["where"], f"this line has {count} syllables but {len(marks)} stress marks")
                marks = None
        elif pattern:
            marks = [pattern[i % len(pattern)] for i in range(count)]
        explicit = any(unit[0] == "bar" for unit in units)
        cells, index, foot = [], 0, len(pattern) if pattern else 0
        for unit in units:
            if unit[0] == "bar":
                cells.append(f'<span class="hm-sc-bar{" hm-sc-caesura" if unit[1] == "||" else ""}"></span>')
                continue
            mark = ""
            if marks:
                symbol = marks[index]
                mark = strong if symbol == "/" else "\\" if symbol == "\\" else weak
            space = " hm-sc-end" if unit[2] else ""
            cells.append(f'<span class="hm-sc-syl{space}"><span class="hm-sc-mark">{esc(mark)}</span><span class="hm-sc-text">{doc.inline(unit[1], line_)}</span></span>')
            index += 1
            if feet and not explicit and foot and index % foot == 0 and index < count:
                cells.append('<span class="hm-sc-bar"></span>')
        letter = rhyme[number] if number < len(rhyme) else ""
        tail = f'<span class="hm-sc-rhyme">{esc(letter)}</span>' if letter else ""
        rows.append(f'<div class="hm-sc-line">{"".join(cells)}{tail}</div>')
    head = f'<div class="hm-sc-title">{doc.inline(title, line_)}</div>' if title else ""
    by_line = f'<div class="hm-sc-by">{doc.inline(by, line_)}</div>' if by else ""
    doc.emit(f'<div class="hm-scansion{" hm-rhymed" if rhyme else ""}">{head}{"".join(rows)}{by_line}</div>')


def chordsheet(doc, body, line_):
    keys = {"title", "by", "key", "capo", "tempo", "time"}
    opts, rest = options(doc, body, line_, keys)
    meta = [
        (opts.get("key") or "").strip() and f"Key: {opts.get('key').strip()}",
        (opts.get("capo") or "").strip() and f"Capo {opts.get('capo').strip()}",
        (opts.get("time") or "").strip() and f"Time: {opts.get('time').strip()}",
        (opts.get("tempo") or "").strip() and f"Tempo: {opts.get('tempo').strip()}",
    ]
    title, by = (opts.get("title") or "").strip(), (opts.get("by") or "").strip()
    opts.finish(keys)
    lines = body_lines([ln for ln in body if ln in rest or not ln.text.strip()])
    blocks, current = [], []
    for ln in lines:
        stripped = ln.text.strip()
        if not stripped:
            if current:
                blocks.append(current)
                current = []
            continue
        heading = GROUP.match(stripped) or re.match(r"^\{(?:c|comment|start_of_\w+|so\w)?:?\s*([^}]*)\}$", stripped)
        if heading:
            if current:
                blocks.append(current)
            current = [f'<div class="hm-cs-part">{doc.inline(heading.group(1), line_)}</div>']
            continue
        current.append(chord_line(doc, stripped, line_))
    if current:
        blocks.append(current)
    if not blocks:
        doc.report.error(line_.where, "chordsheet needs lyrics with chords in brackets, like '[C]Twinkle twinkle [F]little [C]star'")
        return
    head = ""
    if title or by or any(meta):
        info = ", ".join(item for item in meta if item)
        head = (
            '<div class="hm-cs-head">'
            + (f'<div class="hm-cs-title">{doc.inline(title, line_)}</div>' if title else "")
            + (f'<div class="hm-cs-by">{doc.inline(by, line_)}</div>' if by else "")
            + (f'<div class="hm-cs-meta">{esc(info)}</div>' if info else "")
            + "</div>"
        )
    parts = "".join(f'<div class="hm-cs-block">{"".join(block)}</div>' for block in blocks)
    doc.emit(f'<div class="hm-chordsheet">{head}{parts}</div>')


def chord_line(doc, text_, line_):
    pieces = CHORD.split(text_)
    if len(pieces) == 1:
        return f'<div class="hm-cs-line hm-cs-plain">{doc.inline(text_, line_)}</div>'
    if not "".join(pieces[0::2]).strip():
        chords_ = "".join(f'<span class="hm-cs-chord">{esc(chord.strip())}</span>' for chord in pieces[1::2])
        return f'<div class="hm-cs-line hm-cs-only">{chords_}</div>'
    out = []
    if pieces[0]:
        out.append(f'<span class="hm-cs-seg"><span class="hm-cs-chord"></span><span class="hm-cs-words">{doc.inline(pieces[0], line_)}</span></span>')
    for index in range(1, len(pieces), 2):
        chord, words = pieces[index].strip(), pieces[index + 1] if index + 1 < len(pieces) else ""
        shown = doc.inline(words, line_) if words.strip() else ""
        tail = " " if words.endswith(" ") and shown and not shown.endswith(" ") else ""
        out.append(f'<span class="hm-cs-seg"><span class="hm-cs-chord">{esc(chord)}</span><span class="hm-cs-words">{shown}{tail}</span></span>')
    return f'<div class="hm-cs-line">{"".join(out)}</div>'


def artlabel(doc, body, line_):
    keys = {"artist", "life", "title", "date", "medium", "size", "collection", "credit", "number", "wrap", "width", "align"}
    opts, rest = options(doc, body, line_, keys)
    values = {key: (opts.get(key) or "").strip() for key in keys - {"wrap", "width", "align"}}
    classes, style = floated(doc, opts, line_, "40%")
    align = choice(doc, opts, "align", ("left", "center", "right"), "left", line_.where)
    opts.finish(keys)
    words = [ln.text for ln in body_lines([ln for ln in body if ln in rest or not ln.text.strip()])]
    if not values["artist"] and not values["title"]:
        doc.report.error(line_.where, "artlabel needs at least 'artist:' or 'title:'")
        return
    rows = []
    if values["artist"]:
        rows.append(f'<div class="hm-al-artist">{doc.inline(values["artist"], line_)}</div>')
    if values["life"]:
        life = re.sub(r"(?<=\d)\s*-\s*(?=\d)", "–", values["life"])
        rows.append(f'<div class="hm-al-life">{doc.inline(life, line_)}</div>')
    if values["title"]:
        dated = f', {doc.inline(values["date"], line_)}' if values["date"] else ""
        rows.append(f'<div class="hm-al-work"><i>{doc.inline(values["title"], line_)}</i>{dated}</div>')
    elif values["date"]:
        rows.append(f'<div class="hm-al-work">{doc.inline(values["date"], line_)}</div>')
    for key in ("medium", "size"):
        if values[key]:
            rows.append(f'<div class="hm-al-detail">{doc.inline(values[key], line_)}</div>')
    for key in ("collection", "credit", "number"):
        if values[key]:
            rows.append(f'<div class="hm-al-credit">{doc.inline(values[key], line_)}</div>')
    if "".join(words).strip():
        rows.append(f'<div class="hm-al-text">{doc.sub_html([ln for ln in body if ln in rest], line_)}</div>')
    side = "" if align == "left" or classes else f" hm-al-{align}"
    doc.emit(f'<div class="hm-artlabel{classes}{side}"{style}>{"".join(rows)}</div>')


def premises(doc, body, line_):
    keys = {"title", "therefore", "numbers"}
    opts, rest = options(doc, body, line_, keys)
    title = (opts.get("title") or "").strip()
    mark = THEREFORE[choice(doc, opts, "therefore", tuple(THEREFORE), "symbol", line_.where)]
    style = choice(doc, opts, "numbers", ("brackets", "p", "none"), "brackets", line_.where)
    opts.finish(keys)
    rows, count, premise = [], 0, 0
    for ln in rest:
        stripped = ln.text.strip()
        claim, _, why = stripped.partition(" | ")
        found = CONCLUSION.match(claim)
        is_end = bool(found)
        claim = claim[found.end():].strip() if is_end else PREMISE.sub("", claim)
        if is_end and mark.endswith(", ") and claim[:1].isupper() and not claim[1:2].isupper():
            claim = claim[:1].lower() + claim[1:]
        count += 1
        if style == "p":
            if is_end:
                label = "C"
            else:
                premise += 1
                label = f"P{premise}"
        else:
            label = f"({count})" if style == "brackets" else ""
        rows.append(
            f'<div class="hm-ar-row{" hm-ar-end" if is_end else ""}"><span class="hm-ar-n">{esc(label)}</span>'
            f'<span class="hm-ar-claim">{esc(mark) if is_end else ""}{doc.inline(claim.strip(), line_)}</span>'
            f'<span class="hm-ar-why">{doc.inline(why.strip(), line_)}</span></div>'
        )
    if not rows:
        doc.report.error(line_.where, "premises needs one claim per line and a conclusion starting with 'C:'")
        return
    top = f'<div class="hm-ar-title">{doc.inline(title, line_)}</div>' if title else ""
    doc.emit(f'<div class="hm-argument{" hm-ar-plain" if style == "none" else ""}">{top}{"".join(rows)}</div>')
