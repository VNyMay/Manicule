import csv
import hashlib
import io
import json
import mimetypes
import os
import re
import stat
import sys
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HIDDEN = 0x2
SYSTEM = 0x4
OFFLINE = 0x1000
RECALL_OPEN = 0x40000
RECALL_DATA = 0x400000
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".ico", ".svg"}
SHEETS = {".csv", ".tsv", ".xlsx", ".xlsm"}
DATA = SHEETS | {".json", ".geojson"}
ESSAYS = {".txt", ".manicule", ".eb"}
DOCS = {".pdf", ".docx"}
SKIP = {
    "desktop.ini",
    "thumbs.db",
    "ntuser.dat",
    "$recycle.bin",
    "system volume information",
    "recovery",
    "config.msi",
    "pagefile.sys",
    "hiberfil.sys",
    "swapfile.sys",
}
LIMIT = 3000
DIMENSIONS = 240
SIZING_SECONDS = 1.5
BYTES_CAP = 200 * 1024 * 1024
RECENT_MAX = 24
SIZED = {}
SIZED_MAX = 20000
ORDERS = {
    "modified": lambda item: -item["modified"],
    "size": lambda item: -item.get("size", 0),
    "kind": lambda item: item.get("ext", ""),
}
PDF_LOCK = threading.Lock()
KNOWN = (
    ("desktop", "Desktop", "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"),
    ("documents", "Documents", "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}"),
    ("downloads", "Downloads", "{374DE290-123F-4565-9164-39C4925E467B}"),
    ("pictures", "Pictures", "{33E28130-4E1E-4676-835A-98395C3BC3BB}"),
)


def kind_of(path):
    ext = Path(path).suffix.lower()
    if ext in IMAGES:
        return "image"
    if ext in DATA:
        return "data"
    if ext in ESSAYS:
        return "essay"
    if ext == ".pdf":
        return "pdf"
    if ext == ".docx":
        return "doc"
    return "file"


def odd(text):
    return not text or "\x00" in text or text.startswith(("\\\\", "//")) or re.match(r"^[\\/]{2}[.?][\\/]", text) is not None


def through_link(path):
    for step in (path, *path.parents):
        try:
            if step.is_symlink() or getattr(step, "is_junction", lambda: False)():
                return True
        except OSError:
            return True
    return False


def settled(path, strict=False):
    found = Path(path).resolve(strict=strict)
    if str(found).startswith("\\\\") and re.match(r"[A-Za-z]:", str(path)):
        return Path(os.path.abspath(path))
    return found


def clean(raw, want="any"):
    text = str(raw or "").strip()
    if re.match(r"%[^%\\/]+%", text):
        text = os.path.expandvars(text)
    if odd(text):
        raise ValueError("Not a local path")
    path = Path(text)
    if not path.is_absolute():
        raise ValueError("Not a local path")
    try:
        real = settled(path, True)
    except (OSError, RuntimeError):
        raise ValueError("That place is not there any more")
    if odd(str(real)):
        raise ValueError("Not a local path")
    if through_link(Path(os.path.abspath(text))):
        raise ValueError("That place is a link")
    if want == "dir" and not real.is_dir():
        raise ValueError("Not a folder")
    if want == "file" and not real.is_file():
        raise ValueError("Not a file")
    return real


def attributes(info):
    return getattr(info, "st_file_attributes", 0) or 0


def cloud(info):
    return bool(attributes(info) & (OFFLINE | RECALL_OPEN | RECALL_DATA))


def unseen(name, info):
    lower = name.lower()
    if lower.startswith((".", "~$", "$")) or lower in SKIP or lower.endswith((".tmp", ".lnk", ".url", ".sys")):
        return True
    return bool(attributes(info) & (HIDDEN | SYSTEM))


def linked(entry):
    try:
        if entry.is_symlink():
            return True
        return bool(getattr(entry, "is_junction", lambda: False)())
    except OSError:
        return True


def dimensions(path):
    if Path(path).suffix.lower() == ".svg":
        return None
    try:
        from PIL import Image

        with Image.open(path) as image:
            return image.size
    except Exception:
        return None


def crumbs(path):
    parts = []
    here = Path(path)
    for step in [here, *here.parents]:
        parts.append({"name": step.name or str(step).rstrip("\\/") or str(step), "path": str(step)})
    return parts[::-1]


def entry_item(folder, entry):
    try:
        info = entry.stat(follow_symlinks=False)
    except OSError:
        return None
    if unseen(entry.name, info) or linked(entry):
        return None
    folder_like = stat.S_ISDIR(info.st_mode)
    if not folder_like and not stat.S_ISREG(info.st_mode):
        return None
    item = {"name": entry.name, "path": str(Path(folder) / entry.name), "dir": folder_like, "modified": int(info.st_mtime)}
    if not folder_like:
        item["size"] = info.st_size
        item["kind"] = kind_of(entry.name)
        item["ext"] = Path(entry.name).suffix.lower().lstrip(".")
        if cloud(info):
            item["cloud"] = True
    return item


def scan(folder):
    try:
        with os.scandir(folder) as entries:
            return [item for item in (entry_item(folder, entry) for entry in entries) if item]
    except PermissionError:
        raise ValueError("No access to this folder")
    except FileNotFoundError:
        raise ValueError("That place is not there any more")
    except OSError:
        raise ValueError("Could not read this folder")


def size_images(folder, items):
    sized = 0
    budget = time.monotonic() + SIZING_SECONDS
    if len(SIZED) > SIZED_MAX:
        SIZED.clear()
    for item in items:
        if item.get("kind") != "image" or item.get("cloud"):
            continue
        mark = (item["path"], item["modified"], item["size"])
        if mark not in SIZED:
            if sized >= DIMENSIONS or time.monotonic() >= budget:
                continue
            sized += 1
            SIZED[mark] = dimensions(Path(folder) / item["name"])
        if SIZED[mark]:
            item["w"], item["h"] = SIZED[mark]


def natural(item):
    parts = re.split(r"([0-9]+)", item["name"].lower())
    return [int(part) if index % 2 else part for index, part in enumerate(parts)]


def ordered(items, by="", rev=False):
    found = sorted(items, key=natural)
    if by in ORDERS:
        found.sort(key=ORDERS[by])
    if rev:
        found.reverse()
    return sorted(found, key=lambda item: not item["dir"])


def listing(raw, by="", rev=False, term="", only=None):
    folder = clean(raw, "dir")
    found = scan(folder)
    term = str(term or "").strip().lower()
    if term:
        found = [item for item in found if term in item["name"].lower()]
    if only:
        found = [item for item in found if item["dir"] or item["ext"] in only]
    found = ordered(found, by, rev)
    more = len(found) > LIMIT
    items = found[:LIMIT]
    size_images(folder, items)
    parent = folder.parent if folder.parent != folder else None
    return {
        "path": str(folder),
        "name": folder.name or str(folder),
        "parent": str(parent) if parent else "",
        "crumbs": crumbs(folder),
        "items": items,
        "more": more,
        "total": len(found),
    }


def wanted(body):
    only = body.get("only")
    return {"by": str(body.get("by") or ""), "rev": bool(body.get("rev")), "term": body.get("term"), "only": {str(ext) for ext in only} if isinstance(only, list) else None}


def known_folder(guid):
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("data1", wintypes.DWORD), ("data2", wintypes.WORD), ("data3", wintypes.WORD), ("data4", ctypes.c_ubyte * 8)]

        raw = uuid.UUID(guid)
        value = GUID(raw.fields[0], raw.fields[1], raw.fields[2], (ctypes.c_ubyte * 8).from_buffer_copy(raw.bytes[8:]))
        pointer = ctypes.c_wchar_p()
        shell = ctypes.windll.shell32
        if shell.SHGetKnownFolderPath(ctypes.byref(value), 0, None, ctypes.byref(pointer)) != 0:
            return None
        found = pointer.value
        ctypes.windll.ole32.CoTaskMemFree(pointer)
        return Path(found) if found else None
    except Exception:
        return None


FAR_WAIT = 0.3
FAR = {"names": {}, "asking": set()}


def drive_name(root):
    import ctypes

    label = ctypes.create_unicode_buffer(261)
    return label.value if ctypes.windll.kernel32.GetVolumeInformationW(root, label, 261, None, None, None, None, 0) else None


def far_names(roots):
    def ask(root):
        FAR["names"][root] = drive_name(root)
        FAR["asking"].discard(root)

    asked = []
    for root in roots:
        if root not in FAR["asking"]:
            FAR["asking"].add(root)
            asked.append(threading.Thread(target=ask, args=(root,), daemon=True))
            asked[-1].start()
    until = time.monotonic() + FAR_WAIT
    for thread in asked:
        thread.join(max(0, until - time.monotonic()))
    return {root: None if root in FAR["asking"] and root not in FAR["names"] else FAR["names"].get(root) for root in roots}


def drives():
    if sys.platform != "win32":
        return [{"id": "root", "name": "Computer", "path": "/", "icon": "drive"}]
    import ctypes

    out = []
    kernel = ctypes.windll.kernel32
    mask = kernel.GetLogicalDrives()
    system = os.environ.get("SystemDrive", "C:").upper()
    roots = {f"{chr(65 + index)}:\\": 0 for index in range(26) if mask & (1 << index)}
    roots = {root: kernel.GetDriveTypeW(root) for root in roots}
    far = far_names([root for root, kind in roots.items() if kind == 4])
    for root, kind in roots.items():
        if kind not in (2, 3, 4):
            continue
        letter = root[:2]
        label = far[root] if kind == 4 else drive_name(root)
        if label is None:
            continue
        name = label or ("This PC" if letter == system else "USB drive" if kind == 2 else "Network drive" if kind == 4 else "Local disk")
        out.append({"id": f"drive-{letter[0].lower()}", "name": f"{name} ({letter})", "path": root, "icon": "usb" if kind == 2 else "network" if kind == 4 else "drive"})
    return out


def places(essays):
    out = []
    seen = set()

    def add(ident, name, path, icon):
        if not path:
            return
        try:
            real = settled(path, True)
        except (OSError, RuntimeError):
            return
        if not real.is_dir() or os.path.normcase(str(real)) in seen:
            return
        seen.add(os.path.normcase(str(real)))
        out.append({"id": ident, "name": name, "path": str(real), "icon": icon})

    given = os.environ.get("MANICULE_HOME")
    home = Path(given) if given else Path.home()
    for ident, name, guid in KNOWN:
        add(ident, name, (None if given else known_folder(guid)) or home / name, ident)
    for variable in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if os.environ.get(variable):
            add("onedrive", "OneDrive", os.environ[variable], "cloud")
    add("essays", "Manicule", essays, "essays")
    return {"places": out, "drives": drives(), "home": str(Path.home())}


def read_recent(store):
    try:
        saved = json.loads(Path(store).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in saved if isinstance(item, dict) and isinstance(item.get("path"), str)] if isinstance(saved, list) else []


def recent(store):
    out = []
    for item in read_recent(store):
        try:
            path = clean(item["path"])
            info = path.stat()
        except (ValueError, OSError):
            continue
        entry = {"name": path.name or str(path), "path": str(path), "dir": path.is_dir(), "modified": int(info.st_mtime)}
        if not entry["dir"]:
            entry.update({"size": info.st_size, "kind": kind_of(path), "ext": path.suffix.lower().lstrip(".")})
        out.append(entry)
    return out


def remember(store, paths):
    fresh = []
    for raw in paths or []:
        try:
            fresh.append(str(clean(raw)))
        except ValueError:
            continue
    if not fresh:
        return recent(store)
    keys = {os.path.normcase(path) for path in fresh}
    kept = [item for item in read_recent(store) if os.path.normcase(item["path"]) not in keys]
    saved = [{"path": path, "at": int(time.time())} for path in fresh] + kept
    Path(store).parent.mkdir(parents=True, exist_ok=True)
    Path(store).write_text(json.dumps(saved[:RECENT_MAX], indent=1), encoding="utf-8")
    return recent(store)


def cut(value, size=40):
    text = "" if value is None else str(value)
    text = text.replace("\r", " ").replace("\n", " ").strip()
    return text if len(text) <= size else text[: size - 1] + "…"


def sheet_rows(path):
    ext = path.suffix.lower()
    if ext in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook

        book = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = book.worksheets[0]
            rows = [[cut(cell) for cell in row] for row in sheet.iter_rows(min_row=1, max_row=9, max_col=8, values_only=True)]
            total = sheet.max_row or len(rows)
            width = sheet.max_column or 0
        finally:
            book.close()
    else:
        from lib.util import decode_text

        with path.open("rb") as handle:
            data = handle.read(65536)
        if len(data) == 65536:
            data = data[: data.rfind(b"\n") + 1] or data
        lines = decode_text(data).splitlines()
        delimiter = "\t" if ext == ".tsv" else ","
        if ext != ".tsv":
            try:
                delimiter = csv.Sniffer().sniff("\n".join(lines[:20]), delimiters=",;\t|").delimiter
            except csv.Error:
                pass
        parsed = list(csv.reader(io.StringIO("\n".join(lines[:9])), delimiter=delimiter))
        rows = [[cut(cell) for cell in row[:8]] for row in parsed]
        width = max((len(row) for row in parsed), default=0)
        total = None
    rows = [row for row in rows if any(cell for cell in row)]
    return {"table": rows[:9], "cols": width, "rows": total}


def essay_lines(text):
    head, _, body = text.partition("\n---")
    if not body:
        head, body = "", text
    title = ""
    found = re.search(r"^title\s*:\s*(.+?)\s*$", head, re.M | re.I)
    if found:
        title = found.group(1)
    lines = []
    inside = False
    for line in body.splitlines():
        line = line.strip()
        if line.startswith(":::"):
            inside = line != ":::"
            continue
        if inside or line.startswith(("%%", "$$")):
            continue
        line = re.sub(r"[*_`{}\[\]]|^#+\s*|^\|.*\|$", "", line).strip()
        if line:
            lines.append(cut(line, 140))
        if len(lines) >= 14:
            break
    return {"title": cut(title, 80), "lines": lines}


def zip_head(path, name, size):
    with zipfile.ZipFile(path) as bundle, bundle.open(name) as member:
        return member.read(size)


def docx_lines(path):
    xml = zip_head(path, "word/document.xml", 400000).decode("utf-8", "replace")
    lines = []
    for paragraph in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        text = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", paragraph))
        if text.strip():
            lines.append(cut(text, 140))
        if len(lines) >= 14:
            break
    return {"title": "", "lines": lines}


def essay_preview(path, own_thumb):
    if own_thumb:
        ready = own_thumb(path)
        if ready and Path(ready).is_file():
            return "file", Path(ready)
    ext = path.suffix.lower()
    if ext in {".manicule", ".eb"}:
        text = zip_head(path, "essay.txt", 16384).decode("utf-8-sig", "replace")
        return "json", essay_lines(text)
    if ext == ".docx":
        return "json", docx_lines(path)
    with path.open("rb") as handle:
        text = handle.read(16384).decode("utf-8-sig", "replace")
    return "json", essay_lines(text)


def picture(path, box):
    from PIL import Image, ImageOps

    with Image.open(path) as image:
        image.draft("RGB", (box * 2, box * 2))
        image = ImageOps.exif_transpose(image)
        image.thumbnail((box, box))
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "transparency" in image.info or image.mode in ("LA", "P", "PA") else "RGB")
        out = io.BytesIO()
        image.save(out, "PNG" if image.mode == "RGBA" else "JPEG", quality=84)
        return out.getvalue(), "image/png" if image.mode == "RGBA" else "image/jpeg"


def pdf_page(path, box):
    import pymupdf

    with PDF_LOCK, pymupdf.open(path) as doc:
        if not doc.page_count:
            raise ValueError("Empty PDF")
        page = doc[0]
        scale = box / max(page.rect.width, page.rect.height, 1)
        return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png"), "image/png"


def prune(cache, keep=1600):
    try:
        files = sorted(cache.iterdir(), key=lambda file: file.stat().st_mtime)
    except OSError:
        return
    for file in files[: max(0, len(files) - keep)]:
        try:
            file.unlink()
        except OSError:
            pass


def thumb(raw, box, cache, own_thumb=None):
    path = clean(raw, "file")
    info = path.stat()
    if cloud(info):
        raise ValueError("Only in the cloud")
    box = max(48, min(900, int(box or 320)))
    kind = kind_of(path)
    if path.suffix.lower() == ".svg":
        if info.st_size > 2_000_000:
            raise ValueError("Too big")
        return path.read_bytes(), "image/svg+xml"
    cache = Path(cache)
    key = hashlib.sha1(f"{os.path.normcase(str(path))}|{info.st_mtime_ns}|{info.st_size}|{box}".encode("utf-8")).hexdigest()[:24]
    for suffix, mime in ((".jpg", "image/jpeg"), (".png", "image/png"), (".json", "application/json")):
        made = cache / f"{key}{suffix}"
        if made.is_file():
            return made.read_bytes(), mime
    if kind == "image":
        body, mime = picture(path, box)
    elif kind == "pdf":
        body, mime = pdf_page(path, box)
    elif path.suffix.lower() in SHEETS:
        body, mime = json.dumps(sheet_rows(path)).encode("utf-8"), "application/json"
    elif kind in {"essay", "doc"}:
        how, made = essay_preview(path, own_thumb)
        if how == "file":
            return made.read_bytes(), "image/webp" if made.suffix == ".webp" else "image/png"
        body, mime = json.dumps({"page": made}).encode("utf-8"), "application/json"
    else:
        raise ValueError("No preview")
    cache.mkdir(parents=True, exist_ok=True)
    suffix = {"image/jpeg": ".jpg", "image/png": ".png"}.get(mime, ".json")
    (cache / f"{key}{suffix}").write_bytes(body)
    if len(key) and key[0] == "0":
        prune(cache)
    return body, mime


def read_file(raw):
    path = clean(raw, "file")
    info = path.stat()
    if info.st_size > BYTES_CAP:
        raise ValueError("That file is too big")
    return path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream", path.name


def local(handler):
    port = handler.server.server_address[1]
    host = (handler.headers.get("Host") or "").lower()
    if host not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
        return False
    return (handler.headers.get("Sec-Fetch-Site") or "same-origin") in {"same-origin", "none"}


def asked(url):
    query = parse_qs(urlparse(url).query)
    return (query.get("path") or [""])[0], (query.get("box") or ["320"])[0]
