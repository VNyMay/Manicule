import json
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import record
from lib.parse import NO_BODY, SETTINGS, compile_text

FENCE = re.compile(r"^(`{3,}|~{3,})\s*([^`\s]*)\s*$")
DIRECTIVE = re.compile(r"^:::\s*([A-Za-z][\w-]*)\b")
OPTION = re.compile(r"^([A-Za-z][\w-]*)[ \t]*:(?!//)[ \t]*(.*)$")
CLOSER = re.compile(r"^:::\s*(?:end\b.*|/[\w-]*)?\s*$", re.I)
HEADING = re.compile(r"^(#{1,3})(?=[A-Z])(.+)$")
IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*(\{[^}]*\})?\s*$")
PICTURE_TAIL = re.compile(r"\.(png|jpe?g|gif|webp|svg|bmp|tiff?|heic)$", re.I)
WHERE = re.compile(r"^[^:]*:(\d+):\s*(.*)$")
ZERO = dict.fromkeys(map(ord, "​‌‍⁠﻿"))
PICTURE_KEYS = ("src", "file", "path", "image", "picture")
QUIET = ("picture to add:", "it will look blurry", "is never mentioned in the text", "downloading font")
NAME = "AI document.txt"
UNTITLED = "Untitled document"


def kinds(app):
    folder = Path(app.ROOT) / "ai" / "prompts"
    try:
        listed = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in listed if (folder / f"{item['id']}.txt").is_file()]


def file_name(item):
    if item["id"] == "general":
        return "Manicule guide.txt"
    if item["id"] == "everything":
        return "Manicule full guide.txt"
    return f"Manicule {item['name']} guide.txt"


def prompt(app, ident):
    item = next((entry for entry in kinds(app) if entry["id"] == ident), None)
    if item is None:
        raise ValueError("Unknown guide")
    text = (Path(app.ROOT) / "ai" / "prompts" / f"{ident}.txt").read_text(encoding="utf-8")
    folder = Path(app.DATA) / "ai"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / file_name(item)
    if not target.is_file() or target.read_text(encoding="utf-8") != text:
        target.write_text(text, encoding="utf-8", newline="\n")
    return {**item, "file": target.name, "path": str(target), "text": text}


def can_copy_files():
    if sys.platform in ("win32", "darwin"):
        return True
    return bool(shutil.which("wl-copy") or shutil.which("xclip"))


def copy_files(paths):
    paths = [str(Path(path).resolve()) for path in paths]
    if sys.platform == "win32":
        return windows_clip(paths)
    if sys.platform == "darwin":
        script = "set the clipboard to (POSIX file " + json.dumps(paths[0]) + ")"
        subprocess.run(["osascript", "-e", script], check=True, capture_output=True, timeout=10)
        return
    uris = "\n".join(Path(path).as_uri() for path in paths).encode("utf-8")
    if shutil.which("wl-copy"):
        subprocess.run(["wl-copy", "--type", "text/uri-list"], input=uris, check=True, timeout=10)
    elif shutil.which("xclip"):
        subprocess.Popen(["xclip", "-selection", "clipboard", "-t", "text/uri-list"], stdin=subprocess.PIPE).communicate(uris, timeout=10)
    else:
        raise ValueError("Not available on this computer")


def windows_clip(paths):
    import ctypes
    from ctypes import wintypes as wt

    kernel = ctypes.windll.kernel32
    user = ctypes.windll.user32
    kernel.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
    kernel.GlobalAlloc.restype = wt.HGLOBAL
    kernel.GlobalLock.argtypes = [wt.HGLOBAL]
    kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalUnlock.argtypes = [wt.HGLOBAL]
    kernel.GlobalFree.argtypes = [wt.HGLOBAL]
    user.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
    user.CreateWindowExW.restype = wt.HWND
    user.DestroyWindow.argtypes = [wt.HWND]
    user.OpenClipboard.argtypes = [wt.HWND]
    user.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    user.SetClipboardData.restype = wt.HANDLE
    user.RegisterClipboardFormatW.argtypes = [wt.LPCWSTR]
    user.RegisterClipboardFormatW.restype = wt.UINT

    def put(kind, data):
        handle = kernel.GlobalAlloc(0x0042, len(data))
        if not handle:
            raise OSError("Could not copy")
        target = kernel.GlobalLock(handle)
        ctypes.memmove(target, data, len(data))
        kernel.GlobalUnlock(handle)
        if not user.SetClipboardData(kind, handle):
            kernel.GlobalFree(handle)
            raise OSError("Could not copy")

    owner = user.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, wt.HWND(-3), None, None, None)
    try:
        for _ in range(40):
            if user.OpenClipboard(owner):
                break
            time.sleep(0.025)
        else:
            raise OSError("The clipboard is busy")
        try:
            user.EmptyClipboard()
            names = ("\0".join(paths) + "\0\0").encode("utf-16-le")
            put(15, struct.pack("<IiiII", 20, 0, 0, 0, 1) + names)
            put(user.RegisterClipboardFormatW("Preferred DropEffect"), struct.pack("<I", 1))
        finally:
            user.CloseClipboard()
    finally:
        if owner:
            user.DestroyWindow(owner)


def document_like(lines):
    score = 0
    for line in lines:
        stripped = line.strip()
        if DIRECTIVE.match(stripped) or stripped == "---":
            score += 2
        elif stripped.startswith("# ") or OPTION.match(stripped) and OPTION.match(stripped).group(1).lower() in SETTINGS:
            score += 1
    return score


def extract(reply):
    text = str(reply or "").replace("\r\n", "\n").replace("\r", "\n").translate(ZERO)
    lines = text.split("\n")
    best, i = None, 0
    while i < len(lines):
        found = FENCE.match(lines[i].strip())
        if not found:
            i += 1
            continue
        mark, depth, end = found.group(1), 0, None
        for j in range(i + 1, len(lines)):
            inner = FENCE.match(lines[j].strip())
            if not inner or inner.group(1)[0] != mark[0] or len(inner.group(1)) < len(mark):
                continue
            if inner.group(2):
                depth += 1
            elif depth:
                depth -= 1
            else:
                end = j
                break
        body = lines[i + 1 : end if end is not None else len(lines)]
        rank = (document_like(body), len(body))
        if rank[0] and (best is None or rank > best[0]):
            best = (rank, body)
        i = (end if end is not None else len(lines)) + 1
    if best:
        return "\n".join(best[1]).strip("\n") + "\n", []
    start = settings_start(lines)
    if start is None:
        return text.strip("\n") + "\n", []
    chatter = any(line.strip() for line in lines[:start])
    return "\n".join(lines[start:]).strip("\n") + "\n", ["Send the whole file in one code block, with nothing else inside it"] if chatter else []


def settings_start(lines):
    for index, line in enumerate(lines):
        found = OPTION.match(line.strip())
        if found and found.group(1).lower() in SETTINGS and not line[:1].isspace():
            return index
    return None


def humane(value):
    text = str(value).strip().strip("\"'[]{}<>()")
    if re.search(r"[\\/]", text) or PICTURE_TAIL.search(text):
        text = re.split(r"[\\/]", text)[-1]
        text = PICTURE_TAIL.sub("", text)
        text = re.sub(r"[_-]+", " ", text)
    text = re.sub(r"\s+", " ", re.sub(r"^(?:picture|image|photo|insert|add)\s*:\s*", "", text, flags=re.I)).strip()
    return text[:1].upper() + text[1:] if text else ""



def exists(value, folder):
    text = str(value).strip().strip("\"'")
    if not text or folder is None:
        return False
    path = Path(text)
    try:
        return (path if path.is_absolute() else Path(folder) / path).is_file()
    except (OSError, ValueError):
        return False


def repair(text, folder=None):
    fixes = []
    lines = text.replace("\r\n", "\n").split("\n")
    start = next((index for index, line in enumerate(lines) if line.strip()), None)
    if start is not None and lines[start].strip() == "---":
        after = next((index for index in range(start + 1, len(lines)) if lines[index].strip()), None)
        if after is not None and settings_start([lines[after]]) is not None:
            del lines[start]
            fixes.append("Do not put a --- line before the settings")
    lines = edges(lines, fixes)
    lines = settings_end(lines, fixes)
    lines = closed(lines, fixes)
    lines = pictures(lines, folder, fixes)
    return "\n".join(lines).strip("\n") + "\n", list(dict.fromkeys(fixes))


def edges(lines, fixes):
    out, fence, block = [], None, None
    for line in lines:
        stripped = line.strip()
        if fence:
            out.append(line)
            if FENCE.match(stripped) and stripped.startswith(fence) and not FENCE.match(stripped).group(2):
                fence = None
            continue
        if block is None and FENCE.match(stripped) and FENCE.match(stripped).group(2):
            fence = FENCE.match(stripped).group(1)
            out.append(line)
            continue
        if stripped.startswith(":::"):
            if CLOSER.match(stripped) and stripped != ":::":
                fixes.append("Close every block with a line holding only :::")
                stripped = ":::"
            elif line != stripped:
                fixes.append("Start every ::: line at the left edge")
            out.append(stripped)
            found = DIRECTIVE.match(stripped)
            if stripped == ":::":
                block = None
            elif found and found.group(1).lower() not in NO_BODY:
                block = found.group(1).lower()
            continue
        heading = HEADING.match(line)
        if block is None and heading and not line.startswith("#!"):
            fixes.append("Put a space after the # of a heading")
            line = f"{heading.group(1)} {heading.group(2)}"
        out.append(line)
    return out


def settings_end(lines, fixes):
    start = next((index for index, line in enumerate(lines) if line.strip() and not line.strip().startswith("%%")), None)
    if start is None or settings_start([lines[start]]) is None:
        return lines
    end = start
    while end < len(lines) and (OPTION.match(lines[end]) or lines[end].strip().startswith("%%") or (lines[end][:1].isspace() and lines[end].strip())):
        end += 1
    look = end
    while look < len(lines) and not lines[look].strip():
        look += 1
    if look < len(lines) and lines[look].strip() == "---":
        return lines
    fixes.append("End the settings with a line holding only ---")
    return lines[:end] + ["---"] + lines[end:]


def closed(lines, fixes):
    out, opened = [], None
    for line in lines:
        stripped = line.strip()
        found = DIRECTIVE.match(stripped) if not line[:1].isspace() else None
        if found and found.group(1).lower() not in NO_BODY:
            if opened is not None:
                close_at(out, opened)
                fixes.append("Close every block with a line holding only :::")
            opened = len(out)
        elif stripped == ":::":
            opened = None
        out.append(line)
    if opened is not None:
        close_at(out, opened)
        fixes.append("Close every block with a line holding only :::")
    return out


def close_at(out, opened):
    body = out[opened + 1 :]
    if "---" not in [line.strip() for line in body]:
        run = 0
        while run < len(body) and OPTION.match(body[run].strip()) and body[run].strip():
            run += 1
        if run and run < len(body):
            out.insert(opened + 1 + run, ":::")
            return
    at = len(out)
    for index in range(opened + 1, len(out)):
        if re.match(r"^#{1,3} ", out[index]) and index > opened + 1 and not out[index - 1].strip():
            at = index
            break
    while at > opened + 1 and not out[at - 1].strip():
        at -= 1
    out.insert(at, ":::")


def pictures(lines, folder, fixes):
    out, index, count = [], 0, 0
    while index < len(lines):
        line = lines[index]
        found = DIRECTIVE.match(line.strip())
        image = IMAGE.match(line.strip())
        if found and found.group(1).lower() == "figure" and not line[:1].isspace():
            end = next((j for j in range(index + 1, len(lines)) if lines[j].strip() == ":::"), len(lines))
            body, changed = figure(lines[index + 1 : end], folder)
            if changed:
                fixes.append("Use slot: with a short name for every picture, never a file path")
            out += [line, *body]
            index = end
            continue
        if image and not exists(image.group(2), folder):
            count += 1
            name = humane(image.group(2)) or image.group(1) or f"Picture {count}"
            width = re.search(r"width=([\w.%]+)", image.group(3) or "")
            ident = re.search(r"#([A-Za-z][\w-]*)", image.group(3) or "")
            out += [":::figure", f"slot: {name}", *([f"caption: {image.group(1)}"] if image.group(1).strip() else []), *([f"id: {ident.group(1)}"] if ident else []), *([f"width: {width.group(1)}"] if width else []), ":::"]
            fixes.append("Use slot: with a short name for every picture, never a file path")
            index += 1
            continue
        out.append(line)
        index += 1
    return out


def figure(body, folder):
    keys = [(OPTION.match(line.strip()), line) for line in body]
    has_slot = any(found and found.group(1).lower() == "slot" for found, _ in keys)
    caption = next((found.group(2) for found, _ in keys if found and found.group(1).lower() == "caption"), "")
    picture = next(((found, line) for found, line in keys if found and found.group(1).lower() in PICTURE_KEYS), None)
    if picture and picture[0].group(1).lower() in ("src", "file", "path") and exists(picture[0].group(2), folder):
        return body, False
    if has_slot and not picture:
        return body, False
    name = humane(picture[0].group(2)) if picture else ""
    name = name or re.sub(r"[.:]+$", "", caption).strip()[:60] or "Picture"
    kept = [line for found, line in keys if not (found and found.group(1).lower() in PICTURE_KEYS)]
    return ([] if has_slot else [f"slot: {name}"]) + kept, True


def slots(text):
    found, inside = [], False
    for line in text.split("\n"):
        stripped = line.strip()
        if DIRECTIVE.match(stripped) and stripped.lower().startswith(":::figure"):
            inside = True
        elif stripped == ":::":
            inside = False
        elif inside and re.match(r"^slot\s*:", stripped, re.I):
            found.append(stripped.split(":", 1)[1].strip())
    return found


def problems(report, text):
    rows = text.split("\n")
    found = []
    for kind, items in (("error", report.errors), ("warning", report.warnings)):
        for item in items:
            match = WHERE.match(item)
            number, message = (int(match.group(1)), match.group(2)) if match else (0, item.split(": ", 1)[-1])
            if kind == "warning" and any(word in message for word in QUIET):
                continue
            quoted = rows[number - 1].strip()[:70] if 0 < number <= len(rows) else ""
            found.append({"kind": kind, "line": number, "text": quoted, "message": message})
    return found


def message(found, fixes):
    if not found and not fixes:
        return ""
    parts = ["Manicule checked your file. Please fix these points and send the whole file again, in one code block:"]
    for item in found:
        where = f"Line {item['line']}" + (f" ({item['text']})" if item["text"] else "") if item["line"] else "The file"
        parts.append(f"- {where}: {item['message']}")
    if fixes:
        if found:
            parts.append("")
        parts.append("Manicule already fixed these, but please avoid them next time:" if found else "Manicule fixed these small mistakes. Please avoid them next time:")
        parts += [f"- {fix}" for fix in fixes]
    return "\n".join(parts) + "\n"


def title_of(text):
    head = text.partition("\n---")[0]
    found = re.search(r"^title[ \t]*:[ \t]*(.+?)[ \t]*$", head, re.M)
    return found.group(1).strip() if found else ""


def check(app, reply):
    text, fixes = extract(reply)
    folder = Path(app.ESSAYS)
    text, more = repair(text, folder)
    fixes += more
    from io import StringIO
    from contextlib import redirect_stdout

    with redirect_stdout(StringIO()):
        report = compile_text(folder / NAME, text, True)[4]
    found = problems(report, text)
    return {
        "text": text,
        "title": title_of(text),
        "fixes": fixes,
        "problems": found,
        "errors": sum(1 for item in found if item["kind"] == "error"),
        "slots": slots(text),
        "message": message(found, fixes),
        "words": len(text.split()),
    }


def words(app, path, text):
    from io import StringIO
    from contextlib import redirect_stdout

    try:
        with redirect_stdout(StringIO()):
            body = compile_text(Path(path), text, True)[2]
        return app.build.word_count(body)
    except Exception:
        return 0


def create(app, reply):
    checked = check(app, reply)
    text = checked["text"]
    folder = Path(app.ESSAYS)
    folder.mkdir(parents=True, exist_ok=True)
    stem = app.title_stem(text) or UNTITLED
    path = folder / f"{stem}.txt"
    number = 2
    while path.exists() or record.path_for(path).exists():
        path = folder / f"{stem} {number}.txt"
        number += 1
    path.write_text(text, encoding="utf-8")
    app.fresh_versions(path)
    plain = record.tidy(text)
    record.append(path, {"kind": "open", "words": 0, "delta": 0, "detail": {"text": ""}})
    chars = len(plain.encode("utf-16-le")) // 2
    detail = {"chars": chars, "ops": [[0, 0, plain, 0, 0]], "sum": record.crc(record.units(plain)), "from": "ai"}
    record.append(path, {"kind": "paste", "words": words(app, path, plain), "delta": chars, "detail": detail})
    app.anchor.nudge(path, "paste")
    app.STATE.open(path)
    return {**app.STATE.snapshot(), "slots": checked["slots"]}


def answer(app, handler, route, body):
    import browse

    if not browse.local(handler):
        return {"error": "Not allowed"}, 403
    try:
        if route == "/api/ai_kinds":
            return {"items": kinds(app), "files": can_copy_files()}, 200
        if route == "/api/ai_prompt":
            return prompt(app, str(body.get("id") or "general")), 200
        if route == "/api/ai_copy_file":
            made = prompt(app, str(body.get("id") or "general"))
            copy_files([made["path"]])
            return {"ok": True, "file": made["file"]}, 200
        if route == "/api/ai_check":
            return check(app, str(body.get("text") or "")[:2_000_000]), 200
        if route == "/api/ai_open":
            return create(app, str(body.get("text") or "")[:2_000_000]), 200
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return {"error": app.plain_error(error)}, 200
    return {"error": "Unknown"}, 404
