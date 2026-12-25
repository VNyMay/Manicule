import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from lib.inline import clean_math  # noqa: E402
from lib.parse import SETTINGS, Compiler  # noqa: E402, F401
from lib.util import Report  # noqa: E402

HEAD = "title: Reading\ncover: no\ncontents: no\n---\n\nStart here.\n\n"
TAIL = "\n\nThe end.\n\n:::sources\n@smith2020\nauthor: Ann Smith\ntitle: Rain\nyear: 2020\ntype: book\n\n@jones2019\nauthor: Ben Jones\ntitle: Snow\nyear: 2019\ntype: book\n:::\n"
PICTURE = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360f8ffff3f0005fe02fea7355d2c0000000049454e44ae426082"
)
BOXES = {
    "box", "question", "note", "proof", "definition", "theorem", "lemma", "proposition", "corollary",
    "example", "remark", "tip", "warning", "info", "important", "abstract", "steps",
}
MARKS = {
    "font-weight:700": "bold", "font-weight:bold": "bold", "font-style:italic": "italic", "text-decoration:underline": "underline",
    "text-decoration:line-through": "strike", "vertical-align:super": "sup", "vertical-align:sub": "sub",
}
PADDING = re.compile(r"^(?:padding:|border-radius|-webkit-box-decoration-break|box-decoration-break)\b")
SKIPPED = {"lab", "ttl", "at", "qed", "num", "fnb", "mk", "km-adm-h", "abs-h"}
LENGTH = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(pt|cm|mm|in|px)\b")
POINTS = {"pt": 1, "px": 0.75, "in": 72, "cm": 72 / 2.54, "mm": 7.2 / 2.54}
LABEL = re.compile("<b class=.lab.>.*?</b>(?: <span class=.ttl.>.*?</span>)?(?:[.] | )", re.S)
TOKENS = re.compile("\x04(\\d+)\x04|\x01(\\w+):([\\w-]+)\x01")
MATHS = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)


def looks(css):
    found = set()
    parts = [part.strip() for part in css.split(";") if part.strip()]
    raised = any(part.startswith("vertical-align:") for part in parts)
    for part in parts:
        if PADDING.match(part) or raised and part == "font-size:0.75em":
            continue
        part = re.sub(r"\s+", " ", part).replace('"', "'")
        part = re.sub(r"calc\(([\d.]+) \* var\(--pt\)\)", r"\1pt", part)
        part = re.sub(r"calc\(([\d.]+pt) / var\(--z\)\)", r"\1", part)
        part = LENGTH.sub(lambda found: f"{float(found.group(1)) * POINTS[found.group(2)]:.0f}pt", part)
        part = re.sub(r"^font-family:'([^']*)'.*$", r"font-family:\1", part)
        part = part.replace("var(--green)", "accent").replace("var(--accent)", "accent").replace("var(--flow-accent,accent)", "accent")
        part = re.sub(r"\s*([:,])\s*", r"\1", part)
        part = part.lower() if part.startswith("text-align:") else part
        if part.startswith("text-decoration:"):
            found |= {MARKS.get(f"text-decoration:{word}", word) for word in part.partition(":")[2].split()}
        else:
            found.add(MARKS.get(part, part))
    return found


def tidy(runs):
    out = []
    for text, marks in runs:
        text = re.sub(r"[ \t\n\r\u00a0]+", " ", text)
        if text.strip(" ") == "":
            marks = ()
        if out and (out[-1][1] == marks or text == " "):
            out[-1][0] += text
        elif text:
            out.append([text, marks])
    for item in out:
        item[0] = re.sub(" +", " ", item[0])
    if out:
        out[0][0] = out[0][0].lstrip(" ")
        out[-1][0] = out[-1][0].rstrip(" ")
    joined = []
    for text, marks in out:
        if text and joined and joined[-1][1] == marks:
            joined[-1][0] = re.sub(" +", " ", joined[-1][0] + text)
        elif text:
            joined.append([text, marks])
    fixed = []
    for text, marks in joined:
        if fixed and text.startswith(" ") and not fixed[-1][0].endswith(" "):
            fixed[-1][0] += " "
            text = text[1:]
        elif fixed and text.startswith(" "):
            text = text[1:]
        fixed.append([text, sorted(marks)])
    if fixed:
        fixed[-1][0] = fixed[-1][0].rstrip("\u21b5 ")
    return [item for item in fixed if item[0]]


class Printed(HTMLParser):
    def __init__(self, compiler):
        super().__init__(convert_charrefs=False)
        self.compiler = compiler
        self.leaves = []
        self.runs = None
        self.tag = ""
        self.stack = []
        self.lists = []
        self.muted = 0
        self.raw = ""

    def open(self, tag):
        self.close_leaf()
        self.tag, self.runs, self.raw = tag, [], ""

    def close_leaf(self):
        if self.runs is not None:
            self.spill()
            runs = tidy(self.runs)
            self.leaves.append([self.tag, runs])
        self.runs = None

    def marks(self):
        return tuple(sorted({mark for _, marks, _ in self.stack for mark in marks}))

    def spill(self):
        if self.raw and self.runs is not None:
            self.pieces(self.raw, self.marks())
        self.raw = ""

    def pieces(self, text, marks):
        if "code" in marks:
            self.runs.append([text.replace("\ue005", "$"), marks])
            return
        at = 0
        for found in MATHS.finditer(text):
            self.words(text[at : found.start()], marks)
            self.runs.append([f"\u27e6math {flat(found.group(1) or found.group(2))}\u27e7", marks])
            at = found.end()
        self.words(text[at:], marks)

    def words(self, text, marks):
        at = 0
        for found in TOKENS.finditer(text):
            self.runs.append([text[at : found.start()].replace("\ue005", "$"), marks])
            if found.group(1):
                raw, narrative, _ = self.compiler.bib_cites[int(found.group(1))]
                known = re.split(r"[\s,]", raw.lstrip("-@"))[0] in getattr(self.compiler, "bib_entries", {})
                self.runs.append([raw if narrative and not known else f"\u27e6cite {bare_cite(raw)}\u27e7", marks])
            else:
                self.runs.append([f"\u27e6ref {found.group(2)}:{found.group(3)}\u27e7", marks])
            at = found.end()
        self.runs.append([text[at:].replace("\ue005", "$"), marks])

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        names = set((attrs.get("class") or "").split())
        if tag in {"br", "img", "hr", "input", "col", "path"}:
            if tag == "br" and self.runs is not None and not self.muted:
                self.spill()
                self.runs.append(["\u21b5", ()])
            return
        marks = set()
        self.spill()
        if self.muted or names & SKIPPED:
            self.muted += 1
            self.stack.append((tag, marks, True))
            return
        if tag == "sup" and "fnr" in names:
            if self.runs is not None:
                self.runs.append(["\u27e6note\u27e7", self.marks()])
            self.muted += 1
            self.stack.append((tag, marks, True))
            return
        if tag in {"strong", "b"}:
            marks.add("bold")
        elif tag in {"em", "i"}:
            marks.add("italic")
        elif tag == "code":
            marks.add("code")
        elif tag in {"sup", "sub"}:
            marks.add(tag)
        elif tag == "a" and "url" in names:
            marks.add(f"link {attrs.get('href')}")
        elif tag == "span" and attrs.get("style"):
            marks |= looks(attrs["style"])
        elif tag in {"ul", "ol"}:
            self.close_leaf()
            self.lists.append([tag, int(attrs.get("start") or 1)])
        elif tag == "li":
            kind, number = self.lists[-1]
            self.lists[-1][1] += 1
            self.open(f"{kind}{len(self.lists)}" + (f".{number}" if kind == "ol" else ""))
        elif tag in {"p", "h1", "h2", "h3"}:
            self.open(tag)
        self.stack.append((tag, marks, False))

    def handle_endtag(self, tag):
        self.spill()
        while self.stack:
            name, _, hidden = self.stack.pop()
            if hidden:
                self.muted -= 1
            if name == tag:
                break
        if tag in {"p", "li", "h1", "h2", "h3"}:
            self.close_leaf()
        if tag in {"ul", "ol"} and self.lists:
            self.close_leaf()
            self.lists.pop()

    def handle_data(self, data):
        if not self.muted and self.runs is not None:
            self.raw += data

    def handle_entityref(self, name):
        import html

        self.handle_data(html.unescape(f"&{name};"))

    def handle_charref(self, name):
        import html

        self.handle_data("\ue005" if name == "36" else html.unescape(f"&#{name};"))


def flat(tex):
    return re.sub(r"\s+", "", tex.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").lstrip("\ue000"))


def bare_cite(raw):
    return re.sub(r"[\s\[\]]+", " ", raw.replace(",", " ")).strip()


class Reader(Compiler):
    def __init__(self, path, source):
        super().__init__(path, Report(), source)
        self.seen = []

    def emit_top(self, blocks):
        for block in blocks:
            start = len(self.out)
            super().emit_top([block])
            self.seen.append((block, "".join(self.out[start:])))


def compiled(path, source):
    reader = Reader(path, source)
    head, body, _ = reader.build()
    return reader, head + body


def printed(path, sources, clean):
    made = [compiled(path, source) for source in sources]
    pieces = [html.replace("&#36;", "\ue005") for reader, _ in made for _, html in reader.seen]
    pieces = iter(clean(pieces))
    out = []
    for reader, whole in made:
        blocks = []
        for block, _ in reader.seen:
            kind, html = block.data.get("name", block.kind), next(pieces)
            shown = {"kind": kind, "line": block.line.no}
            if kind in {"para", "heading", "list", "quote", "text"} or kind in BOXES:
                parser = Printed(reader)
                parser.feed(LABEL.sub("", html))
                parser.close()
                parser.close_leaf()
                shown["leaves"] = [leaf for leaf in parser.leaves if leaf[1] or kind not in {"text"} | BOXES]
            if kind == "text":
                shown["css"] = sorted(looks(re.search('style="([^"]*)"', html).group(1).replace("&quot;", "'")) - {"break-before:page"})
            blocks.append(shown)
        out.append({"blocks": blocks, "html": whole, "cites": dict(getattr(reader, "cite_map", {})), "errors": reader.report.errors})
    return out


PAGE = r"""
window.SameReading = {
  clean(pieces) {
    return pieces.map((html) => {
      const box = document.createElement('template');
      box.innerHTML = html;
      return box.innerHTML;
    });
  },
  still() {
    clearTimeout(S.timer);
    schedule = () => {};
    saveSoon = () => {};
  },
  runs(node) {
    const out = [];
    node.forEach((child) => {
      if (child.isText) {
        const marks = child.marks.filter((mark) => mark.type.name !== 'printed').map((mark) => {
          if (mark.type.name === 'fmt') return { css: fmtStyle(attrList(mark.attrs.attrs)) };
          if (mark.type.name === 'rlink') return { link: mark.attrs.url };
          return { name: mark.type.name };
        });
        out.push({ text: child.text, marks });
      } else if (child.type.name === 'hardBreak') out.push({ br: true });
      else if (child.type.name === 'chip') {
        const marks = child.marks.filter((mark) => mark.type.name !== 'printed').map((mark) => (mark.type.name === 'fmt' ? { css: fmtStyle(attrList(mark.attrs.attrs)) } : mark.type.name === 'rlink' ? { link: mark.attrs.url } : { name: mark.type.name }));
        out.push({ chip: child.attrs.kind, src: child.attrs.src, marks });
      } else out.push({ other: child.type.name });
    });
    return out;
  },
  leaves(node, out, lists) {
    const name = node.type.name;
    if (name === 'heading') out.push([`h${node.attrs.level}`, this.runs(node)]);
    else if (name === 'paragraph') out.push(['p', this.runs(node)]);
    else if (name === 'bulletList' || name === 'orderedList') {
      let number = name === 'orderedList' ? node.attrs.start ?? 1 : 0;
      node.forEach((item) => {
        const tag = name === 'orderedList' ? `ol${lists + 1}.${number}` : `ul${lists + 1}`;
        number += 1;
        item.forEach((child) => {
          if (child.type.name === 'paragraph') out.push([tag, this.runs(child)]);
          else this.leaves(child, out, lists + 1);
        });
      });
    } else node.forEach((child) => this.leaves(child, out, lists));
    return out;
  },
  shown() {
    const out = [];
    FLOW.editor.state.doc.forEach((node) => {
      const name = node.type.name;
      if (name === 'figureBlock') out.push({ kind: node.attrs.kind, src: node.attrs.src });
      else out.push({ kind: name === 'callout' ? node.attrs.kind : name, opts: node.attrs.opts ? flowOptsStyle(node.attrs.opts) : undefined, leaves: this.leaves(node, [], 0) });
    });
    return out;
  },
  load(source, cites) {
    TABS.index = 0;
    S.cites = cites || {};
    S.source = source;
    flowLoad();
    flowChipify();
  },
  spot(words) {
    let at = null;
    FLOW.editor.state.doc.descendants((node, pos) => {
      if (at === null && node.type.name === 'paragraph' && node.textContent.startsWith(words)) at = pos + 1 + words.length;
    });
    return at;
  },
  read(source, cites) {
    this.load(source, cites);
    const shown = this.shown();
    const at = this.spot('Start here');
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText('Z', at));
    const typed = S.source;
    FLOW.editor.commands.undo();
    const undone = S.source;
    return { shown, typed, undone };
  },
  whole(source, cites) {
    this.load(source, cites);
    return { shown: this.shown(), same: flowSerialize().source, tabs: tabsList(source).tabs.length };
  },
  touch(source, cites) {
    this.load(source, cites);
    const lines = [];
    FLOW.editor.state.doc.forEach((node) => {
      const own = flowNodeLinesFresh(node);
      if (own.length) lines.push(own.join('\n'));
    });
    const text = [...FLOW.before, '', lines.join('\n\n')].join('\n');
    this.load(text, cites);
    return { text, shown: this.shown() };
  },
  all(name, cases) {
    return cases.map(([source, cites]) => {
      try {
        return this[name](source, cites);
      } catch (error) {
        return { failed: String((error && error.stack) || error).slice(0, 400) };
      }
    });
  },
};
SameReading.still();
"""


def marked(marks):
    found = set()
    for mark in marks:
        if "css" in mark:
            found |= looks(mark["css"])
        elif "link" in mark:
            found.add(f"link {mark['link']}")
        else:
            found.add({"superscript": "sup", "subscript": "sub"}.get(mark["name"], mark["name"]))
    return tuple(sorted(found))


def edited(shown):
    blocks = []
    for item in shown:
        kind = {"paragraph": "para", "bulletList": "list", "orderedList": "list", "blockquote": "quote"}.get(item["kind"], item["kind"])
        block = {"kind": "text", "css": sorted(looks(item["opts"]))} if "opts" in item else {"kind": kind}
        if "leaves" in item:
            block["leaves"] = []
            for tag, pieces in item["leaves"]:
                runs = []
                for piece in pieces:
                    marks = marked(piece.get("marks", []))
                    if "text" in piece:
                        runs += powers(piece["text"], marks)
                    elif piece.get("br"):
                        runs.append(["\u21b5", ()])
                    elif piece.get("chip") == "math":
                        runs.append([f"\u27e6math {flat(clean_math(piece['src'].strip('$')))}\u27e7", marks])
                    elif piece.get("chip") == "note":
                        runs.append(["\u27e6note\u27e7", marks])
                    elif piece.get("chip") == "cite":
                        runs.append([f"\u27e6cite {bare_cite(re.sub(r'[{(].*$', '', piece['src']))}\u27e7", marks])
                    elif piece.get("chip") == "ref":
                        runs.append([f"\u27e6ref {piece['src'].lstrip('@')}\u27e7", marks])
                    else:
                        runs.append([f"\u27e6{piece}\u27e7", marks])
                block["leaves"].append([tag, tidy(runs)])
        blocks.append(block)
    return blocks


RANGE = re.compile(r"(?<=\d)\u2013(?=\d)")
POWER = re.compile(r"(?<=[A-Za-z0-9)°])\^(-?\d+(?:\.\d+)?)(?![\w^]|\.\d)")
URL = re.compile(r"(?<![\w/@])https?://[^\s<>]+")


def powers(text, marks):
    if "code" in marks:
        return [[text, marks]]
    out, at = [], 0
    for found in URL.finditer(text):
        url = found.group(0).rstrip(".,;:)]!?'\"\u2019\u201d")
        out += raised(text[at : found.start()], marks)
        out.append([url, tuple(sorted({*marks, *([] if any(mark.startswith("link ") for mark in marks) else [f"link {url}"])}))])
        at = found.start() + len(url)
    return out + raised(text[at:], marks)


def raised(text, marks):
    out, at = [], 0
    for found in POWER.finditer(text):
        out.append([text[at : found.start()], marks])
        out.append([found.group(1).replace("-", "\u2212"), tuple(sorted({*marks, "sup"}))])
        at = found.end()
    return out + [[text[at:], marks]]


def merged(blocks):
    out = []
    for block in blocks:
        if block["kind"] == "list" and out and out[-1]["kind"] == "list":
            out[-1] = {**out[-1], "leaves": out[-1]["leaves"] + block["leaves"]}
        else:
            out.append(block)
    return out


SILENT = {"raw", "notedef"}
LOOSE = {"text", "quote", *BOXES}


def same_kind(one, two):
    return one["kind"] == two["kind"] or one["kind"] == "text" and two["kind"] in {"para", "text"}


def filled(blocks, light):
    return [block for block in blocks if block["kind"] not in light or any(leaf[1] for leaf in block.get("leaves", [["", 1]]))]


def difference(print_blocks, edit_blocks, light=("quote", "para")):
    theirs = merged(filled(print_blocks, light))
    ours = merged([block for block in filled(edit_blocks, light) if block["kind"] not in SILENT])
    if len(theirs) != len(ours) or not all(same_kind(one, two) for one, two in zip(theirs, ours)):
        a, b = [block["kind"] for block in theirs], [block["kind"] for block in ours]
        return "kind", a, b
    for one, two in zip(theirs, ours):
        if "leaves" not in two or "leaves" not in one:
            continue
        a, b = one["leaves"], two["leaves"]
        if one.get("css", []) != two.get("css", []):
            return "look", one.get("css"), two.get("css")
        if one["kind"] in LOOSE:
            a = [leaf for leaf in a if leaf[1] and not leaf[1][0][0].startswith("Keywords:")]
            b = [leaf for leaf in b if leaf[1] and not leaf[1][0][0].startswith("Keywords:")]
        if one["kind"] == "steps":
            a, b = [[leaf[0][:2], leaf[1]] for leaf in a], [["ol", leaf[1]] for leaf in b]
        words = ["".join(run[0] for run in leaf[1]) for leaf in a], [RANGE.sub("-", "".join(run[0] for run in leaf[1])) for leaf in b]
        if words[0] != words[1]:
            return "text", words[0], words[1]
        if [leaf[0] for leaf in a] != [leaf[0] for leaf in b]:
            return "shape", [leaf[0] for leaf in a], [leaf[0] for leaf in b]
        if str(a) != RANGE.sub("-", str(b)):
            return "look", a, b
    return None
