import csv
import difflib
import html
import re
import sqlite3
from http import HTTPStatus

from .. import code as codemod
from ..tables import split_row
from ..util import resolve
from .svgcs import Bad
from .techbase import keys

DIFF_KEYS = keys("name", "lang", "language", "numbers", "context", "start")
COMPARE_KEYS = keys("name", "lang", "language", "numbers", "before", "after")
ANNOTATED_KEYS = keys("name", "lang", "language", "numbers", "start")
TREE_KEYS = keys("highlight")
SHORTCUT_KEYS = keys("platforms", "heads", "symbols")
COMMAND_KEYS = keys("heads")
ENDPOINT_KEYS = keys("method", "path", "auth")
SQL_KEYS = keys("data", "show", "rows", "tables", "name")
CHANGELOG_KEYS = keys()

SPLIT = re.compile(r"^\s*={3,}\s*$")
HUNK = re.compile(r"^@@+\s*-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s*@@+\s?(.*)$")
GIT_META = re.compile(r"^(diff --git|index [0-9a-f]|new file mode|deleted file mode|similarity index|rename (from|to)|old mode|new mode|Binary files)")
MARKER = re.compile(r"(?:\s*(?:#|//|--|;|%|'|/\*|<!--))?((?:\s*(?:\(\d+\)|<\d+>))+)\s*(?:\*/|-->)?\s*$")
NOTE = re.compile(r"^\s*(?:\((\d+)\)|<(\d+)>|(\d+)[.)])\s+(.*)$")
MINUS = "−"


def split_versions(lines, where):
    cut = [i for i, text in enumerate(lines) if SPLIT.match(text)]
    if not cut:
        return None
    if len(cut) > 1:
        raise Bad("use one line of === to separate the two versions", where)
    return lines[: cut[0]], lines[cut[0] + 1 :]


def trim(lines):
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    while lines and not lines[0].strip():
        lines = lines[1:]
    return lines


def language_of(job, name):
    return job.get("lang", "language") or None, name


def colour(texts, name, language):
    parts, label = codemod.highlight("\n".join(texts), name if not language else None, language)
    while len(parts) < len(texts):
        parts.append([])
    return parts, label


def bar(name, label, extra=""):
    return (
        f'<figcaption class="bar"><span class="dots3"><i></i><i></i><i></i></span>'
        f'<span class="fname">{html.escape(name)}</span>{extra}<span class="lang">{label}</span></figcaption>'
    )


def card(name, label, rows, kind, numbers=True, extra=""):
    short = len(rows) <= 12
    if len(rows) > 12:
        rows = ['<div class="cg">' + "".join(rows[:3]) + "</div>", *rows[3:-3], '<div class="cg">' + "".join(rows[-3:]) + "</div>"]
    classes = f"codecard nonum {kind}" + ("" if numbers else " nolines") + (" short" if short else "")
    return f'<figure class="{classes}">{bar(name, label, extra)}<pre class="code">{"".join(rows)}</pre></figure>'


def parse_diff(lines, start, where):
    files, current = [], None
    old_no = new_no = start
    index = 0
    while index < len(lines):
        text = lines[index].rstrip("\n")
        if GIT_META.match(text):
            index += 1
            continue
        if text.startswith("--- ") and index + 1 < len(lines) and lines[index + 1].startswith("+++ "):
            name = re.sub(r"^[ab]/", "", lines[index + 1][4:].split("\t")[0].strip())
            current = {"name": "" if name == "/dev/null" else name, "rows": []}
            files.append(current)
            index += 2
            continue
        if current is None:
            current = {"name": "", "rows": []}
            files.append(current)
        hunk = HUNK.match(text)
        if hunk:
            old_no, new_no = int(hunk.group(1)), int(hunk.group(3))
            current["rows"].append(("hunk", text, None, None))
        elif text.startswith("\\"):
            pass
        elif text.startswith("+"):
            current["rows"].append(("add", text[1:], None, new_no))
            new_no += 1
        elif text.startswith("-"):
            current["rows"].append(("del", text[1:], old_no, None))
            old_no += 1
        else:
            body = text[1:] if text.startswith(" ") else text
            current["rows"].append(("ctx", body, old_no, new_no))
            old_no += 1
            new_no += 1
        index += 1
    files = [item for item in files if item["rows"]]
    if not files or not any(row[0] in {"add", "del"} for item in files for row in item["rows"]):
        raise Bad("diff needs lines starting with + or -, or two versions separated by a line of ===", where)
    return files


def make_diff(before, after, context):
    made = list(difflib.unified_diff(before, after, lineterm="", n=context))
    return made[2:] if len(made) > 2 else made


def build_diff(job, args):
    texts = trim([ln.text for ln in job.raw])
    if not any(t.strip() for t in texts):
        raise Bad("diff needs lines starting with + or -, or two versions separated by a line of ===", job.where)
    versions = split_versions(texts, job.where)
    if versions:
        context = (job.get("context") or "3").strip().lower()
        size = 10**6 if context in {"all", "full", "whole"} else int(job.number("context", default=3))
        texts = make_diff(*versions, size)
        if not texts:
            raise Bad("the two versions are the same", job.where)
    start = int(job.number("start", default=1))
    numbers = job.flag("numbers", default=True)
    cards = []
    for item in parse_diff(texts, start, job.where):
        name = job.get("name") or item["name"] or args.strip() or "diff"
        language, guess = language_of(job, name)
        body = [row[1] for row in item["rows"] if row[0] != "hunk"]
        parts, label = colour(body, guess, language)
        added = sum(row[0] == "add" for row in item["rows"])
        removed = sum(row[0] == "del" for row in item["rows"])
        rows, at = [], 0
        hunks = [row for row in item["rows"] if row[0] == "hunk"]
        lone = len(hunks) == 1 and item["rows"][0][0] == "hunk" and (HUNK.match(hunks[0][1]) or [None, "1"])[1] in {"0", "1"}
        for kind, text, old, new in item["rows"]:
            if kind == "hunk" and lone:
                continue
            if kind == "hunk":
                found = HUNK.match(text)
                where = found.group(5).strip() if found else ""
                shown = f"Line {found.group(3)}" + (f" · {html.escape(where)}" if where else "") if found else ""
                rows.append(f'<div class="cl d-hunk"><span class="lc">{shown}</span></div>')
                continue
            sign = {"add": "+", "del": MINUS, "ctx": ""}[kind]
            gutter = f'<span class="ln">{old or ""}</span><span class="ln">{new or ""}</span>' if numbers else ""
            content = "".join(parts[at]) or "&#8203;"
            at += 1
            rows.append(f'<div class="cl d-{kind}">{gutter}<span class="dm">{sign}</span><span class="lc">{content}</span></div>')
        stats = f'<span class="dstat"><b>+{added}</b> <b>{MINUS}{removed}</b></span>'
        cards.append(card(name, html.escape(label), rows, "tdiff", numbers, stats))
    job.listing("".join(cards), "tdiff-list")


def build_compare(job, args):
    texts = [ln.text.rstrip() for ln in job.raw]
    versions = split_versions(texts, job.where)
    if not versions:
        raise Bad("codecompare needs the old code, a line of ===, then the new code", job.where)
    before, after = trim(versions[0]), trim(versions[1])
    if not before and not after:
        raise Bad("codecompare needs the old code, a line of ===, then the new code", job.where)
    name = job.get("name") or args.strip() or ""
    language = job.get("lang", "language") or None
    left, label = colour(before, name or None, language)
    right, _ = colour(after, name or None, language)
    numbers = job.flag("numbers", default=True)
    rows = []
    matcher = difflib.SequenceMatcher(a=before, b=after, autojunk=False)

    def side(parts, index, kind):
        if index is None:
            return '<div class="cc c-none"><span class="lc">&#8203;</span></div>'
        number = f'<span class="ln">{index + 1}</span>' if numbers else ""
        content = "".join(parts[index]) or "&#8203;"
        return f'<div class="cc c-{kind}">{number}<span class="lc">{content}</span></div>'

    for tag, a1, a2, b1, b2 in matcher.get_opcodes():
        size = max(a2 - a1, b2 - b1)
        for k in range(size):
            a = a1 + k if a1 + k < a2 else None
            b = b1 + k if b1 + k < b2 else None
            kind_a = "same" if tag == "equal" else "del"
            kind_b = "same" if tag == "equal" else "add"
            rows.append(f'<div class="crow">{side(left, a, kind_a)}{side(right, b, kind_b)}</div>')
    head_a = html.escape(job.get("before", default="Before"))
    head_b = html.escape(job.get("after", default="After"))
    shown = f" · {html.escape(name)}" if name else ""
    heads = f'<div class="crow chead"><div class="cc">{head_a}</div><div class="cc">{head_b}</div></div>'
    classes = "codecard nonum tcmp" + ("" if numbers else " nolines") + (" short" if len(rows) <= 12 else "")
    inner = f'<figure class="{classes}">{bar("Compare" + shown, html.escape(label))}<pre class="code">{heads}{"".join(rows)}</pre></figure>'
    job.listing(inner, "tcmp-list")


def marker_numbers(text):
    return [int(a or b) for a, b in re.findall(r"\((\d+)\)|<(\d+)>", text)]


def build_annotated(job, args):
    texts = [ln.text.rstrip() for ln in job.raw]
    versions = split_versions(texts, job.where)
    code_lines, note_lines = (versions[0], versions[1]) if versions else (texts, [])
    code_lines = trim(code_lines)
    if not code_lines:
        raise Bad("annotated code needs code with markers like # (1), then a line of ===, then the notes", job.where)
    marks, clean = {}, []
    for index, text in enumerate(code_lines):
        found = MARKER.search(text)
        if found and marker_numbers(found.group(1)):
            marks[index] = marker_numbers(found.group(1))
            text = text[: found.start()].rstrip()
        clean.append(text)
    notes, order = {}, []
    for text in note_lines:
        if not text.strip():
            continue
        found = NOTE.match(text)
        if found:
            number = int(found.group(1) or found.group(2) or found.group(3))
            notes[number] = found.group(4).strip()
            order.append(number)
        elif order and text[:1].isspace():
            notes[order[-1]] += " " + text.strip()
        elif not order:
            number = len(order) + 1
            notes[number] = text.strip()
            order.append(number)
        else:
            raise Bad(f"cannot read the note '{text.strip()[:40]}' (start each note with its number, like 1. or (1))", job.where)
    used = sorted({n for numbers in marks.values() for n in numbers})
    for number in used:
        if number not in notes:
            job.compiler.report.warn(job.where, f"marker ({number}) has no note under the === line")
    for number in order:
        if number not in used:
            job.compiler.report.warn(job.where, f"note {number} has no marker like ({number}) in the code")
    name = job.get("name") or args.strip() or ""
    language = job.get("lang", "language") or (args.strip() or None)
    try:
        parts, label = colour(clean, name or None, language)
    except Exception:
        parts, label = colour(clean, None, None)
    start = int(job.number("start", default=1))
    numbers = job.flag("numbers", default=True)
    rows = []
    for index, text in enumerate(clean):
        badge = "".join(f'<span class="cmk">{n}</span>' for n in marks.get(index, []))
        number = f'<span class="ln">{index + start}</span>' if numbers else ""
        content = "".join(parts[index]) or "&#8203;"
        rows.append(f'<div class="cl">{number}<span class="lc">{content}{badge}</span></div>')
    listed = "".join(
        f'<li><span class="cmk">{number}</span><span>{job.inline(notes[number])}</span></li>' for number in sorted(notes)
    )
    shown = name or (language or label or "code")
    inner = card(shown, html.escape(label), rows, "tann", numbers) + (f'<ol class="cnotes">{listed}</ol>' if listed else "")
    job.listing(inner, "tann-list")


BOX = re.compile(r"^((?:[│|]\s{1,3}|\s{2,4})*)(?:[├└`|][─\-]{1,3}\s?)")


def tree_rows(lines, where):
    rows, widths = [], []
    boxed = any(BOX.match(ln.text) for ln in lines)
    for ln in lines:
        raw = ln.text.rstrip().replace("\t", "    ")
        if not raw.strip():
            continue
        if boxed:
            found = BOX.match(raw)
            depth = (len(found.group(0)) // 4 + 1) if found else 0
            text = raw[found.end() :] if found else raw.strip()
        else:
            indent = len(raw) - len(raw.lstrip())
            while widths and indent < widths[-1]:
                widths.pop()
            if not widths or indent > widths[-1]:
                widths.append(indent)
            depth = len(widths) - 1
            text = raw.strip()
        text = re.sub(r"^[-*+]\s+", "", text)
        name, note = (re.split(r"\s+(?:#|//)\s+", text, maxsplit=1) + [""])[:2]
        rows.append({"depth": depth, "name": name.strip(), "note": note.strip()})
    if not rows:
        raise Bad("filetree needs one file or folder per line, indented under its folder", where)
    for index, row in enumerate(rows):
        after = rows[index + 1 :]
        row["folder"] = row["name"].endswith("/") or bool(after and after[0]["depth"] > row["depth"])
        row["last"] = True
        for other in after:
            if other["depth"] < row["depth"]:
                break
            if other["depth"] == row["depth"]:
                row["last"] = False
                break
    return rows


def build_filetree(job, args):
    rows = tree_rows(job.lines, job.where)
    wanted = {item.strip().rstrip("/").lower() for item in re.split(r"\s*,\s*", job.get("highlight") or "") if item.strip()}
    base = min(row["depth"] for row in rows)
    open_levels = []
    out = []
    for row in rows:
        depth = row["depth"] - base
        del open_levels[depth:]
        guides = []
        for level in range(depth):
            if level == depth - 1:
                guides.append('<i class="g g-end"></i>' if row["last"] else '<i class="g g-tee"></i>')
            else:
                guides.append('<i class="g g-pipe"></i>' if level + 1 < len(open_levels) and open_levels[level + 1] else '<i class="g"></i>')
        while len(open_levels) < depth:
            open_levels.append(False)
        open_levels.append(not row["last"])
        name = row["name"]
        shown = html.escape(name.rstrip("/")) + ("/" if row["folder"] else "")
        hit = name.rstrip("/").lower() in wanted
        cls = "ft-name" + (" dir" if row["folder"] else "") + (" hit" if hit else "")
        note = f'<span class="ft-note">{job.inline(row["note"])}</span>' if row["note"] else '<span class="ft-note"></span>'
        out.append(f'<span class="ft-path">{"".join(guides)}<span class="{cls}">{shown}</span></span>{note}')
    job.free_figure(f'<div class="ftree-wrap"><div class="ftree">{"".join(out)}</div></div>', "tfiletree")


KEY_NAMES = {
    "ctrl": "Ctrl", "control": "Ctrl", "cmd": "Cmd", "command": "Cmd", "alt": "Alt", "option": "Option", "opt": "Option",
    "shift": "Shift", "win": "Win", "windows": "Win", "super": "Super", "meta": "Meta", "fn": "Fn", "enter": "Enter",
    "return": "Return", "esc": "Esc", "escape": "Esc", "tab": "Tab", "space": "Space", "spacebar": "Space",
    "backspace": "Backspace", "del": "Delete", "delete": "Delete", "ins": "Insert", "insert": "Insert", "home": "Home",
    "end": "End", "pgup": "Page Up", "pageup": "Page Up", "pgdn": "Page Down", "pagedown": "Page Down",
    "up": "↑", "down": "↓", "left": "←", "right": "→", "plus": "+", "minus": "-", "capslock": "Caps Lock",
    "prtsc": "PrtSc", "printscreen": "PrtSc",
}
KEY_SYMBOLS = {"Cmd": "⌘", "Option": "⌥", "Shift": "⇧", "Ctrl": "⌃", "Return": "↩", "Enter": "↩"}


def key_name(text, symbols):
    word = text.strip()
    low = word.lower().replace(" ", "")
    name = KEY_NAMES.get(low) or (word.upper() if len(word) == 1 or re.fullmatch(r"f\d{1,2}", low) else word)
    return KEY_SYMBOLS.get(name, name) if symbols else name


def combo_html(text, symbols):
    parts = text.split("+")
    keys_, index = [], 0
    while index < len(parts):
        part = parts[index]
        if part.strip() == "" and index + 1 < len(parts) and parts[index + 1].strip() == "":
            keys_.append("+")
            index += 2
            continue
        if part.strip():
            keys_.append(part)
        index += 1
    joiner = "" if symbols else '<span class="kplus">+</span>'
    return joiner.join(f'<kbd class="key">{html.escape(key_name(k, symbols))}</kbd>' for k in keys_)


def keys_html(text, symbols):
    choices = [part for part in re.split(r"\s*,\s*|\s+or\s+", text.strip()) if part]
    shown = []
    for choice in choices:
        steps = [step for step in re.split(r"\s+(?=\S)", choice.strip()) if step]
        shown.append('<span class="kthen"> </span>'.join(combo_html(step, symbols) for step in steps))
    return '<span class="kor">or</span>'.join(f'<span class="kcombo">{item}</span>' for item in shown)


def colon_split(text):
    depth, quote = 0, ""
    for index, char in enumerate(text):
        if quote:
            if char == quote:
                quote = ""
            continue
        if char in "\"'`":
            quote = char
        elif char in "<[{(":
            depth += 1
        elif char in ">]})":
            depth = max(0, depth - 1)
        elif char == ":" and depth == 0 and text[index + 1 : index + 2] in (" ", "\t"):
            return text[:index].strip(), text[index + 1 :].strip()
    return None


def section_row(job, text, width):
    return ("first tsec", [(f"<b>{job.inline(text)}</b>", "tsec", f' colspan="{width}"')])


def build_shortcuts(job, args):
    platforms = [p.strip() for p in re.split(r"\s*[,|\u060c]\s*", job.get("platforms") or "") if p.strip()]
    symbols = job.flag("symbols")
    width = max(1, len(platforms))
    rows = []
    for ln in job.lines:
        text = ln.text.strip()
        if text.startswith("#"):
            rows.append(section_row(job, text.lstrip("#").strip(), width + 1))
            continue
        found = colon_split(text)
        if not found:
            raise Bad(f"cannot read '{text[:40]}' (write the keys, a colon, then what they do, like Ctrl+S: Save)", ln.where)
        combos, action = found
        sides = [part.strip() for part in combos.split("|")]
        if len(sides) > width:
            if platforms:
                raise Bad(f"'{text[:40]}' has {len(sides)} key columns but platforms lists {width}", ln.where)
            raise Bad(f"'{text[:40]}' has key columns for several platforms (add platforms: Windows, Mac)", ln.where)
        sides += [""] * (width - len(sides))
        cells = [(keys_html(side, symbols) if side else "", "kcell") for side in sides]
        rows.append(cells + [job.inline(action)])
    if not rows:
        raise Bad("shortcuts needs lines like Ctrl+S: Save", job.where)
    heads = [h.strip() for h in (job.get("heads") or "").replace("\u060c", ",").split(",") if h.strip()]
    head = heads if len(heads) == width + 1 else (platforms or ["Keys"]) + ["Action"]
    job.table([job.inline(h) for h in head], rows, cls="tkeys", wide=width > 1)


def command_html(text):
    shown = html.escape(text)
    shown = re.sub(r"&lt;([^&\s][^&]*?)&gt;", r'<i class="ph-arg">&lt;\1&gt;</i>', shown)
    return f'<code class="cmd">{shown}</code>'


def build_commands(job, args):
    rows = []
    for ln in job.lines:
        text = ln.text.strip()
        if text.startswith("# "):
            rows.append(section_row(job, text.lstrip("#").strip(), 2))
            continue
        found = colon_split(text) or (text, "")
        rows.append([(command_html(found[0]), "ccell"), job.inline(found[1])])
    if not rows:
        raise Bad("commands needs lines like git status: Show what has changed", job.where)
    heads = [h.strip() for h in (job.get("heads") or "Command, Description").replace("\u060c", ",").split(",") if h.strip()]
    if len(heads) != 2:
        raise Bad("heads needs two names, like Command, Description", job.where)
    job.table([job.inline(h) for h in heads], rows, cls="tcmds", wide=True)


METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE", "CONNECT"}
PARAM_HEADS = {1: ["Name"], 2: ["Name", "Description"], 3: ["Name", "Type", "Description"], 4: ["Name", "Type", "Required", "Description"], 5: ["Name", "In", "Type", "Required", "Description"]}


def path_html(path):
    shown = html.escape(path)
    shown = re.sub(r"(\{[^}/]+\}|:[A-Za-z_]\w*|&lt;[^&]+&gt;)", r"<b>\1</b>", shown)
    return f'<code class="ep-path">{shown}</code>'


def guess_language(text):
    first = text.lstrip()[:1]
    return "json" if first in "{[" else "xml" if first == "<" else None


def endpoint_sections(job):
    sections, current = [], {"kind": "about", "title": "", "lines": []}
    sections.append(current)
    for ln in job.raw:
        text = ln.text.rstrip()
        head = re.match(r"^\s*#{1,3}\s+(.*)$", text)
        if head:
            title = head.group(1).strip()
            low = title.lower()
            kind = "params" if re.match(r"^(param|parameters|query|path|headers?|fields?|body fields|arguments|form)", low) else "response" if low.startswith("response") else "request" if low.startswith(("request", "body", "example")) else "about"
            current = {"kind": kind, "title": title, "lines": []}
            sections.append(current)
            continue
        current["lines"].append(text)
    return sections


def status_text(title):
    found = re.search(r"\b([1-5]\d\d)\b", title)
    if not found:
        return title
    code = int(found.group(1))
    try:
        phrase = HTTPStatus(code).phrase
    except ValueError:
        phrase = ""
    rest = title[found.end() :].strip(" -·:")
    return f"{code} {rest or phrase}".strip()


def build_endpoint(job, args):
    words = args.split()
    method = (job.get("method") or (words[0] if words and words[0].upper() in METHODS else "GET")).strip().upper()
    path = (job.get("path") or " ".join(words[1:] if words and words[0].upper() in METHODS else words)).strip()
    if method not in METHODS:
        raise Bad(f"method must be one of: {', '.join(sorted(METHODS))} (not '{method}')", job.where)
    if not path:
        raise Bad("endpoint needs a path, like path: /users/{id}", job.where)
    parts = [f'<div class="ep-head"><span class="ep-method">{method}</span>{path_html(path)}</div>']
    if job.get("auth"):
        parts.append(f'<div class="ep-auth"><i>Authentication:</i> {job.inline(job.get("auth"))}</div>')
    for section in endpoint_sections(job):
        lines = trim(section["lines"])
        if section["kind"] == "about":
            if section["title"]:
                parts.append(f'<div class="ep-sec">{job.inline(section["title"])}</div>')
            paragraphs = [p for p in re.split(r"\n\s*\n", "\n".join(lines)) if p.strip()]
            parts.extend(f'<p class="ep-desc">{job.inline(" ".join(p.split()))}</p>' for p in paragraphs)
            continue
        if section["kind"] == "params":
            rows = [split_row(t) if "|" in t else list(colon_split(t) or (t.strip(), "")) for t in lines if t.strip()]
            if not rows:
                continue
            size = max(len(r) for r in rows)
            if size > 5:
                raise Bad("a parameter row has at most 5 parts: name | in | type | required | description", job.where)
            heads = PARAM_HEADS[size]
            body = []
            for row in rows:
                row = row + [""] * (size - len(row))
                cells = []
                for head, cell in zip(heads, row):
                    if head == "Name":
                        cells.append(f'<code class="cmd">{html.escape(cell)}</code>')
                    elif head == "Required":
                        cells.append("Yes" if cell.lower() in {"yes", "y", "true", "required", "1"} else "No" if cell.lower() in {"no", "n", "false", "optional", "0"} else job.inline(cell))
                    elif head == "Type":
                        cells.append(f"<i>{job.inline(cell)}</i>" if cell else "")
                    else:
                        cells.append(job.inline(cell))
                body.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
            parts.append(f'<div class="ep-sec">{job.inline(section["title"])}</div>')
            parts.append(f'<table class="data table-minimal ep-params"><thead><tr>{"".join(f"<th>{h}</th>" for h in heads)}</tr></thead><tbody>{"".join(body)}</tbody></table>')
            continue
        if not lines:
            continue
        text = "\n".join(lines)
        language = guess_language(text)
        colored, label = colour(lines, None, language)
        rows = [f'<div class="cl"><span class="lc">{"".join(p) or "&#8203;"}</span></div>' for p in colored]
        title = status_text(section["title"]) if section["kind"] == "response" else section["title"]
        parts.append(card(title, html.escape(label if language else ""), rows, "ep-code", False))
    job.listing(f'<div class="ep">{"".join(parts)}</div>', "tendpoint")


def sql_value(text):
    text = text.strip()
    if text == "" or text.upper() == "NULL":
        return None
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?(\d+\.\d*|\.\d+)([eE][-+]?\d+)?", text):
        return float(text)
    return text


def sql_type(values):
    seen = [v for v in values if v is not None]
    if seen and all(isinstance(v, int) for v in seen):
        return "INTEGER"
    if seen and all(isinstance(v, (int, float)) for v in seen):
        return "REAL"
    return "TEXT"


def sql_name(text):
    return '"' + text.replace('"', '""') + '"'


def load_table(conn, name, rows, where):
    if not rows:
        raise Bad(f"table {name} has no rows", where)
    head = [h.strip() or f"column{i + 1}" for i, h in enumerate(rows[0])]
    data = [[sql_value(c) for c in r] + [None] * (len(head) - len(r)) for r in rows[1:]]
    if any(len(r) > len(head) for r in data):
        raise Bad(f"a row of table {name} has more cells than its header", where)
    types = [sql_type([r[i] for r in data]) for i in range(len(head))]
    columns = ", ".join(f"{sql_name(h)} {t}" for h, t in zip(head, types))
    try:
        conn.execute(f"CREATE TABLE {sql_name(name)} ({columns})")
        conn.executemany(f"INSERT INTO {sql_name(name)} VALUES ({', '.join('?' * len(head))})", data)
    except sqlite3.Error as error:
        raise Bad(f"cannot make table {name}: {error}", where) from None
    return head, rows[1:]


def sql_parts(job):
    tables, sql, current = [], [], None
    for ln in job.raw:
        text = ln.text.rstrip()
        head = re.match(r"^\s*#\s+([A-Za-z_][\w ]*)\s*$", text)
        if head:
            current = {"name": head.group(1).strip().replace(" ", "_"), "rows": []}
            tables.append(current)
            continue
        if current is not None and text.strip().startswith("|"):
            cells = split_row(text)
            if all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells if c):
                continue
            current["rows"].append(cells)
            continue
        if text.strip():
            current = None
        sql.append(text)
    return tables, trim(sql)


def run_sql(conn, query, where):
    statements, buffer = [], ""
    for text in query:
        buffer += text + "\n"
        if sqlite3.complete_statement(buffer):
            statements.append(buffer.strip())
            buffer = ""
    if buffer.strip():
        statements.append(buffer.strip())
    result = None
    for statement in statements:
        try:
            cursor = conn.execute(statement)
        except sqlite3.Error as error:
            raise Bad(f"the query failed: {error}", where) from None
        if cursor.description:
            result = ([d[0] for d in cursor.description], cursor.fetchall())
        elif cursor.rowcount >= 0:
            result = (None, cursor.rowcount)
    return result


def cell_html(value):
    if value is None:
        return '<i class="null">NULL</i>', ""
    if isinstance(value, float):
        text = f"{value:.6g}" if abs(value) < 1e15 else str(value)
        return html.escape(text), "r"
    if isinstance(value, int):
        return str(value), "r"
    return html.escape(str(value)), ""


def result_table(head, rows, limit):
    shown = rows[:limit]
    aligns = [""] * len(head)
    body = []
    for row in shown:
        cells = []
        for index, value in enumerate(row):
            text, align = cell_html(value)
            if align:
                aligns[index] = "r"
            cells.append((text, align))
        body.append(cells)
    head_html = "".join(f'<th class="{aligns[i]}">{html.escape(h)}</th>' for i, h in enumerate(head))
    rows_html = "".join("<tr>" + "".join(f'<td class="{a}">{t}</td>' for t, a in cells) + "</tr>" for cells in body)
    more = len(rows) - len(shown)
    count = f"{len(rows)} row{'s' if len(rows) != 1 else ''}" + (f", first {len(shown)} shown" if more else "")
    return f'<table class="data table-classic sqlres"><thead><tr>{head_html}</tr></thead><tbody>{rows_html}</tbody></table>', count


def build_sql(job, args):
    tables, query = sql_parts(job)
    if not query:
        raise Bad("sql needs a query, like SELECT name FROM students;", job.where)
    show = (job.get("show") or "both").strip().lower()
    if show not in {"both", "query", "result"}:
        raise Bad("show must be one of: both, query, result", job.where)
    limit = int(job.number("rows", default=50))
    conn = sqlite3.connect(":memory:")
    shown_tables = []
    try:
        for name in [n.strip() for n in re.split(r"\s*,\s*", job.get("data") or "") if n.strip()]:
            path = resolve(name, job.compiler.bases)
            if path is None:
                raise Bad(f"data file not found: {name}", job.where)
            if path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
                source = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
                source.backup(conn)
                source.close()
            elif path.suffix.lower() in {".csv", ".tsv", ".txt"}:
                with open(path, newline="", encoding="utf-8-sig") as handle:
                    dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
                    rows = [r for r in csv.reader(handle, dialect) if any(c.strip() for c in r)]
                load_table(conn, re.sub(r"\W+", "_", path.stem), rows, job.where)
            else:
                raise Bad(f"data must be a .csv or .db file, not {path.name}", job.where)
        for table in tables:
            head, rows = load_table(conn, table["name"], table["rows"], job.where)
            shown_tables.append((table["name"], head, rows))
        result = run_sql(conn, query, job.where)
    finally:
        conn.close()
    parts = []
    if job.flag("tables") and shown_tables:
        for name, head, rows in shown_tables:
            table, _ = result_table(head, [[sql_value(c) for c in r] for r in rows], limit)
            parts.append(f'<div class="sql-in"><div class="sql-name">{html.escape(name)}</div>{table}</div>')
    if show in {"both", "query"}:
        colored, _ = colour(query, None, "sql")
        rows = [f'<div class="cl"><span class="ln">{i}</span><span class="lc">{"".join(p) or "&#8203;"}</span></div>' for i, p in enumerate(colored, 1)]
        parts.append(card(job.get("name") or "Query", "SQL", rows, "sqlq"))
    if show in {"both", "result"}:
        if result is None:
            raise Bad("the query returns nothing to show", job.where)
        head, rows = result
        if head is None:
            parts.append(f'<div class="sql-count">{rows} row{"s" if rows != 1 else ""} changed</div>')
        else:
            table, count = result_table(head, rows, limit)
            parts.append(f'<div class="sql-out">{table}<div class="sql-count">{count}</div></div>')
    job.listing("".join(parts), "tsql")


CHANGE_TYPES = ["added", "changed", "deprecated", "removed", "fixed", "security"]
CHANGE_WORDS = {"new": "added", "add": "added", "improved": "changed", "change": "changed", "fix": "fixed", "bug": "fixed", "bugfix": "fixed", "remove": "removed", "deprecate": "deprecated"}


def build_changelog(job, args):
    versions, current = [], None
    for ln in job.lines:
        text = ln.text.strip()
        head = re.match(r"^#{1,4}\s*(.+)$", text)
        if head:
            label = head.group(1).strip()
            found = re.match(r"^\[?([^\]\s]+)\]?\s*(?:[-–—(]\s*(.*?)\)?)?$", label)
            version, date = (found.group(1), (found.group(2) or "").strip()) if found else (label, "")
            current = {"version": version, "date": date, "items": {}}
            versions.append(current)
            continue
        if current is None:
            raise Bad("start the changelog with a version line, like ## 1.2.0 - 2024-05-01", ln.where)
        text = re.sub(r"^[-*+]\s+", "", text)
        found = re.match(r"^([A-Za-z]+)\s*:\s+(.*)$", text)
        kind = ""
        if found:
            word = found.group(1).lower()
            word = CHANGE_WORDS.get(word, word)
            if word in CHANGE_TYPES:
                kind, text = word, found.group(2)
        current["items"].setdefault(kind, []).append(text)
    if not versions:
        raise Bad("changelog needs a version line, like ## 1.2.0 - 2024-05-01", job.where)
    out = []
    for item in versions:
        date = f'<span class="cl-date">{job.inline(item["date"])}</span>' if item["date"] else ""
        groups = []
        for kind in [""] + CHANGE_TYPES:
            entries = item["items"].get(kind)
            if not entries:
                continue
            title = f'<div class="cl-type">{kind.capitalize()}</div>' if kind else ""
            groups.append(title + "<ul>" + "".join(f"<li>{job.inline(e)}</li>" for e in entries) + "</ul>")
        out.append(f'<div class="cl-ver"><div class="cl-head"><span class="cl-name">{job.inline(item["version"])}</span>{date}</div>{"".join(groups)}</div>')
    job.compiler.emit(f'<div class="tclog">{"".join(out)}</div>')
