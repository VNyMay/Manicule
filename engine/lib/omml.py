import re
import unicodedata

from lxml import etree

M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
SPACE = "{http://www.w3.org/XML/1998/namespace}space"
APPLY = "\u2061"
NOTHING = "\u200b"
SUMS = set("∑∏∐⋃⋂⋁⋀⨁⨂⨀⨄⨆")
INTEGRALS = set("∫∬∭⨌∮∯∰")
OPENERS = set("([{⟨⌊⌈⟮⎰")
CLOSERS = set(")]}⟩⌋⌉⟯⎱")
RELATIONS = set("=≠<>≤≥≈≡∼≃≅∝∈∉∋⊂⊃⊆⊇→←↔⇒⇐⇔⟹⟸⟺↦⇌:,;≪≫≺≻∣⊢⊨")
PLUSES = set("+-−±∓∪∩∨∧")
PLAIN_BARS = {"∣": "|", "∥": "‖"}
ARROWS = {"→": "⟶", "←": "⟵", "↔": "⟷", "⇒": "⟹", "⇐": "⟸", "⇔": "⟺"}
ACCENTS = {
    "^": "\u0302", "ˆ": "\u0302", "~": "\u0303", "˜": "\u0303", "ˉ": "\u0304", "¯": "\u0304", "˙": "\u0307", "¨": "\u0308",
    "ˇ": "\u030c", "˘": "\u0306", "ˊ": "\u0301", "´": "\u0301", "ˋ": "\u0300", "`": "\u0300", "˚": "\u030a", "⃗": "\u20d7",
    "→": "\u20d7", "←": "\u20d6", "↔": "\u20e1", "⇀": "\u20d1", "↼": "\u20d0", "⃛": "\u20db", "…": "\u20db",
}
LINES = {"‾", "_", "―", "\u0305", "\u0332"}
SCRIPTS = {"double-struck": "double-struck", "script": "script", "fraktur": "fraktur", "sans-serif": "sans-serif", "monospace": "monospace"}
STRIKES = {
    "updiagonalstrike": "strikeBLTR", "downdiagonalstrike": "strikeTLBR", "horizontalstrike": "strikeH", "verticalstrike": "strikeV",
}
SIDES = {"top": "hideTop", "bottom": "hideBot", "left": "hideLeft", "right": "hideRight"}
WRAPPERS = {"mrow", "mstyle", "semantics", "math", "mpadded", "merror", "maction"}
SCRIPTED = {"msub", "msup", "msubsup", "munder", "mover", "munderover"}


def m(tag):
    return f"{{{M}}}{tag}"


def make(tag, *inner, **props):
    made = etree.Element(m(tag))
    if props:
        box = etree.SubElement(made, m(f"{tag}Pr"))
        for key, value in props.items():
            etree.SubElement(box, m(key)).set(m("val"), value)
    for item in inner:
        made.append(item)
    return made


def part(tag, items):
    made = etree.Element(m(tag))
    made.extend(items if len(items) else [run(NOTHING)])
    return made


def run(text, look=None, kind="", variant=""):
    look = look or {}
    made = etree.Element(m("r"))
    rules, props = [], []
    if kind == "text":
        rules.append(("nor", None))
        props += [name for name in ("b", "i") if {"b": "bold", "i": "italic"}[name] in variant]
    else:
        script = next((SCRIPTS[name] for name in SCRIPTS if name in variant), "")
        slanted = "italic" in variant
        weight = "bi" if "bold" in variant and slanted else "b" if "bold" in variant else "p" if variant or kind == "upright" else ""
        if script:
            rules.append(("scr", script))
        if weight:
            rules.append(("sty", weight))
    if rules:
        box = etree.SubElement(made, m("rPr"))
        for name, value in rules:
            rule = etree.SubElement(box, m(name))
            if value:
                rule.set(m("val"), value)
    if props or look.get("color") or kind != "text":
        box = etree.SubElement(made, f"{{{W}}}rPr")
        if kind != "text":
            fonts = etree.SubElement(box, f"{{{W}}}rFonts")
            for side in ("ascii", "hAnsi"):
                fonts.set(f"{{{W}}}{side}", "Cambria Math")
        for name in props:
            etree.SubElement(box, f"{{{W}}}{name}")
        if look.get("color"):
            etree.SubElement(box, f"{{{W}}}color").set(f"{{{W}}}val", look["color"])
    words = etree.SubElement(made, m("t"))
    words.text = unicodedata.normalize("NFC", text)
    if text != text.strip():
        words.set(SPACE, "preserve")
    return made


def name_of(el):
    return el.tag.rpartition("}")[2] if isinstance(el.tag, str) else ""


def shade(value):
    from PIL import ImageColor

    try:
        return "{:02X}{:02X}{:02X}".format(*ImageColor.getrgb((value or "").strip())[:3])
    except ValueError:
        return ""


def zero(el, side):
    return re.fullmatch(r"\s*0*\.?0*\s*(px|em|pt|ex)?\s*", el.get(side) or "x") is not None


def space_text(el):
    found = re.match(r"\s*([\d.]+)\s*(em|ex|mu|pt)?", el.get("width") or "")
    size = float(found.group(1)) if found else 0
    unit = (found.group(2) if found else "") or "em"
    em = size / {"mu": 18, "ex": 2, "pt": 10}.get(unit, 1)
    return "\u2003" * int(em) + ("\u2002" if em - int(em) >= 0.4 else "\u2009" if em - int(em) >= 0.15 else "")


def is_fence(el):
    return name_of(el) == "mo" and el.get("fence") == "true" and not el.get("minsize")


def fenced(el):
    kids = [kid for kid in el if name_of(kid)]
    return name_of(el) == "mrow" and len(kids) > 1 and (is_fence(kids[0]) or is_fence(kids[-1]))


class Item:
    def __init__(self, el, look, base=None, kind=""):
        self.el = el
        self.look = look
        self.base = base
        self.kind = kind or name_of(el)
        self.pre = False
        self.signs = ("", "")

    @property
    def text(self):
        if self.kind in {"mi", "mo", "mn", "mtext"}:
            return "".join(self.el.itertext()).strip("\n")
        return ""


def blank_base(items):
    return all(item.kind == "phantom" for item in items)


def spread(nodes, look):
    return joined(leaves(nodes, look))


def leaves(nodes, look):
    out = []
    for el in nodes:
        name = name_of(el)
        if not name or name in {"annotation", "annotation-xml", "none", "mprescripts"}:
            continue
        kids = [kid for kid in el if name_of(kid)]
        if name == "mspace":
            if el.get("linebreak") == "newline":
                out.append(Item(el, look, kind="newline"))
            elif space_text(el):
                out.append(Item(el, look, kind="space"))
        elif name == "mphantom":
            out.append(Item(el, look, kind="phantom"))
        elif fenced(el):
            out.append(Item(el, look, kind="fenced"))
        elif name in WRAPPERS or (name in {"mi", "mo", "mn", "mtext"} and kids):
            color = shade(el.get("mathcolor")) if el.get("mathcolor") else ""
            inner = leaves(kids[:1] if name == "semantics" else kids, {**look, "color": color} if color else look)
            if name == "mpadded":
                thin = [side for side in ("width", "height", "depth") if zero(el, side)]
                for item in inner:
                    if item.kind == "phantom" and thin:
                        item.look = {**item.look, "thin": [*item.look.get("thin", []), *thin]}
            out.extend(inner)
        else:
            out.append(Item(el, look))
    return out


def is_big(item):
    return item.kind == "mo" and bool(item.el.get("minsize")) and item.text in OPENERS | CLOSERS | set("|∣∥‖")


def grouped(out, closer):
    if is_big(closer) and closer.text not in OPENERS:
        if closer.text in CLOSERS:
            start = opening(out)
            if start is None or not is_big(out[start]):
                return [closer]
            begin, held = out[start].text, out[start + 1 :]
        elif out and out[-1].kind in {"mfrac", "fenced", "pair", *SCRIPTED}:
            start, begin, held = len(out) - 1, "", out[-1:]
        else:
            return [closer]
        del out[start:]
        pair = Item(closer.el, closer.look, held, "pair")
        pair.signs = (begin, PLAIN_BARS.get(closer.text, closer.text))
        return [pair]
    if closer.text in CLOSERS:
        start = opening(out)
        if start is not None:
            held = out[start:]
            del out[start:]
            return [*held, closer]
    return [closer]


def joined(items):
    out, before = [], False
    for item in items:
        if is_big(item) and item.text in CLOSERS:
            out.extend(grouped(out, item))
            continue
        if item.kind in SCRIPTED and item.kind.startswith("ms"):
            kids = [kid for kid in item.el if name_of(kid)]
            item.base = spread(kids[:1], item.look)
            if blank_base(item.base):
                ghost = item.base != []
                if ghost and all(blank_base(spread([kid], {})) for kid in kids[1:]):
                    before = True
                    continue
                item.pre = before or not ghost or not out or out[-1].kind in {"space", "newline"} or out[-1].text in RELATIONS | PLUSES | OPENERS
                before = False
                if not item.pre:
                    item.base = symbol(out, out.pop())
            elif len(item.base) == 1 and (item.base[0].text in CLOSERS or is_big(item.base[0])):
                item.base = grouped(out, item.base[0])
        out.append(item)
    return out


def symbol(out, last):
    if last.kind == "mi" and last.el.get("mathvariant") == "normal" and last.text.islower() and out and out[-1].kind == "mi" and out[-1].el.get("mathvariant") == "normal" and out[-1].text.isupper():
        return [out.pop(), last]
    return grouped(out, last)


def opening(items):
    depth = 0
    for index in range(len(items) - 1, -1, -1):
        depth += bracket(items[index])
        if depth == -1:
            return None
        if depth == 1:
            return index
    return None


def bracket(item):
    if item.kind == "mo":
        return 1 if item.text in OPENERS else -1 if item.text in CLOSERS else 0
    return 0


def core(item):
    if item.kind in SCRIPTED:
        base = item.base if item.base is not None else spread([kid for kid in item.el if name_of(kid)][:1], item.look)
        item.base = base
        return core(base[0]) if len(base) and (len(base) == 1 or base[1].text == APPLY) else None
    return item


def applied(items, at):
    item = items[at]
    if item.kind in SCRIPTED:
        core(item)
        return any(each.text == APPLY for each in item.base) or any(each.kind in SCRIPTED and applied([each], 0) for each in item.base)
    return item.kind in {"mi", "mtext"} and at + 1 < len(items) and items[at + 1].text == APPLY


def nary_sign(item):
    sign = core(item)
    return sign.text if sign is not None and sign.kind == "mo" and sign.text in SUMS | INTEGRALS else ""


def term_end(items, start, sign=""):
    end, depth, last = start, 0, None
    ends = len(items)
    while end < len(items):
        item = items[end]
        depth += bracket(item)
        if depth < 0 or item.kind == "newline" or (item.kind == "space" and "\u2003" in space_text(item.el)):
            ends = end
            break
        if not depth and item.kind == "mo" and end > start:
            if item.text in RELATIONS:
                ends = end
                break
            if item.text in PLUSES and last is None:
                last = end
        end += 1
    if sign in INTEGRALS and sign:
        found = None
        for index in range(start, ends - 1):
            if items[index].text == "d" and items[index + 1].kind in {"mi", "msub", "msup", "mover"}:
                found = index + 2
        if found:
            return found
    return min(ends, last if last is not None else ends)


def argument_end(items, start):
    at = start
    while at < len(items) and items[at].kind == "space":
        at += 1
    if at < len(items) and bracket(items[at]) > 0:
        depth = 0
        while at < len(items):
            depth += bracket(items[at])
            at += 1
            if depth == 0:
                return at
        return at
    if at < len(items) and items[at].kind == "mo" and items[at].text in {"-", "−", "+"}:
        at += 1
    first = at
    while at < len(items):
        item = items[at]
        if item.kind in {"space", "newline", "mtext"} or item.kind == "mo" or nary_sign(item):
            break
        if applied(items, at):
            if at == first:
                return argument_end(items, at + (1 if item.kind in SCRIPTED else 2))
            break
        at += 1
        if item.kind in {"fenced", "pair"}:
            break
    return at if at > first else start


def without_apply(items):
    return [item for item in items if item.text != APPLY]


def row(items):
    out, at = [], 0
    while at < len(items):
        item = items[at]
        if item.text == APPLY:
            at += 1
            continue
        sign = nary_sign(item)
        if sign:
            end = term_end(items, at + 1, sign)
            out.append(nary(item, sign, row(items[at + 1 : end])))
            at = max(end, at + 1)
            continue
        if applied(items, at):
            begin = at + 1 if item.kind in SCRIPTED else at + 2
            wide = item.kind in {"munder", "mover", "munderover"}
            end = term_end(items, begin) if wide else argument_end(items, begin)
            name = [scripts(item)] if item.kind in SCRIPTED else row([item])
            inside = row(items[begin:end])
            out.extend([make("func", part("fName", name), part("e", inside))] if inside else name)
            at = max(end, begin)
            continue
        if item.kind in SCRIPTED and item.pre:
            low, high = sides(item)
            end = at + 2
            while end < len(items) and items[end].kind == "mi" and items[end].el.get("mathvariant") == "normal" and items[end].text.islower() and items[end - 1].text.isalpha():
                end += 1
            found = row(items[at + 1 : end])
            if found:
                out.append(make("sPre", part("sub", low), part("sup", high), part("e", found)))
                at = end
                continue
        out.extend(atom(item))
        at += 1
    return merged(out)


def merged(items):
    out = []
    for item in items:
        last = out[-1] if out else None
        if last is not None and item.tag == last.tag == m("r") and item.find(m("t")) is not None and last.find(m("t")) is not None and look_of(item) == look_of(last):
            words = last.find(m("t"))
            words.text += item.find(m("t")).text
            if words.text != words.text.strip():
                words.set(SPACE, "preserve")
            continue
        out.append(item)
    return out


def look_of(item):
    return [etree.tostring(child) for child in item if child.tag != m("t")]


def sides(item):
    kids = [kid for kid in item.el if name_of(kid)]
    if item.kind in {"msubsup", "munderover"}:
        return [row(spread([kid], item.look)) for kid in kids[1:3]]
    found = row(spread(kids[1:2], item.look))
    return (found, []) if item.kind in {"msub", "munder"} else ([], found)


def nary(item, sign, inside):
    low, high = sides(item) if item.kind in SCRIPTED else ([], [])
    place = "undOvr" if item.kind.startswith("mu") or item.kind == "mover" else "subSup"
    hide = {name: "1" for name, items in (("subHide", low), ("supHide", high)) if not items}
    made = make("nary", chr=sign, limLoc=place, grow="1", **hide)
    for tag, items in (("sub", low), ("sup", high)):
        box = etree.SubElement(made, m(tag))
        box.extend(items)
    made.append(part("e", inside))
    return made


def scripts(item):
    core(item)
    base = row(without_apply(item.base))
    low, high = sides(item)
    if item.kind in {"munder", "mover", "munderover"}:
        made = base
        if low:
            made = [make("limLow", part("e", made), part("lim", low))]
        if high:
            made = [make("limUpp", part("e", made), part("lim", high))]
        return made[0]
    if low and high:
        return make("sSubSup", part("e", base), part("sub", low), part("sup", high))
    return make("sSub", part("e", base), part("sub", low)) if low else make("sSup", part("e", base), part("sup", high))


def arrow(item):
    base = core(item)
    if base is None or base.kind != "mo" or not base.el.get("minsize") or base.el.get("fence") == "true":
        return None
    low, high = sides(item)
    if not low and not high:
        return [run(ARROWS.get(base.text, base.text), item.look)]
    if high:
        made = make("groupChr", part("e", high), chr=base.text, vertJc="bot")
    else:
        made = make("groupChr", part("e", low), chr=base.text, pos="top")
    made = make("box", part("e", [made]), opEmu="1")
    return [make("limLow", part("e", [made]), part("lim", low))] if low and high else [made]


def over(item):
    kids = [kid for kid in item.el if name_of(kid)]
    mark = kids[1] if len(kids) == 2 else None
    if mark is None or name_of(mark) != "mo" or not (item.el.get("accent") == "true" or item.el.get("accentunder") == "true" or mark.get("stretchy") == "true"):
        return None
    above, sign = item.kind == "mover", "".join(mark.itertext()).strip()
    inside = part("e", row(spread(kids[:1], item.look)))
    if sign in LINES:
        return [make("bar", inside, pos="top" if above else "bot")]
    if above and sign in ACCENTS:
        return [make("acc", inside, chr=ACCENTS[sign])]
    return [make("groupChr", inside, chr=sign, pos="top", vertJc="bot") if above else make("groupChr", inside, chr=sign, pos="bot", vertJc="top")]


def fence(item):
    kids = [kid for kid in item.el if name_of(kid)]
    begin = "".join(kids[0].itertext()).strip() if is_fence(kids[0]) else ""
    end = "".join(kids[-1].itertext()).strip() if is_fence(kids[-1]) else ""
    inner = kids[1 if is_fence(kids[0]) else 0 : -1 if is_fence(kids[-1]) else None]
    begin, end = (PLAIN_BARS.get(sign, sign) for sign in (begin, end))
    middles = [kid for kid in inner if is_fence(kid)]
    signs = {"".join(kid.itertext()).strip() for kid in middles}
    groups = [[]]
    for kid in inner:
        if len(signs) == 1 and any(kid is middle for middle in middles):
            groups.append([])
        else:
            groups[-1].append(kid)
    separator = PLAIN_BARS.get(next(iter(signs)), next(iter(signs))) if len(signs) == 1 else ""
    if len(inner) == 1 and name_of(inner[0]) == "mtable":
        parts = [[grid(cut, item.look)] for cut in cuts(inner[0])]
        separator = "|" if len(parts) > 1 else ""
    else:
        parts = [row(spread(group, item.look)) for group in groups]
    return make("d", *(part("e", items) for items in parts), begChr=begin, sepChr=separator, endChr=end)


def rows_of(table):
    return [[cell for cell in line if name_of(cell) == "mtd" and cell.get("class") != "mtr-glue"] for line in table if name_of(line) in {"mtr", "mlabeledtr"}]


def is_number(cell):
    return cell.get("class") == "mml-eqn-num"


def cuts(table):
    lines = (table.get("columnlines") or "").split()
    rows = rows_of(table)
    width = max((len(line) for line in rows), default=0)
    lines += [lines[-1]] * max(0, width - 1 - len(lines)) if lines else []
    stops = [index + 1 for index, line in enumerate(lines[: max(0, width - 1)]) if line != "none"]
    aligned = (table.get("columnalign") or "center").split()
    aligned += [aligned[-1]] * max(0, width - len(aligned))
    spans = list(zip([0, *stops], [*stops, width]))
    return [([line[start:stop] for line in rows], aligned[start:stop]) for start, stop in spans]


def cell_items(cell, look):
    return row(spread([kid for kid in cell if name_of(kid)], look))


def grid(cut, look):
    rows, aligned = cut
    made = etree.Element(m("m"))
    props = etree.SubElement(made, m("mPr"))
    etree.SubElement(props, m("baseJc")).set(m("val"), "center")
    etree.SubElement(props, m("plcHide")).set(m("val"), "1")
    columns = etree.SubElement(props, m("mcs"))
    groups = []
    for side in aligned:
        if groups and groups[-1][0] == side:
            groups[-1][1] += 1
        else:
            groups.append([side, 1])
    for side, count in groups or [["center", 1]]:
        columns.append(make("mc", count=str(count), mcJc=side if side in {"left", "right"} else "center"))
    for line in rows:
        shown = etree.SubElement(made, m("mr"))
        for index in range(len(aligned)):
            cell = etree.SubElement(shown, m("e"))
            if index < len(line):
                cell.extend(cell_items(line[index], look))
    return made


def stacked(table):
    cells = [cell for line in rows_of(table) for cell in line if not is_number(cell)]
    shown = [next((kid for kid in cell if name_of(kid)), None) for cell in cells]
    if not cells or any(kid is None or name_of(kid) != "mstyle" or kid.get("displaystyle") != "true" for kid in shown):
        return ""
    aligned = (table.get("columnalign") or "").split()
    return "aligned" if aligned[:2] == ["right", "left"] else "gathered"


def equations(rows, look, aligned):
    numbers = [["".join(cell.itertext()) for cell in line if is_number(cell)] for line in rows]
    made = make("eqArr", baseJc="center", **({"maxDist": "1"} if any(map(any, numbers)) else {}), rSpRule="3", rSp="4")
    for line, labels in zip(rows, numbers):
        box = etree.SubElement(made, m("e"))
        for index, cell in enumerate(cell for cell in line if not is_number(cell)):
            found = cell_items(cell, look)
            if index and aligned:
                box.append(run("&"))
                if index % 2 == 0 and found and not (found[0].findtext(m("t")) or "").startswith("\u2003"):
                    box.append(run("\u2003", look, "text"))
            box.extend(found)
        box.extend(run(f"#{label}") for label in labels if label)
    return made


def table(item):
    rows = rows_of(item.el)
    if item.el.get("width") == "100%" and len(rows) == 1:
        filled = [cell_items(cell, item.look) for cell in rows[0]]
        filled = [cell for cell in filled if cell]
        if len(filled) == 2:
            label = "".join(words.text or "" for cell in filled[1] for words in cell.iter(m("t")))
            line = part("e", [*filled[0], run(f"#{label}")])
            return [make("eqArr", line, maxDist="1")]
    kind = stacked(item.el)
    if kind:
        return [equations(rows, item.look, kind == "aligned")]
    if len(rows) > 1 and all(len(line) == 1 for line in rows) and item.el.get("columnalign", "center") == "center" and "0.1em" in (item.el.get("rowspacing") or ""):
        return [equations(rows, item.look, False)]
    parts = [[grid(cut, item.look)] for cut in cuts(item.el)]
    if len(parts) == 1:
        return parts[0]
    return [make("d", *(part("e", items) for items in parts), begChr="", sepChr="|", endChr="")]


def enclosed(item):
    marks = (item.el.get("notation") or "box").split()
    inside = part("e", row(spread(list(item.el), item.look)))
    if "box" in marks or "roundedbox" in marks:
        return [make("borderBox", inside)]
    props = {} if any(side in marks for side in SIDES) else dict.fromkeys(SIDES.values(), "1")
    props.update({SIDES[side]: "1" for side in SIDES if side not in marks})
    props.update({STRIKES[mark]: "1" for mark in marks if mark in STRIKES})
    order = ("hideTop", "hideBot", "hideLeft", "hideRight", "strikeH", "strikeV", "strikeBLTR", "strikeTLBR")
    return [make("borderBox", inside, **{name: props[name] for name in order if name in props})]


def phantom(item):
    thin = item.look.get("thin") or []
    inside = row(spread(list(item.el), {key: value for key, value in item.look.items() if key != "thin"}))
    bare = all(each.kind in {"mi", "mn", "mo"} for each in spread(list(item.el), {}))
    if not inside or (thin and "width" in thin and ("height" in thin or bare)):
        return []
    names = {"width": "zeroWid", "height": "zeroAsc", "depth": "zeroDesc"}
    return [make("phant", part("e", inside), show="0", **{names[side]: "1" for side in ("width", "height", "depth") if side in thin})]


def atom(item):
    el, look, kind = item.el, item.look, item.kind
    kids = [kid for kid in el if name_of(kid)]
    if kind == "space":
        return [run(space_text(el), look, "text")]
    if kind == "newline":
        made = etree.Element(m("r"))
        etree.SubElement(made, f"{{{W}}}br")
        return [made]
    if kind == "phantom":
        return phantom(item)
    if kind == "fenced":
        return [fence(item)]
    if kind == "pair":
        return [make("d", part("e", row(item.base)), begChr=item.signs[0], sepChr="", endChr=item.signs[1])]
    if kind == "mtext":
        return [run(item.text, look, "text", el.get("mathvariant") or "")] if item.text else []
    if kind in {"mi", "mn", "mo"}:
        text, variant = item.text.strip(), el.get("mathvariant") or ""
        text = PLAIN_BARS.get(text, text) if kind == "mi" or el.get("stretchy") == "false" else text
        if not text:
            return []
        if kind == "mo" or variant == "normal":
            return [run(text, look, "upright" if re.search(r"[^\W\d_]", text) else "")]
        return [run(text, look, "upright" if kind == "mi" and len(text) > 1 else "", "" if variant == "italic" else variant)]
    if kind == "mfrac":
        parts = [part("num", row(spread(kids[:1], look))), part("den", row(spread(kids[1:2], look)))]
        flat = re.match(r"\s*0*\.?0*\s*(px|em|pt|ex)?\s*$", el.get("linethickness") or "x")
        return [make("f", *parts, type="noBar" if flat else "skw" if el.get("bevelled") == "true" else "bar")]
    if kind == "msqrt":
        return [make("rad", etree.Element(m("deg")), part("e", row(spread(kids, look))), degHide="1")]
    if kind == "mroot":
        return [make("rad", part("deg", row(spread(kids[1:2], look))), part("e", row(spread(kids[:1], look))))]
    if kind == "menclose":
        return enclosed(item)
    if kind == "mtable":
        return table(item)
    if kind in SCRIPTED:
        special = (over(item) or arrow(item)) if kind.startswith("mu") or kind == "mover" else None
        return special if special is not None else [scripts(item)]
    return row(spread(kids, look)) if kids else [run(el.text, look)] if (el.text or "").strip() else []


def convert(tree):
    made = etree.Element(m("oMath"), nsmap={"m": M, "w": W})
    made.extend(row(spread([tree], {})))
    return made
