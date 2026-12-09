import argparse
import base64
import html
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build  # noqa: E402
from lib import fonts  # noqa: E402
from lib.inline import display_inline  # noqa: E402
from lib.inline import plain as source_plain  # noqa: E402
from lib.parse import END_WORDS, FRONT_WORDS, compile_text, page_lang  # noqa: E402

CHART_WIDTH = 400
QUOTE_WORDS = 36
DENSITIES = {"less": 0, "balanced": 2, "more": 3}
THEMES = {
    "midnight": {
        "tone": "dark",
        "bg": "#15172a",
        "quote": "#dfe3fb",
        "glow": "rgba(98,113,187,.55)",
        "ink": "#eef0fb",
        "soft": "#c9cdea",
        "mute": "#8f97c0",
        "foot": "#6c7299",
        "accent": "#9ea9f0",
        "mark": "#ffe45c",
        "grid": "#2c3156",
        "axis": "#aab1d8",
        "card": "#ffffff",
        "edge": "rgba(255,255,255,.08)",
        "series": ["#8b97ec", "#ffe45c", "#6fd6c3", "#f49a7a", "#c39af0", "#eef0fb", "#5fb4f0", "#d9b48c"],
    },
    "paper": {
        "tone": "light",
        "bg": "#fdfcf9",
        "quote": "#1b1d2b",
        "glow": "rgba(98,113,187,.16)",
        "ink": "#1b1d2b",
        "soft": "#454a62",
        "mute": "#7a7f96",
        "foot": "#9a9eb0",
        "accent": "#5866c4",
        "mark": "#6271bb",
        "grid": "#e7e5de",
        "axis": "#4a4f60",
        "card": "#ffffff",
        "edge": "rgba(27,29,43,.09)",
        "series": ["#5866c4", "#e0a100", "#2f9e8a", "#c2415c", "#8a5cc4", "#1b1d2b", "#2f6fd6", "#a0705a"],
    },
    "sand": {
        "tone": "light",
        "bg": "#f4efe6",
        "quote": "#2b2118",
        "glow": "rgba(181,82,59,.13)",
        "ink": "#2b2118",
        "soft": "#5a4a3c",
        "mute": "#8a7766",
        "foot": "#a39282",
        "accent": "#b5523b",
        "mark": "#b5523b",
        "grid": "#e0d6c5",
        "axis": "#5a4a3c",
        "card": "#fffdf8",
        "edge": "rgba(43,33,24,.10)",
        "series": ["#b5523b", "#3f6e8c", "#c99a2e", "#5e7d4f", "#7d4f8c", "#2b2118", "#2a8a8a", "#8c6a4f"],
    },
    "forest": {
        "tone": "dark",
        "bg": "#0f2a24",
        "quote": "#dcefe4",
        "glow": "rgba(127,212,155,.24)",
        "ink": "#ecf6f0",
        "soft": "#c3dccf",
        "mute": "#8fb3a2",
        "foot": "#6f9585",
        "accent": "#7fd49b",
        "mark": "#7fd49b",
        "grid": "#24443b",
        "axis": "#a9c9b9",
        "card": "#ffffff",
        "edge": "rgba(255,255,255,.08)",
        "series": ["#7fd49b", "#ffd86b", "#7cc4f0", "#f29e7d", "#c3a6f0", "#ecf6f0", "#5fd0c8", "#d9c08c"],
    },
}
ENGINE_COLOURS = {
    "#141414": "axis",
    "#5d5d58": "mute",
    "#e3e3dc": "grid",
    "#fff": "bg",
    "#ffffff": "bg",
}
ENGINE_SERIES = ["#1f4e79", "#c0392b", "#2e7d32", "#d98200", "#6a3d9a", "#141414", "#0e8a8a", "#8c564b"]
FACES = [
    ("Slide Serif", "lora", [(500, "normal"), (600, "normal"), (700, "normal"), (400, "italic"), (500, "italic")]),
    ("Slide Sans", "montserrat", [(400, "normal"), (500, "normal"), (600, "normal"), (700, "normal")]),
]
TAG = re.compile(r"<!--[\s\S]*?-->|<(/?)([a-zA-Z][\w:-]*)\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*?(/?)>")
VOID = {"img", "br", "hr", "meta", "link", "col", "source", "input", "wbr", "area", "base", "embed", "param", "track"}
ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "st", "vs", "etc", "e.g", "i.e", "cf", "ca", "c", "no", "p", "pp", "fig", "vol", "ed", "eds", "al", "approx"}
SENTENCE_END = re.compile(r"[.!?][\"”’)]*(?=\s+(?:<[^>]+>)*[\"“‘(]?[A-Z0-9])")
COUNTER = re.compile(r"(?i)\b(evaluat|counter|limitation|critic|objection|alternative|rebuttal)")
LABELLED = re.compile(r"^\s*(?:<(?:strong|b)>)?\s*(claim|thesis|argument|main argument|position)\s*:\s*(?:</(?:strong|b)>)?\s*", re.I)
INLINE_QUOTE = re.compile(r"[\"“]([^\"“”<]{25,320})[\"”]")


def plain(fragment):
    text = re.sub(r"<!--WC-SKIP-->[\s\S]*?<!--/WC-SKIP-->", "", fragment)
    text = re.sub(r"<br\s*/?>", " ", text)
    text = re.sub(r"<!--[\s\S]*?-->|<[^>]+>", "", text)
    return " ".join(html.unescape(text).split())


def word_total(fragment):
    return len(plain(fragment).split())


def children(fragment):
    found, depth, start = [], 0, 0
    for match in TAG.finditer(fragment):
        if match.group(2) is None:
            continue
        name = match.group(2).lower()
        if match.group(1):
            depth -= 1
            if depth == 0:
                found.append((name, fragment[start : match.end()]))
            depth = max(depth, 0)
        elif name in VOID or match.group(3):
            if depth == 0:
                found.append((name, match.group(0)))
        else:
            if depth == 0:
                start = match.start()
            depth += 1
    return found


def opening(fragment):
    match = re.match(r"<[^>]+>", fragment)
    return match.group(0) if match else ""


def classes(fragment):
    match = re.search(r'\sclass="([^"]*)"', opening(fragment))
    return set(match.group(1).split()) if match else set()


def inner(fragment):
    start = fragment.find(">") + 1
    end = fragment.rfind("</")
    return fragment[start:end] if end > start else ""


def balance(fragment):
    stack, keep = [], []
    tags = list(re.finditer(r"<(/?)(em|i|strong|b|sub|sup|u)>", fragment))
    for index, match in enumerate(tags):
        if match.group(1):
            if stack and stack[-1][0] == match.group(2):
                keep.append(stack.pop()[1])
                keep.append(index)
        else:
            stack.append((match.group(2), index))
    out, at = [], 0
    for index, match in enumerate(tags):
        out.append(fragment[at : match.start()])
        if index in keep:
            out.append(match.group(0))
        at = match.end()
    out.append(fragment[at:])
    return "".join(out)


def tidy(fragment, cites=False):
    text = re.sub(r'<sup class="fnr"[\s\S]*?</sup>', "", fragment)
    text = re.sub(r"<!--WC-SKIP-->[\s\S]*?<!--/WC-SKIP-->", "", text)
    text = re.sub(r'\s*\(\s*<a class="xref"[^>]*>[^<]*</a>[^()]*\)', "", text)
    if not cites:
        text = re.sub(r"(?:^|\s+)<!--cite-->[\s\S]*?<!--/cite-->", "", text)
    text = re.sub(r"<br\s*/?>", " ", text)
    text = re.sub(r"<!--[\s\S]*?-->", "", text)
    text = re.sub(r'<a class="xref"[^>]*>([^<]*)</a>', r"<u>\g<1></u>", text)
    text = re.sub(r"<(?!/?(?:em|i|strong|b|sub|sup|u)>)[^>]+>", "", text)
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    return balance(" ".join(text.split()))


def sentences(fragment):
    found, start = [], 0
    for match in SENTENCE_END.finditer(fragment):
        before = re.sub(r"<[^>]+>", "", fragment[start : match.start()]).split()
        word = before[-1].lower().rstrip(".") if before else ""
        if word in ABBREVIATIONS or (len(word) == 1 and word.isalpha()):
            continue
        found.append(fragment[start : match.end()].strip())
        start = match.end()
    tail = fragment[start:].strip()
    if tail:
        found.append(tail)
    return [balance(item) for item in found if item]


def pointer(sentence):
    return "<u>" in sentence


def shorten(sentence, limit):
    if word_total(sentence) <= limit:
        return sentence
    text = plain(sentence)
    words = text.split()
    for mark in (";", ":"):
        head = text.split(mark, 1)[0]
        if mark in text and 6 <= len(head.split()) <= limit:
            return html.escape(head.rstrip(" ,") + ".", quote=False)
    for mark in (", which", ", because", ", but", ", and", ", while", ", so", ","):
        at = text.find(mark)
        if at > 0 and 8 <= len(text[:at].split()) <= limit:
            return html.escape(text[:at].rstrip(" ,") + "…", quote=False)
    return html.escape(" ".join(words[: limit - 2]).rstrip(" ,;:") + "…", quote=False)


def heading_text(fragment):
    text = re.sub(r'<span class="(?:num|pn|hw)"[^>]*>[\s\S]*?</span>', "", inner(fragment))
    return plain(text)


def caption_parts(fragment):
    caption = re.search(r"<figcaption[^>]*>([\s\S]*?)</figcaption>", fragment)
    text = ""
    if caption:
        text = plain(re.sub(r'<b class="lab">[\s\S]*?</b>', "", caption.group(1))).rstrip(".")
    source = re.search(r'<div class="src">([\s\S]*?)</div>', fragment)
    credit = plain(re.sub(r"<i>\s*Source:?\s*</i>", "", source.group(1))) if source else ""
    return text, credit


def visual_of(fragment):
    marks = classes(fragment)
    caption, credit = caption_parts(fragment)
    body = re.sub(r"<figcaption[\s\S]*?</figcaption>", "", fragment)
    body = re.sub(r'<div class="src">[\s\S]*?</div>', "", body)
    images = re.findall(r'<img\b[^>]*\ssrc="([^"]+)"', body)
    if "chart" in marks:
        svg = re.search(r"<svg[\s\S]*</svg>", body)
        if svg:
            return {"kind": "chart", "html": svg.group(0), "caption": caption, "credit": credit}
    if images and not re.search(r"<svg|<table", body):
        subs = [plain(item) for item in re.findall(r'<div class="sub">([\s\S]*?)</div>', body)]
        return {"kind": "photo", "images": images, "subs": subs, "caption": caption, "credit": credit}
    kind = "table" if "tbl" in marks else "card"
    body = re.sub(r'^(<figure\b[^>]*?)\sstyle="[^"]*"', r"\1", body)
    return {"kind": kind, "html": body, "caption": caption, "credit": credit}


def quote_of(blocks):
    for name, fragment in blocks:
        if name == "blockquote":
            cite = re.search(r"<!--cite-->([\s\S]*?)<!--/cite-->", fragment)
            who = plain(cite.group(1)).strip(" ()") if cite else ""
            text = " ".join(tidy(inner(p)) for n, p in children(inner(fragment)) if n == "p") or tidy(inner(fragment))
            words = text.strip().strip('"“”').split()
            if len(words) > QUOTE_WORDS:
                words = words[: QUOTE_WORDS - 2] + [words[QUOTE_WORDS - 2].rstrip(",;:.") + "…"]
            if words:
                return {"text": balance(" ".join(words)), "who": who}
    for name, fragment in blocks:
        if name != "p":
            continue
        body = inner(fragment)
        for match in INLINE_QUOTE.finditer(body):
            words = match.group(1).split()
            if len(words) < 6:
                continue
            after = re.match(r"\s*<!--cite-->([\s\S]*?)<!--/cite-->", body[match.end() :])
            before = list(re.finditer(r"(\S+)<!--cite-->([\s\S]*?)<!--/cite-->", body[: match.start()]))
            who = ""
            if after:
                who = plain(after.group(1)).strip(" ()")
            elif before:
                year = plain(before[-1].group(2)).strip(" ()")
                who = f"{plain(before[-1].group(1))}, {year}" if re.fullmatch(r"[\d, a-z.]+", year) else year
            if who or len(words) >= 8:
                return {"text": html.escape(" ".join(words), quote=False), "who": who}
    return None


def section_parts(fragment):
    blocks = children(fragment)
    head = next((f for n, f in blocks if n == "h1"), "")
    paragraphs = [tidy(inner(f)) for n, f in blocks if n == "p" and "ref" not in classes(f)]
    notes = [tidy(inner(f), True) for n, f in blocks if n == "p" and "ref" not in classes(f)]
    subheads = [heading_text(f) for n, f in blocks if n == "h2"]
    figures = [f for n, f in blocks if n == "figure"]
    chosen = next((f for f in figures if "tbl" not in classes(f)), figures[0] if figures else None)
    boxes = [tidy(inner(f)) for n, f in blocks if n == "div" and "box" in classes(f)]
    refs = [tidy(inner(f)) for f in re.findall(r'<p class="ref"[^>]*>[\s\S]*?</p>', fragment)]
    return {
        "id": (re.search(r'\sid="([^"]+)"', opening(head)) or [None, ""])[1],
        "title": heading_text(head),
        "paragraphs": [p for p in paragraphs if p],
        "notes": [p for p in notes if p],
        "subheads": subheads,
        "visual": visual_of(chosen) if chosen else None,
        "quote": quote_of(blocks),
        "boxes": [re.sub(r"^<p>|</p>$", "", b) for b in boxes],
        "refs": refs,
    }


def sections_of(body):
    found = []
    for match in re.finditer(r'<section class="sec[^"]*">([\s\S]*?)</section>', body):
        part = section_parts(match.group(1))
        low = part["title"].lower()
        if not part["title"] or part["id"] == "contents":
            continue
        part["role"] = "end" if low.startswith(END_WORDS) else "front" if low in FRONT_WORDS else "body"
        if part["role"] == "body" and low.startswith(("introduction", "intro")):
            part["role"] = "intro"
        if part["role"] == "body" and low.startswith(("conclusion", "concluding", "summary and conclusion")):
            part["role"] = "conclusion"
        found.append(part)
    return found


def key_sentence(paragraphs, minimum=6):
    for paragraph in paragraphs:
        for sentence in sentences(paragraph):
            if word_total(sentence) >= minimum and not pointer(sentence):
                return sentence
    return paragraphs[0] if paragraphs else ""


def bullets_of(part, count):
    if count <= 0:
        return []
    if len(part["subheads"]) >= 2:
        return [html.escape(text, quote=False) for text in part["subheads"][:count]]
    picked = []
    pools = [[s for s in sentences(p) if word_total(s) >= 8 and not pointer(s)] for p in part["paragraphs"]]
    if not any(pools):
        pools = [[s for s in sentences(p) if word_total(s) >= 4 and not pointer(s)] for p in part["paragraphs"]]
    for pool in pools:
        if pool and len(picked) < count:
            picked.append(pool.pop(0))
    for pool in pools:
        while pool and len(picked) < count:
            picked.append(pool.pop(0))
    return [shorten(item, 24) for item in picked]


def load_board(essay):
    path = essay.with_name(f"{essay.stem}.board.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    nodes = [node for node in data.get("nodes", []) if isinstance(node, dict)] if isinstance(data, dict) else []
    return nodes or None


def data_visual(node, labels):
    rows = [[html.escape(str(row[0])), html.escape(str(row[1]))] for row in node.get("rows", []) if isinstance(row, list) and len(row) >= 2][:12]
    if not rows:
        return None
    unit = html.escape(str(node.get("unit") or "").strip())
    head = f"<tr><th></th><th>{unit[:1].upper() + unit[1:] if unit else 'Value'}</th></tr>"
    body = "".join(f"<tr><td>{label}</td><td>{value}</td></tr>" for label, value in rows)
    ref = str(node.get("ref") or "").lstrip("@")
    return {
        "kind": "table",
        "html": f'<table class="pipe"><thead>{head}</thead><tbody>{body}</tbody></table>',
        "caption": source_plain(node.get("text", "")),
        "credit": labels.get(ref, ""),
    }


def board_plan(nodes, labels):
    def position(node):
        return (float(node.get("y") or 0), float(node.get("x") or 0))

    thesis = next((n for n in nodes if n.get("kind") == "thesis" and str(n.get("text", "")).strip()), None)
    points = sorted((n for n in nodes if n.get("kind") in {"claim", "counter"} and str(n.get("text", "")).strip()), key=position)
    out = []
    for point in points:
        quote = next((n for n in sorted(nodes, key=position) if n.get("kind") == "quote" and n.get("parent") == point.get("id")), None)
        cite = ""
        if quote:
            ref = str(quote.get("ref") or "").lstrip("@")
            source = next((n for n in nodes if n.get("kind") == "source" and n.get("parent") == quote.get("id")), None)
            cite = labels.get(ref) or (str(source.get("text", "")).strip() if source else "") or ref
        data = next(
            (n for n in sorted(nodes, key=position) if n.get("kind") == "data" and n.get("parent") == point.get("id") and isinstance(n.get("rows"), list)), None
        )
        out.append(
            {
                "kind": point.get("kind"),
                "data": data_visual(data, labels) if data else None,
                "text": source_plain(point["text"]),
                "ref": str(point.get("ref") or "").strip(),
                "quote": {"text": html.escape(str(quote["text"]).strip().strip('"“”'), quote=False), "who": cite} if quote else None,
            }
        )
    return (source_plain(thesis["text"]) if thesis else ""), out


def compile_essay(essay):
    compiler, head, body, title, report = compile_text(essay)
    if report.errors:
        count = len(report.errors)
        raise ValueError(f"Fix {'this problem' if count == 1 else f'these {count} problems'} first, then export again.")
    for job in compiler.jobs:
        if job["kind"] == "chart":
            job["spec"]["width"] = CHART_WIDTH
    body = compiler.run_jobs(body, fonts.parse_family(compiler.cfg["font"])[0])
    return compiler, body, title


def cite_label(entry):
    who = entry.authors[0] if entry.authors else None
    name = (who.org or f"{who.given} {who.family}".strip()) if who else ""
    title = plain(entry.get("title"))
    if name and title and len(title) <= 44:
        return f"{name}, {title}"
    if name:
        return f"{name} ({entry.year})" if entry.year else name
    return title


def plan_deck(essay, density):
    compiler, body, title = compile_essay(essay)
    cfg = compiler.cfg
    parts = sections_of(body)
    labels = {key: cite_label(entry) for key, entry in getattr(compiler, "bib_entries", {}).items()}
    board = load_board(essay)
    board_thesis, points = board_plan(board, labels) if board else ("", [])
    count = DENSITIES[density]
    question = source_plain(cfg.get("question", ""))
    boxes = [box for part in parts for box in part["boxes"]]
    claimed = next((LABELLED.sub("", box, count=1) for box in boxes if LABELLED.match(box)), "")
    deck = []
    thesis, thesis_kind = "", "THESIS"
    if board_thesis:
        thesis = html.escape(board_thesis, quote=False)
    elif claimed:
        thesis = claimed[:1].upper() + claimed[1:]
    elif question:
        thesis, thesis_kind = display_inline(cfg.get("question", "")), "RESEARCH QUESTION"
    elif boxes:
        thesis = boxes[0]
    subtitle = source_plain(cfg.get("subtitle", "")) or (question if question and thesis_kind != "RESEARCH QUESTION" else "")
    byline = " · ".join(source_plain(cfg.get(key, "")) for key in ("author", "date") if source_plain(cfg.get(key, "")))
    deck.append(
        {
            "kind": "title",
            "kicker": source_plain(cfg.get("subject", "")).upper(),
            "title": html.escape(title, quote=False),
            "subtitle": html.escape(subtitle, quote=False),
            "byline": html.escape(byline, quote=False),
            "notes": [title, source_plain(cfg.get("subject", "")), question],
            "outline": title,
        }
    )
    if thesis:
        deck.append({"kind": "thesis", "kicker": thesis_kind, "text": thesis, "notes": [plain(thesis)], "outline": thesis_kind.capitalize()})
    body_parts = [part for part in parts if part["role"] == "body"]
    claims = {}
    unplaced = []
    for point in points:
        target = next((p for p in body_parts if point["ref"] and point["ref"].lower() in {p["id"].lower(), p["title"].lower()}), None)
        if target is not None and id(target) not in claims:
            claims[id(target)] = point
        else:
            unplaced.append(point)
    for part in body_parts:
        if id(part) not in claims and unplaced:
            claims[id(part)] = unplaced.pop(0)
    number = 0
    sources = None
    for part in parts:
        if part["role"] == "end":
            if part["refs"] and sources is None:
                sources = part
            continue
        if part["role"] == "front":
            continue
        notes = [plain(p) for p in part["notes"]]
        visual = part["visual"]
        if visual:
            notes.append(f"Visual: {visual['caption']}" if visual["caption"] else "Visual from the document.")
        if part["role"] in {"intro", "conclusion"}:
            statement = key_sentence(part["paragraphs"], 8 if part["role"] == "conclusion" else 6)
            extra = []
            if count >= 3:
                rest = [s for p in part["paragraphs"] for s in sentences(p) if s != statement and word_total(s) >= 6 and not pointer(s)]
                extra = [shorten(s, 26) for s in rest[:1]]
            deck.append(
                {
                    "kind": part["role"],
                    "kicker": part["title"].upper() if len(part["title"]) <= 28 else part["role"].upper(),
                    "statement": shorten(statement, 40),
                    "extra": extra,
                    "visual": visual,
                    "notes": notes,
                    "outline": part["title"],
                }
            )
            continue
        number += 1
        point = claims.get(id(part))
        label = "SECTION"
        if point:
            label = "COUNTERPOINT" if point["kind"] == "counter" else "CLAIM"
        elif COUNTER.search(part["title"]):
            label = "COUNTERPOINT"
        if point and point.get("data"):
            visual = point["data"]
            notes.append(f"Data: {visual['caption']}" if visual["caption"] else "Data from the board.")
        quote = (point or {}).get("quote") or part["quote"]
        if quote:
            notes.append(f"Quote: {plain(quote['text'])}" + (f" ({quote['who']})" if quote["who"] else ""))
        headline = html.escape(point["text"], quote=False) if point else html.escape(part["title"], quote=False)
        lead = shorten(key_sentence(part["paragraphs"]), 34) if count == 0 else ""
        deck.append(
            {
                "kind": "point",
                "kicker": f"{number:02d} · {label}",
                "headline": headline,
                "lead": lead,
                "bullets": bullets_of(part, count),
                "quote": quote,
                "visual": visual,
                "notes": ([f"Section: {part['title']}"] if point else []) + notes,
                "outline": plain(headline),
            }
        )
    if sources:
        refs = sources["refs"]
        size = 12
        chunks = [refs[i : i + size] for i in range(0, len(refs), size)]
        for index, chunk in enumerate(chunks):
            name = sources["title"] + (f" ({index + 1}/{len(chunks)})" if len(chunks) > 1 else "")
            deck.append(
                {
                    "kind": "sources",
                    "kicker": "SOURCES",
                    "headline": html.escape(name, quote=False),
                    "refs": chunk,
                    "notes": [plain(ref) for ref in chunk],
                    "outline": name,
                }
            )
    return compiler, title, deck


def font_faces():
    rules = []
    for family, ident, styles in FACES:
        base = fonts.PACKAGES / ident / "files"
        if not base.is_dir():
            fonts.install(ident)
        for weight, style in styles:
            for subset in ("latin", "latin-ext"):
                path = base / f"{ident}-{subset}-{weight}-{style}.woff2"
                if path.is_file():
                    span = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
                    span = (
                        span
                        if subset == "latin"
                        else "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"
                    )
                    rules.append(
                        f"@font-face{{font-family:'{family}';font-style:{style};font-weight:{weight};font-display:block;"
                        f"src:url('{path.as_uri()}') format('woff2');unicode-range:{span}}}"
                    )
    return "\n".join(rules)


def recolour(svg, theme):
    palette = {key: theme[value] for key, value in ENGINE_COLOURS.items()}
    palette.update({colour: theme["series"][index] for index, colour in enumerate(ENGINE_SERIES) if colour != "#141414"})

    def swap(match):
        return match.group(1) + palette.get(match.group(2).lower(), match.group(2))

    svg = re.sub(r'((?:fill|stroke|stop-color|color)\s*[=:]\s*"?)(#[0-9a-fA-F]{3,6})\b', swap, svg)
    head = opening(svg)
    cleaned = re.sub(r'\s(?:width|height|style)="[^"]*"', "", head)
    cleaned = cleaned[:-1] + ' style="width:100%;height:100%;display:block;font-size:12px;font-family:var(--essay-font)">'
    return cleaned + svg[len(head) :]


def essay_css(cfg):
    css = (HERE / "essay.css").read_text(encoding="utf-8")
    for extra in sorted((HERE / "css").glob("*.css")):
        css += "\n" + extra.read_text(encoding="utf-8")
    css += "\n" + build.settings_css(cfg, cfg.get("font") or "Cambria")
    css = re.sub(r"@page[^{]*\{[^}]*\}", "", css)
    css = re.sub(r"(^|[}\s,]):root\b", r"\1:scope", css)
    css = re.sub(r"(^|[}\s,])body\b(?=[^{}]*\{)", r"\1:scope", css)
    return f"@scope (.ess) {{\n{css}\n}}"


def visual_html(visual, theme, bleed=False):
    if not visual:
        return ""
    label = f'<div class="vlab">{html.escape(visual["caption"])}</div>' if visual["caption"] else ""
    credit = f'<div class="vsrc one">{html.escape(visual["credit"])}</div>' if visual["credit"] else ""
    if visual["kind"] == "photo" and bleed:
        return f'<div class="bleed"><img src="{visual["images"][0]}" alt=""><div class="fade"></div>{credit}</div>'
    if visual["kind"] == "photo":
        frames = []
        for index, src in enumerate(visual["images"][:3]):
            sub = visual["subs"][index] if index < len(visual["subs"]) else ""
            sub = re.sub(r"^\([a-z]\)\s*", "", sub)
            note = f'<div class="psub">{html.escape(sub)}</div>' if sub and len(visual["images"]) > 1 else ""
            frames.append(f'<div class="pf"><img src="{src}" alt="">{note}</div>')
        stage = f'<div class="stage photos">{"".join(frames)}</div>'
    elif visual["kind"] == "chart":
        stage = f'<div class="stage chart">{recolour(visual["html"], theme)}</div>'
    else:
        stage = f'<div class="stage card"><div class="ess">{visual["html"]}</div></div>'
    return f'<div class="vis">{label}{stage}{credit}</div>'


def slide_html(slide, index, total, title, theme):
    kind = slide["kind"]
    foot = f'<div class="foot"><span class="one ft">{html.escape(title)}</span><span class="pg">{index} / {total}</span></div>'
    if kind == "title":
        kicker = f'<div class="kick">{html.escape(slide["kicker"])}</div>' if slide["kicker"] else ""
        sub = f'<div class="sub">{slide["subtitle"]}</div>' if slide["subtitle"] else ""
        by = f'<div class="by one">{slide["byline"]}</div>' if slide["byline"] else ""
        return f'<section class="slide s-title"><div class="col fit"><div class="bar"></div>{kicker}<div class="hl">{slide["title"]}</div>{sub}</div>{by}</section>'
    if kind == "thesis":
        return (
            f'<section class="slide s-thesis"><div class="col fit"><div class="kick">{html.escape(slide["kicker"])}</div>'
            f'<div class="statement">{slide["text"]}</div></div>{foot}</section>'
        )
    if kind in {"intro", "conclusion"}:
        visual = slide["visual"]
        bleed = bool(visual and visual["kind"] == "photo")
        extra = "".join(f'<div class="lead drop">{item}</div>' for item in slide["extra"])
        art = visual_html(visual, theme, bleed)
        layout = "bled" if bleed else "split" if visual else "solo"
        text = f'<div class="col fit"><div class="kick">{html.escape(slide["kicker"])}</div><div class="statement">{slide["statement"]}</div>{extra}</div>'
        grid = f'<div class="grid">{text}{"" if bleed else art}</div>'
        return f'<section class="slide s-light {layout}">{art if bleed else ""}{grid}{foot}</section>'
    if kind == "sources":
        many = " two" if len(slide["refs"]) > 5 else ""
        refs = "".join(f'<div class="ref">{ref}</div>' for ref in slide["refs"])
        return (
            f'<section class="slide s-sources"><div class="col fit"><div class="kick">{slide["kicker"]}</div>'
            f'<div class="hl">{slide["headline"]}</div><div class="refs{many}">{refs}</div></div>{foot}</section>'
        )
    parts = [f'<div class="kick">{html.escape(slide["kicker"])}</div>', f'<div class="hl">{slide["headline"]}</div>']
    if slide["lead"]:
        parts.append(f'<div class="lead drop">{slide["lead"]}</div>')
    if slide["bullets"]:
        parts.append('<ul class="pts">' + "".join(f'<li class="drop">{item}</li>' for item in slide["bullets"]) + "</ul>")
    if slide["quote"]:
        who = f'<div class="who">{html.escape(slide["quote"]["who"])}</div>' if slide["quote"]["who"] else ""
        parts.append(f'<div class="qt drop"><div class="q">“{slide["quote"]["text"]}”</div>{who}</div>')
    layout = "split" if slide["visual"] else "solo"
    return (
        f'<section class="slide s-point {layout}"><div class="grid"><div class="col fit">{"".join(parts)}</div>'
        f'{visual_html(slide["visual"], theme)}</div>{foot}</section>'
    )


def deck_html(deck, title, theme_name, cfg):
    theme = THEMES[theme_name]
    tokens = "".join(f"--{key}:{value};" for key, value in theme.items() if isinstance(value, str))
    font = fonts.parse_family(cfg.get("font") or "Cambria")[0]
    root = f":root{{{tokens}--fadeedge:{theme['bg']}b3;--essay-font:'{font}',Cambria,Georgia,serif}}"
    total = len(deck)
    slides_markup = "\n".join(slide_html(slide, index, total, title, theme) for index, slide in enumerate(deck, 1))
    style = (HERE / "slides.css").read_text(encoding="utf-8")
    script = (HERE / "slides.js").read_text(encoding="utf-8")
    return (
        f'<!doctype html>\n<html lang="{page_lang(cfg)}">\n<head><meta charset="utf-8"><title>{html.escape(title)}</title>'
        f'<meta name="numbers" content="text">'
        f"<style>{font_faces()}</style>\n<style>{essay_css(cfg)}</style>\n<style>{root}\n{style}</style>"
        f"<script>{script}</script></head>\n<body class=\"{theme['tone']}\">\n<div class=\"glow\"></div>\n{slides_markup}\n</body>\n</html>\n"
    )


def print_deck(page, pdf):
    from lib import cdp

    session = cdp.SESSION
    with session.lock:
        for attempt in range(2):
            try:
                if not session.alive():
                    session.stop()
                    session.start()
                session.events.clear()
                session.send("Emulation.setEmulatedMedia", {"media": "print"})
                try:
                    session.send("Page.navigate", {"url": page.as_uri()})
                    session.wait("Page.loadEventFired")
                    found = session.send("Runtime.evaluate", {"expression": "window.deckReady", "awaitPromise": True, "returnByValue": True})
                    if "exceptionDetails" in found:
                        raise RuntimeError(str(found["exceptionDetails"].get("text", "fit failed")))
                    result = session.send(
                        "Page.printToPDF",
                        {"preferCSSPageSize": True, "printBackground": True, "displayHeaderFooter": False, "transferMode": "ReturnAsBase64"},
                    )
                finally:
                    session.send("Emulation.setEmulatedMedia", {"media": ""})
                Path(pdf).write_bytes(base64.b64decode(result["data"]))
                return list(found.get("result", {}).get("value") or [])
            except Exception:
                session.stop()
                if attempt:
                    raise


def notes_text(deck):
    blocks = []
    for index, slide in enumerate(deck, 1):
        lines = [f"Slide {index}: {slide['outline']}"]
        lines += [line for line in slide["notes"] if line]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def finish_pdf(pdf, title, deck):
    import pymupdf

    finished = pdf.with_name(pdf.stem + ".tmp.pdf")
    with pymupdf.open(pdf) as doc:
        doc.set_metadata({"title": title, "author": "", "creator": "", "producer": ""})
        doc.set_toc([[1, slide["outline"][:120] or f"Slide {index}", index] for index, slide in enumerate(deck, 1) if index <= len(doc)])
        doc.save(finished, garbage=3, deflate=True)
        count = len(doc)
    shutil.move(finished, pdf)
    return count


def build_slides(essay_path, out_pdf, theme="midnight", density="balanced"):
    essay = Path(essay_path).resolve()
    if not essay.is_file():
        raise ValueError(f"File not found: {essay}")
    theme = theme if theme in THEMES else "midnight"
    density = density if density in DENSITIES else "balanced"
    out_pdf = Path(out_pdf).resolve()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    compiler, title, deck = plan_deck(essay, density)
    work = Path(tempfile.mkdtemp(prefix="essay-slides-"))
    try:
        source, printable = work / "deck.html", work / "deck.print.html"
        source.write_text(deck_html(deck, title, theme, compiler.cfg), encoding="utf-8")
        (work / "pages.json").write_text("{}", encoding="utf-8")
        build.render(source, printable, "final", work / "pages.json")
        raw = work / "deck.pdf"
        try:
            problems = print_deck(printable, raw)
        except Exception:
            build.print_pdf_cli(printable, raw)
            problems = None
        shutil.copyfile(raw, out_pdf)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    count = finish_pdf(out_pdf, title, deck)
    notes = out_pdf.with_name(f"{essay.stem}.slides-notes.txt")
    notes.write_text(notes_text(deck), encoding="utf-8")
    return {"path": out_pdf, "slides": count, "notes": notes, "overflow": problems, "outline": [slide["outline"] for slide in deck]}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Turn a document into a slide deck PDF.")
    parser.add_argument("essay", metavar="document")
    parser.add_argument("output", nargs="?")
    parser.add_argument("--theme", default="midnight", choices=sorted(THEMES))
    parser.add_argument("--density", default="balanced", choices=list(DENSITIES))
    args = parser.parse_args()
    essay = Path(args.essay).resolve()
    output = Path(args.output) if args.output else essay.with_name(f"{essay.stem} - Slides.pdf")
    try:
        done = build_slides(essay, output, args.theme, args.density)
    except ValueError as error:
        sys.exit(str(error))
    for problem in done["overflow"] or []:
        print(f"warning: {problem}")
    print(f"{done['slides']} slides -> {done['path']}")


if __name__ == "__main__":
    main()
