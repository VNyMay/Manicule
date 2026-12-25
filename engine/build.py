import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import threading
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.modules.setdefault("pymupdf.layout", None)
sys.modules.setdefault("pymupdf4llm", None)

from lib import cdp, fonts, setup  # noqa: E402  (stdlib only, so it can install the rest first)
from lib.identity import identity, same  # noqa: E402
from lib.pdfkeys import page_key as content_key  # noqa: E402
from lib.setup import browser, browser_flags  # noqa: E402

MODULES = HERE / "node_modules"
KATEX_FONT = MODULES / "katex" / "dist" / "fonts" / "KaTeX_Main-Regular.ttf"
MONO = MODULES / "@fontsource" / "jetbrains-mono" / "files"
RELATION = re.compile(r"=|\\(?:lt|gt|geq|leq|neq|approx|in|to)\b")
PAPERS = {"a4": (210, 297), "a5": (148, 210), "letter": (215.9, 279.4), "legal": (215.9, 355.6)}


def paper_size(cfg):
    width, height = PAPERS.get(str(cfg.get("paper", "a4")).strip().lower(), PAPERS["a4"])
    if str(cfg.get("orientation", "")).strip().lower() == "landscape":
        return height, width
    return width, height


BAND = re.compile(r'<div class="fnb" data-b="(\d+)" data-n="([\d ]*)"( data-tail)?( data-hold="[\d ]+")?></div>')
BAND_BEFORE = re.compile(r'<div class="fnb" data-b="\d+" data-n="[\d ]*"( data-hold="[\d ]+")?></div>\s*$')
NOTE_PAGES = re.compile(r'<section class="fnm">[\s\S]*?</section>')
WORD_RX = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])|[^\W_][\w\u0300-\u036f\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed’'.\-]*")
NOTE_KEY = re.compile(r"\.FN\d+")
FRONT_KEYS = {"contents", "list-of-figures", "list-of-tables"}
BAND_BLUE, NOTE_BLUE = 254 / 255, 253 / 255
BAND_GAP = 6.0
LAYOUT_STEP = 0.75 / 64
NOTE_ROUNDS = 12
OFF = {"no", "off", "false"}
ROMAN = [
    (1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
    (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"),
]


def meta(src, name, default):
    match = re.search(rf'<meta name="{name}" content="([^"]*)"', src)
    return html.unescape(match.group(1)) if match else default


def mono_fonts():
    faces = []

    for weight, style in [(400, "normal"), (400, "italic"), (700, "normal")]:
        data = (MONO / f"jetbrains-mono-latin-{weight}-{style}.woff2").read_bytes()
        faces.append(
            "@font-face{font-family:'JetBrains Mono';"
            f"font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{base64.b64encode(data).decode()})"
            " format('woff2');}"
        )

    return "".join(faces)


def legacy_code(src, folder):
    from lib import code

    def card(match):
        path = folder / match.group(1).strip()
        parts, language = code.highlight(path.read_text(encoding="utf-8"), path.name)
        rows = [(n, p, False) for n, p in enumerate(parts, 1)]
        return code.card(path.name, f"{language} · {len(parts)} lines", rows)

    def run(match):
        label, *commands = match.group(1).strip("\n").split("\n")
        rows = code.terminal_rows([c.strip() for c in commands if c.strip()])
        return code.card("Terminal", label.strip(), rows, " term")

    src = re.sub(r"<!--@CODE ([\s\S]*?)@-->", card, src)
    return re.sub(r"<!--@RUN ([\s\S]*?)@-->", run, src)


def word_count(src):
    return body_words(NOTE_PAGES.sub(" ", src))


HEADING_TAG = re.compile(r"<h([1-3])\b([^>]*)>([\s\S]*?)</h\1>")


def section_words(src):
    found = [match for match in HEADING_TAG.finditer(src) if re.search(r'\sid="(?!contents"|list-of-figures"|list-of-tables")[^"]+"', match.group(2))]
    stop_all = src.find("</body>")
    stop_all = len(src) if stop_all < 0 else stop_all
    out = []
    spans = [(m.start(), src.find("<!--WC-END-->", m.end())) for m in re.finditer("<!--WC-START-->", src)]
    spans = [(a, b if b >= 0 else len(src)) for a, b in spans]
    for index, match in enumerate(found):
        level = int(match.group(1))
        stop = stop_all
        for later in found[index + 1:]:
            if int(later.group(1)) <= level:
                stop = later.start()
                break
        piece = src[match.start():stop].replace("<!--WC-START-->", " ").replace("<!--WC-END-->", " ")
        title = re.sub(r'<span class="(?:num|pn|mk)"[^>]*>[^<]*</span>', "", match.group(3))
        title = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
        classes = re.search(r'\sclass="([^"]*)"', match.group(2))
        out.append({
            "level": level,
            "title": title,
            "words": body_words(NOTE_PAGES.sub(" ", piece)),
            "start": match.start(),
            "tag_end": match.start() + len(f"<h{level}") + len(match.group(2)),
            "classes": set(classes.group(1).split()) if classes else set(),
            "counted": not spans or any(a < match.start() < b for a, b in spans),
        })
    return out


WORDS_ASKED = re.compile(r'<h[12]\b[^>]*\sclass="[^"]*\b(?:show)?words\b')


def mark_section_words(src, cfg):
    mode = cfg.get("contents-words", "").strip().lower()
    mode = {"yes": "sections", "on": "sections", "true": "sections"}.get(mode, mode)
    shown = cfg.get("heading-words", "").strip().lower()
    shown = {"yes": "sections", "on": "sections", "true": "sections"}.get(shown, shown)
    if {mode, shown}.isdisjoint({"all", "sections"}) and not WORDS_ASKED.search(src):
        return src
    sections = section_words(src)
    for item in reversed(sections):
        if item["level"] > 2:
            continue
        flags = item["classes"]
        show = "showwords" in flags or (item["counted"] and "hidewords" not in flags and (shown == "all" or (shown == "sections" and item["level"] == 1)))
        if show:
            close = src.find(f"</h{item['level']}>", item["tag_end"])
            if close > 0:
                count = item["words"]
                label = f'<!--WC-SKIP--><span class="hw"> - {count:,} {"word" if count == 1 else "words"}</span><!--/WC-SKIP-->'
                src = src[:close] + label + src[close:]
        wanted = item["counted"] and (mode == "all" or (mode == "sections" and item["level"] == 1))
        if "words" in flags or (wanted and "nowords" not in flags):
            src = src[:item["tag_end"]] + f' data-words="{item["words"]}"' + src[item["tag_end"]:]
    return src


def drop_notes(body):
    while (start := body.find('<div class="notes">')) >= 0:
        depth, at = 0, start
        for tag in re.finditer(r"<(/?)div\b", body[start:]):
            depth += -1 if tag.group(1) else 1
            if depth == 0:
                at = start + tag.end()
                break
        else:
            at = len(body)
        end = body.find(">", at)
        body = body[:start] + " " + body[end + 1 if end >= 0 else len(body):]
    return body


def body_words(src):
    if "<!--WC-START-->" in src:
        body = " ".join(part.split("<!--WC-END-->")[0] for part in src.split("<!--WC-START-->")[1:])
    else:
        body = src.split("<body", 1)[-1]
    body = drop_notes(body)
    for pattern in [
        r"<!--WC-SKIP-->[\s\S]*?<!--/WC-SKIP-->",
        r'<sup class="fnr"[^>]*>[\s\S]*?</sup>',
        r"<!--cite-->[\s\S]*?<!--/cite-->",
        r"<(table|figure|nav|style|script|svg)\b[\s\S]*?</\1>",
        r'<(div|p) class="(?:cap|src)[^"]*">[\s\S]*?</\1>',
        r'<span class="num"[^>]*>[^<]*</span>',
        r'<div class="eq[\s\S]*?</div>',
        r"\$\$[\s\S]+?\$\$",
    ]:
        body = re.sub(pattern, " ", body)
    body = re.sub(
        r"\$([^$]+?)\$",
        lambda m: " " if RELATION.search(m.group(1)) else " X ",
        body,
    )
    for pattern in [
        r"<span class=\"mk\"[^>]*>[^<]*</span>",
        r"<!--[\s\S]*?-->",
        r"\((?:[A-Za-z][^()]*?,\s*(?:\d{4}|n\.d\.)(?:;\s*)?)+\)",
        r"\([A-Z][\w.&'’ -]*? \d+(?:[–—-]\d+)?\)",
        r"<[^>]+>",
    ]:
        body = re.sub(pattern, " ", body)
    return len(WORD_RX.findall(html.unescape(body)))


def settings_css(cfg, font):
    def number(key, default):
        try:
            return float(cfg.get(key, default))
        except ValueError:
            return float(default)

    paper = paper_size(cfg)
    margin = number("margins", 25)
    # The design is drawn for 12 pt text and scales as a whole with `font-size` (11 by default), so headings,
    # captions, tables, code and spacing keep their proportions. Sizes given explicitly (caption-size, ...) are final pt.
    zoom = max(0.5, min(2.0, number("font-size", 11) / 12))

    def size(key, base):
        value = cfg.get(key, "").strip()
        try:
            return float(value) / zoom if value else base
        except ValueError:
            return base

    generic = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui"}

    def stack(value):
        name, rest = fonts.parse_family(value)
        return ",".join(n if n in generic else f'"{n}"' for n in [name, *rest] if n)

    extra = ""
    if cfg.get("heading-font", "").strip():
        extra += f'--hfont:{stack(cfg["heading-font"])};'
    if cfg.get("code-font", "").strip():
        extra += f'--cfont:{stack(cfg["code-font"])};'
    rules = [
        f'@page{{size:{paper[0]}mm {paper[1]}mm;margin:{margin}mm}}',
        f'@page land{{size:{paper[1]}mm {paper[0]}mm;margin:{margin}mm}}',
        f':root{{--font:{stack(font)};{extra}--fs:12pt;--lh:{number("line-spacing", 1.8)};'
        f'--cap:{size("caption-size", 10.5)}pt;--code:{size("code-size", 8.2)}pt;--tbl:{size("table-size", 10)}pt;'
        f'--accent:{cfg.get("accent", "#1f4e79")};--body-h:{(paper[1] - 2 * margin) / zoom}mm;--m:{margin}mm;--page-w:{paper[0]}mm;--page-h:{paper[1]}mm}}',
    ]
    if abs(zoom - 1) > 0.001:
        rules.append(f":root{{--z:{zoom:.4f}}}body{{zoom:{zoom:.4f}}}")
        rules.append(f".cover.cv{{zoom:{1 / zoom:.4f}}}")
    if cfg.get("justify", "yes").lower() in {"no", "off", "false"}:
        rules.append("p,li{text-align:start}")
    if cfg.get("look", "").strip().lower() == "classic":
        rules.append("body{font-variant-ligatures:none}")
    style = cfg.get("heading-style", "rule").lower()
    if style == "underline":
        rules.append(
            "h1,h2{font-weight:400;border-bottom:0;padding-bottom:0;text-decoration:underline;"
            "text-decoration-thickness:0.7pt;text-underline-offset:3.5pt}"
            f"h1{{font-size:{17 / zoom:.2f}pt;margin-bottom:14pt}}h2{{font-size:{14 / zoom:.2f}pt}}"
            ":root{--head-w:400;--cover-rule:0pt;--cover-pad:4pt}"
        )
    elif style == "plain":
        rules.append(
            f"h1,h2{{border-bottom:0;padding-bottom:0}}h1{{font-size:{17 / zoom:.2f}pt;margin-bottom:12pt}}"
            ":root{--cover-rule:0pt;--cover-pad:4pt}"
        )
    elif style == "accent":  # bold headings in the accent colour, no rules: the clean modern look
        rules.append(
            "h1,h2,h3{color:var(--accent)}"
            f"h1{{border-bottom:0;padding-bottom:0;margin:20pt 0 6pt;font-size:{15 / zoom:.2f}pt;line-height:1.3}}"
            f"h2{{margin:14pt 0 4pt;font-size:{12.5 / zoom:.2f}pt}}h3{{margin:10pt 0 2pt}}"
            "section.sec.flow{margin-top:0}"
            ":root{--head:var(--accent);--cover-rule:0pt;--cover-pad:4pt}"
        )
    elif style == "bold":
        rules.append(
            "h1,h2,h3{border-bottom:0;padding-bottom:0;font-weight:700;font-style:normal}"
            f"h1{{margin:18pt 0 6pt;font-size:{16 / zoom:.2f}pt}}h2{{margin:14pt 0 4pt;font-size:{13 / zoom:.2f}pt}}"
            f"h3{{margin:12pt 0 2pt;font-size:{11.5 / zoom:.2f}pt}}"
            "section.sec.flow{margin-top:0}"
            ":root{--cover-rule:0pt;--cover-pad:4pt}"
        )
    if cfg.get("heading-size", "").strip():
        heading = number("heading-size", 15)
        rules.append(f"h1{{font-size:{heading / zoom:.2f}pt}}h2{{font-size:{heading * 0.85 / zoom:.2f}pt}}")
    colour = cfg.get("heading-color", "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]+", colour or "-"):
        rules.append(f"h1,h2,h3{{color:{colour}}}:root{{--head:{colour}}}")
    if cfg.get("heading-align", "").strip().lower() in {"center", "centre", "right"}:
        rules.append(f"h1,h2{{text-align:{'right' if cfg['heading-align'].strip().lower() == 'right' else 'center'}}}")
    if cfg.get("heading-case", "").strip().lower() in {"upper", "caps", "uppercase"}:
        rules.append("h1,h2{text-transform:uppercase;letter-spacing:0.04em}")
    for key, tag, base in (("h2-size", "h2", 14), ("h3-size", "h3", 12)):
        if cfg.get(key, "").strip():
            rules.append(f"{tag}{{font-size:{number(key, base) / zoom:.2f}pt}}")
    if cfg.get("contents-depth", "").strip() == "1":
        rules.append(".toc a.l2{display:none}")
    if cfg.get("contents-numbers", "yes").strip().lower() in OFF:
        rules.append(".toc:not(.lof){--n1:0em;--n2:0em;--sub:1.6em}.toc:not(.lof) a .n{display:none}")
    if cfg.get("contents-dots", "yes").strip().lower() in OFF:
        rules.append(".toc .fill::before{visibility:hidden}")
    if cfg.get("caption-style", "bold").lower() == "italic":  # whole caption italic, like a Word document
        rules.append(".cap{font-style:italic}.cap .lab{font-weight:400}")
    indent = cfg.get("paragraph-indent", "").strip()
    if indent and indent.lower() not in {"no", "none", "0"}:
        rules.append(f"section.sec>p{{text-indent:{indent}}}")
    if cfg.get("paragraph-spacing", "").strip():
        rules.append(f"p{{margin-bottom:{number('paragraph-spacing', 10)}pt}}")
    return "\n".join(rules)


RTL_TEXT = re.compile(r"[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]")
LATIN_LABEL = re.compile(r'(<p\b[^>]*>(?:<span class="mk"[^>]*>[^<]*</span>)?)<b class="lab">(?=[^<\u0590-\u08FF]*</b>)')
RTL_TAGS = re.compile(r"<(p|ul|ol|h[1-4]|td|th|blockquote|figcaption|dt|dd)(?=[\s>])(?![^>]*\bdir=)")
ASSET_URL = re.compile(r"file:///[^\"'\s)<>&?#]+?\.(?:png|jpe?g|webp|gif|bmp|svg|tiff?|avif)(?=[\"'\s)<>&])", re.I)


SCANS = {}


def scan_url(path, version):
    from lib import util

    key = (str(path), version)
    if key not in SCANS:
        if len(SCANS) > 12:
            SCANS.clear()
        SCANS[key] = f"data:image/png;base64,{base64.b64encode(util.as_png(path.read_bytes())).decode()}"
    return SCANS[key]


LOOSE_URL = re.compile(r'(?:(?<=src=")|(?<=<image href=")|(?<=url\("))file:///[^"?#]+(?=")|(?<=url\(&quot;)file:///[^"?#&]+(?=&quot;)')


def local_path(url):
    from urllib.request import url2pathname

    return Path(url2pathname(unquote(url[len("file:"):])))


def stamped(src, pattern=LOOSE_URL):
    def stamp(match):
        url = match.group(0)
        path = local_path(url)
        try:
            version = (identity(path) or [""])[-1][:20]
            if not version:
                return url
            return scan_url(path, version) if path.suffix.lower() in {".tif", ".tiff"} else f"{url}?v={version}"
        except (OSError, ValueError, SyntaxError):
            return url

    return pattern.sub(stamp, src)


def fresh_assets(src):
    return stamped(stamped(src, ASSET_URL))


def rtl_faces():
    css = fonts.resolve("Noto Naskh Arabic", lambda message: None)
    blocks = re.findall(r"/\* [\w-]+-arabic-\d+-\w+ \*/\s*@font-face\s*\{[^}]*\}", css)
    return re.sub(r"font-family:\s*'[^']*'", "font-family: 'EB Arabic'", "\n".join(blocks))


def rtl_font_css():
    faces = rtl_faces()
    if not faces:
        return ""
    rules = (
        "[dir=auto],[dir=rtl]{font-family:'EB Arabic',var(--font),Cambria,Georgia,serif}"
        "h1[dir],h2[dir],h3[dir],h4[dir]{font-family:'EB Arabic',var(--hfont,var(--font)),Cambria,Georgia,serif}"
    )
    return f"\n{faces}\n{rules}\n"


CAPTION = re.compile(r"<figcaption\b[^>]*>([\s\S]*?)</figcaption>")
NAMELESS_SVG = re.compile(r"<svg\b(?![^>]*\baria-label=)([^>]*)>")
NAMELESS_IMG = re.compile(r'<img\b(?![^>]*\balt="[^"]+")([^>]*?)(\s*/?)>')


EMPTY_ALT = re.compile(r'\s+alt=""')


def described(src):
    out, at = [], 0
    for found in re.finditer(r"<figure\b[^>]*>", src):
        if found.start() < at:
            continue
        end = figure_end(src, found.start())
        if end < 0:
            continue
        block = src[found.start() : end]
        caption = CAPTION.search(block)
        words = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", caption.group(1))).replace("$", "").split()) if caption else ""
        if words:
            name = html.escape(words, quote=True)

            def named_svg(match):
                if 'role="presentation"' in match.group(1):
                    return match.group(0)
                return "<svg" + match.group(1) + ' role="img" aria-label="' + name + '">'

            def named_img(match):
                return "<img" + EMPTY_ALT.sub("", match.group(1)) + ' alt="' + name + '"' + match.group(2) + ">"

            block = NAMELESS_IMG.sub(named_img, NAMELESS_SVG.sub(named_svg, block))
            opening = re.match(r"<figure\b[^>]*>", block).group(0)
            if "aria-label=" not in opening:
                role = ' role="group"' if re.search(r'class="[^"]*\btbl\b', opening) else ""
                block = opening[:-1] + role + ' aria-label="' + name + '">' + block[len(opening) :]
        out += [src[at : found.start()], block]
        at = end
    return "".join(out) + src[at:] if out else src


def prepare(src, cfg, folder, font_css=""):
    latex = meta(src, "numbers", "text") == "latex"
    words = word_count(src)
    count = f'<span class="tex-num">{words:,}</span>' if latex else f"{words:,}"

    src = src.replace("{{WORDS}}", count)
    src = described(src)
    src = mark_section_words(src, cfg)
    src = legacy_code(src, folder)
    src = fresh_assets(src)
    if RTL_TEXT.search(src):
        src = RTL_TAGS.sub(lambda match: f'<{match.group(1)} dir="auto"', src).replace('<span class="mk">', '<span class="mk" dir="ltr">')
        src = LATIN_LABEL.sub(r'\1<b class="lab" dir="ltr">', src)
        font_css += rtl_font_css()

    css = (HERE / "essay.css").read_text(encoding="utf-8")
    for extra in sorted((HERE / "css").glob("*.css")):
        css += "\n" + extra.read_text(encoding="utf-8")
    font = cfg.get("font") or meta(src, "font", "Cambria")
    style = f"{css}\n{settings_css(cfg, font)}\n{mono_fonts()}\n{stamped(font_css)}"
    src = src.replace("</head>", f"<style>\n{style}\n</style>\n</head>", 1)
    return src, words, latex, fonts.parse_family(font)[0]


PATIENCE = 120


class Worker:
    def __init__(self):
        self.process = None
        self.used = 0
        self.lock = threading.Lock()

    def ready(self):
        self.used = time.time()
        cdp.watch()
        if self.process is None or self.process.poll() is not None:
            self.process = subprocess.Popen(
                ["node", str(HERE / "renderd.js")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                cwd=str(HERE),
            )

    def rest(self):
        if self.lock.acquire(blocking=False):
            try:
                if self.process is not None:
                    self.process.kill()
                    self.process.wait()
                self.process = None
            finally:
                self.lock.release()

    def warm(self):
        if self.lock.acquire(blocking=False):
            try:
                self.ready()
            except OSError:
                self.process = None
            finally:
                self.lock.release()

    def ask(self, args):
        with self.lock:
            self.ready()
            stuck = threading.Timer(PATIENCE, self.process.kill)
            stuck.daemon = True
            stuck.start()
            try:
                self.process.stdin.write(json.dumps([str(a) for a in args]) + "\n")
                self.process.stdin.flush()
                line = self.process.stdout.readline()
            finally:
                stuck.cancel()
                self.used = time.time()
            if not line:
                self.process = None
                raise RuntimeError("render worker stopped")
            reply = json.loads(line)
            if not reply["ok"]:
                raise RuntimeError(reply["error"])
            return reply["text"]


WORKER = Worker()
cdp.RESTING.append((lambda: WORKER.used, lambda: WORKER.rest()))


def render(source, target, mode, pages):
    try:
        WORKER.ask((source, target, mode, pages))
    except Exception:
        subprocess.run(
            ["node", HERE / "render.js", source, target, mode, pages],
            check=True,
            timeout=PATIENCE,
        )


def maths_problems(page):
    work = Path(tempfile.mkdtemp())
    source = work / "check.html"
    source.write_text(page, encoding="utf-8")
    try:
        try:
            text = WORKER.ask((source, work / "unused.html", "check", work / "pages.json"))
        except Exception:
            done = subprocess.run(["node", HERE / "render.js", source, work / "unused.html", "check", work / "pages.json"], capture_output=True, text=True, encoding="utf-8", timeout=PATIENCE)
            text = done.stdout.strip().splitlines()[-1] if done.returncode == 0 and done.stdout.strip() else "[]"
        return json.loads(text)
    except Exception:
        return []
    finally:
        shutil.rmtree(work, ignore_errors=True)


def flat_tex(text):
    return re.sub(r"\s+", "", html.unescape(text or ""))


MATH_WORDS = (
    (re.compile(r"Expected '\}', got 'EOF'|Unexpected end of input in a macro argument, expected '\}'"), "a { is never closed"),
    (re.compile(r"Expected 'EOF', got '\}'"), "a } has no matching {"),
    (re.compile(r"Undefined control sequence: (\\\w+)"), r"unknown command \1"),
    (re.compile(r"Expected '\\right', got 'EOF'"), "a \\left has no \\right"),
    (re.compile(r"No such environment: (\w+)"), r"unknown environment \1"),
    (re.compile(r"Can't use function '\$' in math mode"), "a $ sits inside the formula"),
)


def math_words(message):
    message = re.sub(r"\s+at (?:end of input|position \d+):.*$", "", message or "").strip()
    for pattern, plain in MATH_WORDS:
        found = pattern.search(message)
        if found:
            return found.expand(plain) if pattern.groups else plain
    return message[:1].lower() + message[1:] if message else "cannot be read"


def check_maths(page, compiler, report, essay):
    from lib import util

    if "$" not in page:
        return
    known = {}
    for where, body in getattr(compiler, "formulas", []):
        known.setdefault(flat_tex(body.lstrip("\ue000")), where)
    lines = util.text_lines(compiler.source_text if compiler.source_text is not None else util.read_text(essay))
    for problem in maths_problems(page):
        flat = flat_tex(problem.get("tex"))
        where = known.get(flat)
        if where is None and flat:
            hit = next((n for n, line in enumerate(lines, 1) if flat[:24] in re.sub(r"\s+", "", line)), None)
            where = f"{Path(essay).name}:{hit}" if hit else Path(essay).name
        shown = problem.get("tex", "").strip()
        shown = shown if len(shown) <= 40 else shown[:37] + "..."
        mark = "$$" if problem.get("display") else "$"
        report.error(where or Path(essay).name, f"maths: {math_words(problem.get('message'))} in {mark}{shown}{mark}")


PRINTED = {}
PRINTED_LOCK = threading.Lock()
PRINTED_ROOM = 60_000_000


def lend(source, target):
    target.unlink(missing_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


ADDRESS = r"""\s*=\s*["']?([^"'\s>]*)"""
SHOWN_URLS = [
    re.compile(shown)
    for shown in (
        rf"src{ADDRESS}",
        rf"<image\b[^>]*?href{ADDRESS}",
        rf"<use\b[^>]*?href{ADDRESS}",
        rf"<link\b[^>]*?href{ADDRESS}",
        rf"<feImage\b[^>]*?href{ADDRESS}",
        r"""url\(\s*(?:&quot;|["'])?([^"')&]*)""",
    )
]
UNSURE = ("@import", "srcset", "poster", "<object", "<embed", "SRC", "URL(")


def shown_file(url):
    address, _, version = url.partition("?v=")
    found = identity(local_path(address))
    return found[-1] if found and found[-1].startswith(version) else None


def print_key(page, light):
    try:
        look = page.read_text(encoding="utf-8")
        if any(mark in look for mark in UNSURE):
            return None
        urls = {found.group(1) for pattern in SHOWN_URLS for found in pattern.finditer(look)}
        known = [(url, shown_file(url) if url.startswith("file:///") else None) for url in sorted(urls) if not url.startswith(("data:", "#"))]
    except (OSError, ValueError):
        return None
    if not all(digest for _, digest in known):
        return None
    digest = hashlib.sha1(look.encode("utf-8"))
    digest.update(repr((known, fonts.installed_files())).encode("utf-8", "surrogatepass"))
    return digest.hexdigest(), light


def printed_before(key, pdf):
    with PRINTED_LOCK:
        kept = PRINTED.pop(key, None)
        if kept is None or not kept.is_file():
            return False
        PRINTED[key] = kept
        lend(kept, pdf)
        return True


def print_keep(key, pdf):
    with PRINTED_LOCK:
        if cdp.SESSION.profile is None:
            return
        size = pdf.stat().st_size
        while PRINTED and (len(PRINTED) > 3 or size + sum(kept.stat().st_size for kept in PRINTED.values() if kept.is_file()) > PRINTED_ROOM):
            PRINTED.pop(next(iter(PRINTED))).unlink(missing_ok=True)
        kept = cdp.SESSION.profile / f"printed-{key[0]}-{int(key[1])}.pdf"
        lend(pdf, kept)
        PRINTED[key] = kept


def print_pdf(page, pdf, light=False):
    page, pdf = Path(page), Path(pdf)
    key = print_key(page, light)
    try:
        if key and printed_before(key, pdf):
            return
    except OSError:
        pass
    try:
        cdp.print_pdf(page, pdf, light)
    except Exception:
        print_pdf_cli(page, pdf)
        return
    try:
        if key and key == print_key(page, light):
            print_keep(key, pdf)
    except OSError:
        pass


def print_pdf_cli(page, pdf):
    profile = tempfile.mkdtemp()
    subprocess.run(
        [
            browser(),
            *browser_flags(),
            "--no-pdf-header-footer",
            "--generate-pdf-document-outline",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf}",
            page.as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=PATIENCE,
    )
    shutil.rmtree(profile, ignore_errors=True)


MARKS = {}
SCANNED = {}
SHAPES = {}
DIGESTS = {}
SEEN_PAGES = 1200


def remember(memo, key, value):
    while len(memo) >= SEEN_PAGES:
        memo.pop(next(iter(memo)), None)
    memo[key] = value
    return value


def mark_key(name):
    return name[1:] if name.startswith("H") else f".{name}"


def sheet_of(page):
    doc = page.parent
    if not hasattr(doc, "file_mark"):
        try:
            facts = None if doc.stream else os.stat(doc.name)
        except (OSError, TypeError):
            facts = None
        doc.file_mark = facts and (doc.name, facts.st_mtime_ns, facts.st_size, facts.st_ino)
    return doc.file_mark and (*doc.file_mark, page.number)


def page_key(page):
    sheet = sheet_of(page)
    return DIGESTS.get(sheet) or remember(DIGESTS, sheet, content_key(page)) if sheet else content_key(page)


def page_marks(page):
    digest = page_key(page)
    if digest in MARKS:
        return MARKS[digest]
    return remember(MARKS, digest, [mark_key(name) for name in re.findall(r"@@([\w:-]+)@@", page.get_text())])


def find_pages(pdf, notes=False):
    import pymupdf

    pages = {}
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc, 1):
            for key in page_marks(page):
                if notes or not NOTE_KEY.fullmatch(key):
                    pages.setdefault(key, i)
    return pages


def zoom_of(cfg):
    try:
        size = float(cfg.get("font-size", 11))
    except ValueError:
        size = 11.0
    return max(0.5, min(2.0, size / 12))


def margin_of(cfg):
    try:
        return float(cfg.get("margins", 25)) * 72 / 25.4
    except ValueError:
        return 25 * 72 / 25.4


def is_mark(fill, blue):
    return bool(fill) and len(fill) == 3 and abs(fill[2] - blue) < 0.0015 and fill[0] > 0.995 and fill[1] > 0.995


def page_tints(page):
    shape = page_shape(page)
    if "tints" not in shape:
        drawings = page.get_drawings()
        shape["tints"] = {blue: [drawing["rect"] for drawing in drawings if is_mark(drawing.get("fill"), blue)] for blue in (BAND_BLUE, NOTE_BLUE)}
    return shape["tints"]


def marked_rects(doc, blue):
    found = [(number, rect) for number, page in enumerate(doc) for rect in page_tints(page)[blue]]
    return sorted(found, key=lambda item: (item[0], item[1].y0))


def note_sizes(raw):
    import pymupdf

    with pymupdf.open(raw) as doc:
        return tuple(round(rect.height / LAYOUT_STEP) * LAYOUT_STEP for _, rect in marked_rects(doc, NOTE_BLUE))


def fill_bands(text, sizes, keep, zoom):
    def band(match):
        number = int(match.group(1))
        serials = [int(n) for n in re.findall(r"\d+", match.group(2) + (match.group(4) or ""))]
        height = sum(sizes[n - 1] for n in serials if n <= len(sizes))
        style = f' style="height:{(height + BAND_GAP) / zoom:.2f}pt"' if height else ""
        flag = " data-keep" if number in keep else ""
        return f'<div class="fnb" data-b="{number}" data-n="{match.group(2)}"{match.group(3) or ""}{match.group(4) or ""}{style}{flag}></div>'

    return BAND.sub(band, text)


def band_list(src):
    return [(int(a), [int(n) for n in b.split()]) for a, b, *_ in BAND.findall(src)]


def band_pages(raw):
    import pymupdf

    with pymupdf.open(raw) as doc:
        spots = marked_rects(doc, BAND_BLUE)
    return [page + 1 for page, _ in spots], find_pages(raw, True)


def stray_bands(raw, bands):
    spots, pages = band_pages(raw)
    late = set()
    for page, (number, serials) in zip(spots, bands):
        if any(pages.get(f".FN{n}", page) != page for n in serials):
            late.add(number)
    return late


def notes_apart(raw, bands):
    spots, pages = band_pages(raw)
    if len(spots) != len(bands):
        return tuple(sorted(n for _, serials in bands for n in serials))
    return tuple(sorted(n for page, (_, serials) in zip(spots, bands) for n in serials if pages.get(f".FN{n}") != page))


def tails_of(src):
    return {int(number) for number, _, tail, _ in BAND.findall(src) if tail}


def late_notes(src, raw, bands, late):
    spots, pages = band_pages(raw)
    tails, found = tails_of(src), []
    for page, (number, serials) in zip(spots, bands):
        if number in late:
            found.append((number, tuple(n for n in serials if (pages.get(f".FN{n}", page) < page if number in tails else pages.get(f".FN{n}", page) > page))))
    return tuple((number, notes) for number, notes in found if notes)


def split_band(src, number, notes, fresh):
    if len(notes) > 1:
        done = split_band(src, number, notes[-1:], fresh)
        return split_band(done or src, number, notes[:-1], fresh + 1) or done
    head = re.search(rf'<div class="fnb" data-b="{number}" data-n="([\d ]+)"( data-hold="[\d ]+")?></div>', src)
    mark = src.find(f'<sup class="fnr" data-n="{notes[0]}"', head.end()) if head else -1
    if mark < 0:
        return None
    inside = src[head.end() : mark]
    if any(inside.count(f"<{tag}") > inside.count(f"</{tag}>") for tag in ("table", "svg")):
        return None
    for tag in ("li", "p"):
        start = max((found.start() for found in re.finditer(rf"<{tag}\b", inside)), default=-1)
        if start >= 0 and f"</{tag}>" not in inside[start:]:
            break
    else:
        return None
    start += head.end()
    stay = " ".join(n for n in head.group(1).split() if int(n) != notes[0])
    left = f'<div class="fnb" data-b="{number}" data-n="{stay}"{head.group(2) or ""}></div>' if stay or head.group(2) else ""
    before = BAND_BEFORE.search(src, max(head.end(), start - 400), start)
    if before:
        names = src.index('data-n="', before.start()) + len('data-n="')
        return f"{src[: head.start()]}{left}{src[head.end() : names]}{notes[0]} {src[names:]}"
    return f'{src[: head.start()]}{left}{src[head.end() : start]}<div class="fnb" data-b="{fresh}" data-n="{notes[0]}"></div>{src[start:]}'


def held_band(src, number, notes, fresh):
    tail = re.search(rf'<div class="fnb" data-b="{number}" data-n="[\d ]+" data-tail></div>', src)
    unit = "li" if tail and src[: tail.start()].endswith("</li>") else "p"
    start = max((found.start() for found in re.finditer(rf"<{unit}\b", src[: tail.start()])), default=None) if tail else None
    if start is None:
        return None
    hold, before = f' data-hold="{" ".join(map(str, notes))}"', BAND_BEFORE.search(src, max(0, start - 400), start)
    if before is None:
        return f'{src[:start]}<div class="fnb" data-b="{fresh}" data-n=""{hold}></div>{src[start:]}'
    if before.group(1):
        return None
    end = src.index("></div>", before.start())
    return src[:end] + hold + src[end:]


def tail_bands(src, bands, cuts):
    top = max(number for number, _ in bands)
    held, tails = dict(bands), tails_of(src)
    moved = set()
    for number, later, *inner in cuts:
        serials = held.get(number, [])
        if inner or number in tails:
            kept = (split_band if inner else held_band)(src, number, later, top + 1)
            if kept:
                src, top = kept, top + len(later)
                moved.add(number)
            continue
        match = re.search(rf'<div class="fnb" data-b="{number}" data-n="[\d ]+"></div>(\s*<p\b[\s\S]*?</p>|\s*<li\b(?:(?!<li\b)[\s\S])*?</li>)', src)
        if not match:
            continue
        top += 1
        stay = " ".join(str(n) for n in serials if n not in later)
        head = f'<div class="fnb" data-b="{number}" data-n="{stay}"></div>' if stay else ""
        tail = f'<div class="fnb" data-b="{top}" data-n="{" ".join(str(n) for n in later)}" data-tail></div>'
        src = src[: match.start()] + head + match.group(1) + tail + src[match.end() :]
        moved.add(number)
    return src, moved


def place_footnotes(raw, output, cfg, bands):
    import pymupdf

    from lib import pdfpages

    with pymupdf.open(raw) as src:
        notes = marked_rects(src, NOTE_BLUE)
        spots = marked_rects(src, BAND_BLUE)
    if not notes or len(spots) != len(bands):
        print("warning: footnotes could not be placed at the page bottoms")
        return raw, []
    grouped = {}
    for (page, rect), (_, serials) in zip(spots, bands):
        grouped.setdefault(page, []).append((rect, serials))
    return output, pdfpages.place_notes(raw, output, grouped, notes, margin_of(cfg), BAND_GAP)


PAGE_MEMO = {}
NOTES = {}
BLOCK_MARK = re.compile(r"\.B\d+")
LINE_MARK = re.compile(r"\.[BE]\d+")
MARK_SPAN = re.compile(r'<span class="mk\b[^>]*>[^<]*</span>')
FIGURE_MARK = re.compile(r"\.(?:fig|tbl)-[\w-]+")
FIGURE_OPEN = re.compile(r'<figure\b([^>]*)\sid="((?:fig|tbl)-[\w-]+)"[^>]*>')
PROBE = re.compile(r"@@[\w:-]+@@")
FIGURE_TAG = re.compile(r"<(/?)figure\b[^>]*>")
NEXT_PARAGRAPH = re.compile(r"\s*(<p\b[^>]*>(?:(?!</?p\b)[\s\S])*</p>)")
NEXT_HEADING = re.compile(r"(\s*</section>\s*<section class=\"sec flow\"[^>]*>\s*<h1\b[^>]*>[\s\S]*?</h1>|\s*<h([2-5])\b(?![^>]*\bbreak)[^>]*>[\s\S]*?</h\2>)")
NEXT_FIGURE = re.compile(r"\s*<figure\b")
XREF = re.compile(r'href="#((?:fig|tbl)-[\w-]+)"')


def page_items(page):
    import pymupdf

    height = page.rect.height
    found = []
    for kind, box in page.get_bboxlog():
        rect = pymupdf.Rect(box)
        if rect.is_empty or rect.height > height * 0.6 or rect.y1 <= 0 or rect.y0 >= height:
            continue
        if "text" in kind and rect.height < 3:
            continue
        found.append(rect)
    return found


def pymupdf_rect(box):
    import pymupdf

    return pymupdf.Rect(box)


def body_measure(page):
    sizes, steps, lengths = [], [], []
    for block in page.get_text("dict")["blocks"]:
        last = None
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip() and not s["text"].startswith("@@")]
            if not spans:
                continue
            size = max(s["size"] for s in spans)
            sizes.append(size)
            lengths.append((line["bbox"][2] - line["bbox"][0], sum(len(s["text"]) for s in spans)))
            if last is not None and 0 < line["bbox"][3] - last < size * 3:
                steps.append(line["bbox"][3] - last)
            last = line["bbox"][3]
    if not steps or not lengths:
        return None
    steps.sort()
    widest = max(w for w, _ in lengths)
    full = sorted(n for w, n in lengths if w > widest * 0.9)
    return steps[len(steps) // 2], full[len(full) // 2] if full else 80


def page_shape(page):
    digest = page_key(page)
    if digest in SHAPES:
        return SHAPES[digest]
    items = page_items(page)
    helpers = [word for word in page.get_text("words") if "@@" in word[4]]
    marks = [(mark_key(word[4].strip("@")), word[1]) for word in helpers if PROBE.fullmatch(word[4])]
    seen = [box for box in items if box.height > 7 or not any(box.intersects(word[:4]) for word in helpers)]
    return remember(
        SHAPES,
        digest,
        {
            "top": min((box.y0 for box in items), default=page.rect.height),
            "bottom": max((box.y1 for box in items), default=0),
            "floor": max((box.y1 for box in seen), default=0),
            "marks": tuple((key, round(y)) for key, y in marks),
            "figure": min((mark for mark in marks if FIGURE_MARK.fullmatch(mark[0])), key=lambda mark: mark[1], default=None),
        },
    )


def shape_measure(page):
    shape = page_shape(page)
    if "measure" not in shape:
        shape["measure"] = body_measure(page)
    return shape["measure"]


def page_spots(raw):
    import pymupdf

    with pymupdf.open(raw) as doc:
        return tuple((shape["marks"], round(shape["floor"])) for shape in map(page_shape, doc))


def figure_holes(raw, cfg, share=0.12):
    import pymupdf

    margin = margin_of(cfg)
    holes = []
    with pymupdf.open(raw) as doc:
        for index in range(1, len(doc)):
            if not any(FIGURE_MARK.fullmatch(key) for key in page_marks(doc[index])):
                continue
            shape = page_shape(doc[index])
            ident, y = shape["figure"] or ("", shape["top"] + 15)
            if y > shape["top"] + 14:
                continue
            before = doc[index - 1]
            height = before.rect.height
            blank = height - margin - page_shape(before)["bottom"]
            measure = shape_measure(before) if blank >= height * share else None
            if not measure:
                continue
            step, per_line = measure
            holes.append((ident[1:], blank, int(blank // step) * per_line))
    return holes


def figure_end(src, start):
    depth = 0
    for tag in FIGURE_TAG.finditer(src, start):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            return tag.end()
    return -1


def plain_length(fragment):
    return len(html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip())


def lift_text(src, holes, greedy=True, counts=None):
    places = {match.group(2): match for match in FIGURE_OPEN.finditer(src)}
    moves = {}
    wanted = [(ident, None, room) for ident, _, room in holes] if counts is None else [(ident, count, 0) for ident, count in counts.items()]
    for ident, count, room in sorted(wanted, key=lambda item: -places[item[0]].start() if item[0] in places else 0):
        found = places.get(ident)
        if not found or re.search(r"\bwrap\b", found.group(1)):
            continue
        end = figure_end(src, found.start())
        if end < 0:
            continue
        taken, held, used, at, steps, group = [], [], 0, end, 0, {ident}
        while count is None or steps < count:
            unit = next_unit(src, at, places)
            if not unit:
                break
            kind, block, stop, extra = unit
            if kind == "figure":
                if len(held) >= 2:
                    break
                held.append(block)
                group.add(extra)
                at, steps = stop, steps + 1
                continue
            later = [ref for ref in XREF.findall(block) if ref not in group and ref in places and found.start() < places[ref].start() < end]
            size = plain_length(block) + extra
            if later or (count is None and used + size > room and (taken or greedy)):
                break
            taken.append(block)
            used += size
            at, steps = stop, steps + 1
            if count is None and used >= room:
                break
        if taken:
            src = src[: found.start()] + "".join(taken) + src[found.start() : end] + "".join(held) + src[at:]
            moves[ident] = steps
    return src, moves


def next_unit(src, at, places):
    paragraph = NEXT_PARAGRAPH.match(src, at)
    if paragraph:
        return "text", paragraph.group(1), paragraph.end(), 0
    heading = NEXT_HEADING.match(src, at)
    if heading:
        body = NEXT_PARAGRAPH.match(src, heading.end())
        if body:
            return "text", heading.group(1) + body.group(1), body.end(), 160
        return None
    if NEXT_FIGURE.match(src, at):
        start = src.index("<figure", at)
        opened = FIGURE_OPEN.match(src, start)
        close = figure_end(src, start)
        if opened and close > 0 and not re.search(r"\bwrap\b", opened.group(1)):
            return "figure", src[start:close], close, opened.group(2)
    return None


def hole_total(raw, cfg):
    return sum(blank for _, blank, _ in figure_holes(raw, cfg, 0.04))


def page_count(raw):
    import pymupdf

    with pymupdf.open(raw) as doc:
        return len(doc)


FIGURES = {}
STUCK = {}


def hole_shape(holes):
    return tuple(sorted((ident, round(blank / 24)) for ident, blank, _ in holes))


def units_after(src, ident, places, most):
    found = places.get(ident)
    end = figure_end(src, found.start()) if found else -1
    units = []
    while end >= 0 and len(units) < most:
        unit = next_unit(src, end, places)
        if not unit:
            break
        units.append(unit)
        end = unit[2]
    return units, end


def figures_key(src, reach):
    places = {match.group(2): match for match in FIGURE_OPEN.finditer(src)}
    ends = [units_after(src, ident, places, steps + 1)[1] for ident, steps in reach.items()]
    if not ends or min(ends) < 0:
        return ""
    return hashlib.sha1(MARK_SPAN.sub("", src[: max(ends)]).encode("utf-8")).hexdigest()


def figures_near(src, holes):
    places = {match.group(2): match for match in FIGURE_OPEN.finditer(src)}
    return hole_shape(holes), tuple(tuple(round(plain_length(MARK_SPAN.sub("", unit[1])) / 40) for unit in units_after(src, ident, places, 3)[0]) for ident, _, _ in holes)


def settle_figures(src, raw, cfg, redo, memo, stuck):
    holes = figure_holes(raw, cfg) if "<figure" in src else []
    near = figures_near(src, holes) if holes else None
    if not holes or stuck == near:
        FIGURES.pop(memo, None)
        return src, raw
    score = None
    seen = {src}
    for greedy in (True, False):
        tried, moves = lift_text(src, holes, greedy)
        if tried in seen:
            continue
        seen.add(tried)
        score = score or (hole_total(raw, cfg), page_count(raw))
        candidate = redo(tried)
        found = (hole_total(candidate, cfg), page_count(candidate))
        if found[1] <= score[1] and found[0] < score[0] - 20:
            if memo:
                reach = {ident: moves.get(ident, 0) for ident, _, _ in holes}
                FIGURES[memo] = {
                    "counts": moves,
                    "reach": reach,
                    "key": figures_key(src, reach),
                    "left": hole_shape(figure_holes(candidate, cfg)),
                    "holes": tuple(holes),
                    "greedy": greedy,
                    "spots": page_spots(candidate),
                }
                STUCK.pop(memo, None)
            return tried, candidate
    if memo:
        FIGURES.pop(memo, None)
        STUCK[memo] = near
    return src, raw


def block_marks(spots):
    return {key for marks, _ in spots for key, _ in marks if LINE_MARK.fullmatch(key)}


def same_spots(spots, known):
    if bool(block_marks(spots)) != bool(block_marks(known)):
        spots, known = ([(tuple(mark for mark in marks if not LINE_MARK.fullmatch(mark[0])), bottom) for marks, bottom in each] for each in (spots, known))
    return tuple(spots) == tuple(known)


def same_blocks(src, spots):
    known, now = block_marks(spots), {mark_key(name) for name in re.findall(r"@@([BE]\d+)@@", src)}
    return not known or not now or known == now


def lifted_before(src, known):
    if not known or "<figure" not in src:
        return src
    if figures_key(src, known["reach"]) != known["key"] and not (same_blocks(src, known["spots"]) and lift_text(src, known["holes"], known["greedy"])[1] == known["counts"]):
        return src
    return lift_text(src, [], counts=known["counts"])[0]


def place_figures(plain, cfg, redo, memo, essay):
    known = FIGURES.get(essay)
    src = lifted_before(plain, known)
    raw = redo(src)
    if src != plain:
        key, spots = figures_key(plain, known["reach"]), page_spots(raw)
        if (key == known["key"] or same_spots(spots, known["spots"])) and hole_shape(figure_holes(raw, cfg)) == known["left"]:
            if memo:
                FIGURES[memo] = {**known, "key": key, "spots": spots}
            return src, raw, []
        raw = redo(plain)
    return *settle_figures(plain, raw, cfg, redo, memo, STUCK.get(essay)), []


def place_bands(plain, cfg, redo, memo, essay):
    known = NOTES.get(essay)
    zoom, sizes, guessed = zoom_of(cfg), known and known["sizes"], bool(known)
    if known and same_blocks(plain, known["spots"]):
        src = plain
        for cuts in known["cuts"]:
            src = tail_bands(src, band_list(src), cuts)[0]
        text, bands = fill_bands(src, sizes, known["keep"], zoom), band_list(src)
        raw = redo(text)
        measured = note_sizes(raw)
        if measured == sizes and same_spots(page_spots(raw), known["spots"]) and notes_apart(raw, bands) == known["apart"]:
            return text, raw, bands
        sizes, guessed = measured, False
    sizes = sizes or note_sizes(redo(fill_bands(plain, (), (), 1)))
    src, bands, keep, lost, taken = plain, band_list(plain), set(), set(), []
    while True:
        text = fill_bands(src, sizes, keep, zoom)
        raw = redo(text)
        if guessed and note_sizes(raw) != sizes:
            sizes, guessed = note_sizes(raw), False
            continue
        stray = stray_bands(raw, bands)
        late, stuck = stray - keep, (stray & keep) - lost
        if not late | stuck or len(taken) == NOTE_ROUNDS:
            break
        cuts = (*late_notes(src, raw, bands, late), *((number, notes, 1) for number, notes in late_notes(src, raw, bands, stuck)))
        src, moved = tail_bands(src, bands, cuts)
        bands = band_list(src)
        taken.append(cuts)
        keep = (keep | late) - moved
        lost |= stuck - moved
    if memo:
        NOTES[memo] = {"sizes": sizes, "keep": tuple(sorted(keep)), "cuts": tuple(taken), "spots": page_spots(raw), "apart": notes_apart(raw, bands)}
    return text, raw, bands


WRAP_OPEN = re.compile(r'<figure\b[^>]*\bclass="[^"]*\bwrap\b[^"]*"[^>]*>')


def group_wraps(src):
    out, at = [], 0
    for found in WRAP_OPEN.finditer(src):
        if found.start() < at:
            continue
        end = figure_end(src, found.start())
        following = NEXT_PARAGRAPH.match(src, end) if end > 0 else None
        if not following or plain_length(following.group(1)) > 1600:
            continue
        out += [src[at : found.start()], '<div class="wrapgroup">', src[found.start() : following.end()], "</div>"]
        at = following.end()
    return "".join(out) + src[at:] if out else src


def pages_file_of(memo):
    from lib import diagrams

    folder = diagrams.SHELF["folder"]
    return folder and folder / f"pages-{hashlib.sha1(memo.lower().encode('utf-8')).hexdigest()[:20]}.json"


def pages_key(source):
    from lib import diagrams

    return hashlib.sha1(f"{diagrams.shelf_code()}{Path(__file__).stat().st_mtime_ns}{source}".encode("utf-8")).hexdigest()


def frozen(value):
    return tuple(frozen(item) for item in value) if isinstance(value, list) else value


def pages_recall(memo, source):
    file = pages_file_of(memo)
    if file is None or memo in PAGE_MEMO:
        return
    try:
        kept = json.loads(file.read_text(encoding="utf-8"))
        pages = {str(key): int(number) for key, number in kept["pages"].items()}
        if pages:
            PAGE_MEMO[memo] = pages
        if kept["key"] == pages_key(source):
            PAGE_MEMO[memo] = pages
            if kept["figures"]:
                FIGURES[memo] = {key: frozen(value) for key, value in kept["figures"].items()}
            if kept["stuck"]:
                STUCK[memo] = frozen(kept["stuck"])
            if kept["notes"]:
                NOTES[memo] = {key: frozen(value) for key, value in kept["notes"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return


def pages_keep(memo, source):
    file = pages_file_of(memo)
    if file is None or memo not in PAGE_MEMO:
        return
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"key": pages_key(source), "pages": PAGE_MEMO[memo], "figures": FIGURES.get(memo), "stuck": STUCK.get(memo), "notes": NOTES.get(memo)}), encoding="utf-8")
    except OSError:
        pass


def printed_numbers(pages):
    return {key: number for key, number in pages.items() if not BLOCK_MARK.fullmatch(key)}


def paginate(src, work, page, cfg, essay=None, light=False, go_on=lambda: None):
    from lib.halos import settle

    src = group_wraps(settle(src, fonts.parse_family(cfg.get("font") or meta(src, "font", "Cambria"))[0]))
    expanded, pages_file = work / "essay.html", work / "pages.json"
    memo, place = essay if light else None, place_bands if BAND.search(src) else place_figures
    pages, shown = PAGE_MEMO.get(essay) or {}, {}

    def draw(body, mode="both"):
        nonlocal pages
        go_on()
        pdf, numbers = work / f"{len(shown)}.pdf", printed_numbers(pages)
        expanded.write_text(body, encoding="utf-8")
        pages_file.write_text(json.dumps(labelled(numbers, cfg)))
        render(expanded, page, mode, pages_file)
        go_on()
        print_pdf(page, pdf, light or mode == "both")
        shown[pdf] = numbers
        if mode == "both":
            pages = find_pages(pdf)
        return pdf

    for _ in range(2):
        text, settled, bands = place(src, cfg, draw, memo, essay)
        spots, pages = page_spots(settled), find_pages(settled)
        for _ in range(3):
            if printed_numbers(pages) == shown[settled]:
                break
            settled = draw(text)
        if page_spots(settled) == spots:
            break
    apart = notes_apart(settled, bands) if bands else ()
    if memo:
        PAGE_MEMO[memo] = pages
    else:
        settled = draw(text, "final")
    settled, notes = place_footnotes(settled, work / "placed.pdf", cfg, bands) if bands else (settled, [])
    return pages, settled, notes, apart


def section_list(src, pages):
    found = []
    for match in re.finditer(r'<h1\b[^>]*?\bid="([^"]+)"[^>]*>([\s\S]*?)</h1>', src):
        if match.group(1) in pages and match.group(1) not in FRONT_KEYS:
            text = re.sub(r'<span class="(?:num|mk)"[^>]*>[^<]*</span>|<[^>]+>', "", match.group(2))
            found.append((pages[match.group(1)] - 1, html.unescape(text).strip()))
    return sorted(found)


def outline_names(src):
    from lib.inline import PLAIN
    from lib.mathtext import tex_text

    names = []
    for match in re.finditer(r"<h([1-6])\b[^>]*>([\s\S]*?)</h\1>", re.sub(r"<template\b[\s\S]*?</template>", "", src)):
        text = re.sub(r'<sup class="fnr"[\s\S]*?</sup>|<span class="(?:mk|pn|probe)\b[^>]*>[^<]*</span>', "", match.group(2))
        text = re.sub(r'(<span class="num"[^>]*>[^<]*)</span>', r"\1 ", text)
        text = re.sub(r"\$\$?([^$]+)\$\$?", lambda found: tex_text(html.unescape(found.group(1)).strip(PLAIN)), text)
        names.append(" ".join(html.unescape(re.sub(r"<[^>]+>", "", text)).split()))
    return [name for name in names if name]


def named_outline(outline, names):
    known = {"".join(name.split()): name for name in names}
    if len(outline) != len(names):
        names = [known.get("".join(name.split()), name) for _, name, *_ in outline]
    return [[level, name, *rest] for (level, _, *rest), name in zip(outline, names)]


def to_roman(n):
    out = ""
    for value, letters in ROMAN:
        while n >= value:
            out += letters
            n -= value
    return out


def to_letters(n):
    out = ""
    while n > 0:
        n, rest = divmod(n - 1, 26)
        out = chr(97 + rest) + out
    return out


STYLES = {"arabic": ("D", str), "roman": ("r", to_roman), "letter": ("a", to_letters)}


STYLE_WORDS = {
    "numbers": ("D", str),
    "roman": ("r", to_roman),
    "Roman": ("R", lambda n: to_roman(n).upper()),
    "letters": ("a", to_letters),
    "Letters": ("A", lambda n: to_letters(n).upper()),
}
NUMBER_RULE = re.compile(r"\.pn-\d+-([\w-]+)")


def numbering_rules(pages):
    rules = {}
    for key, number in pages.items():
        match = NUMBER_RULE.fullmatch(key)
        if match:
            rules.setdefault(number - 1, []).extend(match.group(1).split("-"))
    return rules


def page_plan(total, first, continuous, cover, cfg, rules):
    _, style, convert = page_format(cfg.get("page-number-format"))
    begin = (1 if cover else 0) if continuous else first
    starts = [i for i, words in rules.items() if "start" in words]
    if starts:
        begin = min(starts)
    from lib.furniture import number_start

    value = number_start(cfg) - (0 if continuous else first)
    plan = []
    for i in range(total):
        words = rules.get(i, [])
        if "start" in words or "restart" in words:
            value = next((int(word) for word in words if word.isdigit()), 1)
        for word in words:
            if word in STYLE_WORDS:
                style, convert = STYLE_WORDS[word]
        if "skip" in words:
            plan.append(None)
            continue
        plan.append({
            "n": value,
            "text": convert(value) if value > 0 else "",
            "style": style,
            "shown": i >= begin and value > 0 and "hide" not in words,
        })
        value += 1
    return plan


def plan_labels(plan):
    labels, previous = [], None
    for i, entry in enumerate(plan):
        if entry and entry["n"] > 0:
            if not (previous and previous[0] == entry["style"] and previous[1] == entry["n"] - 1):
                labels.append({"startpage": i, "prefix": "", "style": entry["style"], "firstpagenum": entry["n"]})
            previous = (entry["style"], entry["n"])
        else:
            if previous != "off":
                labels.append({"startpage": i, "prefix": "", "style": "r", "firstpagenum": i + 1})
            previous = "off"
    return labels


def body_start(pages, cfg):
    if cfg and FRONT_KEYS.isdisjoint(pages):
        return 1 if cfg.get("cover", "yes").lower() not in OFF else 0
    body = [
        number for key, number in pages.items()
        if key not in FRONT_KEYS and not key.startswith((".", "@"))
    ]
    return min(body) - 1 if body else 0


def labelled(pages, cfg):
    if not pages:
        return pages
    continuous = cfg.get("page-numbering", "body").lower() == "continuous"
    cover = cfg.get("cover", "yes").lower() not in OFF
    plan = page_plan(max(pages.values()), body_start(pages, cfg), continuous, cover, cfg, numbering_rules(pages))
    return {**pages, "@labels": [entry["text"] if entry else "" for entry in plan]}


def page_format(value):
    text = (value or "").strip() or "arabic"
    if "{n}" in text:
        return (text, *STYLES["arabic"])
    style, convert = STYLES.get(text.lower(), STYLES["arabic"])
    if text.lower() in {"roman", "letter"} and text != text.lower():
        return "{n}", style.upper(), lambda n: convert(n).upper()
    return "{n}", style, convert


def fill_tokens(text, values):
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), text)


def parts_of(value):
    parts = [part.strip() for part in value.split("|")]
    if len(parts) == 1:
        return ["", parts[0], ""]
    if len(parts) == 2:
        return [parts[0], "", parts[1]]
    return parts[:3]


def clip_text(text, font, size, room):
    if not text or font.text_length(text, fontsize=size) <= room:
        return text
    dots = "…" if font.has_glyph(0x2026) else "..."
    words = text.split()
    while len(words) > 1:
        words.pop()
        shown = " ".join(words).rstrip(",;:.") + dots
        if font.text_length(shown, fontsize=size) <= room:
            return shown
    shown = text
    while len(shown) > 1 and font.text_length(shown + dots, fontsize=size) > room:
        shown = shown[:-1]
    return shown.rstrip() + dots


def fit_parts(parts, font, size, room, gap=18):
    left, centre, right = parts
    wide = {part: font.text_length(part, fontsize=size) for part in parts}
    if centre:
        centre = clip_text(centre, font, size, room if not (left or right) else room * 0.5)
        side = max((room - font.text_length(centre, fontsize=size)) / 2 - gap, 0)
        return [clip_text(left, font, size, side), centre, clip_text(right, font, size, side)]
    if wide[left] + wide[right] + gap <= room:
        return parts
    share = (room - gap) / 2
    if wide[left] <= share:
        return [left, "", clip_text(right, font, size, room - gap - wide[left])]
    if wide[right] <= share:
        return [clip_text(left, font, size, room - gap - wide[right]), "", right]
    return [clip_text(left, font, size, share), "", clip_text(right, font, size, share)]


def furniture_y(page, margin):
    return min(40, margin * 0.55), page.rect.height - min(34, margin * 0.48)


def font_shelf(doc, xref):
    path = ""
    for name in ("Resources", "Font"):
        path = f"{path}{name}"
        kind, value = doc.xref_get_key(xref, path)
        if kind not in {"xref", "dict"}:
            return None
        xref, path = (int(value.split()[0]), "") if kind == "xref" else (xref, f"{path}/")
    return xref, path


def bring_font(page, font_file, held):
    shelf = font_shelf(page.parent, page.xref) if held else None
    if shelf:
        page.parent.xref_set_key(shelf[0], f"{shelf[1]}PageNo", f"{held[0]} 0 R")
    elif not held:
        held.append(page.insert_font("PageNo", fontfile=str(font_file)))


def stamp(page, text, side, y, margin, font, font_file, held, size, color):
    if not text:
        return
    bring_font(page, font_file, held)
    width = font.text_length(text, fontsize=size)
    edge = {"left": margin, "right": page.rect.width - margin - width}
    page.insert_text(
        (edge.get(side, (page.rect.width - width) / 2), y),
        text,
        fontname="PageNo",
        fontfile=str(font_file),
        fontsize=size,
        color=color,
    )


def watermark(page, text, font, font_file, held):
    import math

    import pymupdf

    bring_font(page, font_file, held)
    width, height = page.rect.width, page.rect.height
    unit = max(font.text_length(text, fontsize=1), 0.1)
    size = min(0.62 * math.hypot(width, height) / unit, 150)
    length = unit * size
    centre = pymupdf.Point(width / 2, height / 2)
    page.insert_text(
        pymupdf.Point(centre.x - length / 2, centre.y + size * 0.3),
        text,
        fontname="PageNo",
        fontfile=str(font_file),
        fontsize=size,
        color=(0.5, 0.5, 0.5),
        fill_opacity=0.12,
        morph=(centre, pymupdf.Matrix(-45)),
    )


def date_text(cfg):
    from lib.inline import plain

    value = plain(cfg.get("date", "")).strip()
    if value and value.lower() != "today":
        return value
    now = date.today()
    return f"{now.day} {now.strftime('%B %Y')}"


def number_pages(
    pdf, output, first, font_file, title, numbered=True, continuous=False, cover=True,
    cfg=None, sections=(), fast=False, rules=None, marks=None, names=None, src="",
):
    import pymupdf

    from lib import pdffix, rtltext, running
    from lib.inline import plain

    cfg = cfg or {}
    font = pymupdf.Font(fontfile=str(font_file))
    from lib.furniture import first_off, zones

    pattern, style, convert = page_format(cfg.get("page-number-format"))
    header, footer, plain_number = zones(cfg, pattern)
    margin, grey = margin_of(cfg), (0.38, 0.38, 0.38)
    with pymupdf.open(pdf) as doc:
        total = len(doc)
        plan = page_plan(total, first, continuous, cover, cfg, rules or {})
        shown_pages = [i for i, entry in enumerate(plan) if entry and entry["shown"]]
        last = max((entry["n"] for entry in plan if entry), default=1)
        values = {
            "title": title,
            "author": plain(cfg.get("author", "")).strip(),
            "date": date_text(cfg),
            "pages": convert(max(last, 1)),
        }
        rows, washes, held = [], [], []
        for i in shown_pages:
            page = doc[i]
            values["page"] = plan[i]["text"]
            values["section"] = next((t for p, t in reversed(sections) if p <= i), "")
            top, bottom = furniture_y(page, margin)
            room = page.rect.width - 2 * margin
            for text, kind, y in ((header, "header", top), (footer, "footer", bottom)):
                skip = i == shown_pages[0] and first_off(cfg, kind)
                if text and not skip:
                    parts = [fill_tokens(part, values) for part in parts_of(text)]
                    if not running.simple("".join(parts), font):
                        rows.append((i, y, parts, 9.5, grey))
                        continue
                    parts = fit_parts(parts, font, 9.5, room)
                    for side, shown in zip(("left", "centre", "right"), parts):
                        stamp(page, shown, side, y, margin, font, font_file, held, 9.5, grey)
            if numbered and plain_number and not (i == shown_pages[0] and first_off(cfg, "footer")):
                shown = fill_tokens(pattern, {"n": plan[i]["text"], "pages": values["pages"]})
                if running.simple(shown, font):
                    stamp(page, shown, "centre", bottom, margin, font, font_file, held, 10.5, (0.27, 0.27, 0.27))
                else:
                    rows.append((i, bottom, ["", shown, ""], 10.5, (0.27, 0.27, 0.27)))
        stamps = sorted((marks[f".{key}"] - 1, text) for key, text in json.loads(cfg.get("@watermarks") or "{}").items() if marks and f".{key}" in marks)
        for index, page in enumerate(doc):
            text = cfg.get("watermark", "").strip()
            for start, own in stamps:
                if start <= index:
                    text = own
            if text and running.simple(text, font):
                watermark(page, text, font, font_file, held)
            elif text:
                washes.append((index, text))
        if rows or washes:
            faces = stamped(rtl_faces()) if RTL_TEXT.search("".join([*("".join(row[2]) for row in rows), *(text for _, text in washes)])) else ""
            running.draw(doc, rows, washes, margin, src, faces, print_pdf)
        doc.set_page_labels(plan_labels(plan))
        if names:
            doc.set_toc(named_outline(doc.get_toc(simple=False), names))
        if fast:
            pdffix.finish(doc, title, values["author"])
            doc.save(output)
            return len(doc)
        rtltext.fix(doc)
        doc.subset_fonts()
        pdffix.finish(doc, title, values["author"])
        doc.save(output, garbage=3, deflate=True)
        return len(doc)


def compile_essay(essay):
    from lib.parse import compile_text, page_lang

    compiler, head, body, title, report = compile_text(essay)
    wanted = [compiler.cfg.get("font", ""), compiler.cfg.get("heading-font", ""), compiler.cfg.get("code-font", "")]
    wanted = [fonts.parse_family(f)[0] for f in wanted] + sorted(compiler.text_fonts)
    font_css = fonts.prepare(wanted, lambda message: report.warn(essay.name, message))
    page = f'<!doctype html>\n<html lang="{page_lang(compiler.cfg)}">\n{head}\n<body>\n{body}\n</body>\n</html>\n'
    page = compiler.run_jobs(page, fonts.parse_family(compiler.cfg["font"])[0], font_css)
    check_maths(page, compiler, report, essay)
    return compiler, page, title, report, font_css


SHARED = "manicule-shared.json"


def pdf_pictures(doc):
    import hashlib

    found = {}
    for xref in range(1, doc.xref_length()):
        try:
            if doc.xref_get_key(xref, "Subtype")[1] != "/Image" or "DCTDecode" not in doc.xref_get_key(xref, "Filter")[1]:
                continue
            raw = doc.xref_stream_raw(xref)
        except Exception:
            continue
        if raw:
            found.setdefault(hashlib.sha1(raw).hexdigest(), raw)
    return found


def restore_shared(folder, pdf):
    import pymupdf

    listed = Path(folder) / SHARED
    if not listed.is_file():
        return 0
    try:
        wanted = json.loads(listed.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    with pymupdf.open(pdf) as doc:
        pictures = pdf_pictures(doc)
    restored = 0
    base = Path(folder).resolve()
    for relative, digest in wanted.items():
        target = (base / relative).resolve()
        if base in target.parents and digest in pictures:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pictures[digest])
            restored += 1
    listed.unlink(missing_ok=True)
    return restored


def embed_project(output, essay, used_here):
    import hashlib
    import io
    import zipfile

    import pymupdf

    from lib import pdfpages

    with pymupdf.open(output) as doc:
        pictures = pdf_pictures(doc)
    shared = {}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(essay, essay.name)
        for used in used_here:
            try:
                relative = used.relative_to(essay.parent)
            except ValueError:
                continue
            if used != essay and used.suffix.lower() != ".pdf" and used.stat().st_size < 60_000_000:
                if used.suffix.lower() in {".jpg", ".jpeg"}:
                    digest = hashlib.sha1(used.read_bytes()).hexdigest()
                    if digest in pictures:
                        shared[relative.as_posix()] = digest
                        continue
                bundle.write(used, relative.as_posix())
        if shared:
            bundle.writestr(SHARED, json.dumps(shared, indent=1))
    joined = Path(output).with_name(Path(output).stem + ".joined.pdf")
    with pymupdf.open(output) as doc:
        doc.embfile_add("essay-project.zip", buffer.getvalue(), filename="essay-project.zip", desc="Manicule project")
        doc.save(joined, garbage=3, deflate=True)
    pdfpages.calm(joined)
    shutil.move(joined, output)


def build(essay, output=None, check=False, keep=False):
    essay = Path(essay).resolve()
    if not essay.is_file():
        sys.exit(f"File not found: {essay}")
    from lib import util

    if essay.suffix.lower() in {".html", ".htm"}:
        cfg, source, report, compiler = {}, util.read_text(essay), None, None
        font_css = fonts.prepare([meta(source, "font", "Cambria")], print)
        match = re.search(r"<title>([\s\S]*?)</title>", source)
        title = html.unescape(match.group(1).strip()) if match else essay.stem
    else:
        compiler, source, title, report, font_css = compile_essay(essay)
        cfg = compiler.cfg
        report.show()
        if report.errors:
            sys.exit(f"\n{len(report.errors)} error(s) in {essay.name}. Fix them and run again; nothing was built.")

    src, words, latex, font = prepare(source, cfg, essay.parent, font_css)
    limit = cfg.get("word-limit")
    if limit and limit.replace(".", "").isdigit() and words > float(limit):
        print(f"warning: {words} words is over the limit of {limit}")
    if check:
        print(f"OK: {essay.name} has no errors ({words} words counted, {len(report.warnings) if report else 0} warning(s))")
        return

    if output is None:
        output = essay.with_name(re.sub(r"[^\w-]+", "_", title).strip("_") + ".pdf")
    output = Path(output).resolve()

    work = Path(tempfile.mkdtemp())
    page = essay.with_name(f".{essay.stem}.print.html") if essay.suffix.lower() in {".html", ".htm"} else work / "print.html"

    try:
        pages, raw, _, apart = paginate(src, work, page, cfg, str(essay))
        for line in said_apart(compiler, apart):
            print(f"warning: {line}")
        if keep:
            shutil.copy(page, essay.with_name(f"{essay.stem}.built.html"))
        first = body_start(pages, cfg)
        font_file = KATEX_FONT if latex else (fonts.find_system(font) or KATEX_FONT)
        numbered = cfg.get("page-numbers", "yes").lower() not in OFF
        continuous = cfg.get("page-numbering", "body").lower() == "continuous"
        has_cover = cfg.get("cover", "yes").lower() not in OFF
        count = number_pages(
            raw, output, first, font_file, title, numbered, continuous, has_cover,
            cfg, section_list(src, pages), rules=numbering_rules(pages), marks=pages, names=outline_names(src), src=src,
        )
        stamp_overlays(src, pages, output, work)
        if essay.suffix.lower() not in {".html", ".htm"} and cfg.get("embed-project", "yes").lower() not in OFF:
            embed_project(output, essay, compiler.bases.used())
    finally:
        page.unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)

    print(f"{count} pages, {words} words -> {output}")


def stamp_overlays(src, pages, output, work):
    found = [(key, inner) for key, inner in re.findall(r'<template class="ovt" data-id="(ov-\d+)">(.*?)</template>', src, re.S) if f".{key}" in pages]
    if not found:
        return
    import pymupdf

    from lib import pdffix

    sheets = "".join(f'<section class="cover cv cv-free ov-sheet">{inner}</section>' for _, inner in found)
    sheet = re.sub(r"(<body[^>]*>)[\s\S]*(</body>)", lambda m: m.group(1) + sheets + m.group(2), src, count=1)
    sheet = sheet.replace("</head>", "<style>html,body{background:transparent!important}</style></head>", 1)
    expanded, printable, pdf, empty = work / "ov.html", work / "ov.print.html", work / "ov.pdf", work / "ov.json"
    expanded.write_text(sheet, encoding="utf-8")
    empty.write_text("{}", encoding="utf-8")
    render(expanded, printable, "final", empty)
    print_pdf(printable, pdf)
    stamped = work / "stamped.pdf"
    with pymupdf.open(pdf) as layer, pymupdf.open(output) as doc:
        for index, (key, _) in enumerate(found):
            target = pages[f".{key}"] - 1
            if 0 <= target < len(doc) and index < len(layer):
                doc[target].show_pdf_page(doc[target].rect, layer, index, overlay=True)
        pdffix.fix_cmaps(doc)
        pdffix.plain_hyphens(doc)
        doc.save(stamped, garbage=3, deflate=True)
    shutil.move(stamped, output)


def shown_drawings(page):
    clips = []
    for drawing in page.get_drawings(extended=True):
        level = drawing.get("level", 0)
        clips = [clip for clip in clips if clip[0] < level]
        if drawing["type"] == "clip":
            clips.append((level, drawing["scissor"]))
        elif drawing["type"] != "group" and all(drawing["rect"].y0 < box.y1 - 0.5 and drawing["rect"].y1 > box.y0 + 0.5 for _, box in clips):
            yield drawing


def scan_page(page):
    digest = page_key(page)
    if digest in SCANNED:
        return SCANNED[digest]
    marks, spots, panels, rules = [], [], [], []
    lefts, floats = {}, {}
    for x0, y0, x1, y1, word, *_ in page.get_text("words"):
        match = re.fullmatch(r"@@([BE])(\d+)@@", word)
        if match and match.group(1) == "E":
            floats[int(match.group(2))] = (x1, y1)
        elif match:
            marks.append((int(match.group(2)), y0))
            lefts[int(match.group(2))] = x0
        elif y0 < page.rect.height - 48 and not PROBE.fullmatch(word):
            spots.append((y0, y1))
    for info in page.get_image_info():
        spots.append((info["bbox"][1], info["bbox"][3]))
    for drawing in shown_drawings(page):
        if is_mark(drawing.get("fill"), BAND_BLUE):
            continue
        rect = drawing["rect"]
        color = drawing.get("color") or ()
        note_rule = abs(rect.width - 0.28 * (page.rect.width - 2 * rect.x0)) < 1.5
        if note_rule and rect.height < 1.5 and rect.width > 20 and len(color) == 3 and all(abs(c - 0.35) < 0.02 for c in color) and rect.y0 > page.rect.height * 0.3:
            rules.append(rect.y0)
            continue
        if rect.height < page.rect.height * 0.7 and rect.y0 < page.rect.height - 48:
            spots.append((rect.y0, rect.y1))
            if drawing.get("fill") is not None and rect.height >= 6 and rect.width > 30:
                panels.append((rect.y0, rect.y1))
    note_top = min(rules) if rules else None
    if note_top is not None:
        spots = [spot for spot in spots if spot[0] < note_top - 1]
    wraps = {ident: (lefts[ident], *edge) for ident, edge in floats.items() if ident in lefts}
    return remember(SCANNED, digest, (marks, spots, panels, note_top, wraps))


def caption_edges(pdf, regions, idents):
    import pymupdf

    wanted = [(ident, regions[ident][0]) for ident in idents if regions.get(ident)]
    if not wanted:
        return
    drawn = {}
    with pymupdf.open(pdf) as doc:
        for ident, span in wanted:
            page = doc[span["page"]]
            if span["page"] not in drawn:
                drawn[span["page"]] = [d["rect"] for d in shown_drawings(page) if d["rect"].width > 30]
            left, right = span.get("x0", 0), span.get("x1", page.rect.width)
            clip = pymupdf.Rect(left, span["y0"], right, span["y1"])
            words = sorted((w for w in page.get_text("words", clip=clip) if not w[4].startswith("@@")), key=lambda w: (w[1], w[0]))
            if not words:
                continue
            first = words[0]
            text_end = max(w[3] for w in words if w[5] == first[5])
            lines = [w for w in words if w[1] > text_end - 0.5]
            rules = [rect.y0 for rect in drawn[span["page"]] if text_end + 1.5 < rect.y0 < span["y1"] and rect.x0 < right and rect.x1 > left]
            table_top = min([*rules, *(w[1] for w in lines)] or [span["y1"]])
            if table_top - text_end < 2:
                continue
            span["cap"] = round(text_end + min(4.0, (table_top - text_end) / 2), 2)
            span["grid"] = round(table_top, 2)


def map_frames(pdf, regions, src):
    import pymupdf

    grids = {}
    ident = None
    for mark, grid in re.findall(r'@@B(\d+)@@|<svg [^>]*?data-geo="([^"]+)"', src):
        if mark:
            ident = int(mark)
        elif ident is not None:
            grids.setdefault(ident, grid)
    if not grids:
        return
    with pymupdf.open(pdf) as doc:
        for ident, grid in grids.items():
            width, height = (float(part) for part in grid.split(":")[0].split(",")[2:4])
            for span in regions.get(ident) or []:
                page = doc[span["page"]]
                frames = [
                    drawing["rect"]
                    for drawing in shown_drawings(page)
                    if drawing["rect"].width > 60 and drawing["rect"].y0 > span["y0"] - 2 and drawing["rect"].y1 < span["y1"] + 4 and abs(drawing["rect"].width / max(1, drawing["rect"].height) - width / height) < 0.02
                ]
                if not frames:
                    continue
                frame = max(frames, key=lambda rect: rect.width)
                span["map"] = {"x": round(frame.x0, 2), "y": round(frame.y0, 2), "w": round(frame.width, 2), "h": round(frame.height, 2), "grid": grid}
                break


def studio_regions(pdf, margin=0):
    import pymupdf

    found = []
    boxes = []
    panels = []
    notes_at = []
    floats = {}
    with pymupdf.open(pdf) as doc:
        sizes = [(page.rect.width, page.rect.height) for page in doc]
        for number, page in enumerate(doc):
            marks, spots, backs, note_top, wraps = scan_page(page)
            if margin:
                low, high = margin - 2, page.rect.height - margin - 4
                spots = [b for b in spots if b[1] > low and b[0] < high]
            notes_at.append(note_top)
            found.extend((ident, number, y0) for ident, y0 in marks if ident not in wraps)
            floats.update({ident: [{"page": number, "y0": y0, "y1": wraps[ident][2], "t": y0, "x0": wraps[ident][0], "x1": wraps[ident][1]}] for ident, y0 in marks if ident in wraps})
            boxes.append(spots)
            panels.append(backs)
    found.sort(key=lambda item: (item[1], item[2]))

    def top_of(number, y0):
        tops = [p[0] for p in panels[number] if p[0] <= y0 + 1 and p[1] > y0 + 1]
        return min([y0, *tops])

    regions = {}
    for index, (ident, number, text_top) in enumerate(found):
        y0 = top_of(number, text_top)
        spans = []
        following = found[index + 1] if index + 1 < len(found) else None
        next_top = top_of(following[1], following[2]) if following else None
        if following is None:
            spans.append({"page": number, "y0": y0, "y1": sizes[number][1]})
            for after in range(number + 1, len(sizes)):
                if any(b[0] > 1 for b in boxes[after]):
                    spans.append({"page": after, "y0": 0, "y1": sizes[after][1]})
        elif following[1] == number:
            spans.append({"page": number, "y0": y0, "y1": next_top})
        else:
            spans.append({"page": number, "y0": y0, "y1": sizes[number][1]})
            for between in range(number + 1, following[1]):
                spans.append({"page": between, "y0": 0, "y1": sizes[between][1]})
            spans.append({"page": following[1], "y0": 0, "y1": next_top})
        spans[0]["t"] = text_top
        for position, span in enumerate(spans):
            reaches_bottom = span["y1"] >= sizes[span["page"]][1] - 1
            starts_top = span["y0"] == 0
            if not (reaches_bottom or starts_top):
                continue
            inside = [b for b in boxes[span["page"]] if b[1] >= span["y0"] - 1 and b[0] <= span["y1"] + 1]
            if not inside:
                span["y1"] = span["y0"] if starts_top else span["y0"] + 8
                continue
            if starts_top:
                span["y0"] = max(0, min(b[0] for b in inside) - 3)
            if reaches_bottom:
                span["y1"] = min(span["y1"], max(b[1] for b in inside) + 3)
        for span in spans:
            if span["y1"] < sizes[span["page"]][1] - 1 and span["y1"] - span["y0"] > 4:
                own = [b for b in boxes[span["page"]] if b[0] >= span["y0"] - 1 and b[0] < span["y1"] - 0.5]
                if own:
                    span["y1"] = min(span["y1"], max(b[1] for b in own) + 2)
        for span in spans:
            rule = notes_at[span["page"]]
            if rule is not None and span["y0"] < rule:
                span["y1"] = min(span["y1"], rule - 2)
        regions[ident] = [span for span in spans if span["y1"] - span["y0"] > 4]
    by_page = {}
    for spans in regions.values():
        for span in spans:
            by_page.setdefault(span["page"], []).append(span)
    for number, spans in by_page.items():
        spans.sort(key=lambda span: span["y0"])
        for before, after in zip(spans, spans[1:]):
            edge = after["y0"]
            if abs(before["y1"] - edge) > 1.5:
                continue
            cut = [b for b in boxes[number] if b[0] < edge - 0.5 and b[1] > edge + 0.5 and b[0] >= before["y0"] - 1 and b[1] - b[0] < 30]
            down = [b for b in cut if edge - b[0] > b[1] - edge]
            up = [b for b in cut if edge - b[0] <= b[1] - edge]
            moved = edge
            if down and not up:
                moved = min(max(b[1] for b in down) + 1, after["y1"] - 4)
            elif up and not down:
                moved = max(min(b[0] for b in up) - 1, before["y0"] + 4)
            if moved != edge:
                before["y1"] = moved
                after.update({"y0": moved, "top": edge})
    regions.update(floats)
    return sizes, regions, notes_at


def source_labels(compiler):
    labels = {}
    for key, entry in getattr(compiler, "bib_entries", {}).items():
        who = entry.leads[0] if entry.leads else None
        name = (who.org or who.family) if who else entry.get("title")[:30]
        labels[key] = f"{name} {entry.year}".strip()
    return labels


def cite_forms(compiler):
    from lib import citations

    entries = getattr(compiler, "bib_entries", {})
    style = compiler.cite_style()
    if style not in citations.STYLES:
        style = "apa"
    return {key: citations.form_samples(entry, style, entry.number or "n", entries) for key, entry in entries.items()}


def source_gaps(compiler):
    from lib.kits.bib import source_gaps as found

    return {key: [{"label": label, "slots": slots} for label, slots in missing] for key, missing in found(compiler).items()}


def used_files(compiler, families, css):
    from urllib.request import url2pathname

    used = dict(compiler.bases.tried)
    faces = [Path(url2pathname(unquote(url))) for url in re.findall(r'url\("file:(///[^"]+)"\)', css)]
    for path in {*faces, *filter(None, map(fonts.find_system, families))} - used.keys():
        used[path] = identity(path)
    return [[str(path), known] for path, known in sorted(used.items())]


def unmoved(uses):
    return all(same(path, known) for path, known in uses)


class Dropped(Exception):
    pass


HELD = {}
COMPILING = threading.RLock()


def compiled(essay, source, hold=False):
    from lib.parse import compile_text

    key = (str(essay), source, date.today())
    with COMPILING:
        parts = HELD.pop(key, None)
        HELD.clear()
        if parts is None or not unmoved(parts[0].bases.tried.items()):
            parts = compile_text(essay, source, True)
        if hold:
            HELD[key] = parts
    return parts


cdp.RESTING.append((lambda: WORKER.used, HELD.clear))


def words_of(essay, source, hold=False):
    return word_count(compiled(Path(essay).resolve(), source, hold)[2])


def said_apart(compiler, serials):
    notes = {item["serial"]: item for item in getattr(compiler, "note_items", [])}
    return [f"{notes[n]['where']}: Footnote {notes[n]['number']} is not on the page of its mark" for n in serials if n in notes]


def studio_build(essay, source, output, go_on=lambda: None):
    from lib.parse import page_lang

    WORKER.warm()
    cdp.warm()
    essay = Path(essay).resolve()
    compiler, head, body, title, report = compiled(essay, source)
    go_on()
    wanted = [compiler.cfg.get("font", ""), compiler.cfg.get("heading-font", ""), compiler.cfg.get("code-font", "")]
    wanted = [fonts.parse_family(f)[0] for f in wanted] + sorted(compiler.text_fonts)
    font_css = fonts.prepare(wanted, lambda message: report.warn(essay.name, message))
    page = f'<!doctype html>\n<html lang="{page_lang(compiler.cfg)}">\n{head}\n<body>\n{body}\n</body>\n</html>\n'
    page = compiler.run_jobs(page, fonts.parse_family(compiler.cfg["font"])[0], font_css)
    go_on()
    check_maths(page, compiler, report, essay)
    if RTL_TEXT.search(body):
        font_css += "\n" + rtl_faces()
    result = {
        "uses": used_files(compiler, wanted, font_css),
        "errors": list(report.errors),
        "warnings": list(report.warnings),
        "ranges": compiler.ranges,
        "front": compiler.front,
        "title": title,
        "labels": {f"{kind}:{ident}": value[0] for (kind, ident), value in compiler.registry.items()},
        "refTitles": dict(getattr(compiler, "ref_titles", {})),
        "unnamed": list(getattr(compiler, "unnamed", [])),
        "sectionWords": [[item["level"], item["title"], item["words"], item["counted"]] for item in section_words(page)],
        "cites": dict(getattr(compiler, "cite_map", {})),
        "sources": source_labels(compiler),
        "citeForms": cite_forms(compiler),
        "citeHtml": dict(getattr(compiler, "cite_html", {})),
        "sourceGaps": source_gaps(compiler),
        "settings": {
            key: compiler.cfg.get(key, "")
            for key in (
                "font", "font-size", "paper", "margins", "accent", "cover", "contents",
                "line-spacing", "paragraph-indent", "paragraph-spacing", "justify",
                "heading-style", "heading-size", "heading-color", "heading-align",
                "heading-case", "heading-font", "h2-size", "h3-size", "heading-numbers", "section-breaks", "citations", "contents-words", "heading-words", "language",
                "table-size",
            )
        },
        "fontCss": font_css,
    }
    try:
        src, words, latex, font = prepare(page, compiler.cfg, essay.parent, font_css)
        work = Path(tempfile.mkdtemp())
        printable = work / "print.html"
        try:
            cfg = compiler.cfg
            pages_recall(str(essay), source)
            pages, raw, footnotes, apart = paginate(src, work, printable, cfg, str(essay), light=True, go_on=go_on)
            result["warnings"] += said_apart(compiler, apart)
            go_on()
            pages_keep(str(essay), source)
            pages = printed_numbers(pages)
            has_cover = cfg.get("cover", "yes").lower() not in OFF
            first = body_start(pages, cfg)
            font_file = KATEX_FONT if latex else (fonts.find_system(font) or KATEX_FONT)
            numbered = cfg.get("page-numbers", "yes").lower() not in OFF
            continuous = cfg.get("page-numbering", "body").lower() == "continuous"
            count = number_pages(
                raw, output, first, font_file, title, numbered, continuous, has_cover,
                cfg, section_list(src, pages), True, rules=numbering_rules(pages), marks=pages, src=src,
            )
            go_on()
            sizes, regions, notes = studio_regions(output, margin_of(cfg))
            bare = getattr(compiler, "bare_lines", set())
            sided = getattr(compiler, "side_lines", set())
            caption_edges(output, regions, [item["id"] for item in compiler.ranges if item["kind"] == "table" and item["id"] not in bare | sided])
            for item in compiler.ranges:
                if item["kind"] == "table" and item["id"] in bare and regions.get(item["id"]):
                    regions[item["id"]][0]["bare"] = True
            map_frames(output, regions, src)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        overlays = {key[1:]: number - 1 for key, number in pages.items() if key.startswith(".ov-")}
        result.update({"pdf": str(output), "pages": count, "words": words, "sizes": sizes, "regions": regions, "notes": notes, "overlays": overlays, "footnotes": footnotes})
        return result
    except Exception as error:
        if report.errors and not isinstance(error, Dropped):
            return result
        raise


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Turn a plain-text document (or an HTML document) into a print-ready PDF.")
    parser.add_argument("essay", nargs="?", metavar="document", help="path to the document .txt (or .html) file")
    parser.add_argument("output", nargs="?", help="where to save the PDF (default: next to the document)")
    parser.add_argument("--check", action="store_true", help="only check the document for mistakes; do not make the PDF")
    parser.add_argument("--keep-html", action="store_true", help="also save the generated HTML (for debugging)")
    parser.add_argument("--samples", action="store_true", help="make a PDF with the first page of the document in four different looks")
    parser.add_argument("--fonts", nargs="?", const="", metavar="WORD",
                        help="list the available fonts (2,000+ Google Fonts); add a word or a category to narrow it")
    parser.add_argument("--install-font", metavar="NAME", help="download a font now instead of on first use")
    args = parser.parse_args()
    if args.fonts is not None:
        fonts.search(args.fonts)
        return
    if args.install_font:
        setup.ensure()
        css = fonts.prepare([args.install_font], lambda message: print(f"warning: {message}"))
        print(f"'{args.install_font}' is ready." if css or fonts.find_system(args.install_font) else "Not installed.")
        return
    if not args.essay:
        parser.error("give the path of the document .txt file")
    setup.ensure()
    if args.samples:
        from lib import samples

        print(f"style samples -> {samples.make(args.essay, lambda src, out: build(src, out))}")
        return
    if args.output and args.output.lower().endswith(".docx") and not args.check:
        from lib import docx_export

        try:
            done = docx_export.export(args.essay, args.output)
        except ValueError as error:
            sys.exit(str(error))
        print(f"{done['pages']} pages, {done['words']} words -> {done['path']}")
        return
    build(args.essay, args.output, args.check, args.keep_html)


if __name__ == "__main__":
    main()
