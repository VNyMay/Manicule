import base64
import copy
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zlib
from contextlib import contextmanager
from html import escape as html_escape
from html import unescape as html_unescape
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from docx import Document
from docx.opc.constants import CONTENT_TYPE as CT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part, XmlPart
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Emu, Pt
from lxml import etree
from lxml import html as lhtml

from . import fonts, looks, omml
from .inline import plain
from .docx_import import MAP_NS, word_text
from .labels import latex_to_text
from .mathtext import tex_text
from .util import read_text
from .util import paper_size

ENGINE = Path(__file__).resolve().parent.parent
DECLS = nsdecls("w", "r", "m")
WPS_NS = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
DPI = 220
DOLLAR = "\ue001"
PLAIN = "\ue000"
END_MARK = "_ManiculeEnd"
WATERMARK = (
    '<w:r xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" '
    'xmlns:w10="urn:schemas-microsoft-com:office:word"><w:rPr><w:noProof/></w:rPr><w:pict>'
    '<v:shapetype id="_x0000_t136" coordsize="21600,21600" o:spt="136" adj="10800" path="m@7,l@8,m@5,21600l@6,21600e">'
    '<v:formulas><v:f eqn="sum #0 0 10800"/><v:f eqn="prod #0 2 1"/><v:f eqn="sum 21600 0 @1"/><v:f eqn="sum 0 0 @2"/>'
    '<v:f eqn="sum 21600 0 @3"/><v:f eqn="if @0 @3 0"/><v:f eqn="if @0 21600 @1"/><v:f eqn="if @0 0 @2"/>'
    '<v:f eqn="if @0 @4 21600"/><v:f eqn="mid @5 @6"/><v:f eqn="mid @8 @5"/><v:f eqn="mid @7 @8"/><v:f eqn="mid @6 @7"/>'
    '<v:f eqn="sum @6 0 @5"/></v:formulas><v:path textpathok="t" o:connecttype="custom" '
    'o:connectlocs="@9,0;@10,10800;@11,21600;@12,10800" o:connectangles="270,180,90,0"/><v:textpath on="t" fitshape="t"/>'
    '<v:handles><v:h position="#0,bottomRight" xrange="6629,14971"/></v:handles><o:lock v:ext="edit" text="t" shapetype="t"/>'
    '</v:shapetype><v:shape id="PowerPlusWaterMarkObject{n}" o:spid="_x0000_s{n}025" type="#_x0000_t136" '
    'style="position:absolute;margin-left:0;margin-top:0;width:{width}pt;height:{height}pt;rotation:315;z-index:-251654144;'
    'mso-position-horizontal:center;mso-position-horizontal-relative:margin;mso-position-vertical:center;'
    'mso-position-vertical-relative:margin" o:allowincell="f" fillcolor="#808080" stroked="f"><v:fill opacity=".12"/>'
    '<v:textpath style="font-family:&quot;Calibri&quot;;font-size:1pt" string="{text}"/>'
    '<w10:wrap anchorx="margin" anchory="margin"/></v:shape></w:pict></w:r>'
)
MATH = re.compile(r"\$\$([\s\S]+?)\$\$|\$([^$]+?)\$")
MARK = re.compile(r"@@B(\d+)@@")
LABEL = re.compile(r"^\s*(Figure|Table|Listing|الشكل|الجدول|المقطع)\s+([A-Z]?)(\d+)\s*(:?)\s*$")
SEQ_NAMES = {"الشكل": "Figure", "الجدول": "Table", "المقطع": "Listing"}
OFF = {"no", "off", "false", "none"}
TEXT_TAGS = {
    "div", "span", "p", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "table", "thead", "tbody", "tfoot", "tr", "th", "td",
    "colgroup", "col", "caption", "b", "strong", "i", "em", "u", "s", "sub", "sup", "br", "a", "small", "code", "dl", "dt", "dd",
    "blockquote", "figcaption", "mark", "abbr", "q", "cite", "time", "i",
}
DRAWN = {"fm-st", "fm-sb", "fm-cb", "fm-ar", "fm-cg", "fm-cn", "fm-cards", "fm-fc", "hm-scansion", "hm-chordsheet", "pub-ig", "pl-tt", "pl-cal", "km-post", "km-portrait"}
INK, MUTE, RULE, HAIR, SOFT = "141414", "5D5D58", "141414", "CFCFC8", "F4F4F0"
TOC_PAGE, TOC_ROOM, TOC_LABEL = 26, 2, 5.2
JFIF = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00\x48\x00\x48\x00\x00"
SKIP_MATH = {"pre", "code", "svg", "style", "script", "template"}
CODE_COLORS = {
    **dict.fromkeys(("k", "kn", "kd", "kr", "ow", "sa"), ("8839EF", False)),
    "kc": ("D9590B", False),
    **dict.fromkeys(("nf", "fm"), ("1E66F5", False)),
    "nc": ("B45309", False),
    **dict.fromkeys(("nb", "bp"), ("C4314B", False)),
    "nn": ("0F7B8A", False),
    **dict.fromkeys(("s", "s1", "s2", "sb", "sc", "sd", "sh", "dl"), ("3A8F26", False)),
    "si": ("C33B9A", False),
    "se": ("179299", False),
    **dict.fromkeys(("mi", "mf", "m", "mh", "mo", "il"), ("D9590B", False)),
    "o": ("1B8FC0", False),
    "p": ("6C6F85", False),
    **dict.fromkeys(("c", "c1", "cm", "ch"), ("8C8FA1", True)),
    "nd": ("DF8E1D", False),
    "pc": ("6B7A72", False),
}
CODE_FILLS = {"hl": "FFF6D5", "d-hunk": "EFEFE9", "c-none": "EFEFE9", "d-add": "E7F3E9", "c-add": "E7F3E9", "d-del": "F8E8E7", "c-del": "F8E8E7"}
CODE_TINTS = {"d-add": "1F6F32", "c-add": "1F6F32", "d-del": "A3261C", "c-del": "A3261C"}
TONES = {
    "adm-tip": ("2E7D32", "F0F7F1"),
    "adm-warning": ("B26A00", "FDF5E6"),
    "adm-info": ("1F6FA5", "EFF6FB"),
    "adm-important": ("B00020", "FBEFF1"),
}
BULLETS = ("\u2022", "\u25e6", "\u25aa")
NUMBER_STYLES = {"numbers": "D", "roman": "r", "Roman": "R", "letters": "a", "Letters": "A"}
FORMATS = {"D": "decimal", "r": "lowerRoman", "R": "upperRoman", "a": "lowerLetter", "A": "upperLetter"}
TABLE_ORDER = "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing tblInd tblBorders shd tblLayout tblCellMar tblLook".split()
ORDERS = {
    "pPr": (
        "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
        "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
        "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment "
        "textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange"
    ).split(),
    "sectPr": (
        "headerReference footerReference footnotePr endnotePr type pgSz pgMar paperSrc pgBorders lnNumType pgNumType "
        "cols formProt vAlign noEndnote titlePg textDirection bidi rtlGutter docGrid printerSettings sectPrChange"
    ).split(),
    "settings": (
        "updateFields hdrShapeDefaults footnotePr endnotePr compat docVars rsids mathPr attachedSchema themeFontLang "
        "clrSchemeMapping doNotIncludeSubdocsInStats doNotAutoCompressPictures forceUpgrade captions "
        "readModeInkLockDown smartTagType schemaLibrary shapeDefaults doNotEmbedSmartTags decimalSymbol listSeparator"
    ).split(),
}
RTL = "\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff"
RTL_LETTER = re.compile(rf"[{RTL}]")
RTL_PART = re.compile(rf"([{RTL}](?:(?:(?![^\W\d_{RTL}])[\s\S])*[{RTL}\d])?)")
LTR_PART = re.compile(rf"([^\W\d_{RTL}](?:[^{RTL}]*[^\W_{RTL}])?)")
CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
MATH_JS = r"""
const fs = require('fs');
const katex = require('katex');
require('katex/dist/contrib/mhchem.js');
const AsciiMath = require('./ascii.js');
const ascii = new AsciiMath();
const UNICODE = {
  '²': '^2', '³': '^3', '¹': '^1', '⁰': '^0', '⁴': '^4', '⁵': '^5', '⁶': '^6', '⁷': '^7', '⁸': '^8', '⁹': '^9',
  '√': ' sqrt ', '×': ' xx ', '÷': ' -: ', '≤': ' <= ', '≥': ' >= ', '≠': ' != ', '∞': ' oo ', '±': ' +- ',
  '→': ' -> ', '⇒': ' => ', '·': ' * ', '−': '-', '∑': ' sum ', '∫': ' int ', '∈': ' in ', '∉': ' !in ',
  '⊂': ' subset ', '∪': ' cup ', '∩': ' cap ', '≈': ' ~~ ', '°': '^@',
};
const RELATIONS = ['\\le', '\\ge', '\\ne', '\\approx', '\\equiv', '\\sim', '\\to', '\\Rightarrow', '\\in', '='];
function relationAt(tex) {
  let depth = 0;
  for (let i = 0; i < tex.length; i += 1) {
    const c = tex[i];
    if (c === '{') depth += 1;
    else if (c === '}') depth -= 1;
    else if (depth === 0) {
      const hit = RELATIONS.find((r) => tex.startsWith(r, i) && !/[A-Za-z]/.test(tex[i + r.length] || ''));
      if (hit) return i;
    }
  }
  return -1;
}
function fromPlain(source) {
  const lines = source.split('\n').map((line) => line.trim()).filter(Boolean)
    .map((line) => ascii.parse(line.replace(/[²³¹⁰⁴⁵⁶⁷⁸⁹√×÷≤≥≠∞±→⇒·−∑∫∈∉⊂∪∩≈°]/g, (c) => UNICODE[c])));
  if (lines.length < 2) return lines[0] || '';
  const rows = lines.map((line) => {
    const at = relationAt(line);
    return at <= 0 ? `&${line}` : `${line.slice(0, at)}&${line.slice(at)}`;
  });
  return `\\begin{aligned}${rows.join(' \\\\[3pt] ')}\\end{aligned}`;
}
let counted = 0;
function wordsOf(node) {
  if (Array.isArray(node)) return node.map(wordsOf).join('');
  if (!node || typeof node !== 'object') return '';
  return typeof node.text === 'string' ? node.text : wordsOf(node.body);
}
function numbered(tex, markup) {
  if (!markup.includes('mml-eqn-num')) return markup;
  const tags = [];
  const walk = (node) => {
    if (!node || typeof node !== 'object') return;
    if (node.type === 'array' && node.tags) node.tags.forEach((tag) => tag && tags.push(tag === true ? `(${(counted += 1)})` : wordsOf(tag)));
    Object.values(node).forEach(walk);
  };
  walk(katex.__parse(tex, { displayMode: true, strict: 'ignore' }));
  const shown = (text) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  return markup.replace(/<mtd class ?="mml-eqn-num"><\/mtd>/g, () => `<mtd class="mml-eqn-num"><mtext>${shown(tags.shift() || '')}</mtext></mtd>`);
}
const items = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
const out = items.map(([source, display]) => {
  try {
    let tex = source.trim();
    if (tex.startsWith('\uE000')) tex = fromPlain(tex.slice(1));
    return numbered(tex, katex.renderToString(tex, { displayMode: display, output: 'mathml', throwOnError: true, strict: 'ignore' }));
  } catch (error) {
    return null;
  }
});
fs.writeFileSync(process.argv[2], JSON.stringify(out));
"""


def twips(pt):
    return str(int(round(pt * 20)))


def half(pt):
    return str(max(2, int(round(pt * 2))))


def eighths(pt):
    return str(max(2, min(96, int(round(pt * 8)))))


def classes(el):
    return set((el.get("class") or "").split())


def is_tag(el):
    return isinstance(el.tag, str)


def entry_copy(el):
    clean = copy.deepcopy(el)
    for ref in [item for item in clean.iter("sup") if "fnr" in classes(item)]:
        ref.drop_tree()
    for link in list(clean.iter("a")):
        link.drop_tag()
    return clean


def local(el):
    return el.tag.split("}")[-1].lower() if is_tag(el) else ""


def node(markup):
    return parse_xml(re.sub(r"^<([\w:]+)", lambda m: f"<{m.group(1)} {DECLS}", markup, count=1))


def attr(value):
    return html_escape(str(value), quote=True)


def css(el):
    found = {}
    for part in (el.get("style") or "").split(";"):
        key, _, value = part.partition(":")
        if key.strip() and value.strip():
            found[key.strip().lower()] = value.strip()
    return found


def colour(value, accent):
    from PIL import ImageColor

    value = (value or "").strip().lower()
    if not value or value in {"inherit", "transparent", "currentcolor"}:
        return None
    if "--accent" in value:
        return accent
    if value.startswith("var("):
        return None
    try:
        red, green, blue = ImageColor.getrgb(value)[:3]
    except ValueError:
        return None
    return f"{red:02X}{green:02X}{blue:02X}"


def points(value, em=12.0, full=None):
    value = re.sub(r"^\s*calc\((\S+) / var\(--z\)\)\s*$", r"\1", value or "")
    match = re.fullmatch(r"\s*(-?\d*\.?\d+)\s*(pt|px|mm|cm|in|em|rem|%)?\s*", value)
    if not match:
        return None
    number, unit = float(match.group(1)), match.group(2) or "pt"
    if unit == "%":
        return number / 100 * (full if full is not None else em)
    scale = {"pt": 1, "px": 0.75, "mm": 72 / 25.4, "cm": 72 / 2.54, "in": 72, "em": em, "rem": em}
    return number * scale[unit]


def put(parent, child, order):
    name = child.tag.split("}")[-1]
    for existing in parent.findall(child.tag):
        parent.remove(existing)
    rank = order.index(name) if name in order else len(order)
    for sibling in parent:
        other = sibling.tag.split("}")[-1]
        if other in order and order.index(other) > rank:
            sibling.addprevious(child)
            return child
    parent.append(child)
    return child


def ppr_xml(o):
    parts = []
    if o.get("style"):
        parts.append(f'<w:pStyle w:val="{o["style"]}"/>')
    if o.get("keep_next"):
        parts.append("<w:keepNext/>")
    if o.get("keep_lines"):
        parts.append("<w:keepLines/>")
    if o.get("page_break"):
        parts.append("<w:pageBreakBefore/>")
    if o.get("num") is not None:
        num, level = o["num"]
        parts.append(f'<w:numPr><w:ilvl w:val="{level}"/><w:numId w:val="{num}"/></w:numPr>')
    borders = o.get("borders") or {}
    if borders:
        sides = "".join(
            f'<w:{side} w:val="{kind[0] if kind else "single"}" w:sz="{eighths(size)}" w:space="{int(round(space))}" '
            f'w:color="{color}"/>'
            for side in ("top", "left", "bottom", "right", "between")
            if side in borders
            for size, color, space, *kind in [borders[side]]
        )
        parts.append(f"<w:pBdr>{sides}</w:pBdr>")
    if o.get("fill"):
        parts.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{o["fill"]}"/>')
    if o.get("tabs"):
        stops = "".join(
            f'<w:tab w:val="{kind}" w:leader="{leader}" w:pos="{twips(pos)}"/>' for kind, pos, leader in o["tabs"]
        )
        parts.append(f"<w:tabs>{stops}</w:tabs>")
    spacing = []
    if o.get("before") is not None:
        spacing.append(f'w:before="{twips(o["before"])}"')
    if o.get("after") is not None:
        spacing.append(f'w:after="{twips(o["after"])}"')
    if o.get("line") is not None:
        spacing.append(f'w:line="{twips(o["line"])}" w:lineRule="{o.get("rule", "atLeast")}"')
    elif o.get("single"):
        spacing.append('w:line="240" w:lineRule="auto"')
    if spacing:
        parts.append(f"<w:spacing {' '.join(spacing)}/>")
    indent = []
    if o.get("left") is not None:
        indent.append(f'w:left="{twips(o["left"])}"')
    if o.get("right") is not None:
        indent.append(f'w:right="{twips(o["right"])}"')
    if o.get("hanging"):
        indent.append(f'w:hanging="{twips(o["hanging"])}"')
    elif o.get("first") is not None:
        indent.append(f'w:firstLine="{twips(o["first"])}"')
    if indent:
        parts.append(f"<w:ind {' '.join(indent)}/>")
    if o.get("jc"):
        parts.append(f'<w:jc w:val="{o["jc"]}"/>')
    if o.get("outline") is not None:
        parts.append(f'<w:outlineLvl w:val="{o["outline"]}"/>')
    if o.get("mark"):
        parts.append(f"<w:rPr>{rpr_xml(o['mark'])}</w:rPr>")
    return "".join(parts)


def rpr_xml(f):
    parts = []
    if f.get("rstyle"):
        parts.append(f'<w:rStyle w:val="{f["rstyle"]}"/>')
    if f.get("font"):
        name = attr(f["font"])
        parts.append(f'<w:rFonts w:ascii="{name}" w:hAnsi="{name}" w:eastAsia="{name}" w:cs="{name}"/>')
    if f.get("bold") is not None:
        parts.append("<w:b/><w:bCs/>" if f["bold"] else '<w:b w:val="0"/><w:bCs w:val="0"/>')
    if f.get("italic") is not None:
        parts.append("<w:i/><w:iCs/>" if f["italic"] else '<w:i w:val="0"/><w:iCs w:val="0"/>')
    if f.get("caps"):
        parts.append("<w:caps/>")
    if f.get("smallcaps"):
        parts.append("<w:smallCaps/>")
    if f.get("strike"):
        parts.append("<w:strike/>")
    if f.get("color"):
        parts.append(f'<w:color w:val="{f["color"]}"/>')
    if f.get("tracking"):
        parts.append(f'<w:spacing w:val="{twips(f["tracking"])}"/>')
    if f.get("size"):
        parts.append(f'<w:sz w:val="{half(f["size"])}"/><w:szCs w:val="{half(f["size"])}"/>')
    if f.get("underline") is not None:
        parts.append(f'<w:u w:val="{"single" if f["underline"] else "none"}"/>')
    if f.get("shade"):
        parts.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{f["shade"]}"/>')
    if f.get("vert"):
        parts.append(f'<w:vertAlign w:val="{f["vert"]}"/>')
    return "".join(parts)


def style_xml(kind, ident, name, based="Normal", ppr="", rpr="", extra=""):
    default = ' w:default="1"' if ident == "Normal" else ""
    return (
        f'<w:style {nsdecls("w")} w:type="{kind}"{default} w:styleId="{ident}"><w:name w:val="{name}"/>'
        + (f'<w:basedOn w:val="{based}"/>' if based else "")
        + extra
        + (f"<w:pPr>{ppr}</w:pPr>" if ppr else "")
        + (f"<w:rPr>{rpr}</w:rPr>" if rpr else "")
        + "</w:style>"
    )


def make_run(text, fmt):
    run = OxmlElement("w:r")
    props = rpr_xml(fmt)
    if props:
        run.append(node(f"<w:rPr>{props}</w:rPr>"))
    for piece in re.split(r"(\t|\n)", text):
        if piece == "\t":
            run.append(OxmlElement("w:tab"))
        elif piece == "\n":
            run.append(OxmlElement("w:br"))
        elif piece:
            text_el = OxmlElement("w:t")
            text_el.text = piece
            text_el.set(qn("xml:space"), "preserve")
            run.append(text_el)
    return run


def field_runs(instruction, result, fmt):
    props = rpr_xml(fmt)
    head = f"<w:rPr>{props}</w:rPr>" if props else ""
    runs = [
        node(f'<w:r>{head}<w:fldChar w:fldCharType="begin"/></w:r>'),
        node(f'<w:r>{head}<w:instrText xml:space="preserve"> {attr(instruction)} </w:instrText></w:r>'),
        node(f'<w:r>{head}<w:fldChar w:fldCharType="separate"/></w:r>'),
        make_run(result, fmt),
        node(f'<w:r>{head}<w:fldChar w:fldCharType="end"/></w:r>'),
    ]
    return runs


def convert_math(items, work):
    if not items:
        return {}
    if not shutil.which("node"):
        return {}
    source, target = work / "math-in.json", work / "math-out.json"
    source.write_text(json.dumps(items), encoding="utf-8")
    try:
        subprocess.run(
            ["node", "-e", MATH_JS, str(source), str(target)],
            cwd=str(ENGINE),
            check=True,
            capture_output=True,
            timeout=120,
        )
        rendered = json.loads(target.read_text(encoding="utf-8"))
    except (subprocess.SubprocessError, OSError, ValueError):
        return {}
    found = {}
    for (tex, display), markup in zip(items, rendered):
        if not markup:
            continue
        match = re.search(r"<math[\s\S]*</math>", markup)
        if not match:
            continue
        try:
            made = omml.convert(etree.fromstring(match.group(0)))
        except (etree.XMLSyntaxError, ValueError, AttributeError, IndexError, TypeError):
            continue
        if len(made):
            found[(math_key(tex), display)] = parse_xml(etree.tostring(made))
    return found


MATH_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
AFTER_SIZE = {qn(f"w:{name}") for name in ("highlight", "u", "effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang")}


def sized_math(omml, size):
    for run in omml.iter(f"{MATH_NS}r"):
        look = run.find(qn("w:rPr"))
        if look is None:
            look = OxmlElement("w:rPr")
            face = OxmlElement("w:rFonts")
            for side in ("ascii", "hAnsi"):
                face.set(qn(f"w:{side}"), "Cambria Math")
            look.append(face)
            first = run.find(f"{MATH_NS}rPr")
            run.insert(0 if first is None else 1, look)
        spot = next((index for index, item in enumerate(look) if item.tag in AFTER_SIZE), len(look))
        for name in ("w:szCs", "w:sz"):
            mark = OxmlElement(name)
            mark.set(qn("w:val"), str(half(size)))
            look.insert(spot, mark)
    return omml


def math_key(tex):
    return re.sub(r"\s+", " ", (tex or "").replace(DOLLAR, "$")).strip()


MATH_WORDS = {
    "lt": "<", "gt": ">", "le": "≤", "ge": "≥", "leq": "≤", "geq": "≥", "ne": "≠", "neq": "≠", "dots": "…", "ldots": "…",
    "cdots": "⋯", "vdots": "⋮", "cdot": "·", "times": "×", "div": "÷", "pm": "±", "mp": "∓", "approx": "≈", "sim": "∼",
    "equiv": "≡", "propto": "∝", "infty": "∞", "to": "→", "rightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒",
    "Leftarrow": "⇐", "iff": "⇔", "implies": "⇒", "in": "∈", "notin": "∉", "subset": "⊂", "subseteq": "⊆", "cup": "∪",
    "cap": "∩", "emptyset": "∅", "forall": "∀", "exists": "∃", "partial": "∂", "nabla": "∇", "sum": "∑", "prod": "∏",
    "int": "∫", "circ": "∘", "degree": "°", "angle": "∠", "perp": "⊥", "parallel": "∥", "neg": "¬", "land": "∧",
    "lor": "∨", "sqrt": "√", "ell": "ℓ", "hbar": "ℏ", "prime": "′", "mid": "∣", "langle": "⟨", "rangle": "⟩",
    "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉", "sin": "sin", "cos": "cos", "tan": "tan", "log": "log",
    "ln": "ln", "exp": "exp", "lim": "lim", "max": "max", "min": "min",
}


def fallback_math(tex):
    text = tex.strip()
    if text.startswith(PLAIN):
        text = text[1:]
        text = re.sub(r"\^\(([^()]*)\)", r"^{\1}", text)
        text = re.sub(r"_\(([^()]*)\)", r"_{\1}", text)
        text = text.replace("sqrt", "√").replace("*", "·").replace("<=", "≤").replace(">=", "≥").replace("!=", "≠")
    text = html_unescape(text.replace(DOLLAR, "$"))
    text = re.sub(r"\\(?:begin|end)\{[a-z*]+\}", " ", text).replace("&", " ").replace("\\\\", " ")
    text = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", text)
    text = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", text)
    text = re.sub(r"\\(?:text|mathrm|operatorname)\{([^{}]*)\}", r" \1 ", text)
    text = re.sub(r"\\(left|right|displaystyle|big|Big|bigg|Bigg|,|;|:|!|quad|qquad)(?![A-Za-z])", " ", text)
    text = re.sub(r"\\([A-Za-z]+)", lambda m: MATH_WORDS.get(m.group(1), m.group(0)), text)
    text = latex_to_text(f"${text}$")
    return re.sub(r"\s+", " ", text.replace("\\", "")).strip()


class Writer:
    def __init__(self, compiler, body, result, pdf, work):
        import pymupdf

        self.compiler = compiler
        self.cfg = compiler.cfg
        self.result = result
        self.work = work
        self.pdf = pymupdf.open(str(pdf))
        self.regions = {int(key): value for key, value in (result.get("regions") or {}).items()}
        self.notes = getattr(compiler, "note_items", [])
        mode = compiler.note_mode() if hasattr(compiler, "note_mode") else "footnotes"
        self.footnotes_on = mode == "footnotes"
        self.fs = self.number("font-size", 11)
        self.z = max(0.5, min(2.0, self.fs / 12))
        self.lh = self.number("line-spacing", 1.8)
        paper = paper_size(self.cfg)
        self.paper = paper
        self.margin_mm = self.number("margins", 25)
        self.margin = self.margin_mm * 72 / 25.4
        self.page_w, self.page_h = paper[0] * 72 / 25.4, paper[1] * 72 / 25.4
        self.text_w = self.page_w - 2 * self.margin
        self.body_h = self.page_h - 2 * self.margin
        self.accent = colour(self.cfg.get("accent", "#1f4e79"), "1F4E79") or "1F4E79"
        self.font = fonts.parse_family(self.cfg.get("font") or "Cambria")[0] or "Cambria"
        heading = self.cfg.get("heading-font", "").strip()
        self.hfont = fonts.parse_family(heading)[0] if heading else self.font
        code = self.cfg.get("code-font", "").strip()
        self.cfont = fonts.parse_family(code)[0] if code else "Consolas"
        self.cap = self.size("caption-size", 10.5)
        self.code = self.size("code-size", 8.2)
        self.tbl = self.size("table-size", 10)
        self.p_after = self.number("paragraph-spacing", 10) * self.z
        indent = self.cfg.get("paragraph-indent", "").strip()
        self.indent = points(indent, self.fs) if indent and indent.lower() not in {"no", "none", "0"} else None
        self.justify = self.cfg.get("justify", "yes").strip().lower() not in OFF
        self.doc = Document()
        self.body_el = self.doc.element.body
        self.sect = self.body_el.sectPr
        self.target = None
        self.rel_part = self.doc.part
        self.decor = [{}]
        self.base = [{}]
        self.para_extra = [{}]
        self.styled = False
        self.pending_mark = None
        self.pending_break = False
        self.pending_space = None
        self.at_top = True
        self.emitted = False
        self.body_started = False
        self.body_index = 0
        self.number_style = self.page_style()[1]
        self.unnumbered = set()
        self.counted_from = False
        self.front_pages = 0
        self.ended = False
        self.watermark = ""
        self.skip_comments = False
        self.source_text = ""
        self.essay = None
        self.map_blocks = []
        self.ref_labels = {}
        self.ref_targets = {}
        self.floating = False
        self.pending_float = None
        self.drawing_id = 0
        self.placed = set()
        self.ruler = None
        self.last_kind = ""
        self.last_space = True
        self.bookmarks = {}
        self.bookmark_id = 0
        self.note_id = 0
        self.abstract_id = 100
        self.num_id = 100
        self.heading_num = None
        self.math = {}
        self.math_misses = []
        self.anchor_marks = {}
        self.front_cover = False
        self.use_numbering = False
        self.toc_entries = []
        self.comment_ids = []

    def missed(self, tex):
        self.math_misses.append(tex)
        return fallback_math(tex)

    def formula(self, tex, display):
        key = math_key(tex)
        found = self.math.get((key, display))
        return found if found is not None else self.math.get((key, not display))

    def number(self, key, default):
        try:
            return float(str(self.cfg.get(key, default)).strip() or default)
        except ValueError:
            return float(default)

    def size(self, key, base):
        value = str(self.cfg.get(key, "")).strip()
        try:
            return float(value) if value else base * self.z
        except ValueError:
            return base * self.z

    def build(self, body):
        words = self.result.get("words")
        body = body.replace("{{WORDS}}", f"{words:,}" if isinstance(words, int) else "")
        body = re.sub(r'<span class="mk mk-end"[^>]*>@@E\d+@@</span>', "", body.replace("&#36;", DOLLAR))
        root = lhtml.fromstring(f"<html><body><div id='essay-root'>{body}</div></body></html>")
        root = root.get_element_by_id("essay-root")
        for hint in root.xpath('//span[contains(concat(" ", normalize-space(@class), " "), " ph ")]'):
            self.drop(hint)
        self.prepare(root)
        self.setup_page()
        self.setup_styles()
        self.setup_numbering()
        self.setup_footnotes()
        for child in root:
            self.top(child)
        self.made_up(lambda _: self.land(), None)
        self.trim_end()
        self.page_furniture()
        self.setup_settings()
        self.clean_package()
        self.check_refs()
        self.add_comments()
        self.set_directions()
        for number, props in enumerate(self.body_el.iter(qn("wp:docPr")), 1):
            props.set("id", str(number))
        self.store_map()

    def land(self):
        if self.pending_float is not None and self.target is None:
            self.para(after=0, line=1, rule="exact")

    def set_directions(self):
        stories = [rel.target_part.element for rel in self.doc.part.rels.values() if rel.reltype in {RT.HEADER, RT.FOOTER, RT.FOOTNOTES}]
        for paragraph in [paragraph for story in [self.body_el, *stories] for paragraph in story.iter(qn("w:p"))]:
            runs = [run for run in paragraph.iter(qn("w:r")) if next(run.iterancestors(qn("w:p"))) is paragraph]
            words = "".join(text.text or "" for run in runs for text in run.findall(qn("w:t")))
            if not RTL_LETTER.search(words):
                continue
            first = next((side for side in map(unicodedata.bidirectional, words) if side in {"L", "R", "AL"}), "L")
            turned = first != "L" and paragraph.find(f".//{qn('w:ptab')}") is None
            if turned:
                props = paragraph.get_or_add_pPr()
                put(props, node("<w:bidi/>"), ORDERS["pPr"])
                side = props.find(qn("w:jc"))
                if side is not None and side.get(qn("w:val")) == "right":
                    side.set(qn("w:val"), "left")
            for run in runs:
                self.turn_run(run, turned)

    def turn_run(self, run, turned):
        texts = [part for part in run if part.tag != qn("w:rPr")]
        words = "".join(part.text or "" for part in texts if part.tag == qn("w:t"))
        if len(texts) > 1 or not words:
            pieces = [(words, bool(RTL_LETTER.search(words)))]
        else:
            parts = (LTR_PART if turned else RTL_PART).split(words)
            for index in range(1, len(parts), 2):
                if parts[index].count("(") > parts[index].count(")") and parts[index + 1][:1] == ")":
                    parts[index : index + 2] = parts[index] + ")", parts[index + 1][1:]
            pieces = [(part, bool(index % 2) != turned) for index, part in enumerate(parts) if part]
        for number, (part, right) in enumerate(pieces):
            made = run if number == len(pieces) - 1 else copy.deepcopy(run)
            if made is not run:
                run.addprevious(made)
            if len(pieces) > 1:
                made.find(qn("w:t")).text = part
            if right:
                made.get_or_add_rPr().append(node("<w:rtl/>"))

    def check_refs(self):
        names = {mark.get(qn("w:name")) for mark in self.body_el.iter(qn("w:bookmarkStart"))}
        back = {name: base for ident, (name, _) in self.ref_labels.items() for base in [self.bookmarks.get(ident)]}
        for code in self.body_el.iter(qn("w:instrText")):
            found = re.match(r"\s*REF\s+(\S+)", code.text or "")
            if found and found.group(1) not in names:
                code.text = f' HYPERLINK \\l "{back.get(found.group(1), found.group(1))}" '
                self.ref_targets.pop(found.group(1), None)

    def drop(self, el):
        parent = el.getparent()
        if parent is None:
            return
        if el.tail:
            previous = el.getprevious()
            if previous is not None:
                previous.tail = (previous.tail or "") + el.tail
            else:
                parent.text = (parent.text or "") + el.tail
        parent.remove(el)

    def prepare(self, root):
        items = []
        seen = set()

        def collect(text, display=None):
            for match in MATH.finditer(text or ""):
                if match.group(1) is not None:
                    key = (match.group(1).replace(DOLLAR, "$"), True)
                else:
                    key = (match.group(2).replace(DOLLAR, "$"), False)
                if display is not None:
                    key = (key[0], display)
                if key not in seen:
                    seen.add(key)
                    items.append(list(key))

        def walk(el, skip=False):
            if not is_tag(el):
                return
            name = local(el)
            skip = skip or name in SKIP_MATH or "url" in classes(el) or "mk" in classes(el)
            if not skip:
                collect(el.text)
            for child in el:
                walk(child, skip)
                if not skip:
                    collect(child.tail)

        walk(root)
        for item in self.notes:
            walk(lhtml.fragment_fromstring(item["html"].replace("&#36;", DOLLAR), create_parent="div"))
        self.math = convert_math(items, self.work)
        for el in root.iter():
            if is_tag(el) and el.get("id"):
                ident = el.get("id")
                name = re.sub(r"[^A-Za-z0-9_]", "_", ident)[:36]
                name = name if name[:1].isalpha() else f"x{name}"
                while name in self.bookmarks.values():
                    name = f"{name[:33]}_{len(self.bookmarks)}"
                self.bookmarks[ident] = name
                if local(el) == "figure":
                    self.anchor_marks[ident] = self.mark_in(el)
                elif ident.startswith("pn-"):
                    for holder in el.iterancestors():
                        mark = next((span for span in holder if is_tag(span) and "mk" in classes(span)), None)
                        found = MARK.search(mark.text or "") if mark is not None else None
                        if found:
                            self.anchor_marks[ident] = int(found.group(1))
                            break
        for el in root.iter():
            ident = el.get("id") if is_tag(el) else None
            if not ident or ident not in self.bookmarks:
                continue
            label = None
            if local(el) == "figure" and "codecard" not in classes(el):
                caption = next(iter(el.iter("figcaption")), None)
                lead = caption.find("b") if caption is not None else None
                found = LABEL.match("".join(lead.itertext()).strip()) if lead is not None else None
                label = f"{found.group(1)} {found.group(3)}" if found and not found.group(2) else None
            elif "eq" in classes(el):
                cite = el.find("span[@class='eq-cite']")
                label = "".join(cite.itertext()).strip() if cite is not None else None
            if label:
                self.ref_name(ident, label)
        self.heading_plan(root)

    def heading_plan(self, root):
        expected, first, second = [], 0, 0
        ok = True
        exact = list(self.result.get("sectionWords") or [])
        cursor = 0
        mode = self.cfg.get("contents-words", "").strip().lower()
        mode = {"yes": "sections", "on": "sections", "true": "sections"}.get(mode, mode)
        after = self.cfg.get("heading-words", "").strip().lower()
        after = {"yes": "sections", "on": "sections", "true": "sections"}.get(after, after)
        self.after_words = {}
        for el in root.iter("h1", "h2"):
            if el.get("id") == "contents":
                continue
            num = el.find("span[@class='num']")
            level = 1 if el.tag == "h1" else 2
            text = (num.text or "").strip() if num is not None else ""
            if text and not self.chapter(el):
                if level == 1:
                    first, second = first + 1, 0
                    ok = ok and text == str(first)
                else:
                    second += 1
                    ok = ok and text == f"{first}.{second}"
            title = re.sub(r"\s+", " ", "".join(self.plain_text(el))).strip()
            flags = set(classes(el))
            wanted = "words" in flags or ((mode == "all" or (mode == "sections" and level == 1)) and "nowords" not in flags)
            bare = re.sub(r"^\d+(?:\.\d+)*\s+", "", title) if text else title
            suffix = ""
            for k in range(cursor, len(exact)):
                if exact[k][0] == level and " ".join(str(exact[k][1]).split()).lower() == " ".join(bare.split()).lower():
                    cursor = k + 1
                    live = len(exact[k]) < 4 or exact[k][3]
                    if "showwords" in flags or (live and "hidewords" not in flags and (after == "all" or (after == "sections" and level == 1))):
                        self.after_words[el.get("id")] = int(exact[k][2])
                    if wanted and (len(exact[k]) < 4 or exact[k][3] or "words" in flags):
                        count = int(exact[k][2])
                        suffix = f"({count:,} {'word' if count == 1 else 'words'})"
                    break
            short = el.get("data-toc")
            if short:
                shown = " ".join(html_unescape(re.sub(r"<[^>]+>", "", short).replace("&#36;", DOLLAR)).split())
            else:
                shown = re.sub(r"\s+", " ", "".join(self.plain_text(entry_copy(el), True))).strip()
                shown = re.sub(r"^\d+(?:\.\d+)*\s+", "", shown) if text else shown
            if "notoc" not in flags:
                expected.append((level, text, shown, suffix, self.mark_in(el)))
        self.use_numbering = ok and self.cfg.get("heading-numbers", "yes").strip().lower() not in OFF
        self.toc_entries = expected

    def word_lang(self):
        from .parse import page_lang

        code = page_lang(self.cfg)
        return code if "-" in code else {"en": "en-GB", "fr": "fr-FR", "es": "es-ES", "de": "de-DE", "it": "it-IT", "pt": "pt-PT", "nl": "nl-NL", "ar": "ar-SA", "zh": "zh-CN", "ja": "ja-JP", "ko": "ko-KR", "ru": "ru-RU", "hi": "hi-IN", "tr": "tr-TR"}.get(code, "en-GB")

    def plain_text(self, el, keep=False):
        pieces = [el.text or ""]
        for child in el:
            if is_tag(child) and not ({"mk", "ph"} & classes(child)):
                if local(child) == "span" and "num" in classes(child):
                    pieces.append((child.text or "") + "\u2002")
                else:
                    pieces.extend(self.plain_text(child, keep))
            pieces.append(child.tail or "")
        return pieces if keep else [piece.replace(DOLLAR, "$") for piece in pieces]

    def mark_in(self, el):
        previous = el.getprevious()
        if previous is not None and is_tag(previous) and "mk" in classes(previous):
            match = MARK.search(previous.text or "")
            if match:
                return int(match.group(1))
        for mark in el.iter("span"):
            if "mk" in classes(mark):
                match = MARK.search(mark.text or "")
                if match:
                    return int(match.group(1))
        return None

    def setup_page(self):
        section = self.doc.sections[0]
        section.page_width = Emu(int(self.page_w * 12700))
        section.page_height = Emu(int(self.page_h * 12700))
        for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(section, side, Emu(int(self.margin * 12700)))
        section.header_distance = Pt(max(10, min(40, self.margin * 0.55) - 8))
        section.footer_distance = Pt(22)
        section.gutter = 0

    def heading_look(self):
        z, style = self.z, self.cfg.get("heading-style", "rule").strip().lower()
        look = {
            1: {"size": 20 * z, "before": 0, "after": 16 * z, "line": 1.25, "bold": True, "border": (1.3, RULE, 8 * z)},
            2: {"size": 14 * z, "before": 20 * z, "after": 4 * z, "line": 1.35, "bold": True},
            3: {"size": 12 * z, "before": 14 * z, "after": 2 * z, "line": 1.4, "bold": True, "italic": True},
        }
        if style == "underline":
            look[1].update(size=17, after=14 * z, bold=False, underline=True, border=None)
            look[2].update(size=14, bold=False, underline=True)
        elif style == "plain":
            look[1].update(size=17, after=12 * z, border=None)
        elif style == "accent":
            look[1].update(size=15, before=20 * z, after=6 * z, line=1.3, border=None)
            look[2].update(size=12.5, before=14 * z, after=4 * z)
            look[3].update(before=10 * z, after=2 * z)
            for level in look.values():
                level["color"] = self.accent
        elif style == "bold":
            look[1].update(size=16, before=18 * z, after=6 * z, border=None)
            look[2].update(size=13, before=14 * z, after=4 * z)
            look[3].update(size=11.5, before=12 * z, after=2 * z, italic=False)
        if self.cfg.get("heading-size", "").strip():
            size = self.number("heading-size", 15)
            look[1]["size"], look[2]["size"] = size, size * 0.85
        for key, level in (("h2-size", 2), ("h3-size", 3)):
            if self.cfg.get(key, "").strip():
                look[level]["size"] = self.number(key, look[level]["size"])
        tint = colour(self.cfg.get("heading-color", ""), self.accent)
        if tint:
            for level in look.values():
                level["color"] = tint
        align = self.cfg.get("heading-align", "").strip().lower()
        if align in {"center", "centre", "right"}:
            for level in (1, 2):
                look[level]["jc"] = "right" if align == "right" else "center"
        if self.cfg.get("heading-case", "").strip().lower() in {"upper", "caps", "uppercase"}:
            for level in (1, 2):
                look[level]["caps"] = True
                look[level]["tracking"] = look[level]["size"] * 0.04
        return look

    def setup_styles(self):
        styles = self.doc.styles.element
        defaults = styles.find(qn("w:docDefaults"))
        if defaults is not None:
            styles.remove(defaults)
        name = attr(self.font)
        defaults = node(
            f'<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{name}" w:hAnsi="{name}" w:eastAsia="{name}" '
            f'w:cs="{name}"/><w:sz w:val="{half(self.fs)}"/><w:szCs w:val="{half(self.fs)}"/>'
            f'<w:lang w:val="{self.word_lang()}" w:eastAsia="en-US" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
            "</w:docDefaults>"
        )
        styles.insert(0, defaults)
        z, fs, lh = self.z, self.fs, self.lh
        look = self.heading_look()
        line = lh * fs
        defs = [
            style_xml(
                "paragraph",
                "Normal",
                "Normal",
                None,
                ppr_xml({"after": self.p_after, "line": line, "jc": "both" if self.justify else "left"}),
                rpr_xml({"font": self.font, "size": fs, "color": INK}),
                "<w:qFormat/>",
            )
        ]
        for level in (1, 2, 3):
            item = look[level]
            border = item.get("border")
            ppr = {
                "keep_next": True,
                "keep_lines": True,
                "before": item["before"],
                "after": item["after"],
                "line": item["size"] * item["line"],
                "jc": item.get("jc", "left"),
                "outline": level - 1,
            }
            if border:
                ppr["borders"] = {"bottom": border}
            if self.use_numbering and level < 3:
                ppr["num"] = (self.heading_num_id(), level - 1)
            rpr = {
                "font": self.hfont,
                "size": item["size"],
                "bold": item.get("bold", False),
                "italic": item.get("italic", False),
                "color": item.get("color", INK),
                "underline": item.get("underline"),
                "caps": item.get("caps"),
                "tracking": item.get("tracking"),
            }
            defs.append(
                style_xml(
                    "paragraph",
                    f"Heading{level}",
                    f"heading {level}",
                    "Normal",
                    ppr_xml(ppr),
                    rpr_xml(rpr),
                    '<w:next w:val="Normal"/><w:uiPriority w:val="9"/><w:qFormat/>',
                )
            )
            if level == 1:
                defs.append(
                    style_xml(
                        "paragraph",
                        "TOCHeading",
                        "TOC Heading",
                        "Normal",
                        ppr_xml({**ppr, "num": None, "outline": 9}),
                        rpr_xml(rpr),
                        '<w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/><w:qFormat/>',
                    )
                )
                defs.append(
                    style_xml(
                        "paragraph",
                        "UnlistedHeading",
                        "Unlisted Heading",
                        "Normal",
                        ppr_xml({**ppr, "num": None, "outline": 9}),
                        rpr_xml(rpr),
                        '<w:next w:val="Normal"/><w:qFormat/>',
                    )
                )
        dots = "none" if self.cfg.get("contents-dots", "yes").strip().lower() in OFF else "dot"
        width = self.text_w
        n1, n2, sub = (2.1 * fs, 2.6 * fs, 0) if self.toc_numbered() else (0, 0, 1.6 * fs)
        small = 11 * z
        right, narrow = TOC_PAGE * z + TOC_ROOM * fs, TOC_PAGE * z + TOC_ROOM * small
        self.entry_indents = {
            "TOC1": {"left": n1, "hanging": n1, "right": right},
            "TOC2": {"left": n1 + sub + n2, "hanging": n2, "right": right},
            "TableofFigures": {"left": TOC_LABEL * small, "hanging": TOC_LABEL * small, "right": narrow},
        }
        defs += [
            style_xml(
                "paragraph",
                "TOC1",
                "toc 1",
                "Normal",
                ppr_xml(
                    {
                        "tabs": [("right", width, dots)],
                        "before": 18 * z,
                        "after": 0,
                        "line": 1.35 * fs,
                        "right": right,
                        "jc": "left",
                    }
                ),
                rpr_xml({"bold": look[1].get("bold", False), "font": self.hfont, "color": look[1].get("color", INK)}),
                '<w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "paragraph",
                "TOC2",
                "toc 2",
                "Normal",
                ppr_xml(
                    {
                        "tabs": [("right", width, dots)],
                        "before": 9 * z,
                        "after": 0,
                        "line": 1.35 * fs,
                        "left": n1 + sub,
                        "right": right,
                        "jc": "left",
                    }
                ),
                "",
                '<w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "paragraph",
                "TOC3",
                "toc 3",
                "Normal",
                ppr_xml(
                    {
                        "tabs": [("right", width, dots)],
                        "after": 0,
                        "line": 1.35 * fs,
                        "left": 4 * fs,
                        "right": right,
                        "jc": "left",
                    }
                ),
                "",
                '<w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "paragraph",
                "TableofFigures",
                "table of figures",
                "Normal",
                ppr_xml(
                    {
                        "tabs": [("right", width, dots)],
                        "before": 6 * z,
                        "after": 0,
                        "line": 1.35 * fs,
                        "right": narrow,
                        "jc": "left",
                    }
                ),
                rpr_xml({"size": small}),
                '<w:next w:val="Normal"/><w:uiPriority w:val="99"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "paragraph",
                "Caption",
                "caption",
                "Normal",
                ppr_xml({"before": 8 * z, "after": 0, "line": self.cap * 1.5, "jc": "center", "left": 11, "right": 11}),
                rpr_xml(
                    {
                        "size": self.cap,
                        "color": "2A2A28",
                        "italic": self.cfg.get("caption-style", "bold").lower() == "italic",
                    }
                ),
                '<w:next w:val="Normal"/><w:uiPriority w:val="35"/><w:unhideWhenUsed/><w:qFormat/>',
            ),
            style_xml(
                "paragraph",
                "FigureSource",
                "Figure Source",
                "Normal",
                ppr_xml(
                    {"before": 3, "after": 0, "line": (self.cap - 1) * 1.4, "jc": "center", "left": 11, "right": 11}
                ),
                rpr_xml({"size": self.cap - 1, "color": MUTE}),
                '<w:next w:val="Normal"/>',
            ),
            style_xml(
                "paragraph",
                "Quote",
                "Quote",
                "Normal",
                ppr_xml(
                    {
                        "borders": {"left": (2, HAIR, 12)},
                        "before": 4 * z,
                        "after": self.p_after,
                        "line": 1.6 * fs,
                        "left": 14 * z + 2,
                    }
                ),
                "",
                '<w:next w:val="Normal"/><w:uiPriority w:val="29"/><w:qFormat/>',
            ),
            style_xml(
                "paragraph",
                "Bibliography",
                "Bibliography",
                "Normal",
                ppr_xml({"after": 8 * z, "line": 1.75 * fs, "left": 36, "hanging": 36, "jc": "left"}),
                "",
                '<w:next w:val="Normal"/><w:uiPriority w:val="37"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "paragraph",
                "ListParagraph",
                "List Paragraph",
                "Normal",
                ppr_xml({"after": 3 * z}),
                "",
                '<w:uiPriority w:val="34"/><w:qFormat/>',
            ),
            style_xml(
                "paragraph",
                "FootnoteText",
                "footnote text",
                "Normal",
                ppr_xml({"after": 2, "line": 9 * 1.38, "jc": "left"}),
                rpr_xml({"size": 9}),
                '<w:link w:val="FootnoteTextChar"/><w:uiPriority w:val="99"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "character",
                "FootnoteTextChar",
                "Footnote Text Char",
                "DefaultParagraphFont",
                "",
                rpr_xml({"size": 9}),
                '<w:link w:val="FootnoteText"/><w:uiPriority w:val="99"/>',
            ),
            style_xml(
                "character",
                "FootnoteReference",
                "footnote reference",
                "DefaultParagraphFont",
                "",
                rpr_xml({"vert": "superscript"}),
                '<w:uiPriority w:val="99"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "character",
                "Hyperlink",
                "Hyperlink",
                "DefaultParagraphFont",
                "",
                rpr_xml({"color": self.accent}),
                '<w:uiPriority w:val="99"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "paragraph",
                "Header",
                "header",
                "Normal",
                ppr_xml(
                    {
                        "tabs": [("center", self.text_w / 2, "none"), ("right", self.text_w, "none")],
                        "after": 0,
                        "single": True,
                        "jc": "left",
                    }
                ),
                rpr_xml({"size": 9.5, "color": "616161"}),
                '<w:link w:val="HeaderChar"/><w:uiPriority w:val="99"/><w:unhideWhenUsed/>',
            ),
            style_xml(
                "paragraph",
                "Footer",
                "footer",
                "Normal",
                ppr_xml(
                    {
                        "tabs": [("center", self.text_w / 2, "none"), ("right", self.text_w, "none")],
                        "after": 0,
                        "single": True,
                        "jc": "left",
                    }
                ),
                rpr_xml({"size": 9.5, "color": "616161"}),
                '<w:link w:val="FooterChar"/><w:uiPriority w:val="99"/><w:unhideWhenUsed/>',
            ),
        ]
        replaced = set()
        for markup in defs:
            element = parse_xml(markup)
            ident = element.get(qn("w:styleId"))
            replaced.add(ident)
            for old in styles.findall(qn("w:style")):
                if old.get(qn("w:styleId")) == ident:
                    styles.remove(old)
            styles.append(element)

    def heading_num_id(self):
        if self.heading_num is None:
            self.heading_num = self.num_id
            self.num_id += 1
        return self.heading_num

    def setup_numbering(self):
        self.numbering = self.doc.part.numbering_part.element
        if not self.use_numbering:
            return
        levels = "".join(
            f'<w:lvl w:ilvl="{level}"><w:start w:val="1"/><w:numFmt w:val="{"decimal" if level < 2 else "none"}"/>'
            f'<w:pStyle w:val="Heading{level + 1}"/><w:suff w:val="nothing"/>'
            f'<w:lvlText w:val="{"%1" if level == 0 else "%1.%2" if level == 1 else ""}\u2002"/><w:lvlJc w:val="left"/>'
            '<w:pPr><w:ind w:left="0" w:firstLine="0"/></w:pPr></w:lvl>'
            for level in range(3)
        )
        self.add_numbering(f'<w:multiLevelType w:val="multilevel"/>{levels}', self.heading_num_id())

    def add_numbering(self, body, num_id, starts=None):
        abstract = self.abstract_id
        self.abstract_id += 1
        element = node(f'<w:abstractNum w:abstractNumId="{abstract}">{body}</w:abstractNum>')
        first = self.numbering.find(qn("w:num"))
        if first is not None:
            first.addprevious(element)
        else:
            self.numbering.append(element)
        overrides = "".join(
            f'<w:lvlOverride w:ilvl="{level}"><w:startOverride w:val="{start}"/></w:lvlOverride>'
            for level, start in (starts or {}).items()
        )
        self.numbering.append(
            node(f'<w:num w:numId="{num_id}"><w:abstractNumId w:val="{abstract}"/>{overrides}</w:num>')
        )

    def setup_footnotes(self):
        self.footnotes = None
        if not (self.footnotes_on and self.notes):
            return
        markup = (
            f"<w:footnotes {DECLS}>"
            '<w:footnote w:type="separator" w:id="-1"><w:p><w:pPr><w:spacing w:after="0" w:line="240" '
            'w:lineRule="auto"/></w:pPr><w:r><w:separator/></w:r></w:p></w:footnote>'
            '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:pPr><w:spacing w:after="0" w:line="240" '
            'w:lineRule="auto"/></w:pPr><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>'
            "</w:footnotes>"
        )
        part = XmlPart(PackURI("/word/footnotes.xml"), CT.WML_FOOTNOTES, parse_xml(markup), self.doc.part.package)
        self.doc.part.relate_to(part, RT.FOOTNOTES)
        self.footnote_part = part
        self.footnotes = part.element

    def setup_settings(self):
        settings = self.doc.settings.element
        order = ORDERS["settings"]
        put(settings, node('<w:updateFields w:val="true"/>'), order)
        if self.footnotes is not None:
            put(settings, node('<w:footnotePr><w:footnote w:id="-1"/><w:footnote w:id="0"/></w:footnotePr>'), order)
        for setting in settings.iter(qn("w:compatSetting")):
            if setting.get(qn("w:name")) == "compatibilityMode":
                setting.set(qn("w:val"), "15")
                setting.getparent().insert(0, node("<w:doNotExpandShiftReturn/>"))
        core = self.doc.core_properties
        core.title = re.sub(r"\s+", " ", self.result.get("title") or "")
        core.author = self.author_text()
        core.comments = ""
        core.subject = self.cfg.get("subject", "").strip()
        core.keywords = ""
        core.last_modified_by = ""
        core.revision = 1

    def clean_package(self):
        package = self.doc.part.package
        for key, rel in list(package.rels.items()):
            if rel.reltype.endswith("/thumbnail"):
                del package.rels[key]

    def put_block(self, element):
        if element.tag == qn("w:tbl") and self.pending_break and self.target is None:
            self.pending_break = False
            self.sect.addprevious(
                node('<w:p><w:pPr><w:pageBreakBefore/><w:spacing w:before="0" w:after="0"/></w:pPr></w:p>')
            )
        if self.target is None:
            last = self.last_block()
            if element.tag == qn("w:tbl") and last is not None and last.tag == qn("w:tbl"):
                self.sect.addprevious(self.spacer(self.pending_space or 0))
                self.pending_space = None
            self.sect.addprevious(element)
        else:
            children = [c for c in self.target if c.tag in (qn("w:p"), qn("w:tbl"))]
            if element.tag == qn("w:tbl") and children and children[-1].tag == qn("w:tbl"):
                self.target.append(self.spacer())
            self.target.append(element)
        return element

    def spacer(self, after=0):
        return node(
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="{twips(after)}" w:line="20" w:lineRule="exact"/>'
            '<w:rPr><w:sz w:val="2"/></w:rPr></w:pPr></w:p>'
        )

    @contextmanager
    def into(self, target, rel_part=None):
        saved = (
            self.target,
            self.rel_part,
            self.pending_break,
            self.pending_space,
            self.at_top,
            self.last_kind,
            self.last_space,
        )
        self.target = target
        self.pending_break, self.pending_space, self.at_top, self.last_kind = False, None, True, ""
        if rel_part is not None:
            self.rel_part = rel_part
        self.decor.append({})
        self.base.append({})
        self.para_extra.append({})
        try:
            yield
        finally:
            self.decor.pop()
            self.base.pop()
            self.para_extra.pop()
            (
                self.target,
                self.rel_part,
                self.pending_break,
                self.pending_space,
                self.at_top,
                self.last_kind,
                self.last_space,
            ) = saved

    @contextmanager
    def panel(self, decor=None, fmt=None, extra=None):
        self.decor.append(self.decor[-1] if decor is None else decor)
        self.base.append({**self.base[-1], **(fmt or {})})
        self.para_extra.append({**self.para_extra[-1], **(extra or {})})
        try:
            yield
        finally:
            self.decor.pop()
            self.base.pop()
            self.para_extra.pop()

    def para(self, **options):
        merged = {**self.para_extra[-1], **self.decor[-1]}
        merged.update({key: value for key, value in options.items() if value is not None or key == "num"})
        if self.pending_break and self.target is None:
            merged["page_break"] = True
            merged["before"] = 0
        if self.pending_space is not None and not merged.get("page_break"):
            merged["before"] = max(merged.get("before") or 0, self.pending_space)
        self.pending_break = False
        self.pending_space = None
        paragraph = OxmlElement("w:p")
        props = ppr_xml(merged)
        if props:
            paragraph.append(node(f"<w:pPr>{props}</w:pPr>"))
        if self.pending_float is not None and self.target is None:
            paragraph.append(self.pending_float)
            self.pending_float = None
        self.put_block(paragraph)
        self.last_space = True
        if self.target is None:
            self.at_top = False
            self.emitted = True
        return paragraph

    def fmt(self, **extra):
        return {**self.base[-1], **extra}

    def top(self, el):
        if not is_tag(el):
            return
        name, cls = local(el), classes(el)
        if name == "section" and "cover" in cls:
            self.made_up(self.cover, el)
        elif name == "section" and "fnm" in cls:
            return
        elif name == "section" and el.find("h1[@id='contents']") is not None:
            self.made_up(self.contents, el)
        elif name == "section" and "lists" in cls:
            self.made_up(self.list_page, el)
        elif name == "section":
            self.section(el)
        else:
            self.mapped(el, 1)

    def made_up(self, build, el):
        before = self.sect.getprevious()
        build(el)
        made = []
        item = self.sect.getprevious()
        while item is not None and item is not before:
            made.append(item)
            item = item.getprevious()
        made = [item for item in reversed(made) if item.tag in (qn("w:p"), qn("w:tbl"))]
        if made:
            self.bookmark_id += 1
            made[0].addprevious(node(f'<w:bookmarkStart w:id="{self.bookmark_id}" w:name="_mskip{self.bookmark_id}"/>'))
            made[-1].addnext(node(f'<w:bookmarkEnd w:id="{self.bookmark_id}"/>'))

    def mapped(self, el, depth):
        if self.target is not None or not is_tag(el) or (local(el) == "span" and "mk" in classes(el)):
            self.block(el, depth=depth)
            return
        for rule in [span for span in el.iter("span") if "pn" in classes(span)]:
            self.number_rule((rule.get("id") or "").split("-")[2:])
        mark = self.pending_mark
        if mark is None:
            found = next((MARK.search(span.text or "") for span in el.iter("span") if "mk" in classes(span)), None)
            mark = int(found.group(1)) if found else None
        before = self.sect.getprevious()
        self.block(el, depth=depth)
        if mark is None:
            return
        made = []
        item = self.sect.getprevious()
        while item is not None and item is not before:
            made.append(item)
            item = item.getprevious()
        made.reverse()
        made = [item for item in made if item.tag in (qn("w:p"), qn("w:tbl"))]
        if not made:
            self.map_blocks.append({"line": mark, "shown": False})
            return
        self.bookmark_id += 1
        made[0].addprevious(node(f'<w:bookmarkStart w:id="{self.bookmark_id}" w:name="_mb{mark}"/>'))
        made[-1].addnext(node(f'<w:bookmarkEnd w:id="{self.bookmark_id}"/>'))
        self.map_blocks.append({"line": mark, "shown": True, "text": word_text(made)})

    def source_comments(self):
        notes, names = [], {}
        for line in (self.source_text or "").replace("\r\n", "\n").split("\n")[:4000]:
            found = re.match(r"^%%\s*comment(-colours)?\s*:\s*(\{.*\})\s*$", line, re.I)
            if not found:
                continue
            try:
                value = json.loads(found.group(2))
            except ValueError:
                continue
            if found.group(1):
                names.update({str(key).lower(): str(name) for key, name in value.items()} if isinstance(value, dict) else {})
            elif isinstance(value, dict) and isinstance(value.get("id"), str) and isinstance(value.get("q"), str):
                notes.append(value)
        return notes, names

    def comment_paragraphs(self):
        paragraphs = []
        for paragraph in self.body_el.iter(qn("w:p")):
            pieces, text = [], ""
            for run in paragraph.iter(qn("w:r")):
                owner = run.getparent()
                while owner is not None and owner.tag != qn("w:p"):
                    owner = owner.getparent()
                if owner is not paragraph:
                    continue
                parts = [child for child in run if child.tag != qn("w:rPr")]
                if len(parts) == 1 and parts[0].tag == qn("w:t") and parts[0].text:
                    pieces.append((run, len(text), len(text) + len(parts[0].text)))
                    text += parts[0].text
                elif any(child.tag == qn("w:tab") for child in parts):
                    text += " "
            if text.strip():
                paragraphs.append((paragraph, text, pieces))
        return paragraphs

    def comment_spot(self, note, paragraphs):
        fold = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00a0": " ", "\u202f": " "})
        quote = note["q"].translate(fold).split("\n")[0].strip()
        if not quote:
            return None
        before = (note.get("p") or "").translate(fold)
        after = (note.get("s") or "").translate(fold)
        best = None
        for index, (paragraph, text, pieces) in enumerate(paragraphs):
            folded = text.translate(fold)
            start = folded.find(quote)
            while start >= 0:
                end = start + len(quote)
                score = 0
                for size in range(min(len(before), 24), 0, -1):
                    if folded[:start].endswith(before[-size:]):
                        score += size
                        break
                for size in range(min(len(after), 24), 0, -1):
                    if folded[end:].startswith(after[:size]):
                        score += size
                        break
                if best is None or score > best[0]:
                    best = (score, index, start, end)
                start = folded.find(quote, start + 1)
        return best[1:] if best else None

    def split_run(self, paragraph_pieces, at):
        for number, (run, start, end) in enumerate(paragraph_pieces):
            if start < at < end:
                text = run.find(qn("w:t"))
                tail = copy.deepcopy(run)
                tail.find(qn("w:t")).text = text.text[at - start :]
                tail.find(qn("w:t")).set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                text.text = text.text[: at - start]
                text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                run.addnext(tail)
                paragraph_pieces[number : number + 1] = [(run, start, at), (tail, at, end)]
                return

    def add_comments(self):
        if self.skip_comments:
            return
        notes, names = self.source_comments()
        notes = [note for note in notes if not (note.get("d") and note.get("g"))]
        if not notes:
            return
        from datetime import datetime, timezone

        own = (self.author_text().split("\n")[0].strip() or "Manicule")[:80]
        paragraphs = self.comment_paragraphs()
        w14 = "http://schemas.microsoft.com/office/word/2010/wordml"
        w15 = "http://schemas.microsoft.com/office/word/2012/wordml"
        comments = etree.fromstring(f'<w:comments {nsdecls("w")} xmlns:w14="{w14}"/>'.encode())
        extended = etree.fromstring(f'<w15:commentsEx xmlns:w15="{w15}"/>'.encode())
        ident = 0

        def stamp(ms):
            moment = datetime.fromtimestamp((ms or 0) / 1000, timezone.utc) if ms else datetime.now(timezone.utc)
            return moment.strftime("%Y-%m-%dT%H:%M:%SZ")

        def entry(text, ms, author, parent, done):
            nonlocal ident
            ident += 1
            para = f"{0x10000000 + ident * 7919:08X}"
            initials = "".join(word[0] for word in author.split()[:3]).upper() or "M"
            comment = etree.SubElement(comments, qn("w:comment"))
            comment.set(qn("w:id"), str(ident))
            comment.set(qn("w:author"), author)
            comment.set(qn("w:date"), stamp(ms))
            comment.set(qn("w:initials"), initials)
            lines = [line for line in (text or "").split("\n")] or [""]
            for number, line in enumerate(lines):
                paragraph = etree.SubElement(comment, qn("w:p"))
                if number == len(lines) - 1:
                    paragraph.set(f"{{{w14}}}paraId", para)
                    paragraph.set(f"{{{w14}}}textId", "77777777")
                if number == 0:
                    etree.SubElement(etree.SubElement(paragraph, qn("w:r")), qn("w:annotationRef"))
                run = etree.SubElement(paragraph, qn("w:r"))
                words = etree.SubElement(run, qn("w:t"))
                words.text = CONTROLS.sub("", line)
                words.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            extra = etree.SubElement(extended, f"{{{w15}}}commentEx")
            extra.set(f"{{{w15}}}paraId", para)
            if parent:
                extra.set(f"{{{w15}}}paraIdParent", parent)
            extra.set(f"{{{w15}}}done", "1" if done else "0")
            return ident, para

        for note in notes:
            spot = self.comment_spot(note, paragraphs)
            if spot is None:
                continue
            index, start, end = spot
            paragraph, _, pieces = paragraphs[index]
            self.split_run(pieces, start)
            self.split_run(pieces, end)
            first = next((run for run, a, b in pieces if a >= start and b <= end), None)
            last = next((run for run, a, b in reversed(pieces) if a >= start and b <= end), None)
            if first is None:
                continue
            colour = str(note.get("c") or "#eab308").lower()
            author = (names.get(colour) or "").strip()[:80] or own
            done = bool(note.get("d"))
            made, para = entry(note.get("t") or "", note.get("m"), author, None, done)
            marks = [made]
            for reply in note.get("r") or []:
                if isinstance(reply, dict) and isinstance(reply.get("t"), str):
                    marks.append(entry(reply["t"], reply.get("m"), own, para, done)[0])
            for mark in marks:
                first.addprevious(node(f'<w:commentRangeStart w:id="{mark}"/>'))
            anchor = last
            for mark in marks:
                end_mark = node(f'<w:commentRangeEnd w:id="{mark}"/>')
                anchor.addnext(end_mark)
                reference = node(f'<w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:commentReference w:id="{mark}"/></w:r>')
                end_mark.addnext(reference)
                anchor = reference
            self.comment_ids.append({"id": note["id"], "t": note.get("t") or "", "m": note.get("m") or 0})
        if not self.comment_ids:
            return
        package = self.doc.part.package
        part = XmlPart(PackURI("/word/comments.xml"), CT.WML_COMMENTS, comments, package)
        self.doc.part.relate_to(part, RT.COMMENTS)
        more = Part(
            PackURI("/word/commentsExtended.xml"),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.commentsExtended+xml",
            etree.tostring(extended, xml_declaration=True, encoding="UTF-8", standalone=True),
            package,
        )
        self.doc.part.relate_to(more, "http://schemas.microsoft.com/office/2011/relationships/commentsExtended")

    def store_map(self):
        if not self.source_text or self.cfg.get("embed-project", "yes").strip().lower() in OFF:
            return
        assets, files = [], {}
        for used in self.compiler.bases.used():
            named = self.beside(used)
            if named is None or not used.is_file() or used == self.essay:
                continue
            assets.append(named)
            if named not in self.placed and used.stat().st_size < 20_000_000:
                files[named] = base64.b64encode(zlib.compress(used.read_bytes(), 9)).decode()
        source, blocks = self.source_text, self.map_blocks
        if self.skip_comments:
            lines = source.split("\n")
            gone = [index for index, line in enumerate(lines, 1) if re.match(r"^%%\s*comment(-colours)?\s*:\s*\{", line, re.I)]
            source = "\n".join(line for index, line in enumerate(lines, 1) if index not in gone)
            moved = {block["line"]: block["line"] - sum(1 for index in gone if index < block["line"]) for block in blocks}
            blocks = [{**block, "line": moved[block["line"]]} for block in blocks]
            for mark in self.doc.element.body.iter(qn("w:bookmarkStart")):
                found = re.fullmatch(r"_mb(\d+)", mark.get(qn("w:name")) or "")
                if found:
                    mark.set(qn("w:name"), f"_mb{moved[int(found.group(1))]}")
        data = {
            "version": 2,
            "source": source,
            "blocks": blocks,
            "refs": self.ref_targets,
            "assets": assets,
            "files": files,
            "comments": self.comment_ids,
        }
        packed = base64.b64encode(zlib.compress(json.dumps(data, ensure_ascii=False).encode("utf-8"), 9)).decode()
        package = self.doc.part.package
        taken = {str(part.partname) for part in package.iter_parts()}
        number = 2
        while f"/customXml/item{number}.xml" in taken:
            number += 1
        item = Part(
            PackURI(f"/customXml/item{number}.xml"),
            "application/xml",
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><manicule xmlns="{MAP_NS}" version="1"><data>{packed}</data></manicule>'.encode(),
            package,
        )
        props = Part(
            PackURI(f"/customXml/itemProps{number}.xml"),
            "application/vnd.openxmlformats-officedocument.customXmlProperties+xml",
            (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<ds:datastoreItem xmlns:ds="http://schemas.openxmlformats.org/officeDocument/2006/customXml" '
                'ds:itemID="{6D1C3A52-8E0B-4F7A-9C55-4D616E6963A1}"><ds:schemaRefs>'
                f'<ds:schemaRef ds:uri="{MAP_NS}"/></ds:schemaRefs></ds:datastoreItem>'
            ).encode(),
            package,
        )
        item.relate_to(props, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/customXmlProps")
        self.doc.part.relate_to(item, RT.CUSTOM_XML)

    def page_break(self):
        if not self.at_top:
            self.pending_break = True

    def section(self, el):
        flow = "flow" in classes(el)
        starts_body = not self.body_started and any(h.get("id") != "contents" for h in el.iter("h1"))
        if starts_body:
            self.body_started = True
            continuous = self.cfg.get("page-numbering", "body").strip().lower() == "continuous"
            if self.emitted and not flow and not continuous:
                self.section_break(restart=True)
            elif not flow:
                self.page_break()
        elif not flow:
            self.page_break()
        elif self.emitted and not self.at_top and self.last_kind != "header":
            self.pending_space = {"accent": 20, "bold": 18}.get(self.cfg.get("heading-style", "").strip().lower(), 24) * self.z
        self.land_switch("land" in classes(el))
        if "pub-chap" in classes(el):
            self.para(line=max(1, self.measure(looks.look(el, self.look_values()).get("padding-top"))), rule="exact", after=0)
        for child in el:
            self.mapped(child, 0)

    def land_switch(self, want):
        if want == getattr(self, "land_now", False) or self.target is not None:
            return
        self.land_now = want
        wide, tall = (self.page_h, self.page_w) if want else (self.page_w, self.page_h)
        if not self.emitted or (self.at_top and not self.pending_break):
            orient = ' w:orient="landscape"' if want else ""
            put(self.sect, node(f'<w:pgSz w:w="{twips(wide)}" w:h="{twips(tall)}"{orient}/>'), ORDERS["sectPr"])
            self.text_w = wide - 2 * self.margin
            return
        self.section_break(landscape=want)

    def section_break(self, restart=False, landscape=None, cols=None, continuous=False):
        continuous = continuous and not self.pending_break
        frozen = copy.deepcopy(self.sect)
        last = self.last_block()
        if last is None or last.tag != qn("w:p"):
            last = self.spacer()
            self.sect.addprevious(last)
        props = last.find(qn("w:pPr"))
        if props is None:
            props = OxmlElement("w:pPr")
            last.insert(0, props)
        put(props, frozen, ORDERS["pPr"])
        for ref in self.sect.findall(qn("w:headerReference")) + self.sect.findall(qn("w:footerReference")):
            self.sect.remove(ref)
        order = ORDERS["sectPr"]
        for stale in self.sect.findall(qn("w:titlePg")):
            self.sect.remove(stale)
        put(self.sect, node(f'<w:type w:val="{"continuous" if continuous else "nextPage"}"/>'), order)
        if restart:
            self.body_index = self.section_index()
            self.number_pages(1)
        else:
            self.number_pages()
        if landscape is not None:
            wide, tall = (self.page_h, self.page_w) if landscape else (self.page_w, self.page_h)
            orient = ' w:orient="landscape"' if landscape else ""
            put(self.sect, node(f'<w:pgSz w:w="{twips(wide)}" w:h="{twips(tall)}"{orient}/>'), order)
            self.text_w = wide - 2 * self.margin
        if cols is not None:
            count, gap, rule = cols
            separator = ' w:sep="1"' if rule else ""
            put(self.sect, node(f'<w:cols w:num="{count}" w:space="{twips(gap)}"{separator}/>'), order)
        self.at_top = not continuous
        self.pending_break = False
        if not continuous:
            self.pending_space = None

    def section_index(self):
        return len(self.body_el.findall(f".//{qn('w:sectPr')}")) - 1

    def number_pages(self, start=None):
        for stale in self.sect.findall(qn("w:pgNumType")):
            self.sect.remove(stale)
        if start is not None or self.number_style != "D":
            begin = "" if start is None else f' w:start="{start}"'
            put(self.sect, node(f'<w:pgNumType w:fmt="{FORMATS.get(self.number_style, "decimal")}"{begin}/>'), ORDERS["sectPr"])

    def number_rule(self, words):
        style = next((NUMBER_STYLES[word] for word in words if word in NUMBER_STYLES), None)
        fresh = {"start", "restart"} & set(words)
        if self.target is not None or not (fresh or style or "hide" in words) or not (self.at_top or self.pending_break or not self.emitted):
            return
        if self.pending_break:
            self.section_break()
        held = self.sect.find(qn("w:pgNumType"))
        start = next((int(word) for word in words if word.isdigit()), 1) if fresh else held.get(qn("w:start")) if held is not None else None
        self.number_style = style or self.number_style
        self.number_pages(start)
        if "start" in words:
            self.body_index, self.counted_from = self.section_index(), True
        if "hide" in words:
            self.unnumbered.add(self.section_index())

    def page_style(self):
        value = (self.cfg.get("page-number-format") or "").strip() or "arabic"
        if "{n}" in value:
            return value, "D"
        low = value.lower()
        if low == "roman":
            return "{n}", "R" if value != low else "r"
        if low == "letter":
            return "{n}", "A" if value != low else "a"
        return "{n}", "D"

    def block(self, el, mark=None, depth=1):
        if not is_tag(el):
            return
        name, cls = local(el), classes(el)
        if name == "span" and "mk" in cls:
            match = MARK.search(el.text or "")
            self.pending_mark = int(match.group(1)) if match else None
            return
        if name == "span" and "pn" in cls:
            return
        if mark is None:
            mark = self.take_mark(el)
        if self.styled and (name in {"div", "p", "ul", "ol", "li", "section", "header", "span"} or name == "dl" and css(el).get("display") == "grid"):
            self.dress(el)
            return
        if name in ("h1", "h2", "h3"):
            self.heading(el, int(name[1]))
        elif name == "header" and "doc-title" in cls:
            self.doc_title(el)
        elif name == "p":
            self.paragraph(el, depth)
        elif name in ("ul", "ol"):
            self.checklist(el) if "check" in cls else self.list_block(el)
        elif name == "blockquote":
            self.quote(el)
        elif name == "dl":
            self.glossary(el)
        elif name == "figure":
            self.figure(el, mark)
        elif name == "table":
            self.table(el)
        elif name in ("nav", "template", "script", "style", "br"):
            return
        elif name == "div":
            self.division(el, mark)
        elif name == "section":
            for child in el:
                self.block(child)
        elif name == "pre":
            self.code_lines(el)
        elif mark is not None and self.regions.get(mark):
            self.picture(mark)
        else:
            self.inline_para(el)
        self.last_kind = name

    def take_mark(self, el):
        if self.pending_mark is not None:
            mark, self.pending_mark = self.pending_mark, None
            return mark
        for mark in el.iter("span"):
            if "mk" in classes(mark):
                match = MARK.search(mark.text or "")
                return int(match.group(1)) if match else None
        return None

    def has_blocks(self, el):
        blocks = {"p", "div", "ul", "ol", "table", "figure", "blockquote", "dl", "h1", "h2", "h3", "pre", "section"}
        return any(is_tag(child) and local(child) in blocks for child in el)

    def inline_para(self, el, **options):
        paragraph = self.para(**options)
        self.inline(el, paragraph, self.fmt())
        self.finish(paragraph)
        return paragraph

    def finish(self, paragraph):
        texts = [t for t in paragraph.iter(qn("w:t"))]
        maths = paragraph.findall(qn("m:oMath"))
        if len(maths) == 1 and not "".join(t.text for t in texts).strip():
            if maths[0].get("shown"):
                held = paragraph.find(f"{qn('w:pPr')}/{qn('w:jc')}")
                side = {"center": "center", "right": "right"}.get(held.get(qn("w:val")) if held is not None else "", "left")
                alone = node(f'<m:oMathPara><m:oMathParaPr><m:jc m:val="{side}"/></m:oMathParaPr></m:oMathPara>')
                maths[0].addprevious(alone)
                alone.append(maths[0])
            else:
                paragraph.append(make_run(" ", {}))
                texts = []
        for formula in maths:
            formula.attrib.pop("shown", None)
        shown = list(paragraph.iter(qn("w:t"), qn("m:oMath"), qn("w:footnoteReference"), qn("w:drawing")))
        if texts and shown[-1] is texts[-1]:
            texts[-1].text = texts[-1].text.rstrip(" ")
        if texts and shown[0] is texts[0] and texts[0].getparent().getparent() is paragraph:
            texts[0].text = texts[0].text.lstrip(" ")

    def bookmark(self, paragraph, ident):
        name = self.bookmarks.get(ident or "")
        if not name:
            return
        self.bookmark_id += 1
        start = node(f'<w:bookmarkStart w:id="{self.bookmark_id}" w:name="{name}"/>')
        props = paragraph.find(qn("w:pPr"))
        if props is not None:
            props.addnext(start)
        else:
            paragraph.insert(0, start)
        paragraph.append(node(f'<w:bookmarkEnd w:id="{self.bookmark_id}"/>'))

    def chapter(self, el):
        return any("pub-chap" in classes(section) for section in el.iterancestors("section")) and local(el) == "h1"

    def heading(self, el, level):
        cls = classes(el)
        chapter = self.chapter(el)
        look = looks.look(el, self.look_values()) if chapter else css(el)
        style = f"Heading{level}"
        if "notoc" in cls and level == 1:
            style = "UnlistedHeading"
        num = el.find("span[@class='num']")
        options = {"style": style}
        if self.use_numbering and level < 3 and (chapter or num is None or not (num.text or "").strip()):
            options["num"] = (0, 0)
        if chapter:
            options["after"] = self.measure(look.get("margin-bottom"))
            options["borders"] = {"bottom": (0.6, INK, 12)} if self.stroke(look, "bottom") else {"bottom": (0, "auto", 0, "nil")}
        if level == 2 and self.last_kind == "h1":
            options["before"] = 0
        if look.get("text-align") in ("center", "right", "left"):
            options["jc"] = {"center": "center", "right": "right", "left": "left"}[look["text-align"]]
        if self.at_top and self.target is None:
            options["before"] = 0
        paragraph = self.para(**options)
        fmt = self.fmt(**self.span_fmt(look, self.heading_look()[level]["size"]))
        self.inline(el, paragraph, fmt, numbers=not self.use_numbering and not chapter)
        count = getattr(self, "after_words", {}).get(el.get("id"))
        if count is not None:
            paragraph.append(make_run(f" - {count:,} {'word' if count == 1 else 'words'}", fmt))
        self.finish(paragraph)
        self.bookmark(paragraph, el.get("id"))

    def doc_title(self, el):
        size = 22 * self.z
        paragraph = self.para(after=12 * self.z, line=size * 1.25, jc="left", keep_next=True)
        self.inline(el, paragraph, self.fmt(size=size, bold=True, font=self.hfont, color=INK))
        self.finish(paragraph)

    def paragraph(self, el, depth=1):
        cls = classes(el)
        look = css(el)
        options = {}
        fmt = self.fmt()
        if "ref" in cls:
            options["style"] = "Bibliography"
        if "kw" in cls:
            fmt["size"] = (fmt.get("size") or self.fs) * 0.92
            options["before"] = 8 * self.z
        if depth == 0 and self.indent and not self.decor[-1]:
            options["first"] = self.indent
        if look.get("text-align") in ("center", "right", "left", "justify"):
            options["jc"] = {"center": "center", "right": "right", "left": "left", "justify": "both"}[
                look["text-align"]
            ]
        fmt.update(self.span_fmt(look, fmt.get("size") or self.fs))
        if self.last_kind in ("h1", "h2", "h3") and self.at_top:
            options["before"] = 0
        paragraph = self.para(**options)
        self.inline(el, paragraph, fmt)
        self.finish(paragraph)
        return paragraph

    def span_fmt(self, look, size):
        fmt = {}
        weight = look.get("font-weight", "")
        if weight:
            fmt["bold"] = weight in {"bold", "bolder"} or (weight.isdigit() and int(weight) >= 600)
        if look.get("font-style"):
            fmt["italic"] = look["font-style"] == "italic"
        decoration = look.get("text-decoration", "")
        if "underline" in decoration:
            fmt["underline"] = True
        if "line-through" in decoration:
            fmt["strike"] = True
        if "small-caps" in look.get("font-variant", "") + look.get("font-variant-caps", ""):
            fmt["smallcaps"] = True
        if look.get("text-transform") == "uppercase":
            fmt["caps"] = True
        if look.get("vertical-align") in ("super", "sub"):
            fmt["vert"] = "superscript" if look["vertical-align"] == "super" else "subscript"
        if look.get("font-size") and "vert" not in fmt:
            found = points(look["font-size"], size, size)
            if found:
                fmt["size"] = found * (self.z if look["font-size"].strip().endswith("pt") else 1)
        if look.get("font-family"):
            family = look["font-family"].split(",")[0].strip().strip("'\"")
            if family and not family.startswith("var("):
                fmt["font"] = family
        tint = colour(look.get("color"), self.accent)
        if tint:
            fmt["color"] = tint
        shade = colour(look.get("background-color") or look.get("background"), self.accent)
        if shade:
            fmt["shade"] = shade
        if look.get("letter-spacing"):
            found = points(look["letter-spacing"], size)
            if found:
                fmt["tracking"] = found
        return fmt

    def inline(self, el, box, fmt, numbers=True):
        self.text(el.text, box, fmt)
        for child in el:
            self.inline_child(child, box, fmt, numbers)
            self.text(child.tail, box, fmt)

    def inline_child(self, child, box, fmt, numbers=True):
        if not is_tag(child):
            return
        name, cls = local(child), classes(child)
        if {"mk", "ph", "pn", "fnb", "probe"} & cls or name in ("img", "svg", "template", "script", "style", "nav"):
            return
        if self.styled:
            look = css(child)
            if name in ("sup", "sub"):
                look.pop("font-size", None)
            fmt = {**fmt, **({"bold": True} if name in ("strong", "b") else {}), **({"italic": True} if name in ("em", "i") else {}), **self.span_fmt(look, fmt.get("size") or self.fs)}
            if look.get("display") == "none":
                return
            blank = self.measure(look.get("width") or look.get("min-width")) if not "".join(child.itertext()).strip() and self.stroke(look, "bottom") else 0
            if blank:
                box.append(make_run("\u00a0" * max(1, round(blank / (fmt.get("size") or self.fs) / 0.25)), {**fmt, "underline": True}))
                self.last_space = False
                return
            if look.get("display") in {"block", "flex", "grid"} and next(box.iter(qn("w:t"), qn("m:t")), None) is not None:
                box.append(make_run("\n", fmt))
                self.last_space = True
            if name in ("strong", "b", "em", "i", "span"):
                self.inline(child, box, fmt)
                return
        if name == "br":
            box.append(make_run("\n", fmt))
        elif name in ("strong", "b"):
            self.inline(child, box, {**fmt, "bold": True})
        elif name in ("em", "i", "cite", "var"):
            self.inline(child, box, {**fmt, "italic": True})
        elif name in ("u", "ins"):
            self.inline(child, box, {**fmt, "underline": True})
        elif name in ("s", "del", "strike"):
            self.inline(child, box, {**fmt, "strike": True})
        elif name == "sup" and "fnr" in cls:
            self.note_ref(child, box, fmt)
        elif name == "sup":
            self.inline(child, box, {**fmt, "vert": "superscript"})
        elif name == "sub":
            self.inline(child, box, {**fmt, "vert": "subscript"})
        elif name in ("code", "kbd", "samp"):
            size = (fmt.get("size") or self.fs) * 0.82
            self.inline(child, box, {**fmt, "font": self.cfont, "size": size, "shade": SOFT, "code": True})
        elif name == "a":
            self.link(child, box, fmt)
        elif name == "span" and "num" in cls:
            if numbers and (child.text or "").strip():
                self.text((child.text or "").strip() + "\u2002", box, fmt)
        elif name in ("div", "p"):
            if next(box.iter(qn("w:t"), qn("m:t")), None) is not None:
                box.append(make_run("\n", fmt))
                self.last_space = True
            self.inline(child, box, fmt)
        elif name == "span" and "bad" in cls:
            self.inline(child, box, {**fmt, "color": "B00020", "bold": True})
        else:
            self.inline(child, box, {**fmt, **self.span_fmt(css(child), fmt.get("size") or self.fs)})

    def text(self, text, box, fmt):
        if not text:
            return
        if not fmt.get("pre"):
            text = re.sub(r"[ \t\r\n\f]+", " ", text)
            if self.last_space:
                text = text.lstrip(" ")
            if not text:
                return
        if fmt.get("code") or fmt.get("pre") or box.tag == qn("w:hyperlink"):
            box.append(make_run(text.replace(DOLLAR, "$"), fmt))
            self.last_space = text.endswith(" ")
            return
        at = 0
        for match in MATH.finditer(text):
            if match.start() > at:
                box.append(make_run(text[at : match.start()].replace(DOLLAR, "$"), fmt))
            display = match.group(1) is not None
            tex = (match.group(1) if display else match.group(2)).replace(DOLLAR, "$")
            omml = self.formula(tex, display)
            if omml is not None:
                omml = copy.deepcopy(omml)
                if fmt.get("size") and half(fmt["size"]) != half(self.fs):
                    sized_math(omml, fmt["size"])
                if display:
                    omml.set("shown", "1")
                box.append(omml)
            else:
                box.append(make_run(self.missed(tex), {**fmt, "italic": True}))
            at = match.end()
        if at < len(text):
            box.append(make_run(text[at:].replace(DOLLAR, "$"), fmt))
        self.last_space = text.endswith(" ")

    def link(self, el, box, fmt):
        href = el.get("href") or ""
        cls = classes(el)
        if box.tag == qn("w:hyperlink") or not href:
            self.inline(el, box, fmt)
            return
        if href.startswith("#"):
            name = self.bookmarks.get(href[1:])
            if not name:
                self.inline(el, box, fmt)
                return
            shown = " ".join("".join(el.itertext()).split())
            target, label = self.ref_labels.get(href[1:], (None, None))
            if "xref" in cls and target and shown.endswith(label):
                lead = shown[: len(shown) - len(label)]
                if lead:
                    box.append(make_run(lead, fmt))
                for run in field_runs(f"REF {target} \\h", label, fmt):
                    box.append(run)
                self.last_space = False
                return
            link = node(f'<w:hyperlink w:anchor="{name}" w:history="1"/>')
            box.append(link)
            self.inline(el, link, fmt)
            return
        if not re.match(r"^(https?|mailto|ftp):", href, re.I):
            self.inline(el, box, fmt)
            return
        rel = self.rel_part.relate_to(href, RT.HYPERLINK, is_external=True)
        link = node(f'<w:hyperlink r:id="{rel}" w:history="1"/>')
        box.append(link)
        self.inline(el, link, {**fmt, "rstyle": "Hyperlink"})

    def note_ref(self, el, box, fmt):
        serial = el.get("data-n")
        if not (self.footnotes is not None and serial and serial.isdigit() and 0 < int(serial) <= len(self.notes)):
            label = "".join(el.itertext()).strip()
            box.append(
                make_run(
                    label,
                    {
                        **fmt,
                        "vert": "superscript",
                        "color": self.accent if el.find("a") is not None else fmt.get("color"),
                    },
                )
            )
            self.last_space = False
            return
        self.note_id += 1
        ident = self.note_id
        item = self.notes[int(serial) - 1]
        note = node(f'<w:footnote w:id="{ident}"/>')
        self.footnotes.append(note)
        with self.into(note, self.footnote_part):
            paragraph = self.para(style="FootnoteText")
            paragraph.append(node('<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteRef/></w:r>'))
            paragraph.append(make_run(" ", {}))
            self.last_space = True
            fragment = lhtml.fragment_fromstring(item["html"].replace("&#36;", DOLLAR), create_parent="div")
            self.inline(fragment, paragraph, {})
            self.finish(paragraph)
        box.append(
            node(
                f'<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteReference w:id="{ident}"/></w:r>'
            )
        )
        self.last_space = False

    def division(self, el, mark):
        cls = classes(el)
        look = css(el)
        z = self.z
        if "pb" in cls:
            self.page_break()
        elif "blank-page" in cls:
            self.page_break()
            self.para()
            self.pending_break = True
        elif "fnb" in cls or "lo-title" in cls:
            return
        elif "box" in cls:
            decor = {"borders": self.frame(SOFT, left=(3, RULE)), "fill": SOFT, "left": 19, "right": 16, "jc": "left"}
            with self.panel(decor, {"bold": True}):
                if any(is_tag(child) and "at" in classes(child) for child in el):
                    self.titled(el, MUTE)
                else:
                    self.children(el)
            self.pending_space = 16 * z
        elif "thm" in cls:
            plain = {"proof", "note", "remark"} & cls
            fill = None if plain else "FAFAF7"
            borders = None if {"proof"} & cls else self.frame(fill, left=(2, HAIR))
            decor = {
                "borders": borders,
                "fill": fill,
                "left": 16 if borders else None,
                "right": 14 if borders else None,
            }
            italic = bool({"theorem", "lemma", "proposition", "corollary"} & cls)
            with self.panel(decor, {"italic": True} if italic else {}):
                self.children(el)
            self.pending_space = 14 * z
        elif "adm" in cls:
            tone, wash = next((TONES[c] for c in cls if c in TONES), (self.accent, "F1F5F9"))
            decor = {"borders": self.frame(wash, left=(3, tone)), "fill": wash, "left": 17, "right": 14, "jc": "left"}
            with self.panel(decor):
                self.titled(el, tone)
            self.pending_space = 16 * z
        elif "abs" in cls:
            frame = {
                "top": (1.3, RULE, 10),
                "bottom": (0.6, HAIR, 11),
                "left": (0.5, SOFT, 16),
                "right": (0.5, SOFT, 16),
            }
            decor = {"borders": frame, "fill": SOFT, "left": 16, "right": 16}
            with self.panel(decor):
                self.titled(el, INK)
            self.pending_space = 16 * z
        elif "qa" in cls:
            self.quiz(el)
        elif {"hr", "sig", "pq", "epi", "verse", "form", "memo", "letter", "nocount", "pdfs"} & cls:
            self.document_part(el, cls)
        elif "notes" in cls:
            self.endnotes(el)
        elif "bibwrap" in cls:
            self.children(el)
        elif "steps" in cls:
            title = el.find("div[@class='stt']")
            if title is not None:
                with self.panel(None, {"bold": True}):
                    self.inline_para(title, keep_next=True, after=6 * z, jc="left")
            for child in el:
                if local(child) == "ol":
                    self.list_block(child, steps=True)
        elif "txt" in cls:
            fmt = self.span_fmt(look, self.fs)
            extra = {}
            if look.get("text-align"):
                extra["jc"] = {"center": "center", "right": "right", "justify": "both"}.get(look["text-align"], "left")
            if look.get("padding-left"):
                extra["left"] = points(look["padding-left"], self.fs, self.text_w)
            if look.get("line-height"):
                factor = points(look["line-height"], 1)
                if factor:
                    extra["line"] = factor * (fmt.get("size") or self.fs)
            if "page" in look.get("break-before", ""):
                self.page_break()
            with self.panel(None, fmt, extra):
                self.children(el)
        elif "cols" in cls:
            self.columns(el, look)
        elif "land" in cls:
            self.landscape(el)
        elif "listing" in cls:
            self.listing(el, el.get("id"))
        elif "eq" in cls:
            self.equation(el, mark)
        elif "eq-pair" in cls:
            self.equation_pair(el, mark)
        elif "design-page" in cls or "cover" in cls:
            if mark is not None and self.regions.get(mark):
                self.picture(mark, page_fit=True)
        elif look.get("height") and not len(el) and not (el.text or "").strip():
            height = points(look["height"], self.fs, self.body_h) or 12
            self.para(line=max(1, height), rule="exact", after=0)
        elif mark is not None and self.regions.get(mark) and self.plain_block(el):
            self.text_block(el)
        elif mark is not None and self.regions.get(mark):
            self.picture(mark)
        elif self.has_blocks(el):
            self.children(el)
        elif "".join(el.itertext()).strip():
            self.inline_para(el)

    def plain_block(self, el):
        if not "".join(el.itertext()).strip():
            return False
        nodes = [node_el for node_el in el.iter() if is_tag(node_el)]
        if classes(el) & DRAWN or any(not is_tag(node_el) and "@" in str(node_el.text or "") for node_el in el.iter()):
            return False
        if any(local(node_el) not in TEXT_TAGS or re.search(r"background|border|transform|position|clip-path|grid-", node_el.get("style") or "") for node_el in nodes):
            return False
        if any(local(node_el) == "i" and not "".join(node_el.itertext()).strip() for node_el in nodes):
            return False
        leaves = [node_el for node_el in nodes if local(node_el) in ("div", "td", "th", "span") and not any(is_tag(kid) for kid in node_el) and "mk" not in classes(node_el)]
        empty = [leaf for leaf in leaves if not "".join(leaf.itertext()).strip()]
        return not (len(leaves) > 6 and len(empty) > 0.6 * len(leaves))

    def text_block(self, el):
        for mark in [span for span in el.iter("span") if "mk" in classes(span)]:
            self.drop(mark)
        first = self.first_body_page()
        if first is None:
            first = 0 if self.cfg.get("cover", "yes").strip().lower() in OFF else 1

        def page(match):
            found = self.anchor_page(match.group(2), first)
            return f"{match.group(1)}{found}" if found else ""

        for node_el in el.iter():
            for part in ("text", "tail"):
                value = getattr(node_el, part)
                if value and "@PG:" in value:
                    setattr(node_el, part, re.sub(r"(,?\s*)@PG:([\w-]+)@", page, value))
        self.spread(el)
        with self.dressing(el):
            self.dress(el)

    @contextmanager
    def dressing(self, el):
        held, self.styled = self.styled, True
        looks.bake(el, self.look_values())
        try:
            yield
        finally:
            self.styled = held

    def look_values(self):
        z = self.z
        head = colour(self.cfg.get("heading-color", ""), self.accent)
        sizes = {"--fs": self.fs, "--cap": self.cap, "--tbl": self.tbl, "--code": self.code, "--body-h": self.body_h}
        tints = {"--ink": INK, "--mute": MUTE, "--rule": RULE, "--hair": HAIR, "--soft": SOFT, "--accent": self.accent, "--code-line": "D9D9D3"}
        return {
            **{name: f"{size / z:g}pt" for name, size in sizes.items()},
            **{name: f"#{tint}" for name, tint in tints.items()},
            **({"--head": f"#{head}"} if head else {}),
            "--font": self.font,
            "--hfont": self.hfont,
            "--cfont": self.cfont,
        }

    def measure(self, value, full=None):
        found = points(value, self.base[-1].get("size") or self.fs, full)
        return 0 if found is None else found if re.search(r"(em|%|var\(--z\)\))\s*$", value) else found * self.z

    def stroke(self, look, side):
        found = re.match(r"([\d.]+(?:pt|px|mm))\s+(solid|dashed|dotted|double)\s+(.+)", look.get(f"border-{side}", ""))
        width = self.measure(found.group(1)) if found else 0
        return (max(0.25, width), colour(found.group(3), self.accent) or INK, {"solid": "single"}.get(found.group(2), found.group(2))) if width else None

    def edge(self, item, side, stroke, space):
        size, tint, kind = stroke
        table = item.tag == qn("w:tbl")
        line = node(f'<w:{side} w:val="{kind}" w:sz="{eighths(size)}" w:space="{0 if table else min(31, round(space))}" w:color="{tint}"/>')
        props = item.find(qn("w:tblPr" if table else "w:pPr"))
        if props is None:
            props = OxmlElement("w:pPr")
            item.insert(0, props)
        holder = props.find(qn("w:tblBorders" if table else "w:pBdr"))
        if holder is None:
            holder = OxmlElement("w:tblBorders" if table else "w:pBdr")
            put(props, holder, TABLE_ORDER if table else ORDERS["pPr"])
        put(holder, line, ["top", "left", "bottom", "right", "between", "insideH", "insideV"])

    def leading(self, look, size):
        value = look.get("line-height", "")
        factor = float(value) if re.fullmatch(r"[\d.]+", value) else self.measure(value) / size if value else 0
        return factor or self.para_extra[-1].get("leading") or min(self.lh, 1.5)

    def room(self):
        held = self.para_extra[-1]
        return held.get("room", self.text_w) - (held.get("left") or 0) - (held.get("right") or 0)

    def dress(self, el, bare=False):
        look = css(el)
        if look.get("display") == "none":
            return
        if "page" in look.get("break-before", ""):
            self.page_break()
        fmt = {**self.base[-1], **self.span_fmt(look, self.base[-1].get("size") or self.fs)}
        size = fmt.get("size") or self.fs
        with self.panel(None, fmt):
            held, room = self.para_extra[-1], self.room()
            space = {f"{kind}-{side}": self.measure(look.get(f"{kind}-{side}"), room) for kind in ("margin", "padding") for side in looks.SIDES}
            lines = {side: None if bare else self.stroke(look, side) for side in looks.SIDES}
            extra = {"after": 0, "leading": self.leading(look, size), "left": (held.get("left") or 0) + (0 if bare else space["margin-left"]) + space["padding-left"], "right": (held.get("right") or 0) + (0 if bare else space["margin-right"]) + space["padding-right"]}
            extra["line"] = extra["leading"] * size
            aligned = {"center": "center", "right": "right", "end": "right", "left": "left", "start": "left", "justify": "both"}.get(look.get("text-align"))
            if aligned:
                extra["jc"] = aligned
            elif not held.get("jc"):
                extra["jc"] = "left"
            turn = self.measure(look.get("text-indent"), room)
            if turn < 0:
                extra["hanging"] = min(-turn, extra["left"])
            elif turn:
                extra["first"] = turn
            wide = self.measure(look.get("width"), room) if look.get("width", "").endswith("%") else 0
            spare = room - wide - space["margin-left"] - space["margin-right"]
            if wide and spare > 0 and not bare:
                before = spare if look.get("margin-left") == "auto" and look.get("margin-right") != "auto" else spare / 2 if look.get("margin-left") == "auto" else 0
                extra["left"], extra["right"] = extra["left"] + before, extra["right"] + spare - before
            fill = colour(look.get("background") or look.get("background-color"), self.accent)
            if fill and not bare:
                extra["fill"] = fill
            top = (0 if bare else space["margin-top"]) + (0 if lines["top"] else space["padding-top"])
            self.pending_space = max(self.pending_space or 0, top) or None
            made = self.gathered(lambda: self.dressed(el, look, fmt, extra))
            items = [item for item in made if item.tag in (qn("w:p"), qn("w:tbl"))]
            if items and lines["top"]:
                self.edge(items[0], "top", lines["top"], space["padding-top"])
            if items and lines["bottom"]:
                self.edge(items[-1], "bottom", lines["bottom"], space["padding-bottom"])
            for item in items if lines["left"] else []:
                self.edge(item, "left", lines["left"], space["padding-left"])
            under = (0 if bare else space["margin-bottom"]) + (0 if lines["bottom"] else space["padding-bottom"])
            self.pending_space = max(self.pending_space or 0, under) or None
        if "page" in look.get("break-after", ""):
            self.page_break()

    def gathered(self, build):
        holder = self.body_el if self.target is None else self.target
        before = set(holder)
        build()
        return [item for item in holder if item not in before and item is not self.sect]

    def dressed(self, el, look, fmt, extra):
        flow = look.get("display", "")
        if flow in {"flex", "inline-flex"} and (el.text or "").strip():
            loose = lhtml.Element("span")
            loose.text, el.text = el.text, None
            el.insert(0, loose)
        kids = [child for child in el if is_tag(child) and css(child).get("display") != "none" and "mk" not in classes(child)]
        with self.panel(None, fmt, extra):
            if "src" in classes(el):
                self.inline_para(el, style="FigureSource")
            elif flow in {"flex", "inline-flex"} and not look.get("flex-direction", "").startswith("column") and len(kids) > 1:
                centred = look.get("justify-content") in {"center", "end", "flex-end"} or "wrap" in look.get("flex-wrap", "")
                self.strung(kids, look) if centred else self.abreast(kids, look)
            elif flow == "grid" and len(looks.tracks(look.get("grid-template-columns", ""))) > 1:
                self.abreast(kids, look, looks.tracks(look["grid-template-columns"]))
            elif local(el) in ("ul", "ol") and (not look.get("list-style", "").startswith("none") or any("mark" in css(kid) for kid in kids)):
                self.list_block(el)
            elif local(el) in ("ul", "ol"):
                for item in kids:
                    self.dress(item)
            elif self.has_blocks(el):
                self.children(el)
            elif "".join(el.itertext()).strip():
                self.inline_para(el)
            elif self.measure(look.get("height")):
                self.pending_space = (self.pending_space or 0) + self.measure(look["height"], self.body_h)

    def strung(self, kids, look):
        jc = {"center": "center", "end": "right", "flex-end": "right"}.get(look.get("justify-content"))
        paragraph = self.para(jc=jc)
        for index, kid in enumerate(kids):
            if index:
                paragraph.append(make_run("\u2003", {}))
                self.last_space = True
            self.inline(kid, paragraph, {**self.fmt(), **self.span_fmt(css(kid), self.fmt().get("size") or self.fs)})
        self.finish(paragraph)

    def natural(self, el):
        size = (self.base[-1].get("size") or self.fs) * 0.54
        look = css(el)
        capital = re.search(r"small-caps|uppercase", " ".join((look.get("font-variant", ""), look.get("font-variant-caps", ""), look.get("text-transform", ""), css(el.getparent()).get("font-variant-caps", ""))))
        size = size * (1.2 if capital else 1) + self.measure(look.get("letter-spacing") or css(el.getparent()).get("letter-spacing"))
        longest = max((len(" ".join(line.split())) for line in "\n".join([el.text or "", *("".join(kid.itertext()) + (kid.tail or "") for kid in el)] if self.has_blocks(el) else ["".join(el.itertext())]).split("\n")), default=0)
        return longest * size + 4 + self.measure(look.get("padding-left")) + self.measure(look.get("padding-right"))

    def abreast(self, kids, look, shape=None):
        gap = self.measure(re.split(r"\s+", look.get("column-gap") or look.get("gap") or "0")[-1])
        kids = [piece for kid in kids for piece in ([part for part in kid if is_tag(part)] if css(kid).get("display") == "contents" else [kid])]
        room, packed = self.room(), False
        if shape:
            rows, row = [], []
            for kid in kids:
                if css(kid).get("grid-column", "").replace(" ", "") == "1/-1":
                    rows += [row, [kid]] if row else [[kid]]
                    row = []
                    continue
                row.append(kid)
                if len(row) == len(shape):
                    rows.append(row)
                    row = []
            rows += [row] if row else []
        else:
            rows, shape = [kids], []
            for kid in kids:
                own = css(kid)
                fixed = own.get("width") or own.get("flex-basis") or next((part for part in own.get("flex", "").split() if re.search(r"\d(mm|pt|em|%)$", part)), "")
                shape.append("1fr" if re.match(r"[1-9]", own.get("flex", "")) else fixed if self.measure(fixed, room) else "auto")
            spread = look.get("justify-content") == "space-between" or css(kids[-1]).get("margin-left") == "auto"
            if "1fr" not in shape:
                shape[-2 if spread else -1] = "1fr"
                packed = spread
        ending = look.get("justify-content") in {"end", "flex-end", "right"}
        shape = ["auto" if ending and track.endswith("fr") else track for track in shape]
        count, widths = len(shape), []
        for index, track in enumerate(shape):
            share = re.fullmatch(r"([\d.]+)fr", track)
            capped = re.fullmatch(r"fit-content\((.+)\)", track)
            wanted = max((self.natural(row[index]) for row in rows if len(row) > index), default=0)
            widths.append((0, float(share.group(1))) if share else (min(wanted, self.measure(capped.group(1), room)) if capped else self.measure(track, room) or wanted, 0))
        gaps = gap * (count - 1)
        fixed, shares = sum(width for width, _ in widths), sum(share for _, share in widths)
        most = (room - gaps) * (0.72 if shares else 1)
        squeeze = min(1, most / fixed) if fixed else 1
        left = room - gaps - fixed * squeeze
        sizes = [width * squeeze + (left * share / shares if shares else left if index == count - 1 and not ending else 0) + (gap if index < count - 1 else 0) for index, (width, share) in enumerate(widths)]
        held, base = self.para_extra[-1], self.base[-1]
        if self.pending_space:
            space, self.pending_space = self.pending_space, None
            self.put_block(self.spacer(space))
        grid = "".join(f'<w:gridCol w:w="{twips(size)}"/>' for size in sizes)
        table = node(
            f'<w:tbl><w:tblPr><w:tblW w:w="{twips(sum(sizes))}" w:type="dxa"/><w:jc w:val="{"right" if ending else "left"}"/><w:tblInd w:w="{twips(held.get("left") or 0)}" w:type="dxa"/>'
            '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr>'
            f"<w:tblGrid>{grid}</w:tblGrid></w:tbl>"
        )
        spread = look.get("justify-content") == "space-between"
        valign = {"center": "center", "end": "bottom", "flex-end": "bottom", "baseline": "bottom"}.get(look.get("align-items"), "top")
        below = self.measure(look.get("row-gap"))
        for row in rows:
            tr = node("<w:tr><w:trPr><w:cantSplit/></w:trPr></w:tr>")
            for index, kid in enumerate(row):
                own = css(kid)
                whole = len(row) == 1 and count > 1
                width = sum(sizes) if whole else sizes[index]
                strokes = {side: self.stroke(own, side) for side in looks.SIDES}
                edges = "".join(f'<w:{side} w:val="{strokes[side][2]}" w:sz="{eighths(strokes[side][0])}" w:space="0" w:color="{strokes[side][1]}"/>' for side in ("top", "left", "bottom", "right") if strokes[side])
                fill = colour(own.get("background") or own.get("background-color"), self.accent)
                pad = gap if index < len(row) - 1 else 0
                props = [f'<w:tcW w:w="{twips(width)}" w:type="dxa"/>']
                if whole:
                    props.append(f'<w:gridSpan w:val="{count}"/>')
                if edges:
                    props.append(f"<w:tcBorders>{edges}</w:tcBorders>")
                if fill:
                    props.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>')
                props.append(f'<w:tcMar><w:bottom w:w="{twips(below)}" w:type="dxa"/><w:right w:w="{twips(pad)}" w:type="dxa"/></w:tcMar><w:vAlign w:val="{valign}"/>')
                tc = node(f"<w:tc><w:tcPr>{''.join(props)}</w:tcPr></w:tc>")
                last = spread and index == len(row) - 1 and index
                with self.into(tc), self.panel(None, base, {"after": 0, "leading": held.get("leading"), "jc": "right" if last else "left" if packed else held.get("jc"), "room": width - pad}):
                    self.dress(kid, bare=True)
                    if not [item for item in tc if item.tag == qn("w:p")] or tc[-1].tag != qn("w:p"):
                        self.pending_space = None
                        self.para(line=1 if len(tc) > 1 else None, rule="exact" if len(tc) > 1 else "atLeast")
                tr.append(tc)
            for _ in range(count - len(row) if len(row) > 1 else 0):
                tr.append(node("<w:tc><w:tcPr/><w:p/></w:tc>"))
            table.append(tr)
        self.put_block(table)
        self.last_kind = "table"

    def spread(self, el):
        for piece in list(el.iter("span", "b", "em")):
            parent = piece.getparent()
            previous = piece.getprevious()
            if parent is None or local(parent) == "code" or "kcombo" in classes(parent):
                continue
            if not (classes(piece) or local(parent) == "div") if local(piece) == "span" else previous is None or local(previous) != "span" or previous.tail:
                continue
            before = (previous.tail if previous is not None else parent.text) or ""
            if (previous is not None or before.strip()) and not before[-1:].isspace() and not (piece.text or "")[:1].isspace():
                if previous is not None:
                    previous.tail = before + " "
                else:
                    parent.text = before + " "
            if local(piece) == "span" and piece.tail and not piece.tail[:1].isspace() and piece.tail[:1] not in ",.;:!?)":
                piece.tail = " " + piece.tail

    def document_part(self, el, cls):
        z, fs = self.z, self.fs
        find = lambda node_el, name: [child for child in node_el.iter() if is_tag(child) and name in classes(child)]
        if "nocount" in cls:
            self.children(el)
        elif "pdfs" in cls:
            for index, sheet in enumerate(find(el, "pdfp")):
                if index:
                    self.page_break()
                image = sheet.find("img")
                if image is not None:
                    self.image_file(image, sheet, "center", after=6 * z)
        elif "hr" in cls:
            if "hr-stars" in cls:
                paragraph = self.para(jc="center", before=10 * z, after=12 * z)
                paragraph.append(make_run("*\u2003*\u2003*", self.fmt()))
            else:
                cut = self.text_w * 0.39 if "hr-short" in cls else 0
                tone = INK if "hr-short" in cls else "8F8F88"
                self.para(borders={"bottom": (0.6, tone, 1)}, left=cut, right=cut, before=8 * z, after=14 * z, line=2, rule="exact")
        elif "sig" in cls:
            for cell in find(el, "sg"):
                self.para(borders={"bottom": (0.7, INK, 1)}, right=self.text_w * 0.45, before=34 * z, after=3 * z, line=2, rule="exact", keep_next=True)
                for part, look in (("sg-name", {}), ("sg-role", {"color": MUTE, "size": fs * 0.9})):
                    for item in find(cell, part):
                        paragraph = self.para(after=0, jc="left", keep_next=True)
                        self.inline(item, paragraph, self.fmt(**look))
                        self.finish(paragraph)
                if find(cell, "sg-when"):
                    paragraph = self.para(before=10 * z, after=0, jc="left", tabs=[("left", self.text_w * 0.4, "underscore")])
                    paragraph.append(make_run("Date\t", self.fmt(color=MUTE)))
            self.pending_space = 14 * z
        elif "pq" in cls or "epi" in cls:
            pull = "pq" in cls
            decor = {"borders": {"top": (1.6, self.accent, 8), "bottom": (0.6, HAIR, 8)}, "jc": "center" if "pq-center" in cls else "left"} if pull else {"left": self.text_w * 0.42, "jc": "left"}
            with self.panel(decor, {"italic": True, "size": fs * (1.3 if pull else 0.94)}):
                for text in find(el, "qt-text"):
                    self.children(text)
                for credit in find(el, "qt-by"):
                    paragraph = self.para(before=4 * z, jc="right" if not pull else None)
                    self.inline(credit, paragraph, self.fmt(italic=False, smallcaps=True, size=fs * 0.86, color=MUTE))
                    self.finish(paragraph)
            self.pending_space = 14 * z
        elif "verse" in cls:
            left = fs * 2.4
            for title in find(el, "vt"):
                self.inline_para(title, keep_next=True, left=left, after=6 * z, jc="left")
            for stanza in find(el, "vs"):
                rows = find(stanza, "vl")
                for index, row in enumerate(rows):
                    look = css(row)
                    shift = points(look.get("--in", "0em"), fs) or 0
                    number = row.find("span[@class='vn']")
                    label = (number.text or "").strip() if number is not None else ""
                    if number is not None:
                        self.drop(number)
                    paragraph = self.para(left=left + shift + fs * 2, hanging=fs * 2, after=10 * z if index == len(rows) - 1 else 0, jc="left", keep_lines=True, keep_next=index < len(rows) - 1, tabs=[("right", self.text_w, "none")] if label else None)
                    self.inline(row, paragraph, self.fmt())
                    if label:
                        paragraph.append(make_run(f"\t{label}", self.fmt(size=fs * 0.76, color=MUTE)))
                    self.finish(paragraph)
            for credit in find(el, "vby"):
                paragraph = self.para(jc="right", after=14 * z)
                self.inline(credit, paragraph, self.fmt(italic=True, color=MUTE))
                self.finish(paragraph)
        elif "form" in cls:
            full = [("right", self.text_w, "underscore")]
            for row in el:
                if not is_tag(row):
                    continue
                kind = classes(row)
                if "pair" in kind:
                    halves = find(row, "fh")
                    gap = self.text_w / 2
                    paragraph = self.para(before=8 * z, after=4 * z, jc="left", tabs=[("right", gap - 14, "underscore"), ("left", gap + 14, "none"), ("right", self.text_w, "underscore")])
                    for index, half in enumerate(halves):
                        for label in find(half, "fl"):
                            self.inline(label, paragraph, self.fmt())
                        paragraph.append(make_run("\t\t" if index == 0 else "\t", self.fmt()))
                elif "fr" in kind:
                    paragraph = self.para(before=8 * z, after=4 * z, jc="left", tabs=full)
                    for label in find(row, "fl"):
                        self.inline(label, paragraph, self.fmt())
                    paragraph.append(make_run(" \t", self.fmt()))
                elif "ft" in kind:
                    paragraph = self.para(before=4 * z, after=4 * z, jc="left")
                    paragraph.append(make_run("\u2610 ", self.fmt()))
                    for label in find(row, "fl"):
                        self.inline(label, paragraph, self.fmt())
                elif "fa" in kind:
                    for label in find(row, "fl"):
                        self.inline_para(label, before=8 * z, after=0, jc="left", keep_next=True)
                    for _ in find(row, "fx"):
                        paragraph = self.para(before=10 * z, after=0, tabs=full)
                        paragraph.append(make_run("\t", self.fmt()))
            self.pending_space = 12 * z
        elif "memo" in cls:
            for title in find(el, "mm-title"):
                paragraph = self.para(after=10 * z, jc="left", keep_next=True)
                self.inline(title, paragraph, self.fmt(bold=True, size=fs * 1.9))
                self.finish(paragraph)
            rows = find(el, "mm-row")
            for index, row in enumerate(rows):
                last = index == len(rows) - 1
                paragraph = self.para(after=10 * z if last else 2 * z, jc="left", tabs=[("left", fs * 6.6, "none")], borders={"bottom": (1.3, RULE, 10)} if last else None)
                for key in find(row, "mm-key"):
                    self.inline(key, paragraph, self.fmt(bold=True, caps=True, size=fs * 0.8, color=MUTE, tracking=fs * 0.06))
                paragraph.append(make_run("\t", self.fmt()))
                for value in find(row, "mm-value"):
                    self.inline(value, paragraph, self.fmt(bold=True if "mm-subject" in classes(row) else None))
                self.finish(paragraph)
            self.pending_space = 16 * z
        elif "letter" in cls:
            classic = "lt-classic" in cls
            for part in el:
                if not is_tag(part):
                    continue
                kind = classes(part)
                if "mk" in kind:
                    continue
                right = classic and ({"lt-from", "lt-date"} & kind)
                lines = [child for child in part if is_tag(child)] or [part]
                for index, item in enumerate(lines):
                    self.inline_para(item, after=14 * z if index == len(lines) - 1 else 0, jc="right" if right else "left", keep_next=True)
            self.pending_space = 4 * z

    def frame(self, fill, left=None):
        edge = fill or "FFFFFF"
        borders = {"top": (0.5, edge, 8), "bottom": (0.5, edge, 8), "right": (0.5, edge, 12)}
        if left:
            borders["left"] = (left[0], left[1], 14)
        return borders

    def children(self, el):
        loose = []

        def flush():
            if loose:
                holder = lhtml.Element("span")
                holder.text = ""
                for piece in loose:
                    if isinstance(piece, str):
                        if len(holder):
                            holder[-1].tail = (holder[-1].tail or "") + piece
                        else:
                            holder.text += piece
                    else:
                        clone = copy.deepcopy(piece)
                        clone.tail = None
                        holder.append(clone)
                if "".join(holder.itertext()).strip():
                    self.inline_para(holder)
                loose.clear()

        blocks = {"p", "div", "ul", "ol", "table", "figure", "blockquote", "dl", "h1", "h2", "h3", "pre", "section"}
        if el.text and el.text.strip():
            loose.append(el.text)
        for child in el:
            if is_tag(child) and (local(child) in blocks or "mk" in classes(child)):
                flush()
                self.block(child)
            else:
                loose.append(child if is_tag(child) else "")
            if child.tail:
                loose.append(child.tail)
        flush()

    def titled(self, el, tone):
        for child in el:
            if is_tag(child) and "at" in classes(child):
                paragraph = self.para(keep_next=True, after=3 * self.z, jc="left")
                self.inline(
                    child,
                    paragraph,
                    self.fmt(bold=True, caps=True, color=tone, size=self.fs * 0.82, tracking=self.fs * 0.08),
                )
                self.finish(paragraph)
            else:
                self.block(child)

    def endnotes(self, el):
        z = self.z
        for child in el:
            if not is_tag(child):
                continue
            cls = classes(child)
            if "nh" in cls:
                with self.panel(None, {"bold": True}):
                    self.inline_para(child, keep_next=True, before=14 * z, after=6 * z, jc="left")
                continue
            if "en" not in cls:
                self.block(child)
                continue
            number = child.find("span[@class='nn']")
            label = (number.text or "").strip() if number is not None else ""
            if number is not None:
                self.drop(number)
            size = self.fs * 0.9
            paragraph = self.para(left=1.9 * size, hanging=1.9 * size, after=4 * z, line=1.5 * size, jc="left")
            self.bookmark(paragraph, child.get("id"))
            paragraph.append(make_run(f"{label}\t" if label else "", self.fmt(size=size)))
            self.last_space = True
            self.inline(child, paragraph, self.fmt(size=size))
            self.finish(paragraph)

    def quote(self, el):
        paragraphs = [child for child in el if is_tag(child) and local(child) == "p"] or [el]
        for index, child in enumerate(paragraphs):
            last = index == len(paragraphs) - 1
            self.inline_para(
                child, style="Quote", after=14 * self.z if last else 6 * self.z, jc="both" if self.justify else "left"
            )

    def glossary(self, el):
        z = self.z
        items = [child for child in el if is_tag(child) and local(child) in ("dt", "dd")]
        for index, child in enumerate(items):
            last = index == len(items) - 1
            if local(child) == "dt":
                paragraph = self.para(keep_next=True, before=6 * z, after=0, jc="left")
                self.inline(child, paragraph, self.fmt(bold=True))
            else:
                paragraph = self.para(left=1.6 * self.fs, after=14 * z if last else 0, line=1.55 * self.fs, jc="left")
                self.inline(child, paragraph, self.fmt())
            self.finish(paragraph)

    def checklist(self, el):
        z = self.z
        items = [child for child in el if is_tag(child) and local(child) == "li"]
        for index, item in enumerate(items):
            done = "done" in classes(item)
            last = index == len(items) - 1
            paragraph = self.para(left=1.6 * self.fs, hanging=1.6 * self.fs, after=14 * z if last else 4 * z, jc="left")
            paragraph.append(make_run("\u2612\t" if done else "\u2610\t", self.fmt(color=self.accent if done else INK)))
            self.last_space = True
            self.inline(item, paragraph, self.fmt())
            self.finish(paragraph)

    def quiz(self, el):
        z, em = self.z, self.fs
        look = css(el)
        exam = "exam" in classes(el)
        cols = re.search(r"\d+", look.get("--qa-cols", ""))
        kit = {
            "exam": exam,
            "tone": colour(look.get("--qa"), self.accent) or (INK if exam else self.accent),
            "rule": "55554F" if exam else "8A8A84",
            "glow": colour(look.get("--qa-hi"), self.accent) or "FFF3A3",
            "cols": max(1, min(4, int(cols.group(0)))) if cols else 1,
        }
        fresh = True
        with self.panel({}, None, self.quiz_flow()):
            for child in el:
                if not is_tag(child):
                    continue
                cls = classes(child)
                if "qa-head" in cls:
                    self.quiz_head(child, kit)
                    continue
                if "qa-intro" in cls:
                    with self.panel(None, None, {"after": 3 * z}):
                        self.children(child)
                    self.pending_space = 8 * z
                elif "qa-part" in cls:
                    size = 1.12 * em
                    with self.panel(None, {"bold": True, "color": kit["tone"], "size": size}):
                        self.inline_para(
                            child,
                            keep_next=True,
                            before=None if fresh else (18 if exam else 15) * z,
                            after=(9 if exam else 7) * z,
                            line=1.5 * size,
                            jc="center" if exam else None,
                        )
                elif "qa-q" in cls:
                    self.quiz_ask(child, kit, [])
                    self.pending_space = (self.pending_space or 0) + (17 if exam else 11) * z
                elif "qa-total" in cls and not exam:
                    with self.panel(None, {"bold": True}):
                        self.inline_para(child, jc="right")
                else:
                    continue
                fresh = False
        self.pending_space = 14 * z
        if self.target is None:
            self.at_top = False
            self.emitted = True

    def quiz_flow(self):
        return {"jc": "left", "after": 0, "line": 1.5 * self.fs}

    def quiz_clear(self):
        if self.pending_break and self.target is None:
            self.para(line=1, rule="exact")

    def quiz_gap(self, gap):
        gap = max(gap, self.pending_space or 0)
        self.pending_space = None
        self.quiz_clear()
        blocks = self.body_el if self.target is None else self.target
        last = next((block for block in reversed(blocks) if block.tag in (qn("w:p"), qn("w:tbl"))), None)
        props = last.find(qn("w:pPr")) if last is not None and last.tag == qn("w:p") else None
        plain = props is not None and props.find(qn("w:pBdr")) is None and props.find(qn("w:sectPr")) is None
        spacing = props.find(qn("w:spacing")) if plain else None
        if spacing is None:
            self.put_block(self.spacer(max(0, gap - 1)))
        else:
            spacing.set(qn("w:after"), twips(gap))

    def quiz_edges(self, sides, size, tint):
        return "".join(
            f'<w:{side} w:val="single" w:sz="{eighths(size)}" w:space="0" w:color="{tint}"/>' for side in sides
        )

    def quiz_pad(self, top=0, left=0, bottom=0, right=0):
        return (
            f'<w:tcMar><w:top w:w="{twips(top)}" w:type="dxa"/><w:left w:w="{twips(left)}" w:type="dxa"/>'
            f'<w:bottom w:w="{twips(bottom)}" w:type="dxa"/><w:right w:w="{twips(right)}" w:type="dxa"/></w:tcMar>'
        )

    def quiz_table(self, widths, left=0):
        grid = "".join(f'<w:gridCol w:w="{twips(width)}"/>' for width in widths)
        return node(
            f'<w:tbl><w:tblPr><w:tblW w:w="{twips(sum(widths))}" w:type="dxa"/>'
            f'<w:tblInd w:w="{twips(left)}" w:type="dxa"/><w:tblBorders/><w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/>'
            '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" '
            f'w:noVBand="1"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid></w:tbl>'
        )

    def quiz_row(self, table, height=None, rule="atLeast"):
        tall = f'<w:trHeight w:val="{twips(height)}" w:hRule="{rule}"/>' if height else ""
        row = node(f"<w:tr><w:trPr><w:cantSplit/>{tall}</w:trPr></w:tr>")
        table.append(row)
        return row

    @contextmanager
    def quiz_cell(self, row, width, shape=""):
        cell = node(f'<w:tc><w:tcPr><w:tcW w:w="{twips(width)}" w:type="dxa"/>{shape}</w:tcPr></w:tc>')
        row.append(cell)
        with self.into(cell), self.panel(None, None, self.quiz_flow()):
            yield cell

    def quiz_head(self, el, kit):
        z = self.z
        top = next((child for child in el if is_tag(child) and "qa-top" in classes(child)), None)
        fields = next((child for child in el if is_tag(child) and "qa-fields" in classes(child)), None)
        if top is not None:
            self.quiz_top(top, kit)
        if fields is not None:
            self.quiz_fields(fields, kit, 12 * z if top is not None else None)
        self.pending_space = 14 * z

    def quiz_top(self, el, kit):
        z, em, exam, tone = self.z, self.fs, kit["exam"], kit["tone"]
        found = {name: el.find(f".//div[@class='qa-{name}']") for name in ("title", "sub", "time")}
        total = el.find(".//span[@class='qa-max']/b")
        side = 42 * z if total is not None else 0
        wide = self.text_w - side
        big = (1.22 if exam else 1.55) * em
        upper, lower = [], []
        if found["title"] is not None:
            upper.append(
                ([found["title"]], {"bold": True, "color": tone, "size": big}, big * (1.3 if exam else 1.2), None)
            )
        if exam and found["sub"] is not None:
            upper.append(([found["sub"]], {"bold": True, "size": big}, big * 1.3, None))
        soft = [found[name] for name in (("time",) if exam else ("sub", "time")) if found[name] is not None]
        if soft and exam:
            lower.append((soft, {}, 1.5 * em, 9 * z if upper else None))
        elif soft:
            upper.append((soft, {"color": MUTE}, 1.5 * em, None))
        pad = (5 if exam else 9) * z
        edge = (0.9 if exam else 1) * z
        merge = ('<w:vMerge w:val="restart"/>', "<w:vMerge/>") if side else ("", "")
        shape = self.quiz_pad(right=16 * z if side else 0) + f'<w:vAlign w:val="{"top" if exam else "bottom"}"/>'
        if self.pending_space:
            self.quiz_gap(0)
        self.quiz_clear()
        table = self.quiz_table([wide, side] if side else [wide])
        if upper or side:
            row = self.quiz_row(table, 21 * z if side else None)
            with self.quiz_cell(row, wide, merge[0] + shape):
                self.quiz_words(upper)
        if side:
            sides = self.quiz_edges(("top", "left", "bottom", "right"), edge, tone)
            with self.quiz_cell(row, side, f'<w:tcBorders>{sides}</w:tcBorders><w:vAlign w:val="center"/>'):
                self.para(jc="center", line=1.3 * em, keep_next=True)
            row = self.quiz_row(table)
            with self.quiz_cell(row, wide, merge[1] + shape):
                self.para(line=1, rule="exact", keep_next=True)
            sides = self.quiz_edges(("left", "bottom", "right"), edge, tone)
            with self.quiz_cell(row, side, f'<w:tcBorders>{sides}</w:tcBorders><w:vAlign w:val="center"/>'):
                paragraph = self.para(jc="center", line=1.3 * em, before=1.5 * z, after=2 * z, keep_next=True)
                self.last_space = True
                self.inline(total, paragraph, self.fmt(bold=True))
        row = self.quiz_row(table, None if lower else pad, "exact")
        span = '<w:gridSpan w:val="2"/>' if side else ""
        rule = self.quiz_edges(("bottom",), (1.1 if exam else 1.6) * z, tone)
        tail = self.quiz_pad(bottom=pad) if lower else ""
        with self.quiz_cell(row, self.text_w, f"{span}<w:tcBorders>{rule}</w:tcBorders>{tail}"):
            self.quiz_words(lower)
        self.put_block(table)

    def quiz_words(self, rows):
        for pieces, fmt, line, before in rows:
            paragraph = self.para(line=line, before=before, keep_next=True)
            self.last_space = True
            for index, piece in enumerate(pieces):
                if index:
                    self.text(" \u00b7 ", paragraph, self.fmt(**fmt))
                self.inline(piece, paragraph, self.fmt(**fmt))
            self.finish(paragraph)
        if not rows:
            self.para(line=1, rule="exact", keep_next=True)

    def quiz_fields(self, el, kit, before):
        z = self.z
        names = [child for child in el if is_tag(child) and local(child) == "span"]
        gap = 20 * z
        per = max(1, int((self.text_w + gap) // (110 * z + gap)))
        for start in range(0, len(names), per):
            row = names[start : start + per]
            share = (self.text_w - gap * (len(row) - 1)) / len(row)
            stops = []
            for index in range(len(row)):
                stops.append(("right", index * (share + gap) + share, "underscore"))
                if index < len(row) - 1:
                    stops.append(("left", (index + 1) * (share + gap), "none"))
            paragraph = self.para(tabs=stops, before=8 * z if start else before, keep_next=True)
            for index, name in enumerate(row):
                label = name.find("em")
                self.last_space = True
                self.inline(
                    label if label is not None else name, paragraph, self.fmt(color=INK if kit["exam"] else MUTE)
                )
                paragraph.append(make_run(" \t", {"color": kit["rule"]}))
                if index < len(row) - 1:
                    paragraph.append(make_run("\t", {}))

    def quiz_ask(self, el, kit, lead, left=0):
        z, em, exam = self.z, self.fs, kit["exam"]
        cls = classes(el)
        depth = 2 if "d2" in cls else 1 if "d1" in cls else 0
        inner = left + ((2.1 if depth == 0 else 2.4) if exam else (2.2 if depth == 2 else 1.9)) * em
        number = el.find("span[@class='qa-n']")
        worth = el.find("span[@class='qa-worth']")
        marks = "".join(worth.itertext()).strip() if worth is not None else ""
        label = "".join(number.itertext()).strip() if number is not None else ""
        heads = lead + [(label, left, {"bold": depth == 0 or not exam, "color": kit["tone"]})]
        before = None if depth == 0 or lead else (9 if exam else 6) * z
        strong = True if not exam and depth == 0 and "stem" not in cls else None
        small = {} if exam else {"size": 0.9 * em, "color": MUTE}
        reserve = 12 * z + 0.5 * small.get("size", em) * len(marks) if marks else None
        parts = [child for child in el if is_tag(child) and child is not number and child is not worth]
        for index, child in enumerate(parts):
            kind = classes(child)
            more = index < len(parts) - 1
            if "qa-ask" in kind:
                pieces = [piece for piece in child if is_tag(piece) and local(piece) == "p"] or [child]
                for place, piece in enumerate(pieces):
                    final = place == len(pieces) - 1
                    stops = [("left", at, "none") for _, at, _ in heads[1:]]
                    stops += [("left", inner, "none")] if heads else []
                    stops += [("right", self.text_w, "none")] if final and marks else []
                    paragraph = self.para(
                        left=inner,
                        hanging=inner - heads[0][1] if heads else None,
                        right=reserve,
                        tabs=stops or None,
                        before=5 * z if place else before,
                        keep_next=more or not final or None,
                    )
                    for text, _, fmt in heads:
                        paragraph.append(make_run(f"{text}\t", fmt))
                    heads = []
                    self.last_space = True
                    self.inline(piece, paragraph, self.fmt(bold=strong))
                    self.finish(paragraph)
                    if final and marks:
                        paragraph.append(make_run(f"\t{marks}", small))
            elif "qa-picks" in kind:
                self.quiz_picks(child, kit, inner)
            elif "qa-written" in kind:
                self.quiz_gap(4 * z)
                paragraph = self.para(
                    left=inner + 11 * z, line=1.55 * em, borders={"left": (2 * z, kit["tone"], 9 * z)}
                )
                self.last_space = True
                self.inline(child, paragraph, self.fmt())
                self.finish(paragraph)
            elif "qa-lines" in kind:
                self.quiz_lines(child, kit, inner)
            elif "qa-box" in kind:
                self.quiz_box(child, kit, inner)
            elif "qa-q" in kind:
                self.quiz_ask(child, kit, heads, inner)
                heads = []

    def quiz_picks(self, el, kit, inner):
        z, em, exam = self.z, self.fs, kit["exam"]
        items = [child for child in el if is_tag(child) and local(child) == "li"]
        if not items:
            return
        many = "many" in classes(el)
        letters = [found for found in el.iter("span") if "qa-let" in classes(found)]
        longest = max((len("".join(found.itertext()).strip()) for found in letters), default=0)
        wide = (max(1.3 * em if exam else 0, 0.47 * em * longest) + 6 * z) if longest else 0
        lead = (6.5 if exam else 5.5) * z
        step = (6 if exam else 5) * z
        cols = kit["cols"]
        if cols == 1:
            for index, item in enumerate(items):
                self.quiz_pick(item, kit, many, inner, wide, step if index else lead, index < len(items) - 1)
            return
        gap = 14 * z
        share = (self.text_w - inner - gap * (cols - 1)) / cols
        widths = [share + gap] * (cols - 1) + [share]
        table = self.quiz_table(widths, inner)
        for start in range(0, len(items), cols):
            row = self.quiz_row(table)
            for index, width in enumerate(widths):
                with self.quiz_cell(row, width, self.quiz_pad(right=gap if index < cols - 1 else 0)):
                    if start + index < len(items):
                        more = start + cols < len(items)
                        self.quiz_pick(items[start + index], kit, many, 0, wide, step if start else lead, more)
                    else:
                        self.para(line=1, rule="exact")
        self.quiz_clear()
        self.put_block(table)

    def quiz_pick(self, item, kit, many, left, wide, before, keep=False):
        z, em, exam = self.z, self.fs, kit["exam"]
        on = "on" in classes(item)
        letter = item.find("span[@class='qa-let']")
        answer = item.find("span[@class='qa-pick']")
        label = "".join(letter.itertext()).strip() if letter is not None else ""
        dot = many or not exam
        shade = kit["glow"] if on and not exam else None
        strong = True if on and exam else None
        at = left + (14 * z if dot else 0)
        stops = [("left", at, "none")] if dot and label else []
        at += wide if label else 0
        stops.append(("left", at, "none"))
        paragraph = self.para(
            left=at, hanging=at - left, tabs=stops, before=before, line=1.45 * em, keep_next=keep or None
        )
        if dot:
            glyph = ("\u2611" if on else "\u2610") if many else ("\u25c9" if on else "\u25cb")
            tint = kit["tone"] if on else INK
            paragraph.append(make_run(f"{glyph}\t", {"font": "Segoe UI Symbol", "color": tint, "shade": shade}))
        if label:
            paragraph.append(make_run(f"{label}\t", self.fmt(bold=strong if exam else True, shade=shade)))
        self.last_space = True
        if answer is not None:
            self.inline(answer, paragraph, self.fmt(bold=strong, shade=shade))
        self.finish(paragraph)

    def quiz_lines(self, el, kit, inner):
        z, exam, rule = self.z, kit["exam"], kit["rule"]
        count = len([child for child in el if is_tag(child) and local(child) == "i"])
        if not count:
            return
        if not exam:
            edge = (0.6 * z, rule, 0)
            for index in range(count):
                self.para(
                    left=inner + 1.5,
                    right=1.5,
                    line=19 * z,
                    rule="exact",
                    keep_next=index < count - 1 or None,
                    borders={"bottom": edge, "between": edge},
                )
            return
        edge = (1 * z, rule, 0, "dotted")
        self.quiz_gap(9 * z)
        table = self.quiz_table([self.text_w])
        sides = self.quiz_edges(("top", "left", "bottom", "right"), 0.7 * z, rule)
        shape = f"<w:tcBorders>{sides}</w:tcBorders>" + self.quiz_pad(5 * z, 22 * z, 15 * z, 22 * z)
        with self.quiz_cell(self.quiz_row(table), self.text_w, shape):
            for index in range(count):
                self.para(line=20 * z, rule="exact", borders={"bottom": edge, "between": edge})
        self.put_block(table)
        self.pending_space = 2 * z

    def quiz_box(self, el, kit, inner):
        z, exam, rule = self.z, kit["exam"], kit["rule"]
        count = re.search(r"\d+", css(el).get("--n", ""))
        height = 19 * z * (int(count.group(0)) if count else 1)
        left = 0 if exam else inner
        self.quiz_gap((9 if exam else 6) * z)
        table = self.quiz_table([self.text_w - left], left)
        sides = self.quiz_edges(("top", "left", "bottom", "right"), (0.7 if exam else 0.8) * z, rule)
        shape = f"<w:tcBorders>{sides}</w:tcBorders>" + self.quiz_pad(3 * z, 6 * z, 3 * z, 6 * z)
        with self.quiz_cell(self.quiz_row(table, height), self.text_w - left, shape):
            self.para()
        self.put_block(table)
        self.pending_space = 2 * z if exam else None

    def list_block(self, el, steps=False):
        kinds = {}

        def survey(node_el, depth):
            for item in node_el:
                if is_tag(item) and local(item) == "li":
                    for sub in item:
                        if is_tag(sub) and local(sub) in ("ul", "ol"):
                            kinds.setdefault(depth + 1, (local(sub) == "ol", int(sub.get("start") or 1)))
                            survey(sub, depth + 1)

        kinds[0] = (local(el) == "ol", int(el.get("start") or 1))
        survey(el, 0)
        em = self.fs
        levels = []
        for level in range(9):
            ordered, start = kinds.get(level, (False, 1))
            left = 2.6 * em if steps else 1.6 * em * (level + 1)
            hang = 2.6 * em if steps else 1.6 * em
            props = f'<w:pPr><w:ind w:left="{twips(left)}" w:hanging="{twips(hang)}"/></w:pPr>'
            mark = f'<w:rPr><w:b/><w:color w:val="{self.accent}"/></w:rPr>' if steps else ""
            if ordered:
                text = f"%{level + 1}." if not steps else f"%{level + 1}"
                levels.append(
                    f'<w:lvl w:ilvl="{level}"><w:start w:val="{start}"/><w:numFmt w:val="decimal"/>'
                    f'<w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/>{props}{mark}</w:lvl>'
                )
            else:
                bullet = BULLETS[level % 3]
                levels.append(
                    f'<w:lvl w:ilvl="{level}"><w:start w:val="1"/><w:numFmt w:val="bullet"/>'
                    f'<w:lvlText w:val="{bullet}"/><w:lvlJc w:val="left"/>{props}'
                    f'<w:rPr><w:rFonts w:ascii="{attr(self.font)}" w:hAnsi="{attr(self.font)}"/></w:rPr></w:lvl>'
                )
        num = self.num_id
        self.num_id += 1
        self.add_numbering(f'<w:multiLevelType w:val="hybridMultilevel"/>{"".join(levels)}', num)
        items = []

        def gather(node_el, depth):
            for item in node_el:
                if is_tag(item) and local(item) == "li":
                    items.append((item, depth))
                    for sub in item:
                        if is_tag(sub) and local(sub) in ("ul", "ol"):
                            gather(sub, depth + 1)

        gather(el, 0)
        z = self.z
        for index, (item, depth) in enumerate(items):
            last = index == len(items) - 1
            after = (14 if steps else 10) * z if last else (9 * z if steps else 3 * z)
            paragraph = self.para(
                style="ListParagraph",
                num=(num, depth),
                left=self.para_extra[-1].get("left", 0) + 1.6 * em * (depth + 1) if self.styled else None,
                after=3 * z if self.styled else after,
                jc="left" if steps or not self.justify else "both",
            )
            self.text(item.text, paragraph, self.fmt())
            for child in item:
                if is_tag(child) and local(child) in ("ul", "ol"):
                    break
                if is_tag(child) and local(child) == "p":
                    self.inline(child, paragraph, self.fmt())
                else:
                    self.inline_child(child, paragraph, self.fmt())
                self.text(child.tail, paragraph, self.fmt())
            self.finish(paragraph)

    def figure(self, el, mark):
        cls = classes(el)
        if "cap-side" in cls and self.side_figure(el, mark):
            return
        if "tbl" in cls:
            self.table_figure(el)
            return
        if "codecard" in cls:
            self.code_card(el)
            return
        noted = el.xpath('.//figcaption//sup[contains(@class, "fnr")]')
        if ({"wrap-left", "wrap-right"} & cls) and self.target is None and not self.floating and not noted:
            self.float_figure(el, mark)
            return
        z = self.z
        caption = next((c for c in el if is_tag(c) and local(c) == "figcaption"), None)
        sources = [c for c in el if is_tag(c) and "src" in classes(c)]
        images = [c for c in el if is_tag(c) and local(c) == "img"]
        align = (
            "left"
            if "al-left" in cls or ("wrap-left" in cls and not noted)
            else "right" if "al-right" in cls or ("wrap-right" in cls and not noted) else "center"
        )
        above = "cap-above" in cls and caption is not None
        if above:
            self.caption(caption, keep_next=True, before=6 * z, after=6 * z, ident=el.get("id"))
        follows = (caption is not None and not above) or bool(sources)
        placed = False
        if len(images) == 1 and not el.xpath(".//svg"):
            placed = self.image_file(images[0], el, align, keep_next=follows, after=0 if follows else 18 * z)
        if not placed and mark is not None and self.regions.get(mark):
            cut, head = None, None
            if caption is not None:
                label = caption.find("b")
                lead = " ".join("".join(label.itertext()).split()) if label is not None else ""
                words = " ".join("".join(caption.itertext()).split())
                rest = words[len(lead) :] if lead and words.startswith(lead) else words
                cut = [part for part in (lead, " ".join(rest.strip(" :.").split()[:3]), lead.split()[0] if lead else "") if part]
                if above:
                    cut, head = None, cut
            image = self.crop(mark, cut, head=head) if head else None
            placed = self.picture(mark, cut=cut, align=align, keep_next=follows, after=0 if follows else 18 * z, image=image)
        if not placed:
            for image in el.iter("img"):
                placed = self.image_file(image, el, align, keep_next=True, after=4 * z, share=True) or placed
        if not placed and not follows:
            return
        if caption is not None and not above:
            self.caption(caption, keep_next=bool(sources), after=0 if sources else 18 * z, ident=el.get("id"))
        for index, source in enumerate(sources):
            self.inline_para(source, style="FigureSource", after=18 * z if index == len(sources) - 1 else 0)
        if above and not sources:
            self.pending_space = 18 * z
        self.last_kind = "figure"

    def float_figure(self, el, mark):
        self.land()
        z = self.z
        left = "wrap-left" in classes(el)
        whole = self.text_w
        share = points(css(el).get("width", "45%"), self.fs, whole) or whole * 0.45
        box_w = max(whole * 0.22, min(whole * 0.62, share))
        box = node("<w:txbxContent/>")
        saved = self.pending_space
        self.floating = True
        self.text_w = box_w
        try:
            with self.into(box):
                self.figure(el, mark)
        finally:
            self.floating = False
            self.text_w = whole
            self.pending_space = saved
        if box.find(qn("w:p")) is None:
            box.append(node("<w:p/>"))
        last = box.findall(qn("w:p"))[-1]
        spacing = last.find(f"{qn('w:pPr')}/{qn('w:spacing')}")
        if spacing is not None:
            spacing.set(qn("w:after"), "0")
        tall = sum(int(extent.get("cy")) for extent in box.iter(qn("wp:extent"))) / 12700
        tall += 1.6 * self.cap * len(box.findall(qn("w:p")))
        self.drawing_id += 1
        ident = 9000 + self.drawing_id
        cx, cy, gap = int(box_w * 12700), int(tall * 12700), int(14 * z * 12700)
        anchor = (
            f'<w:r {nsdecls("w", "wp", "a")} xmlns:wps="{WPS_NS}"><w:drawing><wp:anchor distT="0" distB="{gap // 2}" '
            f'distL="{0 if left else gap}" distR="{gap if left else 0}" simplePos="0" relativeHeight="{251660000 + ident}" '
            'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="0"><wp:simplePos x="0" y="0"/>'
            f'<wp:positionH relativeFrom="margin"><wp:align>{"left" if left else "right"}</wp:align></wp:positionH>'
            '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapSquare wrapText="bothSides"/>'
            f'<wp:docPr id="{ident}" name="Figure {ident}"/><wp:cNvGraphicFramePr/>'
            '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp>'
            '<wps:cNvSpPr txBox="1"/><wps:spPr>'
            f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            '<a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr><wps:txbx/>'
            '<wps:bodyPr rot="0" vert="horz" wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="t" anchorCtr="0">'
            '<a:spAutoFit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>'
        )
        run = parse_xml(anchor)
        run.find(f".//{{{WPS_NS}}}txbx").append(box)
        self.pending_float = run
        self.last_kind = "figure"

    def side_figure(self, el, mark):
        pair = next((c for c in el if is_tag(c) and "cap-pair" in classes(c)), None)
        column = next((c for c in pair if is_tag(c) and "cap-col" in classes(c)), None) if pair is not None else None
        block = next((c for c in pair if is_tag(c) and "cap-blk" in classes(c)), None) if pair is not None else None
        if column is None or block is None:
            return False
        z = self.z
        left = "cap-left" in classes(el)
        whole = self.text_w
        cap_w, gap = whole * 0.28, whole * 0.04
        share = re.search(r"width:\s*([\d.]+)%", block.get("style") or "")
        blk_w = min(whole - cap_w - gap, whole * float(share.group(1)) / 100) if share else whole - cap_w - gap
        table = self.plain_table([cap_w, gap, blk_w] if left else [blk_w, gap, cap_w])
        for align in table.iter(qn("w:vAlign")):
            align.set(qn("w:val"), "top")
        table.find(qn("w:tblPr")).find(qn("w:jc")).set(qn("w:val"), "left" if left else "right")
        self.para(after=0, line=1, rule="exact")
        cells = table.find(qn("w:tr")).findall(qn("w:tc"))
        cap_cell, blk_cell = (cells[0], cells[2]) if left else (cells[2], cells[0])
        caption = next((c for c in column if is_tag(c) and local(c) == "figcaption"), None)
        sources = [c for c in column if is_tag(c) and "src" in classes(c)]
        with self.into(cap_cell):
            if caption is not None:
                self.caption(caption, after=0, ident=el.get("id"), jc="left")
            for source in sources:
                self.inline_para(source, style="FigureSource", jc="left", after=0)
        with self.into(cells[1]):
            self.para(after=0)
        self.text_w = blk_w
        try:
            with self.into(blk_cell):
                placed = False
                inner = block.find(".//table")
                images = [c for c in block if is_tag(c) and local(c) == "img"]
                if "tbl" in classes(el) and inner is not None:
                    self.table(inner)
                    placed = True
                elif len(images) == 1 and not block.xpath(".//svg"):
                    placed = self.image_file(images[0], el, "left", after=0)
                if not placed and mark is not None and self.regions.get(mark):
                    reach = (0.31, 1.0) if left else (0.0, 0.69)
                    placed = self.picture(mark, align="left", after=0, image=self.crop(mark, reach=reach))
                if not placed:
                    self.children(block)
                self.para(after=0, single=True, line=None)
        finally:
            self.text_w = whole
        self.put_block(table)
        self.pending_space = 18 * z
        self.last_kind = "table" if "tbl" in classes(el) else "figure"
        return True

    def ref_name(self, ident, label):
        base = self.bookmarks.get(ident or "")
        if not base:
            return None
        if ident in self.ref_labels and self.ref_labels[ident][1] == label:
            return self.ref_labels[ident][0]
        name = f"_Ref{base}"[:40]
        self.ref_labels[ident] = (name, label)
        kind, _, rest = ident.partition("-")
        if rest:
            self.ref_targets[name] = f"{kind}:{rest}"
        return name

    def caption(self, el, keep_next=False, before=None, after=None, ident=None, jc=None):
        paragraph = self.para(style="Caption", keep_next=keep_next, before=before, after=after, jc=jc)
        italic = self.cfg.get("caption-style", "bold").lower() == "italic"
        label = el.find("b")
        fmt = self.fmt()
        if (
            label is not None
            and "lab" in classes(label)
            and label.getprevious() is None
            and not (el.text or "").strip()
        ):
            words = "".join(label.itertext()).strip()
            match = LABEL.match(words)
            bold = {**fmt, "bold": not italic}
            if match and not match.group(2):
                kind = match.group(1)
                name = self.ref_name(ident, f"{kind} {match.group(3)}")
                if name:
                    self.bookmark_id += 1
                    paragraph.append(node(f'<w:bookmarkStart w:id="{self.bookmark_id}" w:name="{name}"/>'))
                paragraph.append(make_run(f"{kind} ", bold))
                for run in field_runs(f"SEQ {SEQ_NAMES.get(kind, kind)} \\* ARABIC", match.group(3), bold):
                    paragraph.append(run)
                if name:
                    paragraph.append(node(f'<w:bookmarkEnd w:id="{self.bookmark_id}"/>'))
                if match.group(4):
                    paragraph.append(make_run(":", bold))
            else:
                paragraph.append(make_run(words, bold))
            self.last_space = False
            self.text(label.tail, paragraph, fmt)
            rest = label.getnext()
            while rest is not None:
                self.inline_child(rest, paragraph, fmt)
                self.text(rest.tail, paragraph, fmt)
                rest = rest.getnext()
        else:
            self.inline(el, paragraph, fmt)
        self.finish(paragraph)
        self.bookmark(paragraph, ident)
        return paragraph

    def image_path(self, img):
        source = img.get("src") or ""
        if not source.startswith("file:"):
            return None
        path = Path(url2pathname(unquote(urlparse(source).path)))
        if not path.is_file():
            path = Path(url2pathname(urlparse(source).path))
        return path if path.is_file() else None

    def svg_png(self, path):
        import pymupdf

        try:
            with pymupdf.open(str(path)) as doc:
                page = doc[0]
                zoom = max(1.0, min(4.0, 2400 / max(page.rect.width, 1)))
                data = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True).tobytes("png")
        except Exception:
            return None
        return io.BytesIO(data)

    def image_file(self, img, figure, align, keep_next=False, after=None, share=False):
        from PIL import Image, ImageOps

        path = self.image_path(img)
        if path is None:
            return False
        drawn = self.svg_png(path) if path.suffix.lower() == ".svg" else None
        whole = False
        if path.suffix.lower() == ".svg" and drawn is None:
            return False
        try:
            with Image.open(drawn or path) as picture:
                kind = picture.format
                turned = drawn is None and (picture.getexif().get(0x0112, 1) != 1 or picture.mode == "CMYK")
                if turned:
                    picture = ImageOps.exif_transpose(picture)
                    picture = picture.convert("RGB") if picture.mode == "CMYK" else picture
                width_px, height_px = picture.size
                if drawn is not None:
                    drawn.seek(0)
                    stream = drawn
                elif turned and kind == "JPEG":
                    stream = io.BytesIO()
                    picture.save(stream, "JPEG", quality=93, subsampling=0)
                    stream.seek(0)
                elif not turned and picture.format in ("PNG", "JPEG", "GIF", "BMP", "TIFF"):
                    stream, whole = str(path), True
                else:
                    buffer = io.BytesIO()
                    picture.convert("RGBA" if picture.mode in ("RGBA", "LA", "P") else "RGB").save(buffer, "PNG")
                    buffer.seek(0)
                    stream = buffer
        except (OSError, Image.DecompressionBombError):
            return False
        look_img, look_fig = css(img), css(figure)
        share_w = 1.0
        if self.floating:
            look_img = {**look_img, "width": "100%"}
        elif "wrap" in classes(figure) and look_fig.get("width"):
            share_w = (points(look_fig["width"], self.fs, self.text_w) or self.text_w) / self.text_w
        width = points(look_img.get("width", "86%"), self.fs, self.text_w * share_w) or self.text_w * 0.86
        if share:
            width = min(width, self.text_w * 0.45)
        width = min(width, self.text_w)
        height = width * height_px / max(1, width_px)
        limit = self.body_h * 0.82
        if height > limit:
            width, height = width * limit / height, limit
        paragraph = self.para(jc=align, keep_next=keep_next, before=8 * self.z, after=after, single=True, line=None)
        named = self.beside(path) if whole else None
        if named:
            self.placed.add(named)
        self.add_picture(paragraph, stream, width, height, named, img.get("alt"))
        return True

    def beside(self, path):
        try:
            return Path(path).resolve().relative_to(Path(self.essay).parent).as_posix()
        except (ValueError, TypeError):
            return None

    def redrawn(self, stream):
        from PIL import Image

        data = Path(stream).read_bytes() if isinstance(stream, str) else stream.getvalue()
        if data.startswith(b"\xff\xd8"):
            return io.BytesIO(data[:2] + JFIF + data[2:])
        kept = io.BytesIO()
        with Image.open(io.BytesIO(data)) as picture:
            picture.convert("RGBA" if picture.mode in ("RGBA", "LA", "P") else "RGB").save(kept, "PNG")
        kept.seek(0)
        return kept

    def add_picture(self, paragraph, stream, width, height, named=None, alt=None):
        size = Emu(int(width * 12700)), Emu(int(height * 12700))
        try:
            inline = self.doc.part.new_pic_inline(stream, *size)
        except Exception:
            inline = self.doc.part.new_pic_inline(self.redrawn(stream), *size)
        props = inline.find(qn("wp:docPr"))
        if named:
            props.set("name", named)
        if alt:
            props.set("descr", alt)
        run = OxmlElement("w:r")
        drawing = OxmlElement("w:drawing")
        drawing.append(inline)
        run.append(drawing)
        paragraph.append(run)

    def cut_bottom(self, page, rect, cut):
        for words in [cut] if isinstance(cut, str) else cut or []:
            hits = [hit for hit in page.search_for(words, clip=rect) if hit.y0 > rect.y0 + 6]
            if hits:
                return min(rect.y1, max(hit.y0 for hit in hits) - 1.5)
        return rect.y1

    def cut_top(self, page, rect, head):
        words = page.get_text("words", clip=rect)
        for part in [head] if isinstance(head, str) else head or []:
            hits = [hit for hit in page.search_for(part, clip=rect) if hit.y0 < rect.y0 + 40]
            if hits:
                first = min(hits, key=lambda hit: hit.y0)
                blocks = {w[5] for w in words if w[1] < first.y1 and w[3] > first.y0}
                return max([first.y1, *(w[3] for w in words if w[5] in blocks)]) + 1.5
        return rect.y0

    def crop(self, mark, cut=None, page_fit=False, reach=None, head=None):
        import pymupdf
        from PIL import Image, ImageChops

        spans = self.regions.get(mark) or []
        pieces = []
        for span in spans:
            if span["page"] >= len(self.pdf):
                continue
            page = self.pdf[span["page"]]
            width = page.rect.width
            left = max(0, self.margin - 14)
            right = min(width, width - self.margin + 14)
            if "x0" in span:
                left, right = span["x0"] - 4, span["x1"] + 4
            if reach:
                inner = width - 2 * self.margin
                left = max(0, self.margin + inner * reach[0] - (14 if reach[0] <= 0 else 0))
                right = min(width, self.margin + inner * reach[1] + (14 if reach[1] >= 1 else 0))
            top, bottom = span["y0"], self.cut_bottom(page, pymupdf.Rect(left, span["y0"], right, span["y1"]), cut)
            if head and span is spans[0]:
                top = self.cut_top(page, pymupdf.Rect(left, span["y0"], right, bottom), head)
            if bottom - top < 2:
                continue
            pix = page.get_pixmap(dpi=DPI, clip=pymupdf.Rect(left, top, right, bottom), alpha=False)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            difference = ImageChops.difference(image, Image.new("RGB", image.size, (255, 255, 255))).convert("L")
            box = difference.point(lambda value: 255 if value > 12 else 0).getbbox()
            if not box:
                continue
            pad = 4
            box = (
                max(0, box[0] - pad),
                max(0, box[1] - pad),
                min(image.width, box[2] + pad),
                min(image.height, box[3] + pad),
            )
            pieces.append(image.crop(box))
        if not pieces:
            return None
        if len(pieces) == 1:
            return pieces[0]
        total_w = max(piece.width for piece in pieces)
        total_h = sum(piece.height for piece in pieces)
        sheet = Image.new("RGB", (total_w, total_h), (255, 255, 255))
        y = 0
        for piece in pieces:
            sheet.paste(piece, ((total_w - piece.width) // 2, y))
            y += piece.height
        return sheet

    def picture(self, mark, cut=None, align="center", keep_next=False, after=None, page_fit=False, image=None):
        if image is None:
            image = self.crop(mark, cut, page_fit)
        if image is None:
            return False
        width = image.width / DPI * 72
        height = image.height / DPI * 72
        if width > self.text_w:
            width, height = self.text_w, height * self.text_w / width
        limit = self.body_h - 30
        if height > limit:
            width, height = width * limit / height, limit
        buffer = io.BytesIO()
        image.save(buffer, "PNG", dpi=(DPI, DPI), optimize=True)
        buffer.seek(0)
        if after is None:
            after = 12 * self.z
        paragraph = self.para(jc=align, keep_next=keep_next, before=6 * self.z, after=after, single=True, line=None)
        self.add_picture(paragraph, buffer, width, height)
        return True

    def own_text(self, el):
        return "".join([el.text or ""] + [child.tail or "" for child in el])

    def equation(self, el, mark):
        z = self.z
        match = MATH.search(self.own_text(el))
        cite = el.find("span[@class='eq-cite']")
        label = "".join(cite.itertext()).strip() if cite is not None else ""
        if not match:
            self.inline_para(el, jc="center")
            return
        tex = (match.group(1) if match.group(1) is not None else match.group(2)).replace(DOLLAR, "$")
        omml = self.formula(tex, True)
        if omml is None and mark is not None and self.regions.get(mark):
            self.picture(mark, after=9 * z)
            return
        if not label:
            paragraph = self.para(jc="center", before=2 * z, after=9 * z, single=True, line=None)
            if omml is not None:
                paragraph.append(node(f"<m:oMathPara>{etree.tostring(omml).decode()}</m:oMathPara>"))
            else:
                paragraph.append(make_run(self.missed(tex), self.fmt(italic=True)))
            self.bookmark(paragraph, el.get("id"))
            return
        side = self.text_w * 0.12
        cells = [side, self.text_w - 2 * side, side]
        table = self.plain_table(cells)
        row = table.find(qn("w:tr"))
        tcs = row.findall(qn("w:tc"))
        with self.into(tcs[1]):
            paragraph = self.para(jc="center", before=2 * z, after=2 * z, single=True, line=None)
            if omml is not None:
                paragraph.append(node(f"<m:oMathPara>{etree.tostring(omml).decode()}</m:oMathPara>"))
            else:
                paragraph.append(make_run(self.missed(tex), self.fmt(italic=True)))
            self.bookmark(paragraph, el.get("id"))
        with self.into(tcs[2]):
            paragraph = self.para(jc="right", after=0, single=True, line=None)
            name = self.ref_name(el.get("id"), label)
            if name:
                self.bookmark_id += 1
                paragraph.append(node(f'<w:bookmarkStart w:id="{self.bookmark_id}" w:name="{name}"/>'))
            paragraph.append(make_run(label, self.fmt()))
            if name:
                paragraph.append(node(f'<w:bookmarkEnd w:id="{self.bookmark_id}"/>'))
        with self.into(tcs[0]):
            self.para(after=0)
        self.put_block(table)
        self.pending_space = 9 * z

    def equation_pair(self, el, mark):
        parts = [child for child in el if is_tag(child) and "eq" in classes(child)]
        found = []
        for part in parts:
            match = MATH.search(self.own_text(part))
            tex = (match.group(1) if match.group(1) is not None else match.group(2)) if match else ""
            found.append(self.formula(tex, True))
        if (not parts or any(item is None for item in found)) and mark is not None and self.regions.get(mark):
            self.picture(mark, after=14 * self.z)
            return
        width = self.text_w / max(1, len(parts))
        table = self.plain_table([width] * len(parts))
        for tc, omml, part in zip(table.find(qn("w:tr")).findall(qn("w:tc")), found, parts):
            with self.into(tc):
                paragraph = self.para(jc="center", after=0, single=True, line=None)
                if omml is not None:
                    paragraph.append(node(f"<m:oMathPara>{etree.tostring(omml).decode()}</m:oMathPara>"))
                else:
                    paragraph.append(make_run(self.missed((part.text or "").strip("$ ")), self.fmt(italic=True)))
        self.put_block(table)
        self.pending_space = 14 * self.z

    def plain_table(self, widths, borders=None):
        grid = "".join(f'<w:gridCol w:w="{twips(w)}"/>' for w in widths)
        cells = "".join(
            f'<w:tc><w:tcPr><w:tcW w:w="{twips(w)}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr></w:tc>'
            for w in widths
        )
        return node(
            f'<w:tbl><w:tblPr><w:tblW w:w="{twips(sum(widths))}" w:type="dxa"/><w:jc w:val="center"/>'
            f'<w:tblBorders>{borders or ""}</w:tblBorders><w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/>'
            '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" '
            f'w:noVBand="1"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid><w:tr>{cells}</w:tr></w:tbl>'
        )

    def table_figure(self, el):
        z = self.z
        caption = next((c for c in el if is_tag(c) and local(c) == "figcaption"), None)
        below = "cap-below" in classes(el)
        if caption is not None and not below:
            self.caption(caption, keep_next=True, before=6 * z, after=8 * z, ident=el.get("id"))
        sources = [c for c in el if is_tag(c) and "src" in classes(c)]
        for child in el:
            if not is_tag(child) or child is caption or child in sources or "mk" in classes(child):
                continue
            if local(child) == "table" and {"hm-tbl", "ms-tbl", "ck-tbl", "pl", "tech"} & classes(el):
                self.spread(child)
                with self.dressing(child):
                    self.table(child)
                continue
            if local(child) == "table":
                self.table(child)
                continue
            self.pending_space = 5 * z
            with self.panel(None, {"size": self.cap}, {"jc": "left" if "pl-notes" in classes(child) else "center"}):
                self.block(child)
        if caption is not None and below:
            self.caption(caption, keep_next=bool(sources), before=6 * z, after=0 if sources else 18 * z, ident=el.get("id"))
        for index, source in enumerate(sources):
            self.inline_para(
                source, style="FigureSource", before=4 * z, after=18 * z if index == len(sources) - 1 else 0
            )
        if not sources:
            self.pending_space = 18 * z
        self.last_kind = "table"

    def ruled(self, text, size):
        if self.ruler is None:
            import pymupdf

            path = fonts.find_system(self.font)
            self.ruler = pymupdf.Font(fontfile=str(path)) if path else pymupdf.Font("tiro")
        return self.ruler.text_length(text, size)

    def reach(self, cell, size, bold):
        def words(el):
            if "mk" in classes(el):
                return ""
            return (el.text or "") + "".join(("\n" if is_tag(kid) and local(kid) in {"br", "p", "div", "li"} else "") + (words(kid) if is_tag(kid) else "") + (kid.tail or "") for kid in el)

        text = MATH.sub(lambda found: tex_text((found.group(1) or found.group(2)).strip(PLAIN)).replace(" ", "\u00a0"), words(cell))
        lines = [" ".join(part for part in re.split(r"[ \t\r]+", line) if part) for line in text.split("\n")]
        pieces = lines if {"r", "c", "k"} & classes(cell) else [word for line in lines for word in re.split(r" |\u200b|(?<=-)", line)]
        factor = 1.06 if bold else 1
        return tuple(max((self.ruled(piece, size) for piece in found), default=0) * factor for found in (pieces, lines))

    def table(self, el):
        z = self.z
        cls = classes(el)
        style = next((c[6:] for c in cls if c.startswith("table-")), "classic")
        self.table_paint = dict(re.findall(r"--tbl-(head|band):\s*#([0-9a-fA-F]{6})", el.get("style") or ""))
        size = self.tbl * (0.86 if "sm" in cls else 0.76 if "xs" in cls else 1)
        rows = []
        head_rows = 0
        for section in el:
            if not is_tag(section):
                continue
            name = local(section)
            members = [section] if name == "tr" else [r for r in section if is_tag(r) and local(r) == "tr"]
            for row in members:
                rows.append((row, name == "thead"))
                head_rows += name == "thead"
        if not rows:
            return
        if self.styled and self.pending_space:
            space, self.pending_space = self.pending_space, None
            self.put_block(self.spacer(space))
        occupied = {}
        layout = []
        for r, (row, head) in enumerate(rows):
            c = 0
            cells = []
            for cell in row:
                if not is_tag(cell) or local(cell) not in ("td", "th"):
                    continue
                while (r, c) in occupied:
                    c += 1
                rowspan = max(1, int(cell.get("rowspan") or 1))
                colspan = max(1, int(cell.get("colspan") or 1))
                for dr in range(rowspan):
                    for dc in range(colspan):
                        occupied[(r + dr, c + dc)] = (r, c)
                cells.append((c, cell, rowspan, colspan))
                c += colspan
            layout.append(cells)
        columns = max(c for _, c in occupied) + 1
        look = css(el)
        room = self.room() if self.styled else self.text_w
        side = (16 if "auto" in look.get("width", "") else 5 if {"sm", "xs"} & cls else 6) if "data" in cls and not self.styled else 6
        least, most = [2 * side * z] * columns, [2 * side * z] * columns
        for (row, head), cells in zip(rows, layout):
            for c, cell, _, colspan in cells:
                if colspan == 1:
                    word, line = self.reach(cell, size, head or "total" in classes(row))
                    least[c], most[c] = max(least[c], word + 2 * side * z + 2), max(most[c], line + 2 * side * z + 2)
        natural = sum(most)
        if look.get("width") and look["width"] != "auto":
            total = points(look["width"], self.fs, room) or room
        elif "auto" in look.get("width", "") or look.get("min-width"):
            minimum = points(look.get("min-width", "0%"), self.fs, room) or 0
            total = max(minimum, min(natural, room))
        else:
            total = room
        total = min(total, room)
        squeeze = max(0.5, min(1, total / sum(least)))
        size, side = size * squeeze, side * squeeze
        slack = sum(most) - sum(least)
        if sum(most) <= total:
            weights = most
        elif sum(least) < total and slack:
            weights = [low + (total - sum(least)) * (high - low) / slack for low, high in zip(least, most)]
        else:
            weights = least
        group = next((c for c in el if is_tag(c) and local(c) == "colgroup"), None)
        shares = [float(m) for col in (group if group is not None else []) for m in re.findall(r"width:\s*([\d.]+)%", col.get("style") or "")]
        if len(shares) == columns and all(shares):
            weights = shares
        widths = [total * w / sum(weights) for w in weights]
        grid = "".join(f'<w:gridCol w:w="{twips(w)}"/>' for w in widths)
        outer = ""
        if style == "grid":
            outer = "".join(
                f'<w:{side} w:val="single" w:sz="6" w:space="0" w:color="{RULE}"/>'
                for side in ("top", "left", "bottom", "right")
            )
            outer += "".join(
                f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="{HAIR}"/>' for side in ("insideH", "insideV")
            )
        elif self.styled and "data" not in cls:
            lines = {side: self.stroke(look, side) for side in ("top", "left", "bottom", "right")}
            outer = "".join(f'<w:{side} w:val="{line[2]}" w:sz="{eighths(line[0])}" w:space="0" w:color="{line[1]}"/>' for side, line in lines.items() if line)
        elif style != "minimal":
            outer = f'<w:top w:val="single" w:sz="10" w:space="0" w:color="{RULE}"/><w:bottom w:val="single" w:sz="10" w:space="0" w:color="{RULE}"/>'
        align = (
            "left"
            if "0 auto 0 0" in look.get("margin", "")
            else "right" if "0 0 0 auto" in look.get("margin", "") else "center"
        )
        table = node(
            f'<w:tbl><w:tblPr><w:tblW w:w="{twips(total)}" w:type="dxa"/><w:jc w:val="{align}"/>'
            f'<w:tblBorders>{outer}</w:tblBorders><w:tblLayout w:type="autofit"/>'
            f'<w:tblCellMar><w:top w:w="{twips(2.6 * z * squeeze)}" w:type="dxa"/><w:left w:w="{twips(side * z)}" w:type="dxa"/>'
            f'<w:bottom w:w="{twips(2.6 * z * squeeze)}" w:type="dxa"/><w:right w:w="{twips(side * z)}" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" '
            f'w:noVBand="1"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid></w:tbl>'
        )
        body_index = 0
        for r, ((row, head), cells) in enumerate(zip(rows, layout)):
            row_cls = classes(row)
            tr = OxmlElement("w:tr")
            tall = max((self.measure(css(cell).get("height")) for cell in row if is_tag(cell)), default=0) if self.styled else 0
            props = "<w:cantSplit/>" + (f'<w:trHeight w:val="{twips(tall)}" w:hRule="atLeast"/>' if tall else "") + ("<w:tblHeader/>" if head else "")
            tr.append(node(f"<w:trPr>{props}</w:trPr>"))
            starts = {c: (cell, rowspan, colspan) for c, cell, rowspan, colspan in cells}
            c = 0
            if not head:
                body_index += 1
            while c < columns:
                if c in starts:
                    cell, rowspan, colspan = starts[c]
                    tc = self.table_cell(
                        cell,
                        widths[c : c + colspan],
                        head,
                        rowspan,
                        colspan,
                        r,
                        head_rows,
                        row_cls,
                        style,
                        body_index,
                        size,
                        False,
                    )
                    tr.append(tc)
                    c += colspan
                    continue
                origin = occupied.get((r, c))
                if origin is None:
                    tr.append(self.empty_cell(widths[c], None))
                    c += 1
                    continue
                source_cells = {cc: (cell, rs, cs) for cc, cell, rs, cs in layout[origin[0]]}
                cell, rowspan, colspan = source_cells[origin[1]]
                tc = self.table_cell(
                    cell,
                    widths[c : c + colspan],
                    head,
                    rowspan,
                    colspan,
                    r,
                    head_rows,
                    row_cls,
                    style,
                    body_index,
                    size,
                    True,
                )
                tr.append(tc)
                c += colspan
            table.append(tr)
        self.put_block(table)
        self.pending_space = self.measure(look.get("margin-bottom", "4pt")) if self.styled else self.pending_space or 10 * z
        self.last_kind = "table"

    def empty_cell(self, width, merge):
        merge_xml = f'<w:vMerge w:val="{merge}"/>' if merge == "restart" else "<w:vMerge/>" if merge else ""
        return node(f'<w:tc><w:tcPr><w:tcW w:w="{twips(width)}" w:type="dxa"/>{merge_xml}</w:tcPr><w:p/></w:tc>')

    def table_cell(
        self, cell, widths, head, rowspan, colspan, r, head_rows, row_cls, style, body_index, size, continued
    ):
        z = self.z
        cls = classes(cell)
        th = local(cell) == "th"
        props = [f'<w:tcW w:w="{twips(sum(widths))}" w:type="dxa"/>']
        if colspan > 1:
            props.append(f'<w:gridSpan w:val="{colspan}"/>')
        if rowspan > 1 or continued:
            props.append('<w:vMerge w:val="restart"/>' if not continued else "<w:vMerge/>")
        borders = []
        if head and r + rowspan == head_rows and style != "grid":
            colour_ = HAIR if style == "minimal" else RULE
            borders.append(
                f'<w:bottom w:val="single" w:sz="{6 if style != "minimal" else 5}" w:space="0" w:color="{colour_}"/>'
            )
        if head and style == "grid":
            borders.append(f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{RULE}"/>')
        if "first" in row_cls and r > head_rows and not head:
            borders.append(f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{HAIR}"/>')
        if "total" in row_cls:
            borders.append(f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{RULE}"/>')
        if "k" in cls:
            borders.append(f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{HAIR}"/>')
        if self.styled:
            own = {side: self.stroke(css(cell), side) or side in ("top", "bottom") and self.stroke(css(cell.getparent()), side) for side in ("top", "left", "bottom", "right")}
            borders = [line for line in borders if not own.get(re.match(r"<w:(\w+)", line).group(1))]
            borders += [f'<w:{side} w:val="{line[2]}" w:sz="{eighths(line[0])}" w:space="0" w:color="{line[1]}"/>' for side, line in own.items() if line]
            borders.sort(key=lambda line: ("top", "left", "bottom", "right").index(re.match(r"<w:(\w+)", line).group(1)))
        if borders:
            props.append(f"<w:tcBorders>{''.join(borders)}</w:tcBorders>")
        fill = None
        if head and style == "grid":
            fill = SOFT
        if not head and style == "striped" and body_index % 2 == 0:
            fill = SOFT
        paint = getattr(self, "table_paint", {})
        if head and paint.get("head"):
            fill = paint["head"]
        if not head and paint.get("band") and body_index % 2 == 0:
            fill = paint["band"]
        own = re.search(r"background:\s*#([0-9a-fA-F]{6})", cell.get("style") or "")
        if own:
            fill = own.group(1)
        if fill:
            props.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>')
        if th:
            pad = twips(5 * z)
            props.append(f'<w:tcMar><w:top w:w="{pad}" w:type="dxa"/><w:bottom w:w="{pad}" w:type="dxa"/></w:tcMar>')
        valign = "center" if {"vm", "k"} & cls or self.styled and css(cell).get("vertical-align") == "middle" else "bottom" if th else "top"
        props.append(f'<w:vAlign w:val="{valign}"/>')
        tc = node(f"<w:tc><w:tcPr>{''.join(props)}</w:tcPr></w:tc>")
        jc = "center" if ({"c", "sp", "k", "cm"} & cls) else "right" if "r" in cls else "left"
        cell_size = size - 0.5 * z if th else size
        fmt = {"size": cell_size}
        if th or "total" in row_cls:
            fmt["bold"] = True
        if self.styled:
            own = css(cell)
            fmt.update(self.span_fmt(own, cell_size))
            jc = {"center": "center", "right": "right", "end": "right", "left": "left", "start": "left"}.get(own.get("text-align"), jc)
        if fill and fill != SOFT:
            red, green, blue = (int(fill[k:k + 2], 16) for k in (0, 2, 4))
            if 0.299 * red + 0.587 * green + 0.114 * blue < 150:
                fmt["color"] = "FFFFFF"
        with self.into(tc), self.panel(None, fmt, None):
            if continued:
                self.para(after=0, line=cell_size * 1.3, jc=jc)
            else:
                blocks = self.has_blocks(cell)
                if blocks:
                    with self.panel(None, None, {"after": 0, "line": cell_size * 1.3, "jc": jc, "first": None}):
                        self.children(cell)
                if not blocks or not [c for c in tc if c.tag in (qn("w:p"), qn("w:tbl"))]:
                    self.inline_para(cell, after=0, line=cell_size * 1.3, jc=jc)
        return tc

    def listing(self, el, ident=None):
        for child in el:
            cls = classes(child) if is_tag(child) else {"mk"}
            if "mk" in cls:
                continue
            if "cap" in cls:
                self.caption(child, keep_next=True, before=6 * self.z, after=6 * self.z, ident=ident)
            elif local(child) == "figure":
                self.code_card(child)
            elif {"ep", "sql-in", "sql-out"} & cls:
                self.listing(child)
            elif "ep-head" in cls:
                self.endpoint_head(child)
            elif "cnotes" in cls:
                self.code_notes(child)
            elif "sql-count" in cls:
                self.pending_space = 4 * self.z
                with self.panel(None, {"size": self.cap - 1, "color": MUTE}):
                    self.inline_para(child, jc="center", after=12 * self.z)
            elif {"ep-sec", "sql-name"} & cls:
                look = {"bold": True, **({"font": self.cfont, "size": self.code} if "sql-name" in cls else {})}
                with self.panel(None, look):
                    self.inline_para(child, jc="left", keep_next=True, before=8 * self.z, after=3 * self.z)
            else:
                self.block(child)

    def endpoint_head(self, el):
        method, path = (el.find(f".//*[@class='{name}']") for name in ("ep-method", "ep-path"))
        paragraph = self.para(jc="left", keep_next=True, after=4 * self.z)
        self.inline(method, paragraph, self.fmt(bold=True, color=self.accent))
        paragraph.append(make_run("\u2002", {}))
        self.inline(path, paragraph, self.fmt(font=self.cfont, size=self.fs * 0.9, pre=True))

    def code_notes(self, el):
        size = self.cap
        self.pending_space = 5 * self.z
        for item in el:
            mark, words = item.find("span[@class='cmk']"), item[-1]
            paragraph = self.para(jc="left", left=size * 2.2, hanging=size * 2.2, tabs=[("left", size * 2.2, "none")], after=3 * self.z)
            paragraph.append(self.code_mark(mark, size))
            paragraph.append(make_run("\t", {}))
            self.last_space = True
            self.inline(words, paragraph, self.fmt(size=size))
            self.finish(paragraph)
        self.pending_space = 12 * self.z

    def code_mark(self, el, size):
        return make_run(f"\u00a0{''.join(el.itertext())}\u00a0", {"font": self.font, "size": size * 0.82, "bold": True, "color": "FFFFFF", "shade": self.accent})

    def code_card(self, el):
        z = self.z
        size = self.code
        bar = el.find("figcaption")
        pre = el.find(".//pre")
        pairs = pre.xpath("./div[contains(@class, 'crow')]") if pre is not None else []
        border = "D9D9D3"
        widths = [self.text_w / 2] * 2 if pairs else [self.text_w]
        grid = "".join(f'<w:gridCol w:w="{twips(width)}"/>' for width in widths)
        across = '<w:gridSpan w:val="2"/>' if pairs else ""
        edge = 0 if pairs else twips(4)
        table = node(
            f'<w:tbl><w:tblPr><w:tblW w:w="{twips(self.text_w)}" w:type="dxa"/><w:jc w:val="center"/>'
            "<w:tblBorders>"
            + "".join(
                f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="{border}"/>'
                for side in ("top", "left", "bottom", "right", *(["insideV"] if pairs else []))
            )
            + '</w:tblBorders><w:tblLayout w:type="fixed"/>'
            f'<w:tblCellMar><w:top w:w="{edge}" w:type="dxa"/><w:left w:w="{twips(6)}" w:type="dxa"/>'
            f'<w:bottom w:w="{edge}" w:type="dxa"/><w:right w:w="{twips(8)}" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" '
            f'w:noVBand="1"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid></w:tbl>'
        )
        if bar is not None:
            name = bar.find(".//span[@class='fname']")
            lang = bar.find(".//span[@class='lang']")
            changed = bar.find(".//span[@class='dstat']")
            tr = node(
                f'<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr><w:tc><w:tcPr><w:tcW w:w="{twips(self.text_w)}" w:type="dxa"/>'
                f'{across}'
                f'<w:tcBorders><w:bottom w:val="single" w:sz="4" w:space="0" w:color="{border}"/></w:tcBorders>'
                '<w:shd w:val="clear" w:color="auto" w:fill="EFEFE9"/></w:tcPr></w:tc></w:tr>'
            )
            with self.into(tr.find(qn("w:tc"))):
                paragraph = self.para(
                    before=4 if pairs else None,
                    after=4 if pairs else 0,
                    single=True,
                    line=None,
                    jc="left",
                    keep_next=True,
                    tabs=[("right", self.text_w - 16, "none")],
                )
                paragraph.append(
                    make_run(
                        "".join(name.itertext()) if name is not None else "",
                        {"font": self.cfont, "size": size, "bold": True, "color": "303446"},
                    )
                )
                for part, tint in zip(changed if changed is not None else [], ("1F6F32", "A3261C")):
                    paragraph.append(make_run(f"\u2002{part.text}", {"font": self.cfont, "size": size, "bold": True, "color": tint}))
                if lang is not None:
                    paragraph.append(
                        make_run("\t" + "".join(lang.itertext()), {"size": size * 0.95, "color": "8C8FA1"})
                    )
            table.append(tr)
        if pairs:
            self.code_pairs(table, pairs, widths[0])
        else:
            self.code_body(table, el, pre)
        self.put_block(table)
        self.pending_space = 12 * z
        self.last_kind = "code"

    def code_pairs(self, table, pairs, width):
        count = max(len(cell.findall("span[@class='ln']")) for pair in pairs for cell in pair)
        for pair in pairs:
            tr = node("<w:tr><w:trPr><w:cantSplit/></w:trPr></w:tr>")
            for cell in pair:
                fill = next((CODE_FILLS[c] for c in classes(cell) if c in CODE_FILLS), "F8F8F5")
                tc = node(
                    f'<w:tc><w:tcPr><w:tcW w:w="{twips(width)}" w:type="dxa"/>'
                    f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/></w:tcPr></w:tc>'
                )
                with self.into(tc):
                    if "chead" in classes(pair):
                        paragraph = self.para(before=3, after=3, single=True, jc="left", keep_next=True)
                        self.inline(cell, paragraph, self.fmt(italic=True, color=MUTE, size=self.code * 1.05))
                    else:
                        self.code_line(cell, count, False, {"color": "4C4F69"})
                tr.append(tc)
            table.append(tr)

    def code_body(self, table, el, pre):
        lines = (
            pre.xpath(".//div[contains(concat(' ', normalize-space(@class), ' '), ' cl ')]") if pre is not None else []
        )
        keep = "<w:trPr><w:cantSplit/></w:trPr>" if len(lines) <= 12 else ""
        tr = node(
            f'<w:tr>{keep}<w:tc><w:tcPr><w:tcW w:w="{twips(self.text_w)}" w:type="dxa"/>'
            '<w:shd w:val="clear" w:color="auto" w:fill="F8F8F5"/></w:tcPr></w:tc></w:tr>'
        )
        tc = tr.find(qn("w:tc"))
        count = max([len([s for s in line if is_tag(s) and "ln" in classes(s)]) for line in lines], default=0)
        signs = any("dm" in classes(s) for line in lines for s in line if is_tag(s))
        with self.into(tc):
            for line in lines:
                self.code_line(line, count, signs, {"color": "303446" if "term" in classes(el) else "4C4F69"})
            if not lines and pre is not None:
                for text in "".join(pre.itertext()).split("\n"):
                    paragraph = self.para(after=0, line=self.code * 1.45, jc="left")
                    paragraph.append(make_run(text, {"font": self.cfont, "size": self.code, "pre": True}))
            if not [c for c in tc if c.tag == qn("w:p")]:
                self.para(after=0)
        table.append(tr)

    def code_line(self, line, count, signs, fmt):
        size = self.code
        cls = classes(line)
        look = {"font": self.cfont, "size": size}
        fill = next((CODE_FILLS[c] for c in cls if c in CODE_FILLS), None)
        tint = next((CODE_TINTS[c] for c in cls if c in CODE_TINTS), None)
        parts = {name: [s for s in line if is_tag(s) and name in classes(s)] for name in ("ln", "dm", "lc")}
        stops, edge = [], 0
        for index in range(count):
            edge += size * (2.6 if index else 3.2)
            stops.append(("right", edge - size * 0.9, "none"))
        if signs:
            edge += size
            stops.append(("center", edge - size, "none"))
        paragraph = self.para(
            after=0,
            line=size * 1.45,
            jc="left",
            left=edge,
            hanging=edge or None,
            tabs=[*stops, ("left", edge, "none")] if stops else None,
            fill=fill,
        )
        if "d-hunk" in cls:
            paragraph.append(make_run("".join(line.itertext()), {**look, "italic": True, "color": MUTE}))
            return
        for index in range(count):
            number = parts["ln"][index] if index < len(parts["ln"]) else None
            prompt = number is not None and "prompt" in classes(number)
            shown = "".join(number.itertext()) if number is not None else ""
            ending = "" if index < count - 1 or signs else "\t"
            paragraph.append(make_run(f"\t{shown}{ending}", {**look, "color": "40A02B" if prompt else tint or "A0A3B1", "bold": prompt or None}))
        if signs:
            paragraph.append(make_run(f"\t{''.join(parts['dm'][0].itertext()) if parts['dm'] else ''}\t", {**look, "color": tint, "bold": True}))
        for body in parts["lc"]:
            self.code_runs(body, paragraph, {**look, **fmt, "pre": True})

    def code_runs(self, el, paragraph, fmt):
        if el.text:
            paragraph.append(make_run(el.text.replace("\u200b", "").replace(DOLLAR, "$"), fmt))
        for child in el:
            if is_tag(child) and "cmk" in classes(child):
                paragraph.append(make_run("  ", fmt))
                paragraph.append(self.code_mark(child, self.code))
            elif is_tag(child):
                tint = next((CODE_COLORS[c] for c in classes(child) if c in CODE_COLORS), None)
                inner = {**fmt}
                if tint:
                    inner["color"] = tint[0]
                    if tint[1]:
                        inner["italic"] = True
                self.code_runs(child, paragraph, inner)
            if child.tail:
                paragraph.append(make_run(child.tail.replace(DOLLAR, "$"), fmt))

    def code_lines(self, el):
        for text in "".join(el.itertext()).replace(DOLLAR, "$").split("\n"):
            paragraph = self.para(after=0, line=self.code * 1.45, jc="left", fill="F8F8F5")
            paragraph.append(make_run(text, {"font": self.cfont, "size": self.code}))
        self.pending_space = 12 * self.z

    def columns(self, el, look):
        count = 2
        match = re.search(r"\d+", look.get("column-count", "2"))
        if match:
            count = max(1, int(match.group(0)))
        gap = points(look.get("column-gap", "8mm"), self.fs) or 22
        rule = "solid" in look.get("column-rule", "")
        if self.target is not None:
            self.children(el)
            return
        self.section_break(cols=(count, gap, rule), continuous=True)
        self.children(el)
        self.section_break(cols=(1, 36, False), continuous=True)

    def landscape(self, el):
        if self.target is not None:
            self.children(el)
            return
        if self.emitted:
            self.section_break(landscape=True)
        else:
            put(
                self.sect,
                node(f'<w:pgSz w:w="{twips(self.page_h)}" w:h="{twips(self.page_w)}" w:orient="landscape"/>'),
                ORDERS["sectPr"],
            )
            self.text_w = self.page_h - 2 * self.margin
        self.children(el)
        self.section_break(landscape=False)

    def cover(self, el):
        cls = classes(el)
        z = self.z
        if "cv-free" in cls:
            if not self.full_page_picture(0):
                image = self.page_image(0)
                if image is not None:
                    self.picture(None, image=image, after=0)
            self.front_cover = True
            self.page_break()
            return
        mm = 72 / 25.4
        rows = [[], [], []]
        fills = [None, None, None]
        scale = self.cover_scale(el)
        if "cover-ib" in cls:
            align = "center"
            head = self.heading_look()[1]
            ruled = self.cfg.get("heading-style", "rule").strip().lower() == "rule"
            subject = el.find(".//div[@class='ib-subject']")
            category = subject.find(".//span[@class='ib-category']") if subject is not None else None
            if category is not None:
                self.drop(category)
            if self.has_text(subject):
                size = 12.5 * z
                rows[0].append(
                    (
                        subject,
                        {"size": size, "bold": True, "caps": True, "tracking": size * 0.12, "font": self.hfont},
                        {"line": size * 1.5},
                    )
                )
            if self.has_text(category):
                rows[0].append((category, {"size": 11 * z, "color": MUTE}, {"before": 4 * z}))
            title = el.find(".//div[@class='ib-title']")
            if self.has_text(title):
                size = 24 * z * scale
                look = {"size": size, "bold": head.get("bold", False), "font": self.hfont, "color": head.get("color", INK)}
                rows[1].append((title, look, {"line": size * 1.26, "after": 15 * z, **self.balance(title, size, 0.55)}))
            label = el.find(".//div[@class='ib-label']")
            if self.has_text(label):
                size = 9.5 * z
                side = self.text_w * 0.3
                look = {"size": size, "bold": True, "caps": True, "color": MUTE, "tracking": size * 0.16}
                edge = {"borders": {"top": (1, RULE, 17)}} if ruled else {}
                rows[1].append((label, look, {"before": (17 if ruled else 34) * z, **edge, "left": side, "right": side}))
            question = el.find(".//p[@class='ib-question']")
            if self.has_text(question):
                size = 14 * z
                rows[1].append(
                    (
                        question,
                        {"size": size, "italic": True},
                        {"before": 9 * z, "line": size * 1.6, **self.balance(question, size, 0.47)},
                    )
                )
            foot = el.find(".//div[@class='ib-foot']")
            if self.has_text(foot):
                rows[2].append((foot, {"size": 12 * z}, {"line": 12 * z * 1.6}))
        else:
            look = css(el)
            style = next(
                (c[3:] for c in cls if c.startswith("cv-") and c not in ("cv-left", "cv-center", "cv-right")), "modern"
            )
            tone = colour(look.get("--cv-bg"), self.accent) or self.accent
            ink = colour(look.get("--cv-fg"), self.accent) or "FFFFFF"
            align = "center" if style == "formal" or "cv-center" in cls else "right" if "cv-right" in cls else "left"
            if style == "banner":
                fills[0] = fills[1] = tone
            elif style == "image":
                fills = [tone, tone, tone]
            light = {0: ink, 1: ink} if style == "banner" else {0: ink, 1: ink, 2: ink} if style == "image" else {}
            kicker = el.find(".//div[@class='cv-kicker']")
            if self.has_text(kicker):
                colour_ = INK if style == "formal" else MUTE if style == "minimal" else tone
                rows[0].append(
                    (
                        kicker,
                        {
                            "size": 10.5,
                            "bold": True,
                            "caps": True,
                            "tracking": 10.5 * 0.16,
                            "color": light.get(0, colour_),
                            "font": self.hfont,
                        },
                        {"line": 15},
                    )
                )
            title = el.find(".//div[@class='cv-title']")
            size = {"formal": 26, "modern": 34, "minimal": 38, "banner": 34, "image": 38}.get(style, 30) * scale
            middle = {}
            if style == "modern":
                middle = {"borders": {"left": (4, tone, 22)}, "left": 8 * mm + 4}
            if style == "formal":
                middle = {"borders": {"top": (1.3, RULE, 31), "bottom": (1.3, RULE, 31)}}
            if self.has_text(title):
                fmt = {"size": size, "bold": style != "minimal", "font": self.hfont, "color": light.get(1, INK)}
                rows[1].append((title, fmt, {"line": size * 1.18, **middle}))
            subtitle = el.find(".//p[@class='cv-subtitle']")
            if self.has_text(subtitle):
                rows[1].append(
                    (
                        subtitle,
                        {"size": 15, "italic": True, "color": light.get(1, MUTE)},
                        {"before": 12, "line": 15 * 1.45, **middle},
                    )
                )
            items = []
            for item in el.iter("div"):
                if "cv-item" in classes(item):
                    label, value = item.find("b"), item.find("span")
                    if self.has_text(value):
                        items.append((label, value))
            edge = {"modern": (0.8, HAIR), "minimal": (0.8, RULE)}.get(style)
            first = {"borders": {"top": (edge[0], edge[1], 22)}} if edge else {}
            for index in range(0, len(items), 2):
                pair = items[index : index + 2]
                rows[2].append(
                    (
                        "pair",
                        pair,
                        {**(first if index == 0 else {}), "before": 12 if index else 0, "tint": light.get(2)},
                    )
                )
            foot = el.find(".//div[@class='cv-foot']")
            if self.has_text(foot):
                rows[2].append(
                    (
                        foot,
                        {"size": 10.5, "color": light.get(2, MUTE)},
                        {"line": 10.5 * 1.6, "before": 16, **(first if not items else {})},
                    )
                )
            credit = el.find(".//div[@class='cv-credit']")
            if self.has_text(credit):
                rows[2].append((credit, {"size": 8, "color": light.get(2, MUTE)}, {"line": 8 * 1.4, "before": 8}))
        height = self.body_h - 30
        needs = [sum(self.estimate(spec) for spec in row) for row in rows]
        heights = [needs[0], max(needs[1], height - needs[0] - needs[2]), needs[2]]
        lower = "center"
        if "cv-banner" in cls:
            heights[1] = max(needs[1], self.page_h * 0.5 - self.margin - needs[0])
            heights[2] = max(needs[2], height - heights[0] - heights[1])
            lower = "bottom"
        elif {"cv-minimal", "cv-image"} & cls:
            lower = "bottom"
        trs = "".join(
            f'<w:tr><w:trPr><w:trHeight w:val="{twips(max(h, 2))}" w:hRule="atLeast"/></w:trPr><w:tc><w:tcPr>'
            f'<w:tcW w:w="{twips(self.text_w)}" w:type="dxa"/>'
            + (f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else "")
            + f'<w:vAlign w:val="{v}"/></w:tcPr></w:tc></w:tr>'
            for h, v, fill in zip(heights, ("top", lower, "bottom"), fills)
        )
        pad = twips(10) if any(fills) else "0"
        table = node(
            f'<w:tbl><w:tblPr><w:tblW w:w="{twips(self.text_w)}" w:type="dxa"/><w:jc w:val="center"/>'
            '<w:tblBorders/><w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
            f'<w:left w:w="{pad}" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="{pad}" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" '
            f'w:noVBand="1"/></w:tblPr><w:tblGrid><w:gridCol w:w="{twips(self.text_w)}"/></w:tblGrid>{trs}</w:tbl>'
        )
        for tr, specs in zip(table.findall(qn("w:tr")), rows):
            with self.into(tr.find(qn("w:tc"))):
                for item, fmt, options in specs:
                    if isinstance(item, str):
                        self.cover_pair(fmt, options, align)
                        continue
                    paragraph = self.para(**{"jc": align, "after": 0, "line": fmt.get("size", 12) * 1.5, **options})
                    self.inline(item, paragraph, {**fmt})
                    self.finish(paragraph)
                if not specs:
                    self.para(after=0, line=1, rule="exact")
        self.put_block(table)
        self.sect.addprevious(self.spacer())
        self.emitted = True
        self.at_top = False
        self.front_cover = True
        self.page_break()

    def has_text(self, el):
        return el is not None and bool("".join(el.itertext()).strip())

    def cover_scale(self, el):
        try:
            return max(0.5, min(1.0, float(css(el).get("--ts", 1))))
        except ValueError:
            return 1.0

    def estimate(self, spec):
        item, fmt, options = spec
        if isinstance(item, str):
            return 8 * 1.6 + 11.5 * 1.35 + (options.get("before") or 0) + 24 * bool(options.get("borders"))
        size = fmt.get("size", 12)
        width = self.text_w - (options.get("left") or 0) - (options.get("right") or 0)
        text = re.sub(r"\s+", " ", "".join(item.itertext())).strip()
        breaks = len(item.findall(".//br"))
        lines = max(1, -(-len(text) * size * 0.52 // max(width, 1))) + breaks
        line = options.get("line") or size * 1.5
        extra = sum(border[2] + border[0] for border in (options.get("borders") or {}).values())
        return lines * line + (options.get("before") or 0) + (options.get("after") or 0) + extra

    def cover_pair(self, pair, options, align):
        tint = options.get("tint")
        half_w = self.text_w / 2
        if align == "center":
            tabs = [("center", half_w / 2, "none"), ("center", half_w * 1.5, "none")]
        else:
            tabs = [("left", half_w + 12, "none")]
        borders = options.get("borders")
        for row, look in (
            (0, {"size": 8, "bold": True, "caps": True, "tracking": 8 * 0.14, "color": tint or MUTE}),
            (1, {"size": 11.5, "color": tint or INK}),
        ):
            paragraph = self.para(
                jc="left",
                tabs=tabs,
                after=0,
                before=options.get("before") if row == 0 else 2,
                line=look["size"] * (1.6 if row == 0 else 1.35),
                borders=borders if row == 0 else None,
                keep_next=row == 0,
            )
            for index, (label, value) in enumerate(pair):
                if align == "center" or index:
                    paragraph.append(make_run("\t", look))
                    self.last_space = True
                source = label if row == 0 else value
                if source is not None:
                    self.inline(source, paragraph, dict(look))
            self.finish(paragraph)

    def balance(self, el, size, factor):
        text = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        room = self.text_w - 2 * 8 * 72 / 25.4 * self.z
        needed = len(text) * size * factor
        if needed <= room:
            return {"left": 8 * 72 / 25.4 * self.z, "right": 8 * 72 / 25.4 * self.z}
        lines = -(-needed // room)
        width = min(room, needed / lines * 1.1)
        side = (self.text_w - width) / 2
        return {"left": side, "right": side}

    def full_page_picture(self, index):
        if index >= len(self.pdf):
            return False
        page = self.pdf[index]
        pix = page.get_pixmap(dpi=DPI, alpha=False)
        buffer = io.BytesIO(pix.tobytes("png"))
        width, height = int(self.page_w * 12700), int(self.page_h * 12700)
        inline = self.doc.part.new_pic_inline(buffer, Emu(width), Emu(height))
        graphic = inline.find(qn("a:graphic"))
        number = inline.find(qn("wp:docPr")).get("id")
        anchor = parse_xml(
            f'<wp:anchor {nsdecls("wp", "a", "pic")} distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" '
            f'behindDoc="1" locked="1" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
            f'<wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>'
            f'<wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>'
            f'<wp:extent cx="{width}" cy="{height}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
            f'<wp:docPr id="{number}" name="Cover"/><wp:cNvGraphicFramePr/></wp:anchor>'
        )
        anchor.append(graphic)
        run = OxmlElement("w:r")
        drawing = OxmlElement("w:drawing")
        drawing.append(anchor)
        run.append(drawing)
        paragraph = self.para(before=0, after=0, single=True, line=None)
        paragraph.append(run)
        return True

    def page_image(self, index):
        import pymupdf
        from PIL import Image

        if index >= len(self.pdf):
            return None
        page = self.pdf[index]
        rect = pymupdf.Rect(
            self.margin - 2, self.margin - 2, page.rect.width - self.margin + 2, page.rect.height - self.margin + 2
        )
        pix = page.get_pixmap(dpi=DPI, clip=rect, alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

    def contents(self, el):
        z = self.z
        if "flow" not in classes(el):
            self.page_break()
        self.land_switch("land" in classes(el))
        heading = el.find("h1")
        paragraph = self.para(style="TOCHeading")
        self.inline(heading, paragraph, self.fmt(), numbers=False)
        self.finish(paragraph)
        depth = "1-1" if self.cfg.get("contents-depth", "").strip() == "1" else "1-2"
        entries = []
        first = self.first_body_page()
        last = first or 0
        numbered = self.toc_numbered()
        for level, number, shown, suffix, mark in self.toc_entries:
            if level == 2 and depth == "1-1":
                continue
            page = ""
            spans = self.regions.get(mark) if mark is not None else None
            found = spans[0]["page"] if spans else None
            if found is None and first is not None:
                words = shown.replace(DOLLAR, "$").strip()[:40]
                found = next((index for index in range(last, len(self.pdf)) if words and self.pdf[index].search_for(words)), None)
            if found is not None and first is not None:
                page = str(found - first + 1)
                last = found
            entries.append((f"TOC{level}", number if numbered else None, shown, suffix, page))
        self.field_block(f'TOC \\o "{depth}" \\h \\z \\u', entries)
        title = None
        for child in el:
            if not is_tag(child):
                continue
            if "lo-title" in classes(child):
                title = child
            elif local(child) == "nav" and title is not None:
                paragraph = self.para(style="TOCHeading", keep_next=True, before=22 * z)
                self.inline(title, paragraph, self.fmt(), numbers=False)
                self.finish(paragraph)
                kind = "Table" if "Table" in "".join(title.itertext()) else "Figure"
                self.field_block(f'TOC \\h \\z \\c "{kind}"', self.list_rows(child, first))
                title = None

    def list_rows(self, nav, first):
        rows = []
        for link in nav.iter("a"):
            number = link.find("span[@class='n']")
            text = link.find("span[@class='t']")
            label = "".join(number.itertext()).strip() if number is not None else ""
            target = (link.get("href") or "#")[1:]
            body = entry_copy(text) if text is not None else ""
            rows.append(("TableofFigures", label, body, "", self.anchor_page(target, first)))
        return rows

    def list_page(self, el):
        if "flow" not in classes(el):
            self.page_break()
        self.land_switch("land" in classes(el))
        heading = el.find("h1")
        paragraph = self.para(style="TOCHeading")
        if heading is not None:
            self.inline(heading, paragraph, self.fmt(), numbers=False)
        self.finish(paragraph)
        kind = "Table" if "list-of-tables" in classes(el) else "Figure"
        nav = el.find(".//nav")
        self.field_block(f'TOC \\h \\z \\c "{kind}"', self.list_rows(nav, self.first_body_page()) if nav is not None else [])

    def first_body_page(self):
        continuous = self.cfg.get("page-numbering", "body").strip().lower() == "continuous"
        if continuous:
            return 0
        pages = [
            spans[0]["page"]
            for *_, mark in self.toc_entries
            for spans in [self.regions.get(mark) if mark is not None else None]
            if spans
        ]
        return min(pages) if pages else None

    def toc_numbered(self):
        shown = self.cfg.get("contents-numbers", "yes").strip().lower() not in OFF
        return shown and any(number for _, number, *_ in self.toc_entries)

    def anchor_page(self, anchor, first):
        mark = self.anchor_marks.get(anchor)
        spans = self.regions.get(mark) if mark is not None else None
        if first is None or not spans:
            return ""
        return str(spans[0]["page"] - first + 1)

    def field_block(self, instruction, entries):
        entries = entries or [("TOC1", None, "", "", "")]
        for index, (style, label, body, suffix, page) in enumerate(entries):
            paragraph = self.para(style=style, **self.entry_indents.get(style, {}))
            if index == 0:
                paragraph.append(node('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'))
                paragraph.append(
                    node(f'<w:r><w:instrText xml:space="preserve"> {attr(instruction)} </w:instrText></w:r>')
                )
                paragraph.append(node('<w:r><w:fldChar w:fldCharType="separate"/></w:r>'))
            if label or not isinstance(body, str) or body:
                self.entry_runs(paragraph, label, body, suffix, page)
            if index == len(entries) - 1:
                paragraph.append(node('<w:r><w:fldChar w:fldCharType="end"/></w:r>'))

    def entry_runs(self, paragraph, label, body, suffix, page):
        if label is not None:
            paragraph.append(make_run(f"{label}\t", {}))
        self.last_space = True
        if isinstance(body, str):
            self.text(body, paragraph, self.fmt())
        else:
            self.inline(body, paragraph, self.fmt(size=11 * self.z))
        if suffix:
            paragraph.append(make_run(f" {suffix}", {"bold": False, "color": "6B6B66", "size": 0.92 * self.fs}))
        paragraph.append(make_run(f"\t{page}", {"color": INK}))

    def last_block(self):
        last = self.sect.getprevious()
        while last is not None and last.tag in (qn("w:bookmarkStart"), qn("w:bookmarkEnd")):
            last = last.getprevious()
        return last

    def trim_end(self):
        last = self.last_block()
        if last is not None and last.tag == qn("w:tbl"):
            self.sect.addprevious(self.spacer())

    def furniture_runs(self, paragraph, text, values, fmt, part):
        pieces = re.split(r"(\{\w+\})", text)
        for piece in pieces:
            token = piece[1:-1] if re.fullmatch(r"\{\w+\}", piece) else None
            if token in ("page", "n"):
                for run in field_runs("PAGE", "1", fmt):
                    paragraph.append(run)
            elif token == "pages":
                self.total_pages(paragraph, fmt)
            elif token == "section":
                for run in field_runs('STYLEREF "heading 1" \\* MERGEFORMAT', "", fmt):
                    paragraph.append(run)
            elif token in values:
                paragraph.append(make_run(values[token], fmt))
            elif piece:
                paragraph.append(make_run(piece, fmt))

    def total_pages(self, paragraph, fmt):
        self.end_mark()
        shown = max(1, (self.result.get("pages") or 1) - self.front_pages)
        for run in field_runs(f"PAGEREF {END_MARK}", str(shown), fmt):
            paragraph.append(run)

    def end_mark(self):
        if self.ended:
            return
        self.ended = True
        last = self.last_block()
        if last is None or last.tag != qn("w:p"):
            last = self.spacer()
            self.sect.addprevious(last)
        self.bookmark_id += 1
        last.append(node(f'<w:bookmarkStart w:id="{self.bookmark_id}" w:name="{END_MARK}"/>'))
        last.append(node(f'<w:bookmarkEnd w:id="{self.bookmark_id}"/>'))

    def fill_story(self, story, text, kind):
        element = story._element
        for child in list(element):
            element.remove(child)
        number = kind == "number"
        fmt = {"size": 10.5, "color": "454545"} if number else {"size": 9.5, "color": "616161"}
        props = ppr_xml({"style": "Footer" if kind != "header" else "Header", "jc": "center" if number else "left"})
        paragraph = node(f"<w:p><w:pPr>{props}</w:pPr></w:p>")
        element.append(paragraph)
        if not text:
            return
        values = {
            "title": re.sub(r"\s+", " ", self.result.get("title") or ""),
            "author": self.author_text(),
            "date": self.date_text(),
        }
        if number:
            self.furniture_runs(paragraph, text, values, fmt, story.part)
            return
        parts = [part.strip() for part in text.split("|")]
        if len(parts) == 1:
            parts = ["", parts[0], ""]
        elif len(parts) == 2:
            parts = [parts[0], "", parts[1]]
        props = rpr_xml(fmt)
        for index, part in enumerate(parts[:3]):
            if index:
                where = "center" if index == 1 else "right"
                paragraph.append(
                    node(
                        f"<w:r><w:rPr>{props}</w:rPr>"
                        f'<w:ptab w:relativeTo="margin" w:alignment="{where}" w:leader="none"/></w:r>'
                    )
                )
            self.furniture_runs(paragraph, part, values, fmt, story.part)

    def author_text(self):
        return plain(self.cfg.get("author", "")).strip()

    def date_text(self):
        from datetime import date

        value = plain(self.cfg.get("date", "")).strip()
        if value and value.lower() != "today":
            return value
        now = date.today()
        return f"{now.day} {now.strftime('%B %Y')}"

    def page_furniture(self):
        sections = self.doc.sections
        continuous = self.cfg.get("page-numbering", "body").strip().lower() == "continuous"
        numbered = self.cfg.get("page-numbers", "yes").strip().lower() not in OFF
        from .furniture import first_off, number_start, zones

        pattern = self.page_style()[0]
        header, footer, plain_number = zones(self.cfg, pattern)
        begin = number_start(self.cfg)
        start = min(self.body_index, len(sections) - 1)
        section = sections[start]
        first = self.first_body_page()
        self.front_pages = 0 if continuous or not first else max(0, first - 1)
        if continuous:
            style = FORMATS.get(self.page_style()[1], "decimal")
            if style != "decimal":
                put(sections[0]._sectPr, node(f'<w:pgNumType w:fmt="{style}"/>'), ORDERS["sectPr"])
        footer_text = footer or (pattern if numbered and plain_number else "")
        footer_kind = "footer" if footer else "number"
        if begin != 1 and not self.counted_from:
            for found in sections[start]._sectPr.findall(qn("w:pgNumType")):
                found.set(qn("w:start"), str(begin))
            if not sections[start]._sectPr.findall(qn("w:pgNumType")):
                style = FORMATS.get(self.page_style()[1], "decimal")
                put(sections[start]._sectPr, node(f'<w:pgNumType w:fmt="{style}" w:start="{begin}"/>'), ORDERS["sectPr"])
        if footer_text:
            section.footer.is_linked_to_previous = False
            self.fill_story(section.footer, footer_text, footer_kind)
        if header:
            section.header.is_linked_to_previous = False
            self.fill_story(section.header, header, "header")
        cover = getattr(self, "front_cover", False)
        skip_header = first_off(self.cfg, "header")
        skip_footer = first_off(self.cfg, "footer")
        if continuous and cover and start == 0:
            section.different_first_page_header_footer = True
            section.first_page_footer.is_linked_to_previous = False
            self.fill_story(section.first_page_footer, "", "footer")
            section.first_page_header.is_linked_to_previous = False
            self.fill_story(section.first_page_header, "", "header")
        elif (skip_header and header) or (skip_footer and footer_text):
            section.different_first_page_header_footer = True
            section.first_page_footer.is_linked_to_previous = False
            self.fill_story(
                section.first_page_footer, "" if skip_footer else footer_text, "" if skip_footer else footer_kind
            )
            section.first_page_header.is_linked_to_previous = False
            self.fill_story(section.first_page_header, "" if skip_header else header, "header")
        for later in sections[start + 1 :]:
            if later._sectPr.find(qn("w:titlePg")) is not None:
                later._sectPr.remove(later._sectPr.find(qn("w:titlePg")))
        for index in self.unnumbered:
            section = sections[index]
            section.different_first_page_header_footer = True
            for story in (section.first_page_footer, section.first_page_header):
                story.is_linked_to_previous = False
                self.fill_story(story, "", "footer")
        self.stamp_watermark()

    def stamp_watermark(self):
        text = plain(self.watermark or "").strip()
        if not text:
            return
        import math

        unit = 0.58 * max(len(text), 1)
        size = min(0.62 * math.hypot(self.page_w, self.page_h) / unit, 150)
        width, height = unit * size, size * 0.74
        count = 0
        for index, section in enumerate(self.doc.sections):
            stories = [section.header]
            if section._sectPr.find(qn("w:titlePg")) is not None:
                stories.append(section.first_page_header)
            for story in stories:
                if index and story.is_linked_to_previous:
                    continue
                story.is_linked_to_previous = False
                paragraphs = story._element.findall(qn("w:p"))
                if not paragraphs:
                    story._element.append(node(f'<w:p><w:pPr>{ppr_xml({"style": "Header"})}</w:pPr></w:p>'))
                    paragraphs = story._element.findall(qn("w:p"))
                count += 1
                paragraphs[0].append(node(WATERMARK.format(n=count, width=f"{width:.1f}", height=f"{height:.1f}", text=attr(text))))


def export(essay, output, source=None, comments=True):
    import build
    from .parse import compile_text

    essay = Path(essay).resolve()
    output = Path(output).resolve()
    if source is None:
        source = read_text(essay)
    original = source
    stamp = re.search(r"(?im)^watermark\s*:(.*)$", source.split("\n---", 1)[0] if "\n---" in source else source)
    source = re.sub(r"(?im)^watermark\s*:.*$", "%%", source)
    work = Path(tempfile.mkdtemp(prefix="essay-docx-"))
    try:
        result = build.studio_build(essay, source, work / "render.pdf")
        if result.get("errors"):
            first = result["errors"][0]
            raise ValueError(f"{len(result['errors'])} error(s) in {essay.name}: {first}")
        compiler, _, body, title, _ = compile_text(essay, source, True)
        result["title"] = result.get("title") or title
        writer = Writer(compiler, body, result, work / "render.pdf", work)
        writer.watermark = stamp.group(1).strip() if stamp else ""
        writer.source_text = original
        writer.essay = essay
        writer.skip_comments = not comments
        try:
            writer.build(body)
            output.parent.mkdir(parents=True, exist_ok=True)
            writer.doc.save(str(output))
            missed = list(writer.math_misses)
        finally:
            writer.pdf.close()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"pages": result.get("pages"), "words": result.get("words"), "path": str(output), "math_missed": missed}
