import io
import re
import unicodedata

DELIM = b"()<>[]{}/%"
SPACE = b" \t\r\n\f\x00"
TEXT_OPS = {b"Tj", b"TJ", b"'", b'"'}
HEXSTR = re.compile(rb"<([0-9A-Fa-f\s]*)>")
MARK = b"%MnRtl"


def tokens(data):
    i, n = 0, len(data)
    while i < n:
        c = data[i : i + 1]
        if c in (b" ", b"\t", b"\r", b"\n", b"\f", b"\x00"):
            i += 1
        elif c == b"%":
            while i < n and data[i : i + 1] not in (b"\r", b"\n"):
                i += 1
        elif c == b"(":
            start, depth = i, 0
            while i < n:
                ch = data[i : i + 1]
                if ch == b"\\":
                    i += 2
                    continue
                if ch == b"(":
                    depth += 1
                elif ch == b")":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
            yield "str", data[start:i], start, i
        elif data[i : i + 2] == b"<<":
            yield "open", b"<<", i, i + 2
            i += 2
        elif data[i : i + 2] == b">>":
            yield "close", b">>", i, i + 2
            i += 2
        elif c == b"<":
            end = data.index(b">", i)
            yield "hex", data[i : end + 1], i, end + 1
            i = end + 1
        elif c in (b"[", b"]", b"{", b"}"):
            yield c.decode(), c, i, i + 1
            i += 1
        elif c == b"/":
            j = i + 1
            while j < n and data[j : j + 1] not in SPACE and data[j] not in DELIM:
                j += 1
            yield "name", data[i:j], i, j
            i = j
        else:
            j = i
            while j < n and data[j : j + 1] not in SPACE and data[j] not in DELIM:
                j += 1
            if j == i:
                j = i + 1
            word = data[i:j]
            kind = "num" if re.fullmatch(rb"[+-]?(\d+\.?\d*|\.\d+)", word) else "op"
            yield kind, word, i, j
            i = j


def instructions(data):
    operands, start, depth = [], None, 0
    stack = []
    for kind, value, a, b in tokens(data):
        if start is None:
            start = a
        if kind in ("[", "open"):
            stack.append((kind, []))
            continue
        if kind in ("]", "close"):
            if not stack:
                raise ValueError("unbalanced")
            opened, items = stack.pop()
            item = ("array", items) if opened == "[" else ("dict", items)
            (stack[-1][1] if stack else operands).append(item)
            continue
        if stack:
            stack[-1][1].append((kind, value))
            continue
        if kind == "op":
            if value in (b"BI", b"ID", b"EI"):
                raise ValueError("inline image")
            yield value, operands, start, b
            operands, start = [], None
        else:
            operands.append((kind, value))


def num(item):
    return float(item[1])


def mul(m, n):
    a, b, c, d, e, f = m
    p, q, r, s, t, u = n
    return (a * p + b * r, a * q + b * s, c * p + d * r, c * q + d * s, e * p + f * r + t, e * q + f * s + u)


def inverse(m):
    a, b, c, d, e, f = m
    det = a * d - b * c
    if abs(det) < 1e-12:
        raise ValueError("singular")
    return (d / det, -b / det, -c / det, a / det, (c * f - d * e) / det, (b * e - a * f) / det)


def apply(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def hexbytes(value):
    digits = re.sub(rb"\s", b"", value[1:-1]).decode("ascii")
    return bytes.fromhex(digits + "0" * (len(digits) % 2))


def litbytes(value):
    body, out, i = value[1:-1], bytearray(), 0
    escapes = {b"n": 10, b"r": 13, b"t": 9, b"b": 8, b"f": 12, b"(": 40, b")": 41, b"\\": 92}
    while i < len(body):
        ch = body[i : i + 1]
        if ch == b"\\":
            nxt = body[i + 1 : i + 2]
            if nxt in escapes:
                out.append(escapes[nxt])
                i += 2
            elif nxt.isdigit():
                digits = re.match(rb"[0-7]{1,3}", body[i + 1 :]).group(0)
                out.append(int(digits, 8) & 255)
                i += 1 + len(digits)
            else:
                i += 2
        else:
            out += ch
            i += 1
    return bytes(out)


def string_bytes(item):
    return hexbytes(item[1]) if item[0] == "hex" else litbytes(item[1])


class Font:
    def __init__(self, doc, xref):
        self.xref = xref
        self.ok = False
        self.widths, self.default = {}, 1000
        self.unicode = {}
        self.gids = None
        self.glyphs = None
        self.upm = 1000
        self.forms = {}
        try:
            self.load(doc)
        except Exception:
            self.ok = False

    def load(self, doc):
        kind = doc.xref_get_key(self.xref, "Subtype")[1]
        self.code_size, self.unit, self.type3 = 2, 0.001, kind == "/Type3"
        self.read_unicode(doc)
        if self.type3:
            self.load_type3(doc)
            return
        if kind != "/Type0":
            return
        desc = doc.xref_get_key(self.xref, "DescendantFonts")
        found = re.search(r"(\d+)\s+0\s+R", desc[1])
        if not found:
            return
        child = int(found.group(1))
        self.child = child
        width_kind, width_value = doc.xref_get_key(child, "W")
        if width_kind == "xref":
            width_value = doc.xref_object(int(width_value.split()[0]))
        self.widths = widths_of(width_value or "")
        dw = doc.xref_get_key(child, "DW")
        if dw[0] in ("int", "float"):
            self.default = float(dw[1])
        mapping = doc.xref_get_key(child, "CIDToGIDMap")
        if mapping[0] == "xref":
            raw = doc.xref_stream(int(mapping[1].split()[0]))
            self.gids = [raw[i] * 256 + raw[i + 1] for i in range(0, len(raw) - 1, 2)]
        from fontTools.ttLib import TTFont

        program = doc.extract_font(self.xref)[3]
        if not program:
            return
        font = TTFont(io.BytesIO(program), fontNumber=0, lazy=True)
        self.order = font.getGlyphOrder()
        self.set = font.getGlyphSet()
        self.upm = font["head"].unitsPerEm
        self.ok = True

    def read_unicode(self, doc):
        cmap = doc.xref_get_key(self.xref, "ToUnicode")
        if cmap[0] != "xref":
            return
        from lib import pdffix

        chars, ranges = pdffix.mappings(doc.xref_stream(int(cmap[1].split()[0])))
        for code, text in chars:
            self.unicode[int(code, 16)] = text
        for low, high, first in ranges:
            for offset in range(int(high, 16) - int(low, 16) + 1):
                self.unicode[int(low, 16) + offset] = chr(ord(first) + offset)

    def load_type3(self, doc):
        self.code_size = 1
        matrix = [float(v) for v in re.findall(r"[-\d.]+", doc.xref_get_key(self.xref, "FontMatrix")[1])]
        if len(matrix) != 6:
            return
        self.matrix = tuple(matrix)
        self.unit = abs(matrix[0]) or 0.001
        first = int(float(doc.xref_get_key(self.xref, "FirstChar")[1] or 0))
        widths = doc.xref_get_key(self.xref, "Widths")
        if widths[0] == "xref":
            widths = ("array", doc.xref_object(int(widths[1].split()[0])))
        self.widths = {first + i: float(v) for i, v in enumerate(re.findall(r"[-\d.]+", widths[1]))}
        self.default = 0
        names, code = {}, 0
        encoding = doc.xref_get_key(self.xref, "Encoding")
        if encoding[0] == "xref":
            encoding = ("dict", doc.xref_object(int(encoding[1].split()[0])))
        found = re.search(r"/Differences\s*\[(.*?)\]", encoding[1], re.S)
        for token in re.findall(r"/[^\s/\[\]]+|[-\d.]+", found.group(1) if found else ""):
            if token.startswith("/"):
                names[code] = token[1:]
                code += 1
            else:
                code = int(float(token))
        procs = doc.xref_get_key(self.xref, "CharProcs")
        if procs[0] == "xref":
            procs = ("dict", doc.xref_object(int(procs[1].split()[0])))
        streams = dict(re.findall(r"/([^\s/<>\[\]]+)\s+(\d+)\s+0\s+R", procs[1]))
        self.procs = {code: int(streams[name]) for code, name in names.items() if name in streams}
        box = [float(v) for v in re.findall(r"[-\d.]+", doc.xref_get_key(self.xref, "FontBBox")[1])]
        self.box = box if len(box) == 4 else [0, 0, 1000, 1000]
        resources = doc.xref_get_key(self.xref, "Resources")
        self.resources = f"{resources[1]}" if resources[0] in ("xref", "dict") else "<< >>"
        self.ok = True

    def type3_form(self, doc, cid):
        ref = self.procs.get(cid)
        if ref is None:
            return None
        body = doc.xref_stream(ref) or b""
        body = re.sub(rb"^\s*(?:[-\d.]+\s+){2}d0|^\s*(?:[-\d.]+\s+){6}d1", b"", body, count=1)
        if not body.strip():
            return b""
        low_x, high_x = sorted((self.box[0], self.box[2]))
        low_y, high_y = sorted((self.box[1], self.box[3]))
        xref = doc.get_new_xref()
        doc.update_object(xref, f"<< /Type /XObject /Subtype /Form /BBox [{low_x} {low_y} {high_x} {high_y}] /Matrix [{' '.join(f'{v:.10f}' for v in self.matrix)}] /Resources {self.resources} >>")
        doc.update_stream(xref, body)
        return xref

    def width(self, cid):
        return self.widths.get(cid, self.default)

    def gid(self, cid):
        if self.gids is not None:
            return self.gids[cid] if cid < len(self.gids) else 0
        return cid

    def form(self, doc, cid):
        if cid in self.forms:
            return self.forms[cid]
        if self.type3:
            self.forms[cid] = self.type3_form(doc, cid)
            return self.forms[cid]
        gid = self.gid(cid)
        name = self.order[gid] if gid < len(self.order) else None
        if name is None or name not in self.set:
            self.forms[cid] = None
            return None
        pen = PathPen(self.set)
        self.set[name].draw(pen)
        body = pen.ops()
        if not body:
            self.forms[cid] = b""
            return b""
        low_x, low_y, high_x, high_y = pen.box()
        scale = 1 / self.upm
        xref = doc.get_new_xref()
        doc.update_object(
            xref,
            f"<< /Type /XObject /Subtype /Form /BBox [{low_x - 1} {low_y - 1} {high_x + 1} {high_y + 1}] /Matrix [{scale:.8f} 0 0 {scale:.8f} 0 0] /Resources << >> >>",
        )
        doc.update_stream(xref, body + b" f")
        self.forms[cid] = xref
        return xref


def widths_of(text):
    found, items = {}, re.findall(r"\[|\]|[-\d.]+", text)
    i, n = 0, len(items)
    while i < n:
        if items[i] in ("[", "]"):
            i += 1
            continue
        first = int(float(items[i]))
        if i + 1 < n and items[i + 1] == "[":
            j, cid = i + 2, first
            while j < n and items[j] != "]":
                found[cid] = float(items[j])
                cid += 1
                j += 1
            i = j + 1
        elif i + 2 < n:
            last, value = int(float(items[i + 1])), float(items[i + 2])
            for cid in range(first, last + 1):
                found[cid] = value
            i += 3
        else:
            break
    return found


class PathPen:
    def __init__(self, glyphs):
        from fontTools.pens.basePen import BasePen

        owner = self
        self.parts, self.xs, self.ys = [], [], []

        class Pen(BasePen):
            def _moveTo(self, pt):
                owner.add(b"m", pt)

            def _lineTo(self, pt):
                owner.add(b"l", pt)

            def _curveToOne(self, a, b, c):
                owner.add(b"c", a, b, c)

            def _qCurveToOne(self, a, b):
                start = self._getCurrentPoint()
                one = (start[0] + 2 / 3 * (a[0] - start[0]), start[1] + 2 / 3 * (a[1] - start[1]))
                two = (b[0] + 2 / 3 * (a[0] - b[0]), b[1] + 2 / 3 * (a[1] - b[1]))
                owner.add(b"c", one, two, b)

            def _closePath(self):
                owner.parts.append(b"h")

        self.pen = Pen(glyphs)

    def __getattr__(self, name):
        return getattr(self.pen, name)

    def add(self, op, *points):
        for x, y in points:
            self.xs.append(x)
            self.ys.append(y)
        self.parts.append(b" ".join(f"{x:.1f} {y:.1f}".encode() for x, y in points) + b" " + op)

    def ops(self):
        return b"\n".join(self.parts)

    def box(self):
        return int(min(self.xs)), int(min(self.ys)), int(max(self.xs)) + 1, int(max(self.ys)) + 1


def strong(text):
    left = right = 0
    for ch in text:
        kind = unicodedata.bidirectional(ch)
        if kind in ("R", "AL"):
            right += 1
        elif kind in ("L", "EN", "AN"):
            left += 1
    return left, right


class Block:
    def __init__(self, start, ctm):
        self.start, self.end, self.ctm = start, None, ctm
        self.glyphs, self.clusters = [], []
        self.reversed = False
        self.safe = True
        self.depth = 0

    def text(self):
        parts = [text for text, _ in self.clusters]
        return "".join(reversed(parts)) if self.reversed else "".join(parts)

    def bounds(self):
        xs = [x for glyph in self.glyphs for x in (glyph["x0"], glyph["x1"])]
        return min(xs), max(xs)

    def baseline(self):
        counts = {}
        for glyph in self.glyphs:
            key = round(glyph["y"], 0)
            counts[key] = counts.get(key, 0) + 1
        return max(counts, key=counts.get)

    def size(self):
        return max(glyph["size"] for glyph in self.glyphs)


def scan(data, fonts):
    ctm, stack = (1, 0, 0, 1, 0, 0), []
    marks = []
    blocks, block = [], None
    state = None
    for op, args, start, end in instructions(data):
        if op == b"q":
            stack.append(ctm)
        elif op == b"Q":
            ctm = stack.pop() if stack else ctm
        elif op == b"cm" and len(args) == 6:
            ctm = mul(tuple(num(a) for a in args), ctm)
        elif op == b"BMC":
            marks.append(("reversed" if args and args[0][1] == b"/ReversedChars" else "other", None))
            if block:
                block.depth += 1
                block.reversed = block.reversed or marks[-1][0] == "reversed"
        elif op == b"BDC":
            actual = None
            if len(args) > 1 and args[1][0] == "dict":
                items = args[1][1]
                for i, item in enumerate(items[:-1]):
                    if item == ("name", b"/ActualText"):
                        actual = items[i + 1]
            text = None
            if actual is not None:
                raw = string_bytes(actual)
                text = raw[2:].decode("utf-16-be", "replace") if raw[:2] == b"\xfe\xff" else raw.decode("latin-1")
            marks.append(("span", [text, True]) if text is not None else ("other", None))
            if block:
                block.depth += 1
        elif op == b"EMC":
            if marks:
                marks.pop()
            if block:
                block.depth -= 1
                if block.depth < 0:
                    block.safe = False
        elif op == b"BT":
            block = Block(start, ctm)
            state = {"tm": (1, 0, 0, 1, 0, 0), "tlm": (1, 0, 0, 1, 0, 0), "font": None, "size": 0, "tc": 0, "tw": 0, "th": 1, "tl": 0, "ts": 0, "tr": 0}
            block.reversed = any(kind == "reversed" for kind, _ in marks)
        elif op == b"ET":
            if block:
                block.end = end
                if block.depth != 0:
                    block.safe = False
                blocks.append(block)
            block, state = None, None
        elif block is not None:
            text_op(op, args, state, block, fonts, marks)
    return blocks


def text_op(op, args, state, block, fonts, marks):
    if op == b"Tf" and len(args) == 2:
        state["font"], state["size"] = args[0][1][1:].decode("latin-1"), num(args[1])
    elif op == b"Tm" and len(args) == 6:
        state["tm"] = state["tlm"] = tuple(num(a) for a in args)
    elif op in (b"Td", b"TD") and len(args) == 2:
        x, y = num(args[0]), num(args[1])
        if op == b"TD":
            state["tl"] = -y
        state["tm"] = state["tlm"] = mul((1, 0, 0, 1, x, y), state["tlm"])
    elif op == b"T*":
        state["tm"] = state["tlm"] = mul((1, 0, 0, 1, 0, -state["tl"]), state["tlm"])
    elif op == b"Tc" and args:
        state["tc"] = num(args[0])
    elif op == b"Tw" and args:
        state["tw"] = num(args[0])
    elif op == b"Tz" and args:
        state["th"] = num(args[0]) / 100
    elif op == b"TL" and args:
        state["tl"] = num(args[0])
    elif op == b"Ts" and args:
        state["ts"] = num(args[0])
    elif op == b"Tr" and args:
        state["tr"] = int(num(args[0]))
    elif op in TEXT_OPS:
        if op in (b"'", b'"'):
            state["tm"] = state["tlm"] = mul((1, 0, 0, 1, 0, -state["tl"]), state["tlm"])
            if op == b'"' and len(args) == 3:
                state["tw"], state["tc"] = num(args[0]), num(args[1])
                args = args[2:]
        show(args, state, block, fonts, marks)
    elif op not in (b"Tf", b"Tm", b"Td", b"TD", b"gs", b"rg", b"RG", b"g", b"G", b"k", b"K", b"sc", b"scn", b"SC", b"SCN", b"cs", b"CS", b"d", b"w", b"j", b"J", b"M", b"ri", b"i"):
        block.safe = False


def show(args, state, block, fonts, marks):
    font = fonts.get(state["font"])
    if font is None or not font.ok or state["tr"] != 0:
        block.safe = False
        return
    items = args[0][1] if args and args[0][0] == "array" else args
    span = next((value for kind, value in reversed(marks) if kind == "span"), None)
    for item in items:
        if item[0] == "num":
            shift = -num(item) / 1000 * state["size"] * state["th"]
            state["tm"] = mul((1, 0, 0, 1, shift, 0), state["tm"])
            continue
        if item[0] not in ("hex", "str"):
            continue
        raw = string_bytes(item)
        step = font.code_size
        for at in range(0, len(raw) - step + 1, step):
            cid = raw[at] * 256 + raw[at + 1] if step == 2 else raw[at]
            size, th = state["size"], state["th"]
            local = mul((size * th, 0, 0, size, 0, state["ts"]), state["tm"])
            full = mul(local, block.ctm)
            advance = (font.width(cid) * font.unit * size + state["tc"]) * th
            x0, y0 = apply(full, 0, 0)
            x1, _ = apply(full, font.width(cid) * font.unit, 0)
            height = abs(full[3]) or abs(full[2])
            block.glyphs.append({"font": font, "cid": cid, "local": local, "x0": min(x0, x1), "x1": max(x0, x1), "y": y0, "size": height})
            if span is not None:
                if span[1]:
                    block.clusters.append((span[0], x0))
                    span[1] = False
            else:
                block.clusters.append((font.unicode.get(cid, ""), x0))
            state["tm"] = mul((1, 0, 0, 1, advance, 0), state["tm"])


def lines_of(blocks):
    lines, current = [], []
    for block in blocks:
        if not block.glyphs:
            continue
        if current:
            last = current[-1]
            size = max(last.size(), block.size())
            near = abs(last.baseline() - block.baseline()) < 0.35 * size
            left, right = block.bounds()
            low, high = min(b.bounds()[0] for b in current), max(b.bounds()[1] for b in current)
            close = left < high + 2 * size and right > low - 2 * size
            if near and close:
                current.append(block)
                continue
            lines.append(current)
        current = [block]
    if current:
        lines.append(current)
    return lines


def logical(line):
    units = sorted(line, key=lambda b: b.bounds()[0])
    left = right = 0
    kinds = []
    for unit in units:
        text = unit.text()
        letters = sum(1 for ch in text if unicodedata.bidirectional(ch) == "L")
        _, b = strong(text)
        digits = sum(1 for ch in text if unicodedata.bidirectional(ch) in ("EN", "AN"))
        left += letters
        right += b
        kinds.append("R" if unit.reversed or b > letters else "L" if letters else "E" if digits else "N")
    base = "R" if right >= left else "L"
    weight = [("R" if base == "R" else "L") if kind == "E" else kind for kind in kinds]
    resolved = []
    for i, kind in enumerate(kinds):
        if kind != "N":
            resolved.append(kind)
            continue
        before = next((k for k in reversed(weight[:i]) if k != "N"), base)
        after = next((k for k in weight[i + 1 :] if k != "N"), base)
        resolved.append(before if before == after else base)
    runs = []
    for unit, kind in zip(units, resolved):
        if runs and runs[-1][0] == kind and kind != "E":
            runs[-1][1].append(unit)
        else:
            runs.append((kind, [unit]))
    ordered = []
    for kind, group in reversed(runs) if base == "R" else runs:
        flow = "L" if kind == "E" else kind
        ordered += [(unit, flow) for unit in (reversed(group) if flow == "R" else group)]
    return ordered, base


class Layer:
    def __init__(self, doc, page):
        self.doc, self.page = doc, page
        self.fonts = []
        self.codes = {}
        self.proc = None

    def code(self, ch):
        if ch not in self.codes:
            index = len(self.codes)
            self.codes[ch] = (index // 254, index % 254 + 1)
        return self.codes[ch]

    def encode(self, text):
        parts, current, run = [], None, bytearray()
        for ch in text:
            font, code = self.code(ch)
            if font != current and run:
                parts.append((current, bytes(run)))
                run = bytearray()
            current = font
            run.append(code)
        if run:
            parts.append((current, bytes(run)))
        return parts

    def finish(self, resources):
        if not self.codes:
            return
        from lib import pdffix

        proc = self.doc.get_new_xref()
        self.doc.update_object(proc, "<< >>")
        self.doc.update_stream(proc, b"500 0 d0")
        groups = {}
        for ch, (font, code) in self.codes.items():
            groups.setdefault(font, []).append((code, ch))
        for font, pairs in groups.items():
            pairs.sort()
            last = pairs[-1][0]
            cmap = self.doc.get_new_xref()
            body = [b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /MnRtl def /CMapType 2 def", b"1 begincodespacerange <01> <FF> endcodespacerange"]
            for at in range(0, len(pairs), 100):
                chunk = pairs[at : at + 100]
                body.append(b"%d beginbfchar" % len(chunk))
                body += [b"<%02X> <" % code + pdffix.hex_of(ch) + b">" for code, ch in chunk]
                body.append(b"endbfchar")
            body.append(b"endcmap CMapName currentdict /CMap defineresource pop end end")
            self.doc.update_object(cmap, "<< >>")
            self.doc.update_stream(cmap, b"\n".join(body))
            procs = " ".join(f"/g{code} {proc} 0 R" for code, _ in pairs)
            widths = " ".join("500" if any(c == code for c, _ in pairs) else "0" for code in range(1, last + 1))
            xref = self.doc.get_new_xref()
            self.doc.update_object(
                xref,
                f"<< /Type /Font /Subtype /Type3 /FontBBox [0 -250 500 750] /FontMatrix [0.001 0 0 0.001 0 0] /CharProcs << {procs} >> "
                f"/Encoding << /Type /Encoding /Differences [{pairs[0][0]} {differences(pairs)}] >> /FirstChar 1 /LastChar {last} /Widths [{widths}] /ToUnicode {cmap} 0 R /Resources << >> >>",
            )
            resources.setdefault("Font", {})[f"MnRtl{font}"] = xref


def differences(pairs):
    parts, expected = [], None
    for code, _ in pairs:
        if expected is not None and code != expected:
            parts.append(str(code))
        parts.append(f"/g{code}")
        expected = code + 1
    return " ".join(parts)


def fmt(m):
    return " ".join(f"{v:.6f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v)) for v in m).encode()


def rewrite(doc, data, fonts, layer, resources):
    blocks = scan(data, fonts)
    changes = []
    for line in lines_of(blocks):
        if not any(block.reversed for block in line) or not all(block.safe for block in line):
            continue
        if not strong("".join(block.text() for block in line))[1]:
            continue
        order, _ = logical(line)
        if not "".join(unit.text() for unit, _ in order).strip():
            continue
        drawn = []
        ok = True
        for block in line:
            parts = []
            for glyph in block.glyphs:
                form = glyph["font"].form(doc, glyph["cid"])
                if form is None:
                    ok = False
                    break
                if form == b"":
                    continue
                name = f"MnG{form}"
                resources.setdefault("XObject", {})[name] = form
                parts.append(b"q " + fmt(glyph["local"]) + b" cm /" + name.encode() + b" Do Q")
            if not ok:
                break
            drawn.append((block, b"\n".join(parts)))
        if not ok:
            continue
        last = line[-1]
        size = max(block.size() for block in line)
        base = sorted(line, key=lambda b: len(b.glyphs))[-1].baseline()
        inv = inverse(last.ctm)
        shown = []
        before = None
        for unit, kind in order:
            text = unit.text()
            if not text:
                continue
            low, high = unit.bounds()
            if before is not None and not before[0][-1:].isspace() and not text[:1].isspace():
                gap = low - before[2] if kind == "L" and before[1] == "L" else before[3] - high if kind == "R" and before[1] == "R" else max(low - before[2], before[3] - high)
                if gap > 0.15 * size:
                    text = " " + text
            before = (text, kind, high, low)
            bases = [not unicodedata.combining(ch) and unicodedata.category(ch) not in ("Mn", "Cf") for ch in text]
            step = max(high - low, 0.1) / max(sum(bases), 1)
            stretch = 100 * step / (0.5 * size) if size else 100
            slot = -1
            for i, ch in enumerate(text):
                font, codes = layer.encode(ch)[0]
                if bases[i] or slot < 0:
                    slot += 1
                flow = kind
                x = high - (slot + 0.9) * step if flow == "R" else low + (slot + 0.1) * step
                spot = mul((1, 0, 0, 1, x, base), inv)
                shown.append(b"/MnRtl%d %s Tf %s Tz " % (font, f"{size:.3f}".encode(), f"{stretch:.3f}".encode()) + fmt(spot) + b" Tm <" + codes.hex().upper().encode() + b"> Tj")
        hidden = b"q BT 3 Tr " + b"\n".join(shown) + b" ET Q"
        for index, (block, paths) in enumerate(drawn):
            extra = b"\n" + hidden if block is last else b""
            changes.append((block.start, block.end, paths + extra))
    if not changes:
        return None
    out, at = [], 0
    for start, end, value in sorted(changes):
        out.append(data[at:start])
        out.append(value)
        at = end
    out.append(data[at:])
    return b"".join(out)


def page_fonts(doc, page):
    found = {}
    for xref, _, _, _, name, *_ in page.get_fonts(full=True):
        if name and name not in found:
            found[name] = xref
    return found


def add_resources(doc, page, resources):
    kind, value = doc.xref_get_key(page.xref, "Resources")
    if kind == "xref":
        holder, prefix = int(value.split()[0]), ""
    else:
        holder, prefix = page.xref, "Resources/"
    for group, items in resources.items():
        sub_kind, sub_value = doc.xref_get_key(holder, f"{prefix}{group}")
        if sub_kind == "xref":
            target, path = int(sub_value.split()[0]), ""
        else:
            target, path = holder, f"{prefix}{group}/"
            if sub_kind == "null":
                doc.xref_set_key(holder, f"{prefix}{group}", "<< >>")
        for name, xref in items.items():
            doc.xref_set_key(target, f"{path}{name}", f"{xref} 0 R")


def fix(doc):
    try:
        import fontTools
    except ImportError:
        return 0
    changed = 0
    cache = {}
    for page in doc:
        try:
            refs = page.get_contents()
            if not refs:
                continue
            datas = [doc.xref_stream(ref) for ref in refs]
            if not any(b"ReversedChars" in data for data in datas) or any(MARK in data for data in datas):
                continue
            fonts = {}
            for name, xref in page_fonts(doc, page).items():
                if xref not in cache:
                    cache[xref] = Font(doc, xref)
                fonts[name] = cache[xref]
            layer, resources, updates = Layer(doc, page), {}, []
            for ref, data in zip(refs, datas):
                if b"ReversedChars" not in data:
                    continue
                rewritten = rewrite(doc, data, fonts, layer, resources)
                if rewritten is not None:
                    updates.append((ref, MARK + b"\n" + rewritten))
            if not updates:
                continue
            layer.finish(resources)
            for ref, data in updates:
                doc.update_stream(ref, data)
            add_resources(doc, page, resources)
            changed += 1
        except Exception:
            continue
    return changed
