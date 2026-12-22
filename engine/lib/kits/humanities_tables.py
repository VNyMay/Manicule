import re

from .drawing import parse_number
from .humanities_svg import MINUS, attr, choice, esc, key_value, num, options

STYLES = ("classic", "grid", "striped", "minimal")
BASE_KEYS = {"caption", "id", "source", "style", "size", "heads", "note"}
GROUP = re.compile(r"^#+\s*(.*)$")
XSAMPA = {
    "a": "a", "b": "b", "b_<": "ɓ", "c": "c", "d": "d", "d`": "ɖ", "d_<": "ɗ", "e": "e", "f": "f", "g": "ɡ", "g_<": "ɠ",
    "h": "h", "h\\": "ɦ", "i": "i", "j": "j", "j\\": "ʝ", "k": "k", "l": "l", "l`": "ɭ", "l\\": "ɺ", "m": "m", "n": "n",
    "n`": "ɳ", "o": "o", "p": "p", "p\\": "ɸ", "q": "q", "r": "r", "r`": "ɽ", "r\\": "ɹ", "r\\`": "ɻ", "s": "s", "s`": "ʂ",
    "s\\": "ɕ", "t": "t", "t`": "ʈ", "u": "u", "v": "v", "v\\": "ʋ", "w": "w", "x": "x", "x\\": "ɧ", "y": "y", "z": "z",
    "z`": "ʐ", "z\\": "ʑ", "A": "ɑ", "B": "β", "B\\": "ʙ", "C": "ç", "D": "ð", "E": "ɛ", "F": "ɱ", "G": "ɣ", "G\\": "ɢ",
    "G\\_<": "ʛ", "H": "ɥ", "H\\": "ʜ", "I": "ɪ", "I\\": "ᵻ", "J": "ɲ", "J\\": "ɟ", "J\\_<": "ʄ", "K": "ɬ", "K\\": "ɮ",
    "L": "ʎ", "L\\": "ʟ", "M": "ɯ", "M\\": "ɰ", "N": "ŋ", "N\\": "ɴ", "O": "ɔ", "O\\": "ʘ", "P": "ʋ", "Q": "ɒ", "R": "ʁ",
    "R\\": "ʀ", "S": "ʃ", "T": "θ", "U": "ʊ", "U\\": "ᵿ", "V": "ʌ", "W": "ʍ", "X": "χ", "X\\": "ħ", "Y": "ʏ", "Z": "ʒ",
    ".": ".", '"': "ˈ", "%": "ˌ", "'": "ʲ", ":": "ː", ":\\": "ˑ", "@": "ə", "@\\": "ɘ", "@`": "ɚ", "{": "æ", "}": "ʉ",
    "1": "ɨ", "2": "ø", "3": "ɜ", "3\\": "ɞ", "4": "ɾ", "5": "ɫ", "6": "ɐ", "7": "ɤ", "8": "ɵ", "9": "œ", "&": "ɶ",
    "?": "ʔ", "?\\": "ʕ", "<\\": "ʢ", ">\\": "ʡ", "!\\": "ǃ", "|\\": "ǀ", "||": "‖", "|\\|\\": "ǁ", "=\\": "ǂ", "-\\": "‿",
    "~": "̃", "_~": "̃", "=": "̩", "_=": "̩", "_0": "̥", "_h": "ʰ", "_w": "ʷ", "_j": "ʲ",
    "_G": "ˠ", "_?\\": "ˤ", "_>": "ʼ", "_d": "̪", "_t": "̤", "_k": "̰", "_v": "̬", "_^": "̯",
    "_}": "̚", '_"': "̈", "_+": "̟", "_-": "̠", "_r": "̝", "_o": "̞", "_A": "̘",
    "_q": "̙", "_O": "̹", "_c": "̜", "_a": "̺", "_m": "̻", "_N": "̼", "_x": "̽",
    "_e": "̴", "_n": "ⁿ", "_l": "ˡ", "_X": "̆", "_F": "̂", "_R": "̌", "`": "˞",
}
XSAMPA_KEYS = sorted(XSAMPA, key=len, reverse=True)


def from_xsampa(source):
    out, at = [], 0
    while at < len(source):
        for key in XSAMPA_KEYS:
            if source.startswith(key, at):
                out.append(XSAMPA[key])
                at += len(key)
                break
        else:
            out.append(source[at])
            at += 1
    return "".join(out)


def cells_of(content):
    if not content.strip():
        return []
    parts = [part.strip() for part in content.strip().split("|")]
    return parts[:-1] if len(parts) > 1 and not parts[-1] else parts


def heads_of(opts, default):
    given = opts.get("heads")
    if not given:
        return list(default)
    names = [part.strip() for part in re.split(r"\s*[|,\u060c]\s*", given)]
    return [names[index] if index < len(names) and names[index] else default[index] if index < len(default) else "" for index in range(max(len(default), len(names)))]


def emit_table(doc, opts, line_, head, rows, kind, keys, widths=None, foot=None, after=""):
    style = choice(doc, opts, "style", STYLES, "classic", line_.where)
    size = {"small": " sm", "tiny": " xs"}.get((opts.get("size") or "").strip().lower(), "")
    spans = sum(span for _, _, span in head) if head else 0
    group_width = max([spans, 1] + [len(cells) for tag, cells in rows if tag == "row"])
    out = []
    if widths:
        out.append("<colgroup>" + "".join(f'<col style="width:{w}">' for w in widths) + "</colgroup>")
    if head:
        out.append("<thead><tr>" + "".join(f'<th{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}{f" colspan={chr(34)}{span}{chr(34)}" if span > 1 else ""}>{body}</th>' for body, cls, span in head) + "</tr></thead>")
    out.append("<tbody>")
    first = True
    for tag, cells in rows:
        if tag == "group":
            out.append(f'<tr class="hm-group"><td colspan="{group_width}">{cells}</td></tr>')
            first = True
            continue
        mark = ' class="first"' if first and any(t == "group" for t, _ in rows) else ""
        first = False
        out.append(f"<tr{mark}>" + "".join(f'<td{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{body}</td>' for body, cls in cells) + "</tr>")
    out.append("</tbody>")
    if foot:
        out.append("<tfoot>" + "".join("<tr>" + "".join(f'<td{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{body}</td>' for body, cls in row) + "</tr>" for row in foot) + "</tfoot>")
    breakable = " breakable" if len(rows) > 12 else ""
    anchor, cap, _ = doc.caption("tbl", opts, line_)
    source = doc.source_line(opts, line_)
    note = f'<div class="src">{doc.inline(opts.get("note"), line_)}</div>' if opts.get("note") else ""
    opts.finish(keys)
    doc.emit(
        f'<figure class="tbl hm-tbl{breakable}" id="{anchor}">{cap}<table class="data table-{style}{size} hm-{kind}">'
        f'{"".join(out)}</table>{after}{source}{note}</figure>'
    )


def pair_rows(doc, rest, line_, width, first_bold=True, colon=True, groups=True):
    rows = []
    for ln in rest:
        stripped = ln.text.strip()
        heading = GROUP.match(stripped)
        if groups and heading:
            rows.append(("group", doc.inline(heading.group(1), line_)))
            continue
        if colon:
            name, content = key_value(stripped)
            if name is None:
                doc.report.error(ln.where, f"cannot read '{stripped[:50]}' (write 'Name: text | text')")
                continue
            cells = [name] + cells_of(content)
        else:
            cells = cells_of(stripped)
        if len(cells) > width:
            doc.report.error(ln.where, f"this row has {len(cells)} cells but the table has {width} columns")
            cells = cells[:width]
        cells += [""] * (width - len(cells))
        shown = [(doc.inline(cell, line_), "hm-key" if index == 0 and first_bold else "") for index, cell in enumerate(cells)]
        rows.append(("row", shown))
    return rows


def head_cells(doc, names, line_):
    return [(doc.inline(name, line_), "", 1) for name in names]


def simple_table(doc, body, line_, kind, defaults, colon=True, first_bold=True, extra=frozenset()):
    keys = BASE_KEYS | set(extra)
    opts, rest = options(doc, body, line_, keys)
    names = heads_of(opts, defaults)
    rows = pair_rows(doc, rest, line_, len(names), first_bold, colon)
    if not any(tag == "row" for tag, _ in rows):
        doc.report.error(line_.where, f"{kind} needs at least one row")
        return
    emit_table(doc, opts, line_, head_cells(doc, names, line_), rows, kind, keys)


def historiography(doc, body, line_):
    simple_table(doc, body, line_, "historiography", ["Historian", "Argument", "Evidence"])


def perspectives(doc, body, line_):
    simple_table(doc, body, line_, "perspectives", ["Perspective", "View", "Reason"])


def visualanalysis(doc, body, line_):
    simple_table(doc, body, line_, "visualanalysis", ["Element", "Observation"])


def quotebank(doc, body, line_):
    keys = BASE_KEYS
    opts, rest = options(doc, body, line_, keys)
    names = heads_of(opts, ["Quotation", "Where", "Technique", "Effect"])
    used = max([len(cells_of(ln.text.strip())) for ln in rest if not GROUP.match(ln.text.strip())] or [0])
    if not used:
        doc.report.error(line_.where, "quotebank needs rows like '\"Fair is foul\" | Act 1 | Paradox | Sets the mood'")
        return
    width = min(max(used, 2), len(names))
    rows = pair_rows(doc, rest, line_, width, first_bold=False, colon=False)
    rows = [(tag, [(body_, "hm-quote" if index == 0 else cls) for index, (body_, cls) in enumerate(cells)]) if tag == "row" else (tag, cells) for tag, cells in rows]
    emit_table(doc, opts, line_, head_cells(doc, names[:width], line_), rows, "quotebank", keys)


def translation(doc, body, line_):
    keys = BASE_KEYS
    opts, rest = options(doc, body, line_, keys)
    names = heads_of(opts, ["Original", "Literal", "Idiomatic"])
    rows = pair_rows(doc, rest, line_, len(names), first_bold=False, colon=False)
    if not any(tag == "row" for tag, _ in rows):
        doc.report.error(line_.where, "translation needs rows like 'Il pleut des cordes | It rains ropes | It is pouring'")
        return
    rows = [(tag, [(body_, "hm-orig" if index == 0 else cls) for index, (body_, cls) in enumerate(cells)]) if tag == "row" else (tag, cells) for tag, cells in rows]
    emit_table(doc, opts, line_, head_cells(doc, names, line_), rows, "translation", keys)


def declension(doc, body, line_):
    keys = BASE_KEYS | {"columns"}
    opts, rest = options(doc, body, line_, keys)
    columns = [part.strip() for part in re.split(r"\s*[|,\u060c]\s*", opts.get("columns") or "Singular, Plural") if part.strip()]
    names = heads_of(opts, ["Case"])[:1] + columns
    rows = pair_rows(doc, rest, line_, len(names))
    if not any(tag == "row" for tag, _ in rows):
        doc.report.error(line_.where, "declension needs rows like 'Nominative: der Mann | die Männer'")
        return
    emit_table(doc, opts, line_, head_cells(doc, names, line_), rows, "declension", keys)


def ipa(doc, body, line_):
    keys = BASE_KEYS | {"brackets", "input"}
    opts, rest = options(doc, body, line_, keys)
    marks = {"slashes": ("/", "/"), "square": ("[", "]"), "none": ("", "")}[choice(doc, opts, "brackets", ("slashes", "square", "none"), "slashes", line_.where)]
    typed = choice(doc, opts, "input", ("ipa", "xsampa"), "ipa", line_.where)
    names = heads_of(opts, ["Word", "Pronunciation", "Meaning"])
    rows = []
    for ln in rest:
        stripped = ln.text.strip()
        heading = GROUP.match(stripped)
        if heading:
            rows.append(("group", doc.inline(heading.group(1), line_)))
            continue
        word, content = key_value(stripped)
        if word is None:
            doc.report.error(ln.where, f"cannot read '{stripped[:50]}' (write 'cat: kæt | a small animal')")
            continue
        parts = cells_of(content) or [""]
        sound = parts[0].strip().strip("/[]")
        if typed == "xsampa":
            sound = from_xsampa(sound)
        shown = f'<span class="hm-ipa">{esc(marks[0] + sound + marks[1])}</span>' if sound else ""
        meaning = doc.inline(" | ".join(parts[1:]), line_) if len(parts) > 1 else ""
        rows.append(("row", [(doc.inline(word, line_), "hm-key"), (shown, ""), (meaning, "")]))
    if not any(tag == "row" for tag, _ in rows):
        doc.report.error(line_.where, "ipa needs rows like 'thought: θɔːt | idea'")
        return
    if not any(cells[2][0] for tag, cells in rows if tag == "row"):
        rows = [(tag, cells[:2]) if tag == "row" else (tag, cells) for tag, cells in rows]
        names = names[:2]
    emit_table(doc, opts, line_, head_cells(doc, names, line_), rows, "ipa", keys)


def ranks(values, high_first):
    order = sorted(range(len(values)), key=lambda i: -values[i] if high_first else values[i])
    out = [0.0] * len(values)
    index = 0
    while index < len(order):
        end = index
        while end + 1 < len(order) and values[order[end + 1]] == values[order[index]]:
            end += 1
        shared = (index + end) / 2 + 1
        for k in range(index, end + 1):
            out[order[k]] = shared
        index = end + 1
    return out


def spearman(doc, body, line_):
    keys = BASE_KEYS | {"x", "y", "order"}
    opts, rest = options(doc, body, line_, keys)
    order = choice(doc, opts, "order", ("high", "low"), "high", line_.where)
    names, xs, ys = [], [], []
    for ln in rest:
        name, content = key_value(ln.text.strip())
        parts = [parse_number(p) for p in re.split(r"\s*[,|;\u060c\u061b]\s*", content or "") if p.strip()]
        if name is None or len(parts) != 2 or None in parts:
            doc.report.error(ln.where, f"cannot read '{ln.text.strip()[:50]}' (write 'Site 1: 12, 45')")
            continue
        names.append(name)
        xs.append(parts[0])
        ys.append(parts[1])
    count = len(names)
    if count < 3:
        doc.report.error(line_.where, "spearman needs at least three rows like 'Site 1: 12, 45'")
        return
    rx, ry = ranks(xs, order == "high"), ranks(ys, order == "high")
    gaps = [a - b for a, b in zip(rx, ry)]
    total = sum(g * g for g in gaps)
    rs = 1 - 6 * total / (count**3 - count)
    x_name, y_name = opts.get("x") or "x", opts.get("y") or "y"
    head = [
        (doc.inline(heads_of(opts, ["Site"])[0], line_), "", 1),
        (doc.inline(x_name, line_), "r", 1),
        ("Rank", "r", 1),
        (doc.inline(y_name, line_), "r", 1),
        ("Rank", "r", 1),
        ("<i>d</i>", "r", 1),
        ("<i>d</i>²", "r", 1),
    ]
    rows = []
    for index in range(count):
        rows.append(("row", [
            (doc.inline(names[index], line_), "hm-key"),
            (num(xs[index], 3), "r"),
            (num(rx[index], 1), "r"),
            (num(ys[index], 3), "r"),
            (num(ry[index], 1), "r"),
            (num(gaps[index], 1), "r"),
            (num(gaps[index] ** 2, 2), "r"),
        ]))
    foot = [[("", ""), ("", ""), ("", ""), ("", ""), ("", ""), ("Σ<i>d</i>²", "r"), (num(total, 2), "r")]]
    formula = (
        f'<div class="hm-calc"><i>r</i><sub>s</sub> = 1 {MINUS} 6Σ<i>d</i>² / (<i>n</i>³ {MINUS} <i>n</i>)'
        f' = 1 {MINUS} (6 × {num(total, 2)}) / ({count}³ {MINUS} {count}) = <b>{num(rs, 3)}</b></div>'
    )
    emit_table(doc, opts, line_, head, rows, "spearman", keys, foot=foot, after=formula)


def seconds(text_):
    match = re.fullmatch(r"\s*(?:(\d+):)?(\d{1,2}):(\d{2})\s*", text_ or "")
    if not match:
        return None
    hours, minutes, secs = match.groups()
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(secs)


def clock(total):
    hours, rest = divmod(int(total), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def setlist(doc, body, line_):
    keys = BASE_KEYS | {"total", "numbers"}
    opts, rest = options(doc, body, line_, keys)
    names = heads_of(opts, ["Title", "Key", "Tempo", "Length"])
    numbered = opts.flag("numbers", True)
    entries = []
    for ln in rest:
        stripped = ln.text.strip()
        heading = GROUP.match(stripped)
        if heading:
            entries.append(("group", heading.group(1)))
            continue
        cells = cells_of(stripped)
        if len(cells) > len(names):
            doc.report.error(ln.where, f"a set list row has at most {len(names)} parts: title | key | tempo | length")
            cells = cells[: len(names)]
        entries.append(("row", cells))
    rows_only = [cells for tag, cells in entries if tag == "row"]
    if not rows_only:
        doc.report.error(line_.where, "setlist needs rows like 'Blue Moon | G | 92 | 3:10'")
        return
    width = max(len(cells) for cells in rows_only)
    lengths = [seconds(cells[3]) if len(cells) > 3 and cells[3] else None for cells in rows_only]
    for cells, value in zip(rows_only, lengths):
        if len(cells) > 3 and cells[3] and value is None:
            doc.report.error(line_.where, f"length '{cells[3]}' must look like 3:45")
    rows, count = [], 0
    for tag, cells in entries:
        if tag == "group":
            rows.append(("group", doc.inline(cells, line_)))
            continue
        count += 1
        cells = cells + [""] * (width - len(cells))
        shown = [(f"{count}", "r hm-num")] if numbered else []
        shown += [(doc.inline(cell, line_), "r" if index == 3 or (index == 2 and parse_number(cell) is not None) else "") for index, cell in enumerate(cells)]
        rows.append(("row", shown))
    head = ([("", "r", 1)] if numbered else []) + [(doc.inline(name, line_), "r" if index >= 2 else "", 1) for index, name in enumerate(names[:width])]
    foot = None
    known = [value for value in lengths if value is not None]
    if width >= 4 and known and opts.flag("total", True):
        foot = [([("", "")] if numbered else []) + [("Total", "")] + [("", "")] * (width - 2) + [(clock(sum(known)), "r")]]
    emit_table(doc, opts, line_, head, rows, "setlist", keys, foot=foot)


def motifs(doc, body, line_):
    keys = BASE_KEYS | {"parts"}
    opts, rest = options(doc, body, line_, keys)
    parts = [part.strip() for part in re.split(r"\s*[|,\u060c]\s*", opts.get("parts") or "") if part.strip()]
    if not parts:
        doc.report.error(line_.where, "motifs needs 'parts: Act 1, Act 2, Act 3' (the chapters or acts across the top)")
        return
    lookup = {part.lower(): index for index, part in enumerate(parts)}
    rows, notes = [], False
    for ln in rest:
        stripped = ln.text.strip()
        heading = GROUP.match(stripped)
        if heading:
            rows.append(("group", doc.inline(heading.group(1), line_)))
            continue
        name, content = key_value(stripped)
        if name is None:
            doc.report.error(ln.where, f"cannot read '{stripped[:50]}' (write 'Ambition: 1, 3, 5+')")
            continue
        where, _, note = content.partition("|")
        marks = {}
        for token in [t.strip() for t in where.replace("\u060c", ",").split(",") if t.strip()]:
            strong = token.endswith("+")
            token = token.rstrip("+").strip()
            index = int(token) - 1 if token.isdigit() else lookup.get(token.lower())
            if index is None or not 0 <= index < len(parts):
                doc.report.error(ln.where, f"'{token}' is not one of the parts (use 1 to {len(parts)} or a part name)")
                continue
            marks[index] = marks.get(index, False) or strong
        notes = notes or bool(note.strip())
        cells = [(doc.inline(name, line_), "hm-key")]
        for index in range(len(parts)):
            dot = "" if index not in marks else f'<span class="hm-dot{" hm-strong" if marks[index] else ""}" title="{attr(parts[index])}"></span>'
            cells.append((dot, "c hm-mark"))
        cells.append((doc.inline(note.strip(), line_), "hm-note"))
        rows.append(("row", cells))
    if not any(tag == "row" for tag, _ in rows):
        doc.report.error(line_.where, "motifs needs rows like 'Ambition: 1, 3, 5+'")
        return
    if not notes:
        rows = [(tag, cells[:-1]) if tag == "row" else (tag, cells) for tag, cells in rows]
    names = heads_of(opts, ["Theme"])
    head = [(doc.inline(names[0], line_), "", 1)] + [(doc.inline(part, line_), "c", 1) for part in parts] + ([("Notes", "", 1)] if notes else [])
    emit_table(doc, opts, line_, head, rows, "motifs", keys)


def source_groups(doc, rest, line_):
    sources, current = [], None
    for ln in rest:
        stripped = ln.text.strip()
        heading = GROUP.match(stripped)
        if heading:
            current = {"title": heading.group(1).strip(), "rows": []}
            sources.append(current)
            continue
        name, content = key_value(stripped)
        if name is None:
            doc.report.error(ln.where, f"cannot read '{stripped[:50]}' (write 'Origin: ...' under a '# Source A' line)")
            continue
        if current is None:
            current = {"title": "", "rows": []}
            sources.append(current)
        current["rows"].append((name, content))
    return [item for item in sources if item["rows"]]


def sourceanalysis(doc, body, line_):
    keys = BASE_KEYS
    opts, rest = options(doc, body, line_, keys)
    sources = source_groups(doc, rest, line_)
    if not sources:
        doc.report.error(line_.where, "sourceanalysis needs a '# Source A: ...' line and rows like 'Origin: ...'")
        return
    aspects = []
    for item in sources:
        for name, _ in item["rows"]:
            if name.lower() not in [a.lower() for a in aspects]:
                aspects.append(name)
    titled = all(item["title"] for item in sources)
    if 2 <= len(sources) <= 3 and titled:
        head = [("", "", 1)] + [(doc.inline(item["title"], line_), "", 1) for item in sources]
        rows = []
        for aspect in aspects:
            cells = [(doc.inline(aspect, line_), "hm-key")]
            for item in sources:
                found = next((content for name, content in item["rows"] if name.lower() == aspect.lower()), "")
                cells.append((doc.inline(found, line_), ""))
            rows.append(("row", cells))
        share = 80 / len(sources)
        emit_table(doc, opts, line_, head, rows, "sources", keys, ["20%"] + [f"{share:.2f}%"] * len(sources))
        return
    rows = []
    for item in sources:
        if item["title"] and len(sources) > 1:
            rows.append(("group", doc.inline(item["title"], line_)))
        for name, content in item["rows"]:
            rows.append(("row", [(doc.inline(name, line_), "hm-key"), (doc.inline(content, line_), "")]))
    head = [(doc.inline(sources[0]["title"], line_), "", 2)] if len(sources) == 1 and sources[0]["title"] else None
    emit_table(doc, opts, line_, head, rows, "sources", keys, ["22%", "78%"])


def split_person(text_, pronouns):
    text_ = text_.strip()
    if "|" in text_:
        who, _, form = text_.partition("|")
        return who.strip(), form.strip()
    if not pronouns:
        return "", text_
    elided = re.match(r"^([A-Za-zÀ-ÿ]{1,3}['’])(\S.*)$", text_)
    if elided:
        return elided.group(1), elided.group(2)
    who, _, form = text_.partition(" ")
    return (who, form.strip()) if form.strip() else ("", who)


def common_stem(forms):
    words = [form for form in forms if form and " " not in form]
    if len(words) < 2 or len(words) != len([f for f in forms if f]):
        return ""
    stem = words[0]
    for word in words[1:]:
        while stem and not word.lower().startswith(stem.lower()):
            stem = stem[:-1]
    return stem if len(stem) >= 2 else ""


def show_form(form, stem, endings):
    if endings and stem and form.lower().startswith(stem.lower()) and len(form) > len(stem):
        return f'{esc(form[: len(stem)])}<b class="hm-end">{esc(form[len(stem):])}</b>'
    return esc(form)


def conjugation(doc, body, line_):
    keys = BASE_KEYS | {"verb", "tense", "stem", "endings", "pronouns"}
    opts, rest = options(doc, body, line_, keys)
    endings = opts.flag("endings", True)
    pronouns = opts.flag("pronouns", True)
    tenses, current = [], None
    for ln in rest:
        stripped = ln.text.strip()
        heading = GROUP.match(stripped)
        if heading:
            current = {"name": heading.group(1).strip(), "rows": []}
            tenses.append(current)
            continue
        if current is None:
            current = {"name": opts.get("tense") or "", "rows": []}
            tenses.append(current)
        current["rows"].append(split_person(stripped, pronouns))
    tenses = [tense for tense in tenses if tense["rows"]]
    if not tenses:
        doc.report.error(line_.where, "conjugation needs one form per line, like 'je parle'")
        return
    given = (opts.get("stem") or "").strip()
    for tense in tenses:
        tense["stem"] = given or common_stem([form for _, form in tense["rows"]])
    verb = doc.inline(opts.get("verb") or "", line_)
    if len(tenses) == 1 and len(tenses[0]["rows"]) == 6 and any(who for who, _ in tenses[0]["rows"]):
        tense = tenses[0]
        title = doc.inline(tense["name"], line_) if tense["name"] else ""
        words = [part for part in (f'<span class="hm-verb">{verb}</span>' if verb else "", f'<span class="hm-tense">{title}</span>' if title else "") if part]
        head = [(" ".join(words), "", 4)] if words else None
        rows = []
        for k in range(3):
            cells = []
            for who, form in (tense["rows"][k], tense["rows"][k + 3]):
                cells += [(esc(who), "hm-who"), (show_form(form, tense["stem"], endings), "hm-form")]
            rows.append(("row", cells))
        emit_table(doc, opts, line_, head, rows, "conjugation hm-pairs", keys)
        return
    count = max(len(tense["rows"]) for tense in tenses)
    base = tenses[0]["rows"]
    persons = [base[i][0] if i < len(base) else "" for i in range(count)]
    has_who = any(persons)
    head = []
    if verb or any(tense["name"] for tense in tenses):
        head = ([(f'<span class="hm-verb">{verb}</span>', "", 1)] if has_who else []) + [(doc.inline(tense["name"], line_), "", 1) for tense in tenses]
    rows = []
    for index in range(count):
        cells = [(esc(persons[index]), "hm-who")] if has_who else []
        for tense in tenses:
            if index >= len(tense["rows"]):
                cells.append(("", ""))
                continue
            who, form = tense["rows"][index]
            gap = "" if who.endswith(("'", "’")) else " "
            prefix = f'<span class="hm-who">{esc(who)}</span>{gap}' if who and who.lower() != persons[index].lower() else ""
            cells.append((prefix + show_form(form, tense["stem"], endings), "hm-form"))
        rows.append(("row", cells))
    emit_table(doc, opts, line_, head or None, rows, "conjugation", keys)
