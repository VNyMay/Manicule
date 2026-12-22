import base64
import hashlib
import json
import os
import re
import secrets
import ssl
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import date
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

import ebfile
from lib import lookup

AGENT = "Manicule"
TIMEOUT = 8
LIMIT = 8_000_000
OCR_TIMEOUT = 30
DPI = 144
WIDEST = 1600
TEXT_LIMIT = 20_000
EXTRA = ("kind", "url", "title", "author", "site", "published", "context", "locator", "shot", "figure")
IDENT = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
WORD = re.compile(r"\w+(?:'\w+)*")
GAP = re.compile(r"\[[^\]]*\]|\.(?:\s?\.){2,}")
END = re.compile(r"[.!?][\"')\]]*$")
PNG = b"\x89PNG\r\n\x1a\n"
SKIP = {"script", "style", "noscript", "template", "head", "svg"}
BLOCKS = {
    "p",
    "div",
    "li",
    "tr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "blockquote",
    "section",
    "article",
    "header",
    "footer",
    "pre",
    "table",
    "ul",
    "ol",
    "dd",
    "dt",
    "figcaption",
    "aside",
    "nav",
}
SAME = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u2032": "'",
        "\u00b4": "'",
        "`": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u2033": '"',
        "\u00ab": '"',
        "\u00bb": '"',
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
        "\u00ad": None,
        "\u200b": None,
        "\ufeff": None,
    }
)
OCR_SCRIPT = r"""
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$cast = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function Wait-Result($operation, [Type]$type) { $task = $cast.MakeGenericMethod($type).Invoke($null, @($operation)); $null = $task.Wait(-1); $task.Result }
$file = Wait-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:EB_OCR_IMAGE)) ([Windows.Storage.StorageFile])
$stream = Wait-Result ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Wait-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Wait-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result = Wait-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$stream.Dispose()
$result.Lines | ForEach-Object { $_.Text }
"""


class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.hidden = 0
        elif tag in SKIP:
            self.hidden += 1
        elif tag == "br":
            self.parts.append("\n")
        elif tag in BLOCKS:
            self.parts.append("\n")
        elif tag in {"td", "th"}:
            self.parts.append(" ")

    def handle_startendtag(self, tag, attrs):
        if tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.hidden = max(0, self.hidden - 1)
        elif tag in BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def html_text(markup):
    reader = Text()
    try:
        reader.feed(str(markup or ""))
        reader.close()
    except Exception:
        pass
    lines = (re.sub(r"[ \t\r\f\v\u00a0]+", " ", line).strip() for line in "".join(reader.parts).split("\n"))
    return "\n".join(line for line in lines if line)


def cf_html(raw):
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    raw = raw.split(b"\0", 1)[0]
    head = raw[: raw.find(b"<") if b"<" in raw else len(raw)].decode("latin-1")
    fields = {key.lower(): value.strip() for key, value in re.findall(r"^(\w+):(.*?)\r?$", head, re.M)}

    def offset(name):
        value = fields.get(name, "")
        return int(value) if value.lstrip("-").isdigit() else -1

    start, end = offset("startfragment"), offset("endfragment")
    if 0 <= start <= end <= len(raw):
        fragment = raw[start:end]
    else:
        whole = raw[max(offset("starthtml"), 0) :]
        found = re.search(rb"<!--\s*StartFragment\s*-->(.*?)<!--\s*EndFragment\s*-->", whole, re.S | re.I)
        fragment = found.group(1) if found else whole
    markup = fragment.decode("utf-8", "replace")
    url = fields.get("sourceurl", "")
    return {"url": url if urlparse(url).scheme in {"http", "https", "file"} else "", "html": markup, "text": html_text(markup)}


def dib_png(dib):
    import pymupdf

    if len(dib) < 40:
        return None
    size, _, _, _, bits, compression = struct.unpack_from("<IiiHHI", dib)
    used = struct.unpack_from("<I", dib, 32)[0]
    masks = 12 if size == 40 and compression in {3, 6} else 0
    palette = (used or (1 << bits)) * 4 if bits <= 8 else used * 4
    bitmap = b"BM" + struct.pack("<IHHI", 14 + len(dib), 0, 0, 14 + size + masks + palette) + dib
    try:
        image = pymupdf.Pixmap(bitmap)
        if image.colorspace and image.colorspace.n != 3:
            image = pymupdf.Pixmap(pymupdf.csRGB, image)
        if image.alpha:
            image = pymupdf.Pixmap(image, 0)
        return image.tobytes("png")
    except Exception:
        return None


def clipboard():
    found = {"text": "", "url": "", "html": "", "image": None}
    if sys.platform != "win32":
        return found
    import ctypes
    from ctypes import wintypes

    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    user.OpenClipboard.argtypes = [wintypes.HWND]
    user.OpenClipboard.restype = wintypes.BOOL
    user.CloseClipboard.restype = wintypes.BOOL
    user.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user.GetClipboardData.argtypes = [wintypes.UINT]
    user.GetClipboardData.restype = wintypes.HANDLE
    user.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    user.RegisterClipboardFormatW.restype = wintypes.UINT
    kernel.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalUnlock.restype = wintypes.BOOL
    kernel.GlobalSize.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalSize.restype = ctypes.c_size_t

    def grab(kind):
        if not kind or not user.IsClipboardFormatAvailable(kind):
            return b""
        handle = user.GetClipboardData(kind)
        pointer = kernel.GlobalLock(handle) if handle else None
        if not pointer:
            return b""
        try:
            return ctypes.string_at(pointer, kernel.GlobalSize(handle))
        finally:
            kernel.GlobalUnlock(handle)

    for attempt in range(20):
        if user.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return found
    try:
        markup = grab(user.RegisterClipboardFormatW("HTML Format"))
        plain = grab(13)
        pictures = [grab(8), grab(17)]
    finally:
        user.CloseClipboard()
    if markup:
        parsed = cf_html(markup)
        found.update(url=parsed["url"], html=parsed["html"], text=parsed["text"])
    if plain:
        text = plain.decode("utf-16-le", "replace").split("\0", 1)[0].strip()
        found["text"] = text or found["text"]
    for picture in pictures:
        if picture and found["image"] is None:
            found["image"] = dib_png(picture)
    return found


def fetch_page(url):
    if urlparse(str(url)).scheme not in {"http", "https"}:
        raise ValueError("Paste a web link")
    request = Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,application/xhtml+xml"})

    def read(context=None):
        with urlopen(request, timeout=TIMEOUT, context=context) as response:
            return response.read(LIMIT), response.headers.get_content_charset() or "", response.headers.get_content_type()

    try:
        try:
            body, charset, kind = read()
        except URLError as error:
            context = lookup.system_context() if isinstance(error.reason, ssl.SSLCertVerificationError) else None
            if context is None:
                raise
            body, charset, kind = read(context)
    except (URLError, OSError, ValueError) as error:
        raise ValueError("The page could not be reached") from error
    if "html" not in kind and "xml" not in kind:
        raise ValueError("That link is not a web page")
    return lookup.decode(body, charset)


def names_from(value, index):
    items = value if isinstance(value, list) else [value] if value else []
    found = []
    for item in items:
        if isinstance(item, dict) and not item.get("name"):
            item = index.get(item.get("@id"), item)
        found.append(lookup.ld_name(item))
    return found


def byline(text):
    return [re.sub(r"^by\s+", "", part.strip(), flags=re.I) for part in re.split(r"\s*(?:;|\band\b|&)\s*", lookup.tidy(text))]


def page_meta(url, html=None):
    url = str(url or "").strip()
    if urlparse(url).scheme not in {"http", "https"}:
        raise ValueError("Paste a web link")
    if html is None:
        html = fetch_page(url)
    page = lookup.Page()
    try:
        page.feed(html)
        page.close()
    except Exception:
        pass
    nodes = lookup.ld_nodes(page.scripts)
    node = next((item for item in nodes if lookup.ld_types(item) & lookup.ARTICLE_TYPES), None) or {}
    index = {item["@id"]: item for item in nodes if isinstance(item.get("@id"), str)}
    site = page.first("og:site_name", "application-name") or lookup.ld_name(node.get("publisher")) or page.first("dc.publisher", "dcterms.publisher")
    site = site or lookup.host_name(url)
    title = page.first("citation_title", "og:title", "dc.title", "dcterms.title") or lookup.tidy(node.get("headline") or node.get("name") or "")
    title = lookup.strip_site(title or page.first("twitter:title") or page.title, site)
    names = [lookup.tidy(name) for name in page.meta.get("citation_author", [])]
    names = names or names_from(node.get("author") or node.get("creator"), index)
    names = names or byline(page.first("author", "article:author", "dc.creator", "dcterms.creator", "parsely-author", "byl"))
    names = [name for name in dict.fromkeys(names) if name and not name.lower().startswith("http")]
    published = page.first("article:published_time", "citation_publication_date", "citation_date", "citation_online_date")
    published = published or lookup.tidy(node.get("datePublished") or "")
    published = published or page.first("dc.date", "dc.date.issued", "dcterms.date", "dcterms.issued", "dcterms.created", "date", "pubdate")
    return {"title": title, "author": "; ".join(names), "site": site, "published": lookup.date_text(published) if published else "", "url": url}


def reference_fields(meta, kind="website"):
    people = [lookup.person(name) for name in str(meta.get("author") or "").split("; ")]
    return {
        "type": kind,
        "author": lookup.join_people(people),
        "date": meta.get("published", ""),
        "title": meta.get("title", ""),
        "container": meta.get("site", ""),
        "url": meta.get("url", ""),
        "accessed": date.today().isoformat() if meta.get("url") else "",
    }


CITED = re.compile(r"^(?P<who>.+?),?\s*\((?P<year>\d{4})[a-z]?(?:,[^)]*)?\)[.,]?\s+(?P<rest>.+)$")
INITIALS = re.compile(r"([^\s,&;][^,&;]*?),\s*((?:[A-Z]\.\s?-?)+)")
LINK = re.compile(r"https?://[^\s<>\"']+")
MLA = re.compile(r"^(?P<who>[^.,]+,[^.]+?)\.\s+(?P<title>[^.]+?)\.\s+(?P<rest>.*?)(?P<year>\d{4})\.?$")
JOURNAL = re.compile(r"^(?P<name>.+?),\s*(?P<volume>\d+)\s*(?:\((?P<issue>[^)]+)\))?\s*,\s*(?:pp?\.\s*)?(?P<pages>\d+\s*[-–]\s*\d+|\d+)\.?$")


def squash(text):
    return " ".join(str(text or "").split())


def cited_people(text):
    pairs = INITIALS.findall(text)
    if pairs:
        return lookup.join_people(f"{family.strip()}, {given.strip()}" for family, given in pairs)
    chunks = [chunk.strip(" .,") for chunk in re.split(r"\s*(?:;|&|\band\b)\s*", text) if chunk.strip(" .,")]
    return lookup.join_people(
        (
            lookup.org(chunk)
            if re.search(r"\b(news|press|times|review|university|institute|society|museum|bbc|ministry|office|council|bank)\b", chunk, re.I)
            else lookup.person(chunk)
        )
        for chunk in chunks
    )


def reference_text(text):
    text = squash(text)
    link = LINK.search(text)
    url = link.group(0).rstrip(".,;)") if link else ""
    found = CITED.match(text)
    loose = None if found else MLA.match(text)
    if loose:
        rest = loose.group("rest").strip(" ,.")
        fields = {
            "type": "website" if url else "book",
            "author": cited_people(loose.group("who")),
            "date": loose.group("year"),
            "title": loose.group("title").strip(),
        }
        fields["container" if url else "publisher"] = LINK.sub("", rest).strip(" ,.")
        if url:
            fields.update(url=url, accessed=date.today().isoformat())
        return {key: value for key, value in fields.items() if value}
    if not found:
        if len(text) > 200:
            return {}
        fields = {
            "type": "website" if url else "book",
            "title": LINK.sub("", text).strip(" .,"),
            "url": url,
            "accessed": date.today().isoformat() if url else "",
        }
        return {key: value for key, value in fields.items() if value}
    rest = LINK.sub("", found.group("rest")).strip()
    rest = re.sub(r"\b(?:Available (?:at|from)|Retrieved from|Accessed)\b.*$", "", rest, flags=re.I).strip(" .,:")
    parts = [part.strip() for part in re.split(r"(?<=[^A-Z])\.\s+", rest) if part.strip()]
    fields = {
        "type": "website" if url else "book",
        "author": cited_people(found.group("who")),
        "date": found.group("year"),
        "title": parts[0].strip(" .") if parts else "",
    }
    after = parts[1].strip(" .") if len(parts) > 1 else ""
    journal = JOURNAL.match(after)
    if journal:
        fields.update(
            type="article",
            container=journal.group("name"),
            volume=journal.group("volume"),
            issue=journal.group("issue") or "",
            pages=journal.group("pages").replace(" ", ""),
        )
    elif url:
        fields.update(container=after, url=url, accessed=date.today().isoformat())
    elif after:
        fields["publisher"] = after
    return {key: value for key, value in fields.items() if value}


def source_from_paste(text, clip=None):
    text = str(text or "").strip()
    if not text:
        return {"error": "Nothing to paste"}
    try:
        lookup.kind(text)
        direct = True
    except lookup.NotFound:
        direct = False
    if direct:
        try:
            return {"source": lookup.find(text)}
        except lookup.NotFound as error:
            return {"error": str(error)}
    clip = clipboard() if clip is None else clip
    url, copied = str(clip.get("url") or ""), squash(clip.get("text"))
    if url.startswith("http") and copied and (squash(text) in copied or copied in squash(text)):
        try:
            meta = page_meta(url)
        except ValueError:
            meta = None
        if meta and meta.get("title"):
            return {"source": reference_fields(meta)}
    inner = lookup.DOI.search(text) or LINK.search(text)
    if inner:
        try:
            return {"source": lookup.find(inner.group(0).rstrip(".,;)"))}
        except lookup.NotFound:
            pass
    fields = reference_text(text)
    return {"source": fields} if fields.get("title") else {"error": "Paste a link, DOI or ISBN"}


def powershell():
    found = Path(os.environ.get("SystemRoot") or "C:\\Windows") / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(found) if found.is_file() else "powershell"


def ocr(png_path):
    if sys.platform != "win32" or not Path(png_path).is_file():
        return ""
    encoded = base64.b64encode(OCR_SCRIPT.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(
            [powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
            env={**os.environ, "EB_OCR_IMAGE": str(Path(png_path).resolve())},
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=OCR_TIMEOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if done.returncode:
        return ""
    lines = done.stdout.decode("utf-8", "replace").lstrip("\ufeff").splitlines()
    return "\n".join(line.strip() for line in lines if line.strip())


def normalize(s):
    text = unicodedata.normalize("NFKC", str(s or "")).translate(SAME)
    return re.sub(r"\s+", " ", text).strip()


def segments(quote):
    text = re.sub(r"\[(\w)\](?=\w)", r"\1", normalize(quote))
    return [found for found in (WORD.findall(part) for part in GAP.split(text)) if found]


def tokenize(chunks):
    tokens, owners = [], []
    for number, chunk in enumerate(chunks):
        for token in WORD.findall(normalize(chunk)):
            tokens.append(token)
            owners.append(number)
    return tokens, owners


def same(a, b, first):
    return a[:1].lower() + a[1:] == b[:1].lower() + b[1:] if first else a == b


def place(key, low, start):
    for begin in dict.fromkeys((start, 0)):
        for at in range(begin, len(low) - len(key) + 1):
            if low[at : at + len(key)] == key:
                return at
    for begin in dict.fromkeys((start, 0)):
        longest = SequenceMatcher(None, key, low[begin:], autojunk=False).find_longest_match(0, len(key), 0, len(low) - begin)
        if longest.size:
            return begin + longest.b - longest.a
    return None


def locate(quote, chunks):
    parts = segments(quote)
    tokens, owners = tokenize(chunks)
    total = sum(len(part) for part in parts)
    empty = {"status": "none", "score": 0.0, "missing": [], "extra": []}
    if not total or not tokens:
        return empty, None, set()
    low = [token.lower() for token in tokens]
    start = matched = span = 0
    missing, extra, used = [], [], set()
    placed = True
    edges = []
    for part in parts:
        key = [token.lower() for token in part]
        hit = place(key, low, start)
        if hit is None:
            extra.append(" ".join(part))
            placed = False
            continue
        lo, hi = max(0, hit - 3), min(len(low), hit + len(key) + 3)
        codes = SequenceMatcher(None, key, low[lo:hi], autojunk=False).get_opcodes()
        equal = [index for index, code in enumerate(codes) if code[0] == "equal"]
        first, last = equal[0], equal[-1]
        for index, (kind, i1, i2, j1, j2) in enumerate(codes):
            inside = first <= index <= last
            if kind == "equal":
                for offset in range(i2 - i1):
                    a, b = part[i1 + offset], tokens[lo + j1 + offset]
                    used.add(lo + j1 + offset)
                    if same(a, b, i1 + offset == 0):
                        matched += 1
                    else:
                        extra.append(a)
                        missing.append(b)
                continue
            if i2 > i1:
                extra.append(" ".join(part[i1:i2]))
            if j2 > j1 and (inside or kind == "replace"):
                take = range(j1, j2) if inside else range(j1, min(j2, j1 + i2 - i1)) if index > last else range(max(j1, j2 - (i2 - i1)), j2)
                if take:
                    missing.append(" ".join(tokens[lo + j] for j in take))
                    span += len(take)
                    used.update(lo + j for j in take)
        a, b = lo + codes[first][3], lo + codes[last][4]
        span += b - a
        edges += [min(used | {a}), max(used | {b - 1})]
        start = b
    score = round(2 * matched / (total + span), 3) if total + span else 0.0
    exact = placed and not missing and not extra
    status = "exact" if exact else "changed" if score >= 0.5 else "none"
    result = {"status": status, "score": 1.0 if exact else score, "missing": missing, "extra": extra}
    if not edges:
        return result, None, set()
    return result, (owners[min(edges)], owners[max(edges)] + 1), {owners[index] for index in used}


def match(quote, text):
    return locate(quote, str(text or "").split())[0]


def around(chunks, first, last, reach=60):
    start, end = first, last
    for step in range(2):
        while start > 0 and not END.search(chunks[start - 1]) and first - start < reach:
            start -= 1
        if step == 0 and start > 0:
            start -= 1
    for step in range(2):
        while end < len(chunks) and not END.search(chunks[end - 1]) and end - last < reach:
            end += 1
        if step == 0 and end < len(chunks):
            end += 1
    return " ".join(chunks[start:end])


def page_words(sheet):
    words = sorted(sheet.get_text("words"), key=lambda word: (word[5], word[6], word[7]))
    chunks, boxes, lines = [], [], []
    index = 0
    while index < len(words):
        x0, y0, x1, y1, text, block, line = words[index][:7]
        rects = [(x0, y0, x1, y1)]
        keys = [(block, line)]
        following = words[index + 1] if index + 1 < len(words) else None
        while following and text.endswith(("-", "\u00ad")) and len(text) > 1 and (following[5], following[6]) != (block, line):
            text = text[:-1] + following[4]
            rects.append(tuple(following[:4]))
            keys.append((following[5], following[6]))
            block, line = following[5], following[6]
            index += 1
            following = words[index + 1] if index + 1 < len(words) else None
        chunks.append(text)
        boxes.append(rects)
        lines.append(keys)
        index += 1
    return chunks, boxes, lines


def snapshot(sheet, boxes, lines, chosen, first, last):
    import pymupdf

    rows = {}
    for number in sorted(chosen):
        for rect, key in zip(boxes[number], lines[number]):
            rows[key] = rows.get(key, pymupdf.Rect(rect)) | pymupdf.Rect(rect)
    region = pymupdf.Rect(boxes[first][0])
    for number in range(first, last):
        for rect in boxes[number]:
            region |= pymupdf.Rect(rect)
    blocks = {key[0] for number in range(first, last) for key in lines[number]}
    for x0, y0, x1, y1, _, block, _ in sheet.get_text("blocks"):
        if block in blocks:
            region.x0, region.x1 = min(region.x0, x0), max(region.x1, x1)
    height = sum(rect.height for rect in rows.values()) / max(1, len(rows)) or 12
    clip = region + (-14, -height * 2.6, 14, height * 2.6)
    for rects in boxes:
        for rect in rects:
            if pymupdf.Rect(rect).intersects(clip):
                clip |= pymupdf.Rect(rect)
    clip &= sheet.rect
    dpi = int(min(DPI, WIDEST * 72 / max(clip.width, 1)))
    pix = sheet.get_pixmap(dpi=dpi, clip=clip, annots=False)
    k = pix.width / max(clip.width, 1)
    marked = [((rect.x0 - clip.x0) * k, (rect.y0 - clip.y0) * k, (rect.x1 - clip.x0) * k, (rect.y1 - clip.y0) * k) for rect in sorted(rows.values(), key=lambda rect: (rect.y0, rect.x0))]
    return {"png": pix.tobytes("png"), "lines": marked, "width": pix.width, "height": pix.height, "scale": dpi / 96}


def pdf_passage(pdf_path, page, quote):
    import annotate
    import pymupdf

    best = {"text": "", "context": "", "png": None, "page": None, "match": {"status": "none", "score": 0.0, "missing": [], "extra": []}}
    with pymupdf.open(pdf_path) as doc:
        if doc.needs_pass:
            raise ValueError("This PDF is locked")
        wanted = int(page) - 1 if str(page or "").strip().isdigit() and 0 < int(page) <= len(doc) else None
        order = ([wanted] if wanted is not None else []) + [number for number in range(len(doc)) if number != wanted]
        for number in order:
            sheet = doc[number]
            chunks, boxes, lines = page_words(sheet)
            result, bounds, chosen = locate(quote, chunks)
            if bounds is None or result["status"] == "none" or result["score"] <= best["match"]["score"]:
                continue
            first, last = bounds
            shot = snapshot(sheet, boxes, lines, chosen, first, last)
            best = {
                "text": " ".join(chunks[first:last]),
                "context": around(chunks, first, last),
                "png": shot["png"],
                "marks": annotate.snapshot_marks(shot["lines"], shot["width"], shot["height"], shot["scale"]),
                "size": [shot["width"], shot["height"]],
                "page": number + 1,
                "match": result,
            }
            if result["status"] == "exact":
                break
    return best


def evidence_folder(essay_path):
    return ebfile.sidecars(Path(essay_path))["evidence"]


def write_atomic(target, data):
    temp = target.with_name(f".{target.name}.saving")
    try:
        temp.write_bytes(data)
        ebfile.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def save(essay_path, data):
    folder = evidence_folder(essay_path)
    folder.mkdir(parents=True, exist_ok=True)
    ident = str(data.get("id") or "")
    old = {}
    if IDENT.match(ident) and (folder / f"{ident}.json").is_file():
        old = load(folder / f"{ident}.json") or {}
    else:
        ident = f"e{secrets.token_hex(3)}"
        while (folder / f"{ident}.json").exists():
            ident = f"e{secrets.token_hex(3)}"
    page = data.get("page")
    entry = {
        "id": ident,
        "ref": str(data.get("ref") or "")[:200],
        "text": str(data.get("text") or "").strip()[:TEXT_LIMIT],
        "page": int(page) if str(page or "").strip().isdigit() else None,
        "origin": str(data.get("origin") or "")[:2000],
        "captured": old.get("captured") or data.get("captured") or ebfile.stamp(),
    }
    for key in EXTRA:
        if data.get(key):
            entry[key] = str(data[key]).strip()[: TEXT_LIMIT if key == "context" else 2000]
    size = data.get("size")
    if isinstance(size, (list, tuple)) and len(size) == 2 and all(isinstance(value, int) and 0 < value < 100_000 for value in size):
        import annotate

        entry["size"] = list(size)
        entry["marks"] = annotate.clean(data.get("marks"), *size)
    picture = data.get("png")
    if isinstance(picture, (bytes, bytearray)) and picture.startswith(PNG):
        write_atomic(folder / f"{ident}.png", bytes(picture))
    write_atomic(folder / f"{ident}.json", ebfile.dumps(entry))
    return entry


def load(file):
    try:
        found = json.loads(Path(file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) and found.get("id") == Path(file).stem else None


def listing(essay_path):
    folder = evidence_folder(essay_path)
    if not folder.is_dir():
        return []
    items = []
    for file in folder.glob("*.json"):
        entry = load(file)
        if entry is not None:
            picture = folder / f"{file.stem}.png"
            items.append({**entry, "png": f"{folder.name}/{picture.name}" if picture.is_file() else ""})
    return sorted(items, key=lambda entry: (str(entry.get("captured") or ""), str(entry["id"])))


def from_clipboard(essay_path, clip=None, meta=None):
    clip = clip if clip is not None else clipboard()
    text, url = str(clip.get("text") or "").strip(), str(clip.get("url") or "")
    data, fields = {"text": text, "origin": url or "clipboard"}, {}
    if text and url.startswith("http"):
        data["kind"], data["url"] = "web", url
        try:
            markup = fetch_page(url) if meta is None else None
            found = meta or page_meta(url, markup)
        except ValueError:
            markup, found = None, {"title": "", "author": "", "site": lookup.host_name(url), "published": "", "url": url}
        data.update({key: found.get(key) for key in ("title", "author", "site", "published")})
        if markup:
            chunks = html_text(markup).split()
            result, bounds, _ = locate(text, chunks)
            if bounds and result["status"] != "none":
                data["context"] = around(chunks, *bounds)
        fields = reference_fields(found)
    elif text:
        data["kind"] = "text"
    elif clip.get("image"):
        data["kind"], data["png"] = "image", clip["image"]
        with tempfile.TemporaryDirectory() as temp:
            picture = Path(temp) / "capture.png"
            picture.write_bytes(clip["image"])
            data["text"] = ocr(picture)
    else:
        raise ValueError("Copy a passage or a picture first")
    return {"evidence": save(essay_path, data), "fields": fields}


def page_copy(essay_path, url, ref="", markup=None):
    markup = fetch_page(url) if markup is None else markup
    meta = page_meta(url, markup)
    text = html_text(markup)
    if not text.strip():
        raise ValueError("That page has no readable text")
    data = {"kind": "page", "text": text, "url": url, "origin": url, "ref": ref}
    data.update({key: meta.get(key) for key in ("title", "author", "site", "published")})
    return save(essay_path, data)


NOISE = re.compile(
    r"(?:^|[\s_-])(?:nav|navbar|menu|footer|masthead|sidebar|comments?|share|sharing|social|ads?|advert\w*|promo\w*|related|newsletter|cookies?|consent|subscribe|signup|breadcrumbs?|popup|modal|banner|toolbar|skip|byline|dateline|timestamp|editsection|jump-link|navbox)(?:$|[\s_-])",
    re.I,
)
DROP = (SKIP - {"noscript"}) | {"nav", "header", "footer", "aside", "form", "button", "iframe", "select", "textarea", "dialog", "menu", "video", "audio", "canvas"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
HEADS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 4, "h6": 4}
READ_BLOCKS = {"p", "li", "blockquote", "figcaption", "pre", "dd", "dt"} | set(HEADS)
OPEN_TAGS = {"div", "section", "article", "main", "td", "th", "body"}
MAIN = re.compile(r"(?:^|[\s_-])(?:article|post|entry|story)[\s_-]?(?:body|content|text)(?:$|[\s_-])", re.I)
CHROME = re.compile(r"^(?:advertisement|ad|share|share this|read more|related|sign up|subscribe|skip to content|menu|close)$", re.I)
READ_LIMIT = 2400
TABLE_ROWS = 300
VIEW_KINDS = {"book", "chapter"}
VIEW_VERSION = 2
TEX = re.compile(r"\\\(.+?\\\)|\\\[.+?\\\]|\$\$.+?\$\$")
INLINE = {"b": "b", "strong": "b", "i": "i", "em": "i", "cite": "i", "var": "i", "dfn": "i", "sup": "s", "sub": "s", "code": "c", "kbd": "c", "samp": "c", "tt": "c", "a": "a"}
MATH_TAGS = {
    "math", "mi", "mn", "mo", "ms", "mtext", "mrow", "msup", "msub", "msubsup", "mfrac", "msqrt", "mroot", "mover", "munder", "munderover",
    "mtable", "mtr", "mtd", "mspace", "mstyle", "semantics", "mpadded", "mphantom", "menclose", "mfenced", "mmultiscripts", "mprescripts", "none",
}
MATH_ATTRS = {
    "display", "mathvariant", "stretchy", "fence", "separator", "lspace", "rspace", "accent", "accentunder", "linethickness", "columnalign",
    "displaystyle", "scriptlevel", "notation", "open", "close", "separators", "largeop", "movablelimits", "symmetric", "width", "height", "depth", "form",
}
PLACEHOLDER = re.compile(r"(?:^data:|blank|spacer|placeholder|lazy|loading|transparent|1x1|pixel)", re.I)


def srcset_best(value):
    found = []
    for part in re.split(r",\s+", str(value or "").strip()):
        bits = part.split()
        if not bits or bits[0].startswith("data:"):
            continue
        score = 800
        if len(bits) > 1 and bits[1][:-1].replace(".", "", 1).isdigit():
            number = float(bits[1][:-1])
            score = int(number) if bits[1].endswith("w") else int(number * 800)
        found.append((score, bits[0]))
    if not found:
        return ""
    fitting = [item for item in found if item[0] <= 2400]
    return max(fitting)[1] if fitting else min(found)[1]


def plain_source(attrs):
    own = attrs.get("src", "")
    lazy = next((attrs[name] for name in ("data-src", "data-lazy-src", "data-original", "data-lazy", "data-url") if attrs.get(name)), "")
    if lazy and (not own or PLACEHOLDER.search(own.rsplit("/", 1)[-1]) or own.startswith("data:")):
        return lazy
    return own or lazy


class Reader(HTMLParser):
    def __init__(self, base, strict=True):
        super().__init__(convert_charrefs=True)
        self.base, self.strict = base, strict
        self.stack, self.drop, self.inside, self.quoted = [], None, None, []
        self.blocks, self.kind, self.buffer, self.figure = [], None, [], None
        self.marks, self.lists, self.seen = [], [], set()
        self.table = self.math = self.pre = self.picture = self.hush = None

    def handle_starttag(self, tag, attrs):
        attrs = {key.lower(): (value or "") for key, value in attrs}
        if tag in VOID:
            if self.drop is not None or self.math is not None:
                return
            if tag == "br":
                self.buffer.append(["\n" if self.pre is not None else " ", {}])
            elif tag == "img" and attrs.get("aria-hidden") != "true":
                self.image(attrs)
            elif tag == "source" and self.picture is not None and not self.picture["src"]:
                self.picture["src"] = srcset_best(attrs.get("srcset") or attrs.get("data-srcset"))
            return
        self.stack.append(tag)
        depth = len(self.stack)
        if self.drop is not None:
            return
        if self.math is not None:
            self.math_open(tag, attrs, depth)
            return
        if self.hush is not None:
            return
        marks = f"{attrs.get('class', '')} {attrs.get('id', '')} {attrs.get('role', '')}"
        hidden = attrs.get("aria-hidden") == "true" or "hidden" in attrs or attrs.get("role") == "navigation"
        if tag in DROP or hidden or (self.strict and tag not in {"article", "main", "body", "html"} and NOISE.search(marks)):
            self.flush()
            self.drop = depth
            return
        if tag == "noscript":
            self.hush = depth
            return
        if tag == "math":
            self.math = {"depth": depth, "tree": ["math", self.math_attrs(attrs)], "path": [], "skip": None, "text": []}
            self.math["path"].append(self.math["tree"])
            return
        if self.inside is None and (tag in {"article", "main"} or attrs.get("role") == "main" or attrs.get("itemprop") == "articleBody" or MAIN.search(marks)):
            self.flush()
            self.inside = depth
        if tag in INLINE:
            self.inline(tag, attrs, depth)
            return
        if tag == "picture":
            self.picture = {"depth": depth, "src": ""}
            return
        if tag in {"ul", "ol"}:
            if self.table is None:
                self.flush()
            self.lists.append((depth, tag == "ol"))
            return
        if self.table is not None:
            self.table_open(tag, attrs, depth)
            return
        if tag == "table":
            self.flush()
            self.table = {"depth": depth, "role": attrs.get("role", "").lower(), "rows": [], "row": None, "cell": None, "caption": None}
            return
        if tag == "pre":
            self.flush()
            self.pre = depth
            self.kind = "pre"
        elif tag == "figure":
            self.flush()
            self.figure = {"t": "img", "src": "", "alt": "", "caption": ""}
        elif tag == "blockquote":
            self.flush()
            self.quoted.append(depth)
            self.kind = "q"
        elif tag in READ_BLOCKS and self.pre is None:
            self.flush()
            self.kind = tag

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return
        if self.drop is None and self.math is None and self.hush is None and (tag in READ_BLOCKS or tag in OPEN_TAGS or tag == "figure"):
            self.flush()
        while self.stack:
            if self.stack.pop() == tag:
                break
        depth = len(self.stack)
        if self.drop is not None:
            if depth < self.drop:
                self.drop = None
            return
        if self.math is not None:
            self.math_close(depth)
            return
        if self.hush is not None:
            if depth < self.hush:
                self.hush = None
            return
        self.marks = [item for item in self.marks if item[0] <= depth]
        self.lists = [item for item in self.lists if item[0] <= depth]
        if self.picture is not None and depth < self.picture["depth"]:
            self.picture = None
        if self.pre is not None and depth < self.pre:
            self.flush()
            self.pre = self.kind = None
        if self.table is not None:
            self.table_close(tag, depth)
            return
        if self.quoted and depth < self.quoted[-1]:
            self.quoted.pop()
        if self.inside is not None and depth < self.inside:
            self.inside = None
        if tag == "figure" and self.figure is not None:
            if self.figure["src"]:
                self.blocks.append({**self.figure, "in": self.inside is not None})
            self.figure = None

    def handle_data(self, data):
        if self.drop is not None or self.hush is not None:
            return
        if self.math is not None:
            if self.math["skip"] is None and data.strip():
                self.math["path"][-1].append(data.strip())
                self.math["text"].append(data)
            return
        if self.pre is not None:
            self.buffer.append([data, self.current()])
        elif data.strip():
            self.buffer.append([data, self.current()])
        elif self.buffer:
            self.buffer.append([" ", {}])

    def inline(self, tag, attrs, depth):
        kind = INLINE[tag]
        if kind == "a":
            href = urljoin(self.base, attrs.get("href", "").strip())
            if urlparse(href).scheme not in {"http", "https"} or href.split("#")[0] == self.base.split("#")[0]:
                return
            self.marks.append((depth, "a", href))
        elif kind == "s":
            self.marks.append((depth, "s", tag))
        else:
            self.marks.append((depth, kind, 1))

    def current(self):
        return {kind: value for _, kind, value in self.marks}

    def math_attrs(self, attrs):
        return {key: value[:40] for key, value in attrs.items() if key in MATH_ATTRS and value}

    def math_open(self, tag, attrs, depth):
        if self.math["skip"] is not None:
            return
        if tag not in MATH_TAGS or tag in {"annotation", "annotation-xml"}:
            self.math["skip"] = depth
            return
        node = [tag, self.math_attrs(attrs)]
        self.math["path"][-1].append(node)
        self.math["path"].append(node)
        node.append(depth)

    def math_close(self, depth):
        math = self.math
        if math["skip"] is not None and depth < math["skip"]:
            math["skip"] = None
        while len(math["path"]) > 1 and math["path"][-1][2] > depth:
            math["path"].pop()
        if depth < math["depth"]:
            self.math = None
            tree = self.math_clean(math["tree"])
            self.buffer.append([{"m": tree, "x": squash("".join(math["text"]))}, {}])

    def math_clean(self, node):
        if isinstance(node, str):
            return node
        head = node[:2]
        rest = node[3:] if len(node) > 2 and isinstance(node[2], int) else node[2:]
        return [*head, *(self.math_clean(child) for child in rest)]

    def table_open(self, tag, attrs, depth):
        table = self.table
        if tag == "table":
            table.setdefault("nested", []).append(depth)
            return
        if table.get("nested"):
            if tag in {"td", "th", "tr", "p", "div", "li"} | set(HEADS):
                self.buffer.append([" ", {}])
            return
        if tag == "caption":
            self.table_cell()
            table["caption"] = depth
        elif tag == "tr":
            self.table_cell()
            self.table_row()
            table["row"] = []
        elif tag in {"td", "th"}:
            self.table_cell()
            if table["row"] is None:
                table["row"] = []
            cell = {"h": 1} if tag == "th" else {}
            for name, key in (("colspan", "cs"), ("rowspan", "rs")):
                value = attrs.get(name, "")
                if value.isdigit() and 1 < int(value) <= 40:
                    cell[key] = int(value)
            table["cell"] = cell
        elif tag in READ_BLOCKS | {"div"}:
            self.buffer.append([" ", {}])

    def table_close(self, tag, depth):
        table = self.table
        if table.get("nested"):
            table["nested"] = [item for item in table["nested"] if item <= depth]
            return
        if tag == "caption" and table["caption"] is not None and not isinstance(table["caption"], str):
            table["caption"] = self.runs()[0]
        elif tag in {"td", "th"}:
            self.table_cell()
        elif tag == "tr":
            self.table_cell()
            self.table_row()
        if depth < table["depth"]:
            self.table_cell()
            self.table_row()
            self.table = None
            self.table_done(table)

    def table_cell(self):
        table = self.table
        cell = table["cell"]
        if cell is None:
            self.buffer = []
            return
        text, runs = self.runs()
        cell["x"] = text
        if runs:
            cell["r"] = runs
        table["row"].append(cell)
        table["cell"] = None

    def table_row(self):
        table = self.table
        if table["row"] and len(table["rows"]) < TABLE_ROWS:
            table["rows"].append(table["row"])
        table["row"] = None

    def table_done(self, table):
        rows = [row for row in table["rows"] if any(cell.get("x") for cell in row)]
        wide = max((sum(cell.get("cs", 1) for cell in row) for row in rows), default=0)
        here = self.inside is not None
        if not rows:
            return
        if table["role"] in {"presentation", "none"} or len(rows) < 2 or wide < 2:
            for row in rows:
                cells = [cell for cell in row if cell.get("x")]
                runs = []
                for cell in cells:
                    if runs:
                        runs.append({"x": " "})
                    runs += cell.get("r") or [{"x": cell["x"]}]
                text = squash(" ".join(cell["x"] for cell in cells))
                block = {"t": "q" if self.quoted else "p", "text": text, "in": here}
                if any(len(run) > 1 or "m" in run for run in runs):
                    block["r"] = self.merge(runs)
                self.blocks.append(block)
            return
        block = {"t": "table", "rows": rows, "in": here}
        if isinstance(table["caption"], str) and table["caption"]:
            block["caption"] = table["caption"]
        self.blocks.append(block)

    def merge(self, runs):
        out = []
        for run in runs:
            if "m" not in run and out and "m" not in out[-1] and {k: v for k, v in run.items() if k != "x"} == {k: v for k, v in out[-1].items() if k != "x"}:
                out[-1] = {**out[-1], "x": out[-1]["x"] + run["x"]}
            else:
                out.append(dict(run))
        return out

    def runs(self, raw=False):
        pieces, self.buffer = self.buffer, []
        runs, text = [], ""
        for piece, marks in pieces:
            if isinstance(piece, dict):
                if not piece["m"][2:]:
                    continue
                runs.append(dict(piece))
                text += piece["x"]
                continue
            part = piece if raw else re.sub(r"\s+", " ", piece)
            if not raw and (not text or text.endswith(" ")) and part.startswith(" "):
                part = part[1:]
            if not part:
                continue
            runs.append({"x": part, **marks})
            text += part
        if raw:
            text = text.strip("\n").rstrip()
            return text, []
        while runs and "m" not in runs[-1] and runs[-1]["x"].endswith(" "):
            runs[-1]["x"] = runs[-1]["x"].rstrip()
            if not runs[-1]["x"]:
                runs.pop()
        runs = self.merge(runs)
        text = "".join(run["x"] for run in runs)
        styled = any(len(run) > 1 or "m" in run for run in runs)
        return squash(text), runs if styled else []

    def image(self, attrs):
        src = srcset_best(attrs.get("srcset") or attrs.get("data-srcset") or attrs.get("data-lazy-srcset")) or plain_source(attrs)
        if (not src or src.startswith("data:")) and self.picture is not None and self.picture["src"]:
            src = self.picture["src"]
        if not src or src.startswith("data:") or src.lower().split("?")[0].endswith(".svg"):
            return
        if self.table is not None:
            return
        sizes = [int(attrs[name]) for name in ("width", "height") if attrs.get(name, "").isdigit()]
        if sizes and min(sizes) < 80:
            return
        found = {"t": "img", "src": urljoin(self.base, src), "alt": squash(attrs.get("alt")), "caption": ""}
        if found["src"] in self.seen:
            return
        self.seen.add(found["src"])
        if attrs.get("width", "").isdigit():
            found["w"] = int(attrs["width"])
        if self.figure is not None:
            if not self.figure["src"]:
                self.figure.update({key: value for key, value in found.items() if key != "caption"})
            return
        self.flush()
        self.blocks.append({**found, "in": self.inside is not None})

    def flush(self):
        if self.table is not None:
            return
        kind = self.kind
        if kind == "pre" or (self.pre is not None and kind is None):
            text, runs = self.runs(raw=True)
            kind = "pre"
        else:
            text, runs = self.runs()
        self.kind = None if self.pre is None else "pre"
        if self.quoted and kind is None:
            kind = "q"
        if not text:
            return
        if self.figure is not None:
            self.figure["caption"] = squash(f"{self.figure['caption']} {text}")
            return
        if kind in HEADS:
            block = {"t": "h", "level": HEADS[kind], "text": text}
        elif kind == "pre":
            block = {"t": "pre", "text": text}
        elif kind == "li":
            block = {"t": "li", "text": text}
            if self.lists:
                if len(self.lists) > 1:
                    block["lv"] = min(len(self.lists) - 1, 4)
                if self.lists[-1][1]:
                    block["o"] = 1
        else:
            block = {"t": "q" if self.quoted else "p", "text": text}
        if runs and kind not in HEADS:
            block["r"] = runs
        self.blocks.append({**block, "in": self.inside is not None})


def read_size(blocks):
    return sum(len(block.get("text", "")) + sum(len(cell.get("x", "")) for row in block.get("rows", []) for cell in row) for block in blocks)


def reader_blocks(url, markup, strict=True):
    reader = Reader(url, strict)
    try:
        reader.feed(markup)
        reader.close()
    except Exception:
        pass
    reader.flush()
    blocks = reader.blocks
    inside = [block for block in blocks if block["in"]]
    if read_size(inside) >= 200:
        blocks = inside
    kept, last = [], ""
    for block in blocks:
        text = block.get("text", "")
        if block["t"] not in {"img", "table"} and (CHROME.match(text) or text == last):
            continue
        last = text or last
        kept.append({key: value for key, value in block.items() if key != "in" and value != ""})
    if strict and read_size(kept) < 80:
        loose = reader_blocks(url, markup, False)
        if read_size(loose) > read_size(kept):
            return loose
    return kept[:READ_LIMIT]


def page_reader(url, markup):
    meta = page_meta(url, markup)
    page = lookup.Page()
    try:
        page.feed(markup)
        page.close()
    except Exception:
        pass
    image = page.first("og:image", "og:image:url", "twitter:image")
    blocks = reader_blocks(url, markup)
    if blocks and blocks[0]["t"] == "h" and blocks[0]["text"].lower() == squash(meta["title"]).lower():
        blocks = blocks[1:]
    image = urljoin(url, image) if image else ""
    if image and any(block.get("src") == image for block in blocks[:4]):
        image = ""
    if not any(block["t"] in {"p", "q", "li"} for block in blocks):
        raise ValueError("Couldn't load this page")
    return {
        "kind": "page",
        "url": url,
        "title": meta["title"],
        "byline": meta["author"],
        "date": meta["published"],
        "site": meta["site"],
        "image": image,
        "blocks": blocks,
        "tex": bool(re.search(r"mathjax|katex", markup, re.I) and any(TEX.search(block.get("text", "")) for block in blocks)),
        "v": VIEW_VERSION,
    }


def book_view(isbn):
    found = {"kind": "book", "cover": f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false" if isbn else ""}
    if not isbn:
        return found
    try:
        edition = lookup.fetch_json(f"https://openlibrary.org/isbn/{isbn}.json", lookup.BOOK_TIMEOUT)
        works = [item.get("key") for item in edition.get("works") or [] if isinstance(item, dict) and item.get("key")]
        about = edition.get("description")
        if not about and works:
            about = lookup.fetch_json(f"https://openlibrary.org{works[0]}.json", lookup.BOOK_TIMEOUT).get("description")
        about = about.get("value") if isinstance(about, dict) else about
        found["description"] = squash(re.sub(r"\(\[source\][^)]*\)|\[([^\]]*)\]\([^)]*\)", r"\1", str(about or "")))[:4000]
        found["pages"] = str(edition.get("number_of_pages") or "")
    except Exception:
        pass
    return found


def article_view(doi):
    try:
        item = lookup.fetch_json(f"https://api.crossref.org/works/{doi}").get("message") or {}
    except Exception as error:
        raise ValueError("Couldn't load this article") from error
    if not item:
        raise ValueError("Couldn't load this article")
    abstract = re.sub(r"^abstract\s+", "", squash(re.sub(r"<[^>]+>", " ", str(item.get("abstract") or ""))), flags=re.I)
    people = [squash(f"{who.get('given', '')} {who.get('family', '')}") or squash(who.get("name")) for who in item.get("author") or [] if isinstance(who, dict)]
    containers = [lookup.tidy(name) for name in item.get("container-title") or [] if lookup.tidy(name)]
    parts = ((item.get("published") or item.get("issued") or {}).get("date-parts") or [[]])[0]
    return {
        "kind": "article",
        "url": f"https://doi.org/{doi}",
        "title": lookup.tidy((item.get("title") or [""])[0]),
        "byline": "; ".join(name for name in people if name),
        "date": "-".join(str(part).zfill(2) for part in parts if part),
        "site": containers[0] if containers else lookup.tidy(item.get("publisher", "")),
        "blocks": [{"t": "h", "level": 2, "text": "Abstract"}, {"t": "p", "text": abstract}] if abstract else [],
    }


def view_target(fields):
    url = str(fields.get("url") or "").strip()
    isbn = re.sub(r"[^0-9Xx]", "", str(fields.get("isbn") or "")).upper()
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", str(fields.get("doi") or "").strip().lower())
    kind = str(fields.get("type") or "").strip().lower()
    if kind in VIEW_KINDS or (isbn and not url):
        return "book", isbn
    if urlparse(url).scheme in {"http", "https"}:
        return "page", url
    if doi:
        return "article", doi
    return "book", ""


def view_file(essay_path, kind, ident):
    if not essay_path or not ident:
        return None
    name = hashlib.sha1(f"{kind}:{ident}".encode("utf-8")).hexdigest()[:20]
    return evidence_folder(essay_path) / "views" / f"{name}.json"


def source_view(essay_path, fields, refresh=False):
    fields = fields if isinstance(fields, dict) else {}
    kind, ident = view_target(fields)
    file = view_file(essay_path, kind, ident)
    kept = None
    if file is not None and file.is_file() and not refresh:
        try:
            kept = {**json.loads(file.read_text(encoding="utf-8")), "cached": True}
        except (OSError, ValueError):
            kept = None
        if kept is not None and (kept.get("kind") != "page" or kept.get("v") == VIEW_VERSION):
            return kept
    try:
        return source_fresh(file, kind, ident, fields)
    except ValueError:
        if kept is not None:
            return kept
        raise


def source_fresh(file, kind, ident, fields):
    if kind == "book":
        found = book_view(ident)
    elif kind == "article":
        found = article_view(ident)
    else:
        try:
            found = page_reader(ident, fetch_page(ident))
        except ValueError:
            backup = view_target({"doi": fields.get("doi")})
            if backup[0] != "article":
                raise ValueError("Couldn't load this page") from None
            found = article_view(backup[1])
    found["fetched"] = ebfile.stamp()
    if file is not None:
        file.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(file, json.dumps(found, ensure_ascii=False).encode("utf-8"))
    return {**found, "cached": False}


def source_quote(essay_path, data):
    text = squash(data.get("text"))
    if not text:
        raise ValueError("Select a passage first")
    entry = {key: data.get(key) for key in ("ref", "url", "title", "author", "site", "published", "locator")}
    return save(essay_path, {**entry, "kind": "quote", "text": text, "context": squash(data.get("context")), "origin": data.get("url") or "reader"})


def from_pdf(essay_path, pdf_path, page, quote):
    import pymupdf

    pdf = Path(str(pdf_path or ""))
    if pdf.suffix.lower() != ".pdf" or not pdf.is_file():
        raise ValueError("Choose a PDF first")
    if not normalize(quote):
        raise ValueError("Type the quote first")
    found = pdf_passage(pdf, page, quote)
    if not found["text"]:
        raise ValueError("That passage was not found in the PDF")
    with pymupdf.open(pdf) as doc:
        info = doc.metadata or {}
    title, author = lookup.tidy(info.get("title")) or pdf.stem, lookup.tidy(info.get("author"))
    data = {**found, "kind": "pdf", "origin": pdf.name, "title": title, "author": author}
    fields = reference_fields({"title": title, "author": author}, "")
    return {"evidence": save(essay_path, data), "match": found["match"], "fields": fields}


def check(essay_path, ident, quote):
    ident = str(ident or "")
    entry = load(evidence_folder(essay_path) / f"{ident}.json") if IDENT.match(ident) else None
    if entry is None:
        raise ValueError("That evidence was not found")
    result = match(quote, entry.get("text"))
    if result["status"] != "exact" and entry.get("context"):
        wider = match(quote, entry["context"])
        result = wider if wider["score"] > result["score"] else result
    return result


SHOT_WORDS = r"""(() => {
  const skip = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'SVG', 'HEAD', 'TEXTAREA', 'SELECT']);
  for (const el of document.querySelectorAll('body *')) {
    const look = getComputedStyle(el);
    if (look.position === 'fixed') el.style.setProperty('visibility', 'hidden', 'important');
    else if (look.position === 'sticky') el.style.setProperty('position', 'relative', 'important');
  }
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      const host = node.parentElement;
      if (!host || skip.has(host.tagName.toUpperCase()) || host.closest('script, style, noscript, template, svg, [hidden], [aria-hidden=true]')) return NodeFilter.FILTER_REJECT;
      return /\S/.test(node.data) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
    },
  });
  const words = [];
  const spots = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.parentElement.getClientRects().length) continue;
    for (const found of node.data.matchAll(/\S+/g)) {
      words.push(found[0]);
      spots.push([node, found.index, found.index + found[0].length]);
    }
  }
  window.__shot = spots;
  return words;
})()"""

SHOT_BOXES = r"""((chosen, first, last) => {
  const spots = window.__shot;
  const rectsOf = (index) => {
    const [node, a, b] = spots[index];
    const range = document.createRange();
    range.setStart(node, a);
    range.setEnd(node, b);
    return [...range.getClientRects()].filter((r) => r.width > 0 && r.height > 0);
  };
  const block = (node) => {
    let el = node.parentElement;
    while (el && el !== document.body && getComputedStyle(el).display.startsWith('inline')) el = el.parentElement;
    return el || document.body;
  };
  const anchor = rectsOf(first)[0];
  if (anchor) window.scrollTo(0, Math.max(0, scrollY + anchor.top - innerHeight / 3));
  const sx = scrollX;
  const sy = scrollY;
  const lines = [];
  chosen.forEach((index) => {
    rectsOf(index).forEach((r) => {
      const row = lines.find((line) => Math.abs((line[1] + line[3]) / 2 - (r.top + r.bottom) / 2) < r.height * 0.5 && r.left - line[2] < r.height * 2.5);
      if (row) {
        row[0] = Math.min(row[0], r.left);
        row[1] = Math.min(row[1], r.top);
        row[2] = Math.max(row[2], r.right);
        row[3] = Math.max(row[3], r.bottom);
      } else lines.push([r.left, r.top, r.right, r.bottom]);
    });
  });
  const blocks = [];
  for (let index = first; index < last; index += 1) {
    const el = block(spots[index][0]);
    if (!blocks.includes(el)) blocks.push(el);
  }
  const edges = blocks
    .map((el) => {
      const range = document.createRange();
      range.selectNodeContents(el);
      return range.getBoundingClientRect();
    })
    .filter((r) => r.width > 0);
  const text = edges.length ? [Math.min(...edges.map((r) => r.left)), Math.min(...edges.map((r) => r.top)), Math.max(...edges.map((r) => r.right)), Math.max(...edges.map((r) => r.bottom))] : null;
  const near = [];
  if (text) {
    const [a, b, c, d] = [text[0] - 140, text[1] - 160, text[2] + 60, text[3] + 160];
    spots.forEach(([node], index) => {
      if (blocks.some((el) => el.contains(node))) return;
      const host = node.parentElement.getBoundingClientRect();
      if (host.right < a || host.left > c || host.bottom < b || host.top > d) return;
      rectsOf(index).forEach((r) => {
        if (r.right > a && r.left < c && r.bottom > b && r.top < d) near.push([r.left + sx, r.top + sy, r.right + sx, r.bottom + sy]);
      });
    });
  }
  return {
    lines: lines.map(([a, b, c, d]) => [a + sx, b + sy, c + sx, d + sy]),
    block: text ? [text[0] + sx, text[1] + sy, text[2] + sx, text[3] + sy] : null,
    near,
    page: [document.documentElement.scrollWidth, document.documentElement.scrollHeight],
  };
})"""

SHOT_WIDTH = 1180
SHOT_HEIGHT = 1400
SHOT_SCALE = 2
SHOT_WAIT = 20


def shot_eval(session, code):
    reply = session.send("Runtime.evaluate", {"expression": code, "awaitPromise": True, "returnByValue": True})
    if "exceptionDetails" in reply:
        raise ValueError("The page could not be read")
    return reply.get("result", {}).get("value")


def shot_clip(lines, block, page, near=()):
    x0, y0 = min(box[0] for box in lines), min(box[1] for box in lines)
    x1, y1 = max(box[2] for box in lines), max(box[3] for box in lines)
    height = sum(box[3] - box[1] for box in lines) / len(lines)
    if block and block[2] - block[0] <= 900:
        x0, x1 = min(x0, block[0]), max(x1, block[2])
    if x1 - x0 > 900:
        middle = (x0 + x1) / 2
        x0, x1 = middle - 450, middle + 450
    if block and block[3] - block[1] <= 560:
        y0, y1 = min(y0, block[1]), max(y1, block[3])
        reach = 20
    else:
        reach = height * 2.6
    left, right, top, bottom = x0 - 84, x1 + 18, y0 - reach, y1 + reach
    for a, b, c, d in near:
        if c <= left or a >= right or d <= top or b >= bottom:
            continue
        if c <= x0:
            left = max(left, c + 6)
        elif a >= x1:
            right = min(right, a - 6)
        elif d <= y0:
            top = max(top, d + 4)
        elif b >= y1:
            bottom = min(bottom, b - 4)
    left, right, top, bottom = max(0, left), min(page[0], right), max(0, top), min(page[1], bottom)
    return left, top, max(1, right - left), max(1, bottom - top)


def page_shot(url, quote):
    from lib import cdp

    if urlparse(str(url)).scheme not in {"http", "https"}:
        raise ValueError("Snapshots need a web link")
    session = cdp.Session()
    try:
        try:
            session.start()
        except Exception as error:
            raise ValueError("The snapshot browser could not start") from error
        session.send("Emulation.setDeviceMetricsOverride", {"width": SHOT_WIDTH, "height": SHOT_HEIGHT, "deviceScaleFactor": SHOT_SCALE, "mobile": False})
        session.send("Emulation.setScrollbarsHidden", {"hidden": True})
        session.send("Page.navigate", {"url": url})
        deadline = time.time() + SHOT_WAIT
        while time.time() < deadline and shot_eval(session, "document.readyState") != "complete":
            time.sleep(0.25)
        shot_eval(session, "document.fonts.ready.then(() => true)")
        time.sleep(0.6)
        words = shot_eval(session, SHOT_WORDS) or []
        result, bounds, chosen = locate(quote, words)
        if bounds is None or result["status"] == "none" or not chosen:
            raise ValueError("That passage was not found on the page")
        first, last = bounds
        found = shot_eval(session, f"{SHOT_BOXES}({json.dumps(sorted(chosen))}, {first}, {last})")
        time.sleep(0.5)
        found = shot_eval(session, f"{SHOT_BOXES}({json.dumps(sorted(chosen))}, {first}, {last})")
        if not found or not found.get("lines"):
            raise ValueError("That passage is not shown on the page")
        x, y, w, h = shot_clip(found["lines"], found.get("block"), found["page"], found.get("near") or [])
        shot_eval(session, f"window.scrollTo(0, {max(0, y - 8)}); new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))")
        clip = {"x": x, "y": y, "width": w, "height": h, "scale": 1}
        picture = session.send("Page.captureScreenshot", {"format": "png", "clip": clip, "captureBeyondViewport": h > SHOT_HEIGHT - 16})
    except (OSError, RuntimeError) as error:
        raise ValueError("The page could not be reached") from error
    finally:
        session.stop()
    png = base64.b64decode(picture["data"])
    width, height = struct.unpack(">II", png[16:24])
    scale = width / w
    lines = [((a - x) * scale, (b - y) * scale, (c - x) * scale, (d - y) * scale) for a, b, c, d in found["lines"]]
    return {"png": png, "width": width, "height": height, "scale": scale, "lines": lines, "text": " ".join(words[first:last]), "match": result}


def web_snapshot(essay_path, ident):
    import annotate

    ident = str(ident or "")
    folder = evidence_folder(essay_path)
    entry = load(folder / f"{ident}.json") if IDENT.match(ident) else None
    if entry is None:
        raise ValueError("That evidence was not found")
    url = next((value for value in (entry.get("url"), entry.get("origin")) if str(value or "").startswith(("http://", "https://"))), "")
    if not url:
        raise ValueError("Snapshots need a web link")
    shot = page_shot(url, entry.get("text") or "")
    marks = annotate.snapshot_marks(shot["lines"], shot["width"], shot["height"], shot["scale"])
    saved = save(essay_path, {**entry, "png": shot["png"], "marks": marks, "size": [shot["width"], shot["height"]], "shot": ebfile.stamp()})
    picture = folder / f"{ident}.png"
    return {"evidence": {**saved, "png": f"{folder.name}/{picture.name}"}, "match": shot["match"]}


def evidence_marks(essay_path, ident, marks):
    import annotate

    ident = str(ident or "")
    folder = evidence_folder(essay_path)
    entry = load(folder / f"{ident}.json") if IDENT.match(ident) else None
    if entry is None or not (folder / f"{ident}.png").is_file():
        raise ValueError("That evidence was not found")
    size = entry.get("size")
    if not (isinstance(size, list) and len(size) == 2):
        png = (folder / f"{ident}.png").read_bytes()
        size = list(struct.unpack(">II", png[16:24]))
    saved = save(essay_path, {**entry, "marks": annotate.clean(marks, *size), "size": size})
    return {"evidence": {**saved, "png": f"{folder.name}/{ident}.png"}}
