import posixpath
import re
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
V = "urn:schemas-microsoft-com:vml"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
DC = "http://purl.org/dc/elements/1.1/"
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}
TEXT_WIDTH_CM = 16.0
BREAK = "\\\\\n"
GUARD = "\u200b"
TAB = "\x1f"
BOX_WORDS = 60
MIN_CONTRAST = 1.5
PLAIN = (frozenset(), None, None, None)
FLAG_ORDER = ("bold", "italic", "underline", "strike", "sup", "sub", "smallcaps", "caps")
HEADINGS = {"h1", "h2", "h3"}
HIGHLIGHTS = {
    "yellow": "highlight",
    "green": "#00ff00",
    "cyan": "#00ffff",
    "magenta": "#ff00ff",
    "blue": "#0000ff",
    "red": "#ff0000",
    "darkBlue": "#000080",
    "darkCyan": "#008080",
    "darkGreen": "#008000",
    "darkMagenta": "#800080",
    "darkRed": "#800000",
    "darkYellow": "#808000",
    "darkGray": "#808080",
    "lightGray": "#c0c0c0",
    "black": "#000000",
}
GREEK = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", "ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖαβχδεφγηιϕκλμνοπθρστυϖωξψζ"))
SYMBOL = dict(
    zip(
        bytes.fromhex("222427405c5e7ea2a3a4a5abacadaeafb0b1b2b3b4b5b6b7b8b9babbbcc5c6c7c8c9cacbcccdcecfd0d1d2d3d4d5d6d7d8d9dadbdcdddedfe5f2"),
        "∀∃∋≅∴⊥∼′≤⁄∞↔←↑→↓°±″≥×∝∂•÷≠≡≈…⊕∅∩∪⊃⊇⊄⊂⊆∈∉∠∇®©™∏√⋅¬∧∨⇔⇐⇑⇒⇓∑∫",
    )
)
WINGDINGS = dict(zip(bytes.fromhex("4a4c6c6e6f7176a7a8d8dfe0e1e2e8f0fbfcfdfe"), "☺☹●■□❑❖▪◻➢←→↑↓➔⇨✗✓☒☑"))
WINGDINGS2 = dict(zip(bytes.fromhex("4f505254a3"), "✗✓☑☒☐"))
NARY = {"∑": "\\sum", "∏": "\\prod", "∫": "\\int", "∬": "\\iint", "∭": "\\iiint", "∮": "\\oint", "⋃": "\\bigcup", "⋂": "\\bigcap", "⋁": "\\bigvee", "⋀": "\\bigwedge"}
ACCENTS = {
    "\u0300": "\\grave",
    "\u0301": "\\acute",
    "\u0302": "\\hat",
    "\u0303": "\\tilde",
    "\u0304": "\\bar",
    "\u0305": "\\overline",
    "\u0306": "\\breve",
    "\u0307": "\\dot",
    "\u0308": "\\ddot",
    "\u030c": "\\check",
    "\u20d7": "\\vec",
}
FUNCTIONS = set("sin cos tan cot sec csc sinh cosh tanh arcsin arccos arctan log ln exp lim max min det gcd sup inf arg deg dim ker".split())
FENCES = {"": ".", "{": "\\{", "}": "\\}", "‖": "\\|", "⌊": "\\lfloor", "⌋": "\\rfloor", "⌈": "\\lceil", "⌉": "\\rceil", "⟨": "\\langle", "⟩": "\\rangle"}
LATEX_HINT = re.compile(r"\\[A-Za-z\\{}\[\],;:!|]|[\^_]\{")
FIGURE_CAPTION = re.compile(r"^(\*{0,3})(?:figure|fig\.?)\s*\w*\d+(?:\.\d+)*\s*[.:\-\u2013\u2014]?\1\s*", re.I)
TABLE_CAPTION = re.compile(r"^(\*{0,3})table\s*\w*\d+(?:\.\d+)*\s*[.:\-\u2013\u2014]?\1\s*", re.I)
LABEL_END = (".", ":", "-", "\u2013", "\u2014", "*")
TYPED_NUMBER = re.compile(r"^\d{1,2}(?:\.\d{1,2})*[.)]?\s+\S")
WHOLE_EMPHASIS = re.compile(r"^(\*{1,3})([^*]+)\1$")
MONO = re.compile(r"mono|courier|consol|code|menlo|typewriter", re.I)
EQUATION = re.compile(r"\$[^$]+\$")
EQUATION_LABEL = re.compile(r"\(\d+(?:\.\d+)*\)")
CARD = re.compile(r"(?:●\s*){3}(\S+)\s+(\S.*?) · .*")


def w(tag):
    return f"{{{W}}}{tag}"


def m(tag):
    return f"{{{M}}}{tag}"


def flag(element, tag):
    found = element.find(w(tag)) if element is not None else None
    if found is None:
        return None
    return found.get(w("val")) not in {"0", "false", "none", "off"}


def on(element, tag):
    return bool(flag(element, tag))


def value(element, tag):
    found = element.find(w(tag)) if element is not None else None
    return found.get(w("val")) if found is not None else None


def number(text, default=0):
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return default


def escape(text):
    text = text.replace("\\", "\\\\")
    for char in "*_[@$`{":
        text = text.replace(char, "\\" + char)
    return text


def bare(text):
    return re.sub(r"\\([\\*_\[\]@$`{])", r"\1", text)


def code_of(pieces):
    words = [piece for piece in pieces if piece[3] == "text" and piece[0].strip()]
    if not words or not all("code" in piece[1][0] for piece in words) or any(piece[3] != "text" and piece[0] != BREAK for piece in pieces):
        return None
    return "".join(bare(text) if kind == "text" else "\n" for text, _, _, kind in pieces)


def fenced(code):
    lines = code.split("\n")
    info = lines.pop(0)[1:] if lines[0].startswith(TAB) else ""
    found = [re.match(r"\s*(\d+)(?:\t|$)", line) for line in lines]
    if len(lines) > 1 and all(found) and all(int(after.group(1)) == int(before.group(1)) + 1 for before, after in zip(found, found[1:])):
        lines = [line[hit.end() :] for line, hit in zip(lines, found)]
    lines = [line.rstrip().replace("\t", "    ") for line in lines]
    margin = min((len(line) - len(line.lstrip(" ")) for line in lines if line), default=0)
    lines = [line[margin:] for line in lines]
    return "\n".join(["```" + info] + [GUARD + line if line.lstrip().startswith("```") else line for line in lines] + ["```"])


def flat(text):
    return " ".join(text.replace(BREAK, " ").split())


def trim(text):
    text = re.sub(r"(?<=\S)  +(?=\S)", " ", text.strip())
    while text.endswith("\\\\") and not text.endswith("\\\\\\"):
        text = text[:-2].rstrip()
    while text.startswith(BREAK):
        text = text[len(BREAK) :].lstrip()
    return text


def guard(line):
    if line.startswith(("#", ">", "|", "```", "---")) or re.match(r"[-+]\s", line):
        return "\\" + line
    found = re.match(r"(\d+)([.)]\s)", line)
    if found:
        return f"{found.group(1)}\\{line[found.end(1) :]}"
    if line.startswith((":::", "%%")) or re.match(r"//(\s|$)", line):
        return GUARD + line
    return line


def guarded(text):
    return "\n".join(guard(line) for line in text.split("\n"))


def unwrapped(text):
    found = WHOLE_EMPHASIS.match(text)
    return found.group(2) if found else text


def shading(props):
    fill = props.find(w("shd")) if props is not None else None
    if fill is None:
        return None
    shade = ((fill.get(w("color")) if fill.get(w("val")) == "solid" else fill.get(w("fill"))) or "").lower()
    return shade if re.fullmatch(r"[0-9a-f]{6}", shade) and shade != "ffffff" else None


def luminance(color):
    levels = [int(color.lstrip("#")[spot : spot + 2], 16) / 255 for spot in (0, 2, 4)]
    red, green, blue = (level / 12.92 if level <= 0.03928 else ((level + 0.055) / 1.055) ** 2.4 for level in levels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def readable(color, ground):
    top, bottom = sorted((luminance(color), luminance(ground)), reverse=True)
    return (top + 0.05) / (bottom + 0.05) >= MIN_CONTRAST


def painted(text, fill):
    whole = re.fullmatch(r"\[(.*)\]\{([^{}]*)\}", text)
    if whole:
        return f"[{whole.group(1)}]{{{whole.group(2)} fill=#{fill}}}"
    return f"[{text}]{{fill=#{fill}}}"


def run_props(props):
    out = {}
    if props is None:
        return out
    for key, tags in (("bold", ("b",)), ("italic", ("i",)), ("strike", ("strike", "dstrike")), ("caps", ("caps",)), ("smallcaps", ("smallCaps",)), ("hidden", ("vanish",))):
        for tag in tags:
            state = flag(props, tag)
            if state is not None:
                out[key] = state or out.get(key, False)
    underline = props.find(w("u"))
    if underline is not None:
        out["underline"] = underline.get(w("val"), "single") not in {"none", "0", "false"}
    vert = props.find(w("vertAlign"))
    if vert is not None:
        out["vert"] = vert.get(w("val"), "")
    color = props.find(w("color"))
    if color is not None:
        shade = (color.get(w("val")) or "").lower()
        out["color"] = shade if re.fullmatch(r"[0-9a-f]{6}", shade) else None
    size = props.find(w("sz"))
    if size is not None and number(size.get(w("val"))):
        out["size"] = number(size.get(w("val")))
    fonts = props.find(w("rFonts"))
    if fonts is not None and (fonts.get(w("ascii")) or fonts.get(w("hAnsi"))):
        out["font"] = fonts.get(w("ascii")) or fonts.get(w("hAnsi"))
    mark = props.find(w("highlight"))
    if mark is not None:
        out["bg"] = HIGHLIGHTS.get(mark.get(w("val")))
    if props.find(w("shd")) is not None and not out.get("bg"):
        shade = shading(props)
        out["bg"] = f"#{shade}" if shade else None
    return out


def symbol(font, char):
    try:
        code = int(char or "", 16)
    except ValueError:
        return ""
    low = code - 0xF000 if code >= 0xF000 else code
    font = (font or "").lower()
    if font == "symbol":
        return SYMBOL.get(low) or GREEK.get(chr(low)) or (chr(low) if 0x20 < low < 0x7F else "")
    if font.startswith("wingdings"):
        return (WINGDINGS2 if font.endswith("2") else WINGDINGS if font == "wingdings" else {}).get(low, "")
    if font.startswith("webdings"):
        return ""
    return chr(code) if code < 0xE000 else chr(low) if 0x20 < low < 0x7F else ""


def numeral(count, fmt):
    if fmt in {"lowerLetter", "upperLetter"}:
        letter = chr(ord("a") + (count - 1) % 26) * ((count - 1) // 26 + 1) if count > 0 else ""
        return letter.upper() if fmt == "upperLetter" else letter
    if fmt in {"lowerRoman", "upperRoman"}:
        out, left = "", max(count, 0)
        for size, mark in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
            while left >= size:
                out += mark
                left -= size
        return out.upper() if fmt == "upperRoman" else out
    if fmt == "decimalZero":
        return f"{count:02d}"
    return str(count)


def math_text(text):
    text = re.sub("[\u2061-\u2064]", "", text).replace("\u2212", "-").replace("\\", "\\backslash ")
    for char in "{}%#&_$":
        text = text.replace(char, "\\" + char)
    return text


def math_base(text):
    return text if re.fullmatch(r"\w|\\[A-Za-z]+", text) else f"{{{text}}}"


def math_part(node, name):
    found = node.find(m(name))
    return omml(found).strip() if found is not None else ""


def math_prop(node, kind, name):
    found = node.find(f"{m(kind + 'Pr')}/{m(name)}")
    return found.get(m("val"), "") if found is not None else None


def math_piece(node):
    if not node.tag.startswith(f"{{{M}}}"):
        return ""
    kind = node.tag.rpartition("}")[2]
    if kind.endswith("Pr"):
        return ""
    if kind == "r":
        text = "".join(part.text or "" for part in node.findall(m("t")))
        if node.find(f"{m('rPr')}/{m('nor')}") is not None and text.strip():
            return f"\\text{{{math_text(text)}}}"
        return math_text(text)
    if kind == "f":
        top, bottom, shape = math_part(node, "num"), math_part(node, "den"), math_prop(node, "f", "type")
        if shape == "lin":
            return f"{top}/{bottom}"
        return f"\\binom{{{top}}}{{{bottom}}}" if shape == "noBar" else f"\\frac{{{top}}}{{{bottom}}}"
    if kind == "sSup":
        return f"{math_base(math_part(node, 'e'))}^{{{math_part(node, 'sup')}}}"
    if kind == "sSub":
        return f"{math_base(math_part(node, 'e'))}_{{{math_part(node, 'sub')}}}"
    if kind == "sSubSup":
        return f"{math_base(math_part(node, 'e'))}_{{{math_part(node, 'sub')}}}^{{{math_part(node, 'sup')}}}"
    if kind == "sPre":
        return f"{{}}_{{{math_part(node, 'sub')}}}^{{{math_part(node, 'sup')}}}{math_base(math_part(node, 'e'))}"
    if kind == "rad":
        degree = math_part(node, "deg")
        hidden = math_prop(node, "rad", "degHide") in {"", "1", "on", "true"}
        return f"\\sqrt{{{math_part(node, 'e')}}}" if hidden or not degree else f"\\sqrt[{degree}]{{{math_part(node, 'e')}}}"
    if kind == "nary":
        sign = math_prop(node, "nary", "chr")
        out = NARY.get("∫" if sign is None else sign, sign or "")
        low, high = math_part(node, "sub"), math_part(node, "sup")
        return out + (f"_{{{low}}}" if low else "") + (f"^{{{high}}}" if high else "") + f" {math_part(node, 'e')}"
    if kind == "d":
        left, right, gap = math_prop(node, "d", "begChr"), math_prop(node, "d", "endChr"), math_prop(node, "d", "sepChr")
        left, right = "(" if left is None else left, ")" if right is None else right
        inner = f" {'|' if gap is None else math_text(gap)} ".join(omml(item).strip() for item in node.findall(m("e")))
        return f"\\left{FENCES.get(left, left)} {inner} \\right{FENCES.get(right, right)}"
    if kind == "func":
        name = math_part(node, "fName")
        name = f"\\{name}" if name in FUNCTIONS else name if name.startswith("\\") else f"\\operatorname{{{name}}}"
        return f"{name} {math_part(node, 'e')}"
    if kind in {"limLow", "limUpp"}:
        base, limit = math_part(node, "e"), math_part(node, "lim")
        if kind == "limLow" and base in FUNCTIONS:
            return f"\\{base}_{{{limit}}}"
        return f"\\{'underset' if kind == 'limLow' else 'overset'}{{{limit}}}{{{base}}}"
    if kind == "acc":
        sign = ACCENTS.get(math_prop(node, "acc", "chr") or "\u0302", "\\hat")
        return f"{sign}{{{math_part(node, 'e')}}}"
    if kind == "bar":
        return f"\\{'overline' if math_prop(node, 'bar', 'pos') == 'top' else 'underline'}{{{math_part(node, 'e')}}}"
    if kind == "groupChr":
        return f"\\{'overbrace' if math_prop(node, 'groupChr', 'pos') == 'top' else 'underbrace'}{{{math_part(node, 'e')}}}"
    if kind == "m":
        rows = " \\\\ ".join(" & ".join(omml(item).strip() for item in row.findall(m("e"))) for row in node.findall(m("mr")))
        return f"\\begin{{matrix}} {rows} \\end{{matrix}}"
    if kind == "eqArr":
        rows = " \\\\ ".join(omml(item).strip() for item in node.findall(m("e")))
        return f"\\begin{{aligned}} {rows} \\end{{aligned}}"
    return omml(node)


def omml(node):
    return "".join(math_piece(child) for child in node)


def latex(node):
    text = " ".join(omml(node).split())
    if text and not LATEX_HINT.search(text):
        text = f"\\textstyle {text}"
    return text


class Converter:
    def __init__(self, path, images):
        self.zip = zipfile.ZipFile(path)
        self.images = images
        self.saved = {}
        self.notes = []
        self.note_ids = {}
        self.blocks = []
        self.settings = {}
        self.warnings = []
        self.math = 0
        self.lost = 0
        self.dropped = 0
        self.caption = None
        self.trail = []
        self.fields = []
        self.inside = 0
        self.counters = {}
        self.started = set()
        self.headings = []
        self.numbered = 0
        self.hint = ""
        self.ground = None
        self.cache = {}
        self.part_rels = {}
        self.usual_size = None
        self.usual_color = None
        self.usual_font = None
        self.default_size = 20
        self.default_font = None
        self.default_style = None
        self.styles = self.read_styles()
        self.abstracts, self.nums = self.read_numbering()
        self.rels = self.read_rels("word/_rels/document.xml.rels")
        self.sources = {"footnote": self.read_notes("footnote"), "endnote": self.read_notes("endnote")}

    def xml(self, name):
        try:
            return ET.fromstring(self.zip.read(name))
        except KeyError:
            return None

    def read_rels(self, name):
        if name in self.part_rels:
            return self.part_rels[name]
        root = self.xml(name)
        rels = {}
        if root is not None:
            for rel in root.findall(f"{{{PKG}}}Relationship"):
                rels[rel.get("Id")] = (rel.get("Target"), rel.get("TargetMode") == "External")
        self.part_rels[name] = rels
        return rels

    def read_styles(self):
        root = self.xml("word/styles.xml")
        styles = {}
        if root is None:
            return styles
        base = root.find(f"{w('docDefaults')}/{w('rPrDefault')}/{w('rPr')}")
        self.default_size = run_props(base).get("size", 20)
        self.default_font = run_props(base).get("font")
        for style in root.findall(w("style")):
            name_node = style.find(w("name"))
            name = (name_node.get(w("val")) if name_node is not None else "").lower()
            props = style.find(w("pPr"))
            outline = props.find(w("outlineLvl")) if props is not None else None
            based = style.find(w("basedOn"))
            listed = props.find(w("numPr")) if props is not None else None
            indent = props.find(w("ind")) if props is not None else None
            ident = style.get(w("styleId"))
            if style.get(w("type")) == "paragraph" and style.get(w("default")) in {"1", "true"}:
                self.default_style = ident
            styles[ident] = {
                "name": name,
                "outline": int(outline.get(w("val"))) if outline is not None else None,
                "based": based.get(w("val")) if based is not None else None,
                "run": run_props(style.find(w("rPr"))),
                "num": (value(listed, "numId"), value(listed, "ilvl")) if listed is not None else None,
                "indent": indent,
                "align": value(props, "jc"),
                "break": flag(props, "pageBreakBefore"),
            }
        return styles

    def read_level(self, node):
        text, start, indent = node.find(w("lvlText")), value(node, "start"), node.find(f"{w('pPr')}/{w('ind')}")
        left = number(indent.get(w("left")) or indent.get(w("start")), None) if indent is not None else None
        return {"fmt": value(node, "numFmt") or "decimal", "text": (text.get(w("val")) or "") if text is not None else None, "start": number(start, 1), "left": left}

    def read_numbering(self):
        root = self.xml("word/numbering.xml")
        abstracts, nums = {}, {}
        if root is None:
            return abstracts, nums
        for abstract in root.findall(w("abstractNum")):
            levels = {number(level.get(w("ilvl"))): self.read_level(level) for level in abstract.findall(w("lvl"))}
            abstracts[abstract.get(w("abstractNumId"))] = {"levels": levels, "link": value(abstract, "numStyleLink")}
        for num in root.findall(w("num")):
            overrides = {}
            for item in num.findall(w("lvlOverride")):
                start, level = value(item, "startOverride"), item.find(w("lvl"))
                overrides[number(item.get(w("ilvl")))] = {"start": number(start, None), "level": self.read_level(level) if level is not None else None}
            nums[num.get(w("numId"))] = {"abstract": value(num, "abstractNumId"), "overrides": overrides}
        return abstracts, nums

    def read_notes(self, kind):
        root = self.xml(f"word/{kind}s.xml")
        notes = {}
        if root is None:
            return notes
        for note in root.findall(w(kind)):
            if note.get(w("type")) in {"separator", "continuationSeparator", "continuationNotice"}:
                continue
            notes[note.get(w("id"))] = note
        return notes

    def style_of(self, paragraph):
        node = paragraph.find(f"{w('pPr')}/{w('pStyle')}")
        return node.get(w("val")) if node is not None else None

    def chain(self, style_id):
        out, seen = [], set()
        while style_id and style_id not in seen and style_id in self.styles:
            seen.add(style_id)
            out.append(self.styles[style_id])
            style_id = self.styles[style_id]["based"]
        return out

    def inherited(self, style_id, key):
        for style in self.chain(style_id or self.default_style):
            if style[key] is not None:
                return style[key]
        return None

    def style_run(self, style_id):
        if style_id not in self.cache:
            merged = {}
            for style in reversed(self.chain(style_id)):
                merged.update(style["run"])
            self.cache[style_id] = merged
        return self.cache[style_id]

    def base_props(self, style_id, looks=False):
        usual = self.style_run(self.default_style)
        own = self.style_run(style_id) if style_id in self.styles else usual
        base = {"size": own.get("size") or usual.get("size") or self.default_size, "font": own.get("font") or usual.get("font") or self.default_font}
        return {**own, **base} if looks else base

    def kind_of(self, style_id):
        seen = set()
        while style_id and style_id not in seen:
            seen.add(style_id)
            style = self.styles.get(style_id)
            if not style:
                break
            name = style["name"]
            match = re.fullmatch(r"heading (\d)", name)
            if match:
                return f"h{min(int(match.group(1)), 3)}"
            if name in {"title", "subtitle", "caption", "quote", "intense quote", "block text"}:
                return "quote" if name.endswith(("quote", "text")) else name
            if name.startswith("toc") or name == "table of figures":
                return "toc" if name.startswith("toc") else "tof"
            if style["outline"] is not None and style["outline"] < 9:
                return f"h{min(style['outline'] + 1, 3)}"
            style_id = style["based"]
        lowered = (style_id or "").lower()
        match = re.fullmatch(r"heading(\d)", lowered)
        return f"h{min(int(match.group(1)), 3)}" if match else "p"

    def image(self, rel_id, extent):
        target = self.rels.get(rel_id)
        if not target or target[1]:
            return None
        member = posixpath.normpath(posixpath.join("word", target[0])).lstrip("/")
        suffix = Path(member).suffix.lower()
        if suffix not in IMAGE_TYPES:
            self.warnings.append(f"skipped a picture in an unsupported format ({suffix or 'unknown'})")
            return None
        if member not in self.saved:
            try:
                data = self.zip.read(member)
            except KeyError:
                return None
            self.images.mkdir(parents=True, exist_ok=True)
            name = f"image{len(self.saved) + 1}{suffix}"
            (self.images / name).write_bytes(data)
            self.saved[member] = name
        width = None
        if extent:
            width = max(10, min(100, round(extent / 360000 / TEXT_WIDTH_CM * 100)))
        return {"src": f"images/{self.saved[member]}", "width": width}

    def scan(self, node, state, extent=None):
        for child in node:
            if child.tag == f"{{{MC}}}AlternateContent":
                pick = child.find(f"{{{MC}}}Choice")
                pick = pick if pick is not None else child.find(f"{{{MC}}}Fallback")
                if pick is not None:
                    self.scan(pick, state, extent)
                continue
            if child.tag == w("txbxContent"):
                state["boxes"].append(child)
                continue
            width = extent
            if child.tag == w("drawing"):
                size = child.find(f".//{{{WP}}}extent")
                width = number(size.get("cx"), None) if size is not None else None
                data = child.find(f".//{{{A}}}graphicData")
                self.dropped += 1 if data is not None and re.search(r"/(chart|diagram)$", data.get("uri") or "") else 0
            picture = None
            if child.tag == f"{{{A}}}blip":
                picture = self.image(child.get(f"{{{R}}}embed"), width)
            elif child.tag == f"{{{V}}}imagedata":
                picture = self.image(child.get(f"{{{R}}}id"), None)
            if picture:
                state["pictures"].append(picture)
            self.scan(child, state, width)

    def run_style(self, run, base):
        direct = run.find(w("rPr"))
        props = dict(base)
        linked = value(direct, "rStyle")
        if linked:
            props.update(self.style_run(linked))
        props.update(run_props(direct))
        return props

    def look(self, props, mode, linked):
        if mode in {"plain", "running"}:
            return PLAIN
        font = props.get("font")
        if font and font != self.usual_font and MONO.search(font):
            return (frozenset({"code"}), None, None, None)
        flags = {name for name in ("bold", "italic", "underline", "strike", "smallcaps", "caps") if props.get(name)}
        if props.get("vert") in {"superscript", "subscript"}:
            flags.add("sup" if props["vert"] == "superscript" else "sub")
        if mode == "light":
            return (frozenset(flags & {"italic", "sup", "sub"}), None, None, None)
        color, shade, size = props.get("color"), props.get("bg"), props.get("size")
        if color in {"000000", self.usual_color} or linked:
            color = None
        ground = "ffff00" if shade == "highlight" else shade[1:] if shade else self.ground or "ffffff"
        if color and not readable(color, ground):
            color = None
        if mode != "full" or not size or not self.usual_size or abs(size - self.usual_size) < 2:
            size = None
        if linked:
            flags.discard("underline")
        return (frozenset(flags), color, shade, size)

    def field_mark(self, kind, state):
        if kind == "begin":
            self.fields.append({"code": "", "open": True, "kind": "", "link": None})
            return ""
        if not self.fields:
            return ""
        field = self.fields[-1]
        token = ""
        if field["open"]:
            field["open"] = False
            token = self.field_code(field, state)
        if kind == "end":
            self.fields.pop()
        return token

    def field_code(self, field, state):
        code = field["code"].strip()
        name = code.split(None, 1)[0].upper() if code else ""
        field["kind"] = name
        if name == "HYPERLINK":
            found = re.search(r'HYPERLINK\s+"([^"]+)"', code, re.I)
            field["link"] = found.group(1) if found else None
        elif name == "TOC":
            listed = re.search(r'\\c\s+"?(\w+)', code)
            key = "contents" if not listed else "list-of-tables" if listed.group(1).lower().startswith("tab") else "list-of-figures"
            self.settings[key] = "yes"
        elif state["mode"] == "running" and name in {"PAGE", "NUMPAGES", "SECTIONPAGES"}:
            return "{page}" if name == "PAGE" else "{pages}"
        return ""

    def in_toc(self):
        return any(field["kind"] == "TOC" and not field["open"] for field in self.fields)

    def field_link(self):
        return next((field["link"] for field in reversed(self.fields) if field["link"] and not field["open"]), None)

    def fresh(self, mode="full"):
        return {"pictures": [], "boxes": [], "tables": [], "page_break": False, "pieces": [], "mode": mode}

    def inline(self, container, mode="full", state=None, base=None):
        state = state if state is not None else self.fresh(mode)
        state["mode"] = mode
        base = base or self.base_props(None)
        pieces = []

        def add(text, style=PLAIN, link=None, kind="text"):
            if not text:
                return
            if pieces and pieces[-1][1] == style and pieces[-1][2] == link and pieces[-1][3] == kind:
                pieces[-1] = (pieces[-1][0] + text, style, link, kind)
            else:
                pieces.append((text, style, link, kind))

        def clean(text):
            return text if mode == "running" else escape(text)

        def run(node, link):
            props = self.run_style(node, base)
            style = self.look(props, mode, bool(link or self.field_link()))
            for part in node:
                tag = part.tag
                if tag == w("fldChar"):
                    add(self.field_mark(part.get(w("fldCharType")), state), PLAIN, None, "mark")
                    continue
                if tag == w("instrText"):
                    if self.fields and self.fields[-1]["open"]:
                        self.fields[-1]["code"] += part.text or ""
                    continue
                if self.in_toc() or props.get("hidden"):
                    continue
                if mode == "running" and self.fields and self.fields[-1]["kind"] in {"PAGE", "NUMPAGES", "SECTIONPAGES"}:
                    continue
                target = self.field_link() or link
                if tag == w("t"):
                    add(clean(part.text or ""), style, target)
                elif tag == w("tab"):
                    add(TAB if mode == "running" else "\t" if "code" in style[0] else " ", style, target)
                elif tag == w("noBreakHyphen"):
                    add("-", style, target)
                elif tag == w("sym"):
                    glyph = symbol(part.get(w("font")), part.get(w("char")))
                    self.lost += 0 if glyph else 1
                    add(clean(glyph), style, target)
                elif tag in {w("br"), w("cr")}:
                    if part.get(w("type")) == "page":
                        state["page_break"] = True
                    elif part.get(w("type")) != "column":
                        add(" " if mode in {"plain", "running"} else BREAK, PLAIN, None, "mark")
                elif tag in {w("footnoteReference"), w("endnoteReference")} and mode in {"full", "small"}:
                    add(self.note_mark(tag.rpartition("}")[2][:-9], part.get(w("id"))), PLAIN, None, "mark")
            if mode != "running" and not self.in_toc():
                self.scan(node, state)

        def walk(node, link=None):
            for child in node:
                tag = child.tag
                if tag == w("r"):
                    run(child, link)
                elif tag == w("hyperlink"):
                    target = self.rels.get(child.get(f"{{{R}}}id"))
                    walk(child, target[0] if target and target[1] and mode != "plain" else link)
                elif tag == w("fldSimple"):
                    field = {"code": child.get(w("instr")) or "", "open": False, "kind": "", "link": None}
                    token = self.field_code(field, state)
                    if token:
                        add(token, PLAIN, None, "mark")
                    elif field["kind"] != "TOC":
                        walk(child, field["link"] or link)
                elif tag in {w("smartTag"), w("ins"), w("moveTo"), w("sdt"), w("sdtContent"), w("customXml"), w("dir"), w("bdo")}:
                    walk(child, link)
                elif tag == f"{{{MC}}}AlternateContent":
                    pick = child.find(f"{{{MC}}}Choice")
                    pick = pick if pick is not None else child.find(f"{{{MC}}}Fallback")
                    if pick is not None:
                        walk(pick, link)
                elif tag in {m("oMath"), m("oMathPara")} and mode != "running" and not self.in_toc():
                    for formula in [child] if tag == m("oMath") else child.findall(m("oMath")):
                        text = latex(formula)
                        if text:
                            self.math += 1
                            if pieces and pieces[-1][3] == "math":
                                add("\n\n", PLAIN, None, "gap")
                            add(f"${text}$", PLAIN, None, "math")

        walk(container)
        state["pieces"] = pieces
        return self.compose(pieces), state

    def compose(self, pieces):
        return trim("".join(self.wrap(text, style, link) if kind == "text" else text for text, style, link, kind in pieces))

    def wrap(self, text, style, link):
        lead = text[: len(text) - len(text.lstrip(" "))]
        tail = text[len(text.rstrip(" ")) :]
        core = text.strip(" ")
        if not core:
            return text
        flags, color, shade, size = style
        options = []
        if "code" in flags:
            raw = bare(core).replace("\t", " ")
            core, flags = (core.replace("\t", " "), set()) if "`" in raw else (f"`{raw}`", set())
        if size:
            options.append(f"size={size / 2:g}")
        if color:
            options.append(f"color=#{color}")
        if shade:
            options.append("highlight" if shade == "highlight" else f"bg={shade}")
        if options or flags - {"bold", "italic"} or link:
            core = core.replace("]", "\\]")
        if options or flags - {"bold", "italic"}:
            core = f"[{core}]{{{' '.join(options + [name for name in FLAG_ORDER if name in flags])}}}"
        elif flags == {"bold", "italic"}:
            core = f"***{core}***"
        elif "bold" in flags:
            core = f"**{core}**"
        elif "italic" in flags:
            core = f"*{core}*"
        if link:
            core = f"[{core}]({link.replace(' ', '%20').replace(')', '%29')})"
        return f"{lead}{core}{tail}"

    def note_mark(self, kind, ident):
        key = (kind, ident)
        if key not in self.note_ids:
            note = self.sources[kind].get(ident)
            if note is None:
                return ""
            self.notes.append("")
            spot = len(self.notes)
            self.note_ids[key] = spot
            held = (self.rels, self.fields)
            self.rels, self.fields = self.read_rels(f"word/_rels/{kind}s.xml.rels"), []
            text = " ".join(part for part in (flat(self.inline(p, "small")[0]) for p in note.iter(w("p"))) if part)
            self.rels, self.fields = held
            self.notes[spot - 1] = f"[^{spot}]: {text}"
        return f"[^{self.note_ids[key]}]"

    def levels_of(self, num_id):
        num = self.nums[num_id]
        abstract = self.abstracts.get(num["abstract"])
        if abstract and not abstract["levels"] and abstract["link"]:
            linked = self.styles.get(abstract["link"], {}).get("num")
            other = self.nums.get(linked[0]) if linked else None
            if other and other is not num and other["abstract"] in self.abstracts:
                return other["abstract"], self.abstracts[other["abstract"]]["levels"]
        return num["abstract"], abstract["levels"] if abstract else {}

    def listing(self, paragraph, style_id):
        direct = paragraph.find(f"{w('pPr')}/{w('numPr')}")
        num_id, level, depth = value(direct, "numId"), value(direct, "ilvl"), None
        if num_id is None:
            for style in self.chain(style_id):
                if style["num"]:
                    level = level if level is not None else style["num"][1]
                if style["num"] and style["num"][0]:
                    num_id = style["num"][0]
                    hint = re.search(r"^list (?:bullet|number) (\d)$", style["name"])
                    depth = int(hint.group(1)) - 1 if hint else None
                    break
        if num_id in {None, "0"} or num_id not in self.nums:
            return None
        level = number(level)
        abstract, levels = self.levels_of(num_id)
        override = self.nums[num_id]["overrides"].get(level, {}).get("level")
        spec = override or levels.get(level) or {"fmt": "decimal", "text": f"%{level + 1}.", "start": 1}
        counts = self.counters.setdefault(abstract, {})
        if num_id not in self.started:
            self.started.add(num_id)
            for spot, change in self.nums[num_id]["overrides"].items():
                if change["start"] is not None:
                    counts[spot] = change["start"] - 1
        counts[level] = counts[level] + 1 if level in counts else spec["start"]
        for deeper in [spot for spot in counts if spot > level]:
            del counts[deeper]
        pattern = f"%{level + 1}." if spec["text"] is None else spec["text"]
        out = {"depth": level if depth is None else depth, "number": counts[level], "label": ""}
        if spec["fmt"] == "bullet":
            indent = paragraph.find(f"{w('pPr')}/{w('ind')}")
            left = number(indent.get(w("left")) or indent.get(w("start")), None) if indent is not None else None
            deeper = round((left - spec["left"]) / 360) if left is not None and spec.get("left") is not None else 0
            return {**out, "kind": "bullet", "depth": out["depth"] + max(0, min(2, deeper))}
        if spec["fmt"] == "none" or not pattern.strip():
            return {**out, "kind": "none"}
        if spec["fmt"] == "decimal" and re.fullmatch(rf"\(?%{level + 1}[.)]?", pattern):
            return {**out, "kind": "number"}

        def fill(match):
            spot = int(match.group(1)) - 1
            other = spec if spot == level else levels.get(spot, {"fmt": "decimal", "start": 1})
            return numeral(counts.get(spot, other["start"]), other["fmt"])

        return {**out, "kind": "label", "label": re.sub(r"%(\d)", fill, pattern)}

    def push(self, block, kind="block"):
        held, self.caption = self.caption, None
        if held and kind == held["kind"]:
            block = {**block, "caption": held["text"]}
        elif held:
            self.blocks.append(("block", held["raw"]))
            self.trail = []
        if not kind.startswith("item"):
            self.trail = []
        self.blocks.append((kind, block))

    def flush_caption(self):
        if self.caption:
            self.blocks.append(("block", self.caption["raw"]))
            self.caption = None

    def item(self, listed, text):
        depth, kind = min(listed["depth"], self.trail[-1][0] + 1 if self.trail else 0), listed["kind"]
        marker = f"{listed['number']}. " if kind == "number" else "- "
        if kind == "label":
            text = f"{listed['label']} {text}"
        restart = False
        for level, sort, count in reversed(self.trail):
            if level < depth:
                break
            if level == depth:
                restart = (kind == sort == "number" and count + 1 != listed["number"]) or (not depth and (kind == "number") != (sort == "number"))
                break
        trail = [] if restart else self.trail
        self.push("  " * depth + marker + text, "item!" if restart else "item")
        self.trail = trail + [(depth, kind, listed["number"])]

    def body(self, paragraph, props, style_id, state):
        pieces = state["pieces"]
        words = [piece for piece in pieces if piece[3] == "text" and piece[0].strip()]
        text = self.compose(pieces)
        if not words or self.inside:
            self.push(guarded(text))
            return
        if self.framed(props):
            if all("bold" in piece[1][0] for piece in words):
                pieces = [(text, (style[0] - {"bold"}, *style[1:]), link, kind) for text, style, link, kind in pieces]
            self.push(guarded(self.compose(pieces)), "boxed")
            return
        align = value(props, "jc") or self.inherited(style_id, "align")
        align = {"center": "center", "right": "right", "end": "right"}.get(align)
        indent = props.find(w("ind")) if props is not None else None
        indent = indent if indent is not None else self.inherited(style_id, "indent")
        left = hanging = 0
        if indent is not None:
            left = number(indent.get(w("left")) or indent.get(w("start")))
            hanging = number(indent.get(w("hanging")))
        left = left if left >= 280 and not hanging and not align else 0
        sizes = {piece[1][3] for piece in words}
        size = sizes.pop() if len(sizes) == 1 else None
        if not (align or left or size):
            self.push(guarded(text))
            return
        looks = [name for name in ("bold", "italic") if all(name in piece[1][0] for piece in words)]
        if size or looks:
            pieces = [
                (text, (style[0] - set(looks), style[1], style[2], None if size else style[3]), link, kind) if kind == "text" else (text, style, link, kind) for text, style, link, kind in pieces
            ]
        head = [":::text"]
        if align:
            head.append(f"align: {align}")
        if looks:
            head.append(f"style: {' '.join(looks)}")
        if size:
            head.append(f"size: {size / 2:g}")
        if left:
            head.append(f"indent: {round(left / 1440 * 25.4)}mm")
        self.push("\n".join(head + ["---", guarded(self.compose(pieces)), ":::"]))

    def framed(self, props):
        if props is None:
            return False
        fill, edges = props.find(w("shd")), props.find(w("pBdr"))
        shade = (fill.get(w("fill")) or "").lower() if fill is not None else ""
        sides = {side.tag.rpartition("}")[2] for side in edges if side.get(w("val")) not in {None, "none", "nil"}} if edges is not None else set()
        return bool(re.fullmatch(r"[0-9a-f]{6}", shade) and shade != "ffffff") or "left" in sides or {"top", "bottom"} <= sides

    def title_block(self, text, look, size):
        if self.inside:
            self.push(guarded(text))
            return
        head = [":::text", "align: center", f"style: {look}"] + ([f"size: {size}"] if size else [])
        self.push("\n".join(head + ["---", guarded(text), ":::"]))

    def paragraph(self, paragraph):
        props = paragraph.find(w("pPr"))
        style_id = self.style_of(paragraph)
        kind = self.kind_of(style_id)
        breaks = flag(props, "pageBreakBefore")
        if (self.inherited(style_id, "break") if breaks is None else breaks) and self.blocks and not self.inside:
            self.push(":::pagebreak")
        if kind in HEADINGS:
            self.fields = [field for field in self.fields if field["kind"] != "TOC"]
        mode = "plain" if kind in {"title", "subtitle"} else "light" if kind in HEADINGS | {"caption"} else "full"
        text, state = self.inline(paragraph, mode, base=self.base_props(style_id, kind == "p"))
        if kind in {"toc", "tof"}:
            if kind == "toc":
                self.settings.setdefault("contents", "yes")
            return
        if mode != "full":
            text = flat(text)
        if kind == "title" and text:
            self.settings.setdefault("title", text.replace("\\", ""))
            self.title_block(text, "bold", 20)
        elif kind == "subtitle" and text:
            self.settings.setdefault("subtitle", text.replace("\\", ""))
            self.title_block(text, "italic", 0)
        elif kind in HEADINGS and text:
            text = unwrapped(text)
            text += GUARD if text.endswith("}") and not re.search(r"\]\{[^{}]*\}$", text) else ""
            if re.fullmatch(r"(table of )?contents", text, re.I):
                self.settings["contents"] = "yes"
            else:
                listed = self.listing(paragraph, style_id)
                self.numbered += 1 if listed and listed["kind"] in {"number", "label"} else 0
                self.headings.append(text)
                self.push(f"{'#' * int(kind[1])} {text}")
        elif kind == "caption" and text:
            self.captioned(text, True)
        elif text:
            listed = self.listing(paragraph, style_id)
            code = code_of(state["pieces"]) if kind == "p" and not listed else None
            if code is not None:
                self.push(f"{TAB}{self.hint}\n{code}" if self.hint else code, "code")
                self.hint = ""
            elif listed and (listed["kind"] in {"bullet", "number"} or (listed["kind"] == "label" and listed["depth"])):
                self.item(listed, flat(text))
            elif kind == "quote":
                self.push("\n".join(f"> {line}" for line in text.replace(BREAK, " ").split("\n") if line.strip()))
            else:
                if listed and listed["kind"] == "label":
                    state["pieces"].insert(0, (f"{escape(listed['label'])} ", PLAIN, None, "mark"))
                    text = self.compose(state["pieces"])
                if not self.captioned(text, False):
                    self.body(paragraph, props, style_id, state)
        elif kind == "p":
            self.listing(paragraph, style_id)
            if self.blocks and self.blocks[-1][0] in {"code", "gap"} and not state["pictures"]:
                self.blocks.append(("gap", ""))
        for picture in state["pictures"]:
            self.push(picture, "figure")
        for box in state["boxes"]:
            self.walk_body(box)
        section = props.find(w("sectPr")) if props is not None else None
        if (state["page_break"] or (section is not None and value(section, "type") != "continuous")) and not self.inside:
            self.push(":::pagebreak")

    def captioned(self, text, styled):
        bare = unwrapped(text)
        figure, table = FIGURE_CAPTION.match(bare), TABLE_CAPTION.match(bare)
        if not styled:
            figure, table = (found if found and found.group(0).rstrip().endswith(LABEL_END) else None for found in (figure, table))
        if not styled and (len(bare) > 300 or BREAK in bare or not (figure or table)):
            return False
        last = self.blocks[-1] if self.blocks and not self.caption else None
        after = last is not None and last[0] == "figure" and "caption" not in last[1]
        raw = guarded(text) if not styled or WHOLE_EMPHASIS.match(text) else f"*{text}*"
        if table and len(bare) > table.end():
            self.flush_caption()
            self.caption = {"kind": "table", "text": bare[table.end() :], "raw": raw}
        elif after and (styled or figure):
            self.blocks[-1] = ("figure", {**last[1], "caption": FIGURE_CAPTION.sub("", bare)})
        elif figure and len(bare) > figure.end() and styled:
            self.flush_caption()
            self.caption = {"kind": "figure", "text": bare[figure.end() :], "raw": raw}
        elif styled:
            self.push(raw)
        else:
            return False
        return True

    def cells(self, row):
        for child in row:
            if child.tag == w("tc"):
                yield child
            elif child.tag in {w("sdt"), w("sdtContent"), w("customXml")}:
                yield from self.cells(child)

    def rows(self, table):
        for child in table:
            if child.tag == w("tr"):
                yield child
            elif child.tag in {w("sdt"), w("sdtContent"), w("customXml")}:
                yield from self.rows(child)

    def cell_text(self, cell, state, aligns):
        parts = []
        for child in cell:
            if child.tag == w("tbl"):
                state["tables"].append(child)
            elif child.tag in {w("sdt"), w("sdtContent"), w("customXml")}:
                parts.append(self.cell_text(child, state, aligns))
            elif child.tag == w("p"):
                style_id = self.style_of(child)
                text = flat(self.inline(child, "small", state)[0])
                listed = self.listing(child, style_id)
                if listed and text:
                    text = {"bullet": "• ", "number": f"{listed['number']}. ", "label": f"{escape(listed['label'])} ", "none": ""}[listed["kind"]] + text
                if text:
                    parts.append(text)
                    aligns.append(value(child.find(w("pPr")), "jc") or self.inherited(style_id, "align"))
        return " ".join(part for part in parts if part)

    def card(self, lone):
        top = lone[0][0].findall(w("p")) if len(lone) == 2 else []
        found = CARD.fullmatch(bare(flat(self.inline(top[0], "plain", self.fresh("plain"))[0]))) if len(top) == 1 else None
        if found:
            name, language = found.group(1), found.group(2).lower()
            language = language if re.fullmatch(r"[a-z0-9+#.-]+", language) and language != "text" else ""
            self.hint = f"{language} {{name={name}}}".strip() if re.fullmatch(r"[\w+-]+\.[\w.+-]+", name) else language
        return bool(found and self.hint)

    def crowded(self, cell):
        return sum(1 for part in cell.iter(w("p")) if "".join(part.itertext()).strip() or part.find(f".//{w('drawing')}") is not None) > 1

    def boxed(self, cell):
        held, self.blocks = self.blocks, []
        self.inside += 1
        self.walk_body(cell)
        self.flush_caption()
        inner, self.blocks = self.blocks, held
        kept = [block for block in inner if block[0] != "figure"]
        words = self.join(kept)
        self.inside -= 1
        self.trail = []
        if words and not self.inside and len(words.split()) <= BOX_WORDS:
            self.push(f":::box\n{words}\n:::")
        elif words:
            self.flush_caption()
            self.blocks.extend(kept)
        for block in inner:
            if block[0] == "figure":
                self.push(block[1], "figure")

    def table(self, table):
        found = list(self.rows(table))
        lone = [list(self.cells(row)) for row in found]
        if len(found) == 1 and len(lone[0]) == 1:
            self.boxed(lone[0][0])
            return
        if all(len(row) == 1 for row in lone) and (self.card(lone) or any(self.crowded(row[0]) for row in lone)):
            for row in lone[1:] if self.hint else lone:
                self.walk_body(row[0])
            self.hint = ""
            return
        state = self.fresh("small")
        grid, sides, heads, counting = [], {}, 0, True
        for row in found:
            props = row.find(w("trPr"))
            line = [""] * number(value(props, "gridBefore"))
            for cell in self.cells(row):
                setup = cell.find(w("tcPr"))
                span = max(1, number(value(setup, "gridSpan"), 1))
                merge = setup.find(w("vMerge")) if setup is not None else None
                if merge is not None and merge.get(w("val"), "continue") != "restart":
                    line += ["^^"] * span
                    continue
                aligns = []
                fill = shading(setup)
                held, self.ground = self.ground, fill
                text = self.cell_text(cell, state, aligns).replace("|", "\\|")
                self.ground = held
                if span == 1 and aligns:
                    sides.setdefault(len(line), []).append((len(grid), aligns[0]))
                text = text if text not in {"^^", "<<", ">>"} else GUARD + text
                line += [painted(text, fill) if fill else text] + ["<<"] * (span - 1)
            if line:
                grid.append(line)
                counting = counting and on(props, "tblHeader")
                heads += 1 if counting else 0
        width = max((len(line) for line in grid), default=0)
        marks = {"^^", "<<", ""}
        filled = [text.replace("\\|", "|") for text in grid[0] if text.strip()] if len(grid) == 1 else []
        if 0 < len(filled) < 3 and EQUATION.fullmatch(filled[0]) and all(EQUATION_LABEL.fullmatch(text) for text in filled[1:]):
            formula = filled[0][1:-1]
            formula = formula[11:] if formula.startswith("\\textstyle ") else formula
            self.push(f"$${formula}$$ {{#eq-{filled[1][1:-1].replace('.', '-')}}}" if filled[1:] else filled[0])
            return
        if width and any(text not in marks for line in grid for text in line) or not state["pictures"]:
            if width:
                grid = [line + [""] * (width - len(line)) for line in grid]
                top = [text for line in grid[: max(1, heads)] for text in line if text not in marks]
                if top and all(re.fullmatch(r"\*\*[^*]+\*\*", text) for text in top):
                    grid[: max(1, heads)] = [[text[2:-2] if text not in marks else text for text in line] for line in grid[: max(1, heads)]]
                rule = []
                for column in range(width):
                    seen = {{"center": "c", "right": "r", "end": "r"}.get(side, "l") for at, side in sides.get(column, []) if at >= max(1, heads)}
                    rule.append(":-:" if seen == {"c"} else "--:" if seen == {"r"} else "---")
                self.push({"rows": grid, "rule": rule, "heads": heads}, "table")
        for picture in state["pictures"]:
            self.push(picture, "figure")
        for box in state["boxes"]:
            self.walk_body(box)
        for nested in state["tables"]:
            self.table(nested)

    def table_text(self, block):
        lines = [f"| {' | '.join(text or ' ' for text in line)} |" for line in block["rows"]]
        lines.insert(1, f"|{'|'.join(block['rule'])}|")
        caption = block.get("caption")
        if block["heads"] > 1 and not self.inside:
            return "\n".join([":::table"] + ([f"caption: {caption}"] if caption else []) + [f"header-rows: {block['heads']}", "---"] + lines + [":::"])
        return "\n".join(([f"Table: {caption}{GUARD if caption.endswith('}') else ''}", ""] if caption else []) + lines)

    def walk_body(self, node):
        for child in node:
            if child.tag == w("p"):
                self.paragraph(child)
            elif child.tag == w("tbl"):
                self.table(child)
            elif child.tag == w("sdt"):
                gallery = child.find(f".//{w('docPartGallery')}")
                if gallery is not None and "contents" in (gallery.get(w("val")) or "").lower():
                    self.settings["contents"] = "yes"
                    continue
                content = child.find(w("sdtContent"))
                if content is not None:
                    self.walk_body(content)
            elif child.tag in {w("customXml"), w("ins"), w("moveTo")}:
                self.walk_body(child)

    def usual(self, body):
        sizes, colors, fonts = Counter(), Counter(), Counter()
        for paragraph in body.iter(w("p")):
            style_id = self.style_of(paragraph)
            if self.kind_of(style_id) != "p":
                continue
            base = self.base_props(style_id, True)
            for run in paragraph.iter(w("r")):
                weight = sum(len(part.text or "") for part in run.findall(w("t")))
                if weight:
                    props = self.run_style(run, base)
                    sizes[props.get("size")] += weight
                    colors[props.get("color")] += weight
                    fonts[props.get("font")] += weight
        self.usual_size = sizes.most_common(1)[0][0] if sizes else None
        self.usual_color = colors.most_common(1)[0][0] if colors else None
        self.usual_font = fonts.most_common(1)[0][0] if fonts else None

    def running(self, body):
        section = body.find(w("sectPr"))
        for kind in ("header", "footer"):
            refs = section.findall(w(f"{kind}Reference")) if section is not None else []
            pick = next((ref for ref in refs if ref.get(w("type")) == "default"), refs[0] if refs else None)
            target = self.read_rels("word/_rels/document.xml.rels").get(pick.get(f"{{{R}}}id")) if pick is not None else None
            if not target or target[1]:
                continue
            name = posixpath.normpath(posixpath.join("word", target[0])).lstrip("/")
            root = self.xml(name)
            if root is None:
                continue
            self.rels, self.fields = self.read_rels(f"word/_rels/{posixpath.basename(name)}.rels"), []
            slots = [[], [], []]
            for paragraph in root.iter(w("p")):
                text = self.inline(paragraph, "running")[0].replace("|", "/")
                parts = [" ".join(part.split()) for part in text.split(TAB)]
                if len(parts) == 1:
                    side = value(paragraph.find(w("pPr")), "jc") or self.inherited(self.style_of(paragraph), "align")
                    parts = {"center": ["", parts[0]], "right": ["", "", parts[0]], "end": ["", "", parts[0]]}.get(side, parts)
                for slot, part in zip(slots, parts[:2] + [" ".join(parts[2:])]):
                    if part:
                        slot.append(part)
            left, centre, right = (" ".join(slot) for slot in slots)
            line = centre if not (left or right) else f"{left} | {centre} | {right}".strip()
            if re.search(r"[^\W\d_]", re.sub(r"\{pages?\}|\bpage\b|\bof\b", "", line, flags=re.I)) or "{pages}" in line:
                self.settings[kind] = line
        self.rels, self.fields = self.read_rels("word/_rels/document.xml.rels"), []
        if "{page}" in self.settings.get("header", "") and "footer" not in self.settings:
            self.settings["page-numbers"] = "no"

    def convert(self, fallback_title):
        root = self.xml("word/document.xml")
        if root is None:
            raise ValueError("This file is not a Word document")
        body = root.find(w("body"))
        self.usual(body)
        self.walk_body(body)
        self.flush_caption()
        self.running(body)
        if "title" not in self.settings:
            core = self.xml("docProps/core.xml")
            node = core.find(f"{{{DC}}}title") if core is not None else None
            self.settings["title"] = (node.text or "").strip() if node is not None and node.text else fallback_title
        typed = sum(1 for text in self.headings if TYPED_NUMBER.match(text))
        if self.headings and (typed * 2 >= len(self.headings) or self.numbered * 2 < len(self.headings)):
            self.settings["heading-numbers"] = "no"
        if self.math:
            self.warnings.append(f"{self.math} equation(s) were converted; check them against the original")
        if self.lost:
            self.warnings.append(f"{self.lost} special symbol(s) could not be read")
        if self.dropped:
            self.warnings.append(f"{self.dropped} chart(s) or diagram(s) could not be brought in; add them again as pictures")
        return self.render()

    def join(self, blocks):
        out, gaps = [], 0
        for kind, block in blocks:
            if kind == "gap":
                gaps += 1
                continue
            if kind == "figure":
                lines = [":::figure", f"src: {block['src']}"]
                if block.get("caption"):
                    lines.append(f"caption: {block['caption']}")
                if block.get("width"):
                    lines.append(f"width: {block['width']}%")
                lines.append(":::")
                block = "\n".join(lines)
            elif kind == "table":
                block = self.table_text(block)
            if block == ":::pagebreak" and out and out[-1][1] == ":::pagebreak":
                continue
            glue = {"item": "\n", "code": "\n" * (gaps + 1), "boxed": "\n\n"}.get(kind)
            if glue and out and out[-1][0] == kind:
                out[-1] = (kind, out[-1][1] + glue + block)
            else:
                out.append(("item" if kind.startswith("item") else kind, block))
            gaps = 0
        while out and out[-1][1] == ":::pagebreak":
            out.pop()
        return "\n\n".join(fenced(block) if kind == "code" else f":::box\n{block}\n:::" if kind == "boxed" and len(block.split()) <= BOX_WORDS else block for kind, block in out)

    def render(self):
        head = [f"title: {self.settings['title']}"]
        if self.settings.get("subtitle"):
            head.append(f"subtitle: {self.settings['subtitle']}")
        head += ["cover: no", f"contents: {self.settings.get('contents', 'no')}", "section-breaks: no"]
        for key in ("list-of-figures", "list-of-tables", "heading-numbers", "header", "footer", "page-numbers"):
            if self.settings.get(key):
                head.append(f"{key}: {self.settings[key]}")
        head += ["---", ""]
        text = "\n".join(head) + "\n" + self.join(self.blocks) + "\n"
        if self.notes:
            text += "\n" + "\n".join(self.notes) + "\n"
        return text


def import_docx(source, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder.name
    converter = Converter(source, folder / "images")
    try:
        text = converter.convert(stem)
    finally:
        converter.zip.close()
    target = folder / f"{stem}.txt"
    target.write_text(text, encoding="utf-8")
    return target, converter.warnings
