import re
from pathlib import Path

HEX = re.compile(rb"<([0-9A-Fa-f]*)>")
BLOCK = re.compile(rb"(\d+)\s+begin(bfchar|bfrange)(.*?)end\2", re.S)
FIRST = re.compile(rb"\d+\s+begin(?:bfchar|bfrange)")
CHUNK = 100
SOFT = re.compile(rb"/Span\s*<<\s*/ActualText\s*<FEFF00AD>\s*>>\s*BDC\s*((?:[-\d.]+\s+[-\d.]+\s+Td\s*)?)(?:<[0-9A-Fa-f]*>\s*Tj|\[[^\]]*\]\s*TJ)\s*EMC[ \t]*\n?")
BREAK = re.compile(rb"(/ActualText\s*)<FEFF2010>")


def version():
    try:
        return (Path(__file__).resolve().parents[2] / "studio" / "version.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def metadata(title, author=""):
    shown = version()
    maker = f"Manicule {shown}" if shown else "Manicule"
    found = {"title": title, "author": author, "creator": maker, "producer": maker}
    return {key: value for key, value in found.items() if value}


def text_of(digits):
    digits = digits.decode("ascii")
    if not digits:
        return ""
    if len(digits) % 4 == 0:
        try:
            text = bytes.fromhex(digits).decode("utf-16-be")
        except UnicodeDecodeError:
            text = None
        if text is not None:
            return text
    value = int(digits, 16)
    if value > 0x10FFFF:
        raise ValueError(digits)
    return chr(value)


def hex_of(text):
    return text.encode("utf-16-be").hex().upper().encode("ascii")


def sound(digits):
    if len(digits) % 4:
        return False
    try:
        text = bytes.fromhex(digits.decode("ascii")).decode("utf-16-be")
    except (UnicodeDecodeError, ValueError):
        return False
    return True


def broken(stream):
    for match in BLOCK.finditer(stream):
        values = HEX.findall(match.group(3))
        step = 2 if match.group(2) == b"bfchar" else 3
        if match.group(2) == b"bfrange":
            for entry in re.finditer(rb"<[0-9A-Fa-f]*>\s*<[0-9A-Fa-f]*>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", match.group(3)):
                if any(not sound(v) for v in HEX.findall(entry.group(1))):
                    return True
            continue
        if any(not sound(v) for v in values[1::step]):
            return True
    return False


def mappings(stream):
    chars, ranges = [], []
    for match in BLOCK.finditer(stream):
        body = match.group(3)
        if match.group(2) == b"bfchar":
            values = HEX.findall(body)
            chars += [(values[i], text_of(values[i + 1])) for i in range(0, len(values) - 1, 2)]
            continue
        for entry in re.finditer(rb"<([0-9A-Fa-f]*)>\s*<([0-9A-Fa-f]*)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", body):
            low, high, target = entry.groups()
            width, start, end = len(low), int(low, 16), int(high, 16)
            if target.startswith(b"["):
                for offset, value in enumerate(HEX.findall(target)):
                    if start + offset <= end:
                        chars.append((format(start + offset, f"0{width}X").encode(), text_of(value)))
                continue
            first = text_of(HEX.match(target).group(1))
            if len(first) == 1 and ord(first) <= 0xFFFF and ord(first) + end - start <= 0xFFFF and (ord(first) & 0xFF) + end - start <= 0xFF:
                ranges.append((low, high, first))
                continue
            head, last = first[:-1], ord(first[-1])
            for offset in range(end - start + 1):
                chars.append((format(start + offset, f"0{width}X").encode(), head + chr(last + offset)))
    return chars, ranges


def rebuilt(stream):
    chars, ranges = mappings(stream)
    head = stream[: FIRST.search(stream).start()]
    tail = stream[stream.rindex(b"endcmap") :]
    parts = [head]
    for at in range(0, len(chars), CHUNK):
        group = chars[at : at + CHUNK]
        parts.append(b"%d beginbfchar\n" % len(group))
        parts += [b"<" + code.upper() + b"> <" + hex_of(text) + b">\n" for code, text in group]
        parts.append(b"endbfchar\n")
    for at in range(0, len(ranges), CHUNK):
        group = ranges[at : at + CHUNK]
        parts.append(b"%d beginbfrange\n" % len(group))
        parts += [b"<" + low.upper() + b"> <" + high.upper() + b"> <" + hex_of(text) + b">\n" for low, high, text in group]
        parts.append(b"endbfrange\n")
    parts.append(tail)
    return b"".join(parts)


def cmap_refs(doc):
    found = set()
    for xref in range(1, doc.xref_length()):
        try:
            kind, value = doc.xref_get_key(xref, "ToUnicode")
        except Exception:
            continue
        if kind == "xref":
            found.add(int(value.split()[0]))
    return sorted(found)


def fix_cmaps(doc):
    fixed = 0
    for ref in cmap_refs(doc):
        try:
            stream = doc.xref_stream(ref)
        except Exception:
            continue
        if not stream or not broken(stream) or not FIRST.search(stream) or b"endcmap" not in stream:
            continue
        try:
            doc.update_stream(ref, rebuilt(stream))
        except ValueError:
            continue
        fixed += 1
    return fixed


def plain_hyphens(doc):
    changed = 0
    for xref in sorted({ref for page in doc for ref in page.get_contents()}):
        try:
            stream = doc.xref_stream(xref)
        except Exception:
            continue
        if not stream or b"/ActualText" not in stream or (b"<FEFF00AD>" not in stream and b"<FEFF2010>" not in stream):
            continue
        cleaned = BREAK.sub(rb"\1<FEFF002D>", SOFT.sub(rb"\1", stream))
        if cleaned != stream:
            doc.update_stream(xref, cleaned)
            changed += 1
    return changed


def finish(doc, title, author=""):
    fix_cmaps(doc)
    plain_hyphens(doc)
    doc.set_metadata(metadata(title, author))
