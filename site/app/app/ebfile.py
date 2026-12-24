import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
import zlib
from pathlib import Path, PurePosixPath

import anchor
import maphistory
import record

STUDIO = Path(__file__).resolve().parent
FOLDERS = ("images", "data", "assets")
LINKED = "linked"
REQUIRED = ("manifest.json", "essay.txt", "board.json", "record.jsonl", "seal.json")
SPECIAL = ("essay.txt", "record.jsonl")
BOARD = {"version": 1, "nodes": [], "inbox": []}
LIMIT = 2_000_000_000
EXTENSION = ".manicule"
EXTENSIONS = (EXTENSION, ".eb")
NOT_OURS = "This is not a Manicule file"
DAMAGED = "This file is damaged"
TOO_LARGE = "This file would be too large to open"
SYSTEM = ("/etc", "/bin", "/sbin", "/usr", "/lib", "/lib64", "/boot", "/dev", "/proc", "/sys", "/System", "/Library", "/private/etc", "/root")
WINDOWS = ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData")


class Missing(ValueError):
    def __init__(self, problems):
        self.problems = problems
        names = [PurePosixPath(key.replace("\\", "/")).name or key for key, _ in problems]
        gone = all(reason == "missing" for _, reason in problems)
        more = f" and {len(names) - 1} more" if len(names) > 1 else ""
        verb = ("is" if len(names) == 1 else "are") + " missing" if gone else "can't be included"
        super().__init__(f"{names[0]}{more} {verb}")


class Damaged(ValueError):
    pass


def opened(path):
    try:
        return zipfile.ZipFile(path)
    except (zipfile.BadZipFile, NotImplementedError, UnicodeDecodeError):
        raise ValueError(NOT_OURS) from None


def chunks(bundle, name):
    try:
        with bundle.open(name) as reader:
            while chunk := reader.read(1 << 20):
                yield chunk
    except (OSError, EOFError, RuntimeError, zipfile.BadZipFile, zlib.error):
        raise Damaged(DAMAGED) from None


def is_bundle(path):
    return Path(path).suffix.lower() in EXTENSIONS


def waiting(bundle, essays):
    bundle = Path(bundle)
    stem = clean_stem(bundle.stem)
    return not bundle.with_suffix(".txt").exists() and not (Path(essays) / stem / f"{stem}.txt").exists()


def title(path):
    try:
        with opened(path) as bundle:
            manifest = load_json(b"".join(chunks(bundle, "manifest.json")))
    except (OSError, KeyError, ValueError):
        return ""
    found = manifest.get("title") if manifest else ""
    return found.strip() if isinstance(found, str) else ""


def retire(old, fresh):
    old = Path(old)
    if not old.is_file() or not verify(fresh)["ok"]:
        return None
    target = old.with_name(f"{old.name}.old")
    number = 2
    while target.exists():
        target = old.with_name(f"{old.stem} {number}{old.suffix}.old")
        number += 1
    try:
        os.rename(old, target)
    except OSError:
        return None
    return target


def sidecars(essay):
    essay = Path(essay)
    return {
        "board.json": essay.with_name(f"{essay.stem}.board.json"),
        "evidence": essay.with_name(f"{essay.stem}.evidence"),
        "linked": essay.with_name(f"{essay.stem}.linked"),
        "record.jsonl": record.path_for(essay),
        "maps.jsonl": essay.with_name(f"{essay.stem}.maps.jsonl"),
        "received.json": essay.with_name(f"{essay.stem}.received.json"),
    }


def receive(eb_path, essay, checked):
    note = {"from": str(Path(eb_path).resolve()), "name": Path(eb_path).name, "verify": checked}
    sidecars(essay)["received.json"].write_text(json.dumps(note, ensure_ascii=False), encoding="utf-8")


def received(essay):
    if not essay:
        return None
    marker = sidecars(essay)["received.json"]
    if not marker.is_file():
        return None
    note = load_json(marker.read_text(encoding="utf-8", errors="replace")) or {}
    source = Path(str(note.get("from") or ""))
    checked = verify(source) if note.get("from") and source.is_file() else note.get("verify")
    if not isinstance(checked, dict):
        checked = {"ok": False, "code": "", "reasons": ["This copy could not be checked"]}
    return {"name": str(note.get("name") or ""), "verify": checked}


def app_version():
    try:
        return (STUDIO / "version.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def dumps(data):
    return json.dumps(data, indent=1, ensure_ascii=False).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_stream(parts):
    hashed = hashlib.sha256()
    for chunk in parts:
        hashed.update(chunk)
    return hashed.hexdigest()


def engine():
    folder = str(STUDIO.parent / "engine")
    if folder not in sys.path:
        sys.path.insert(0, folder)


def essay_title(text, fallback):
    head = re.split(r"^---[ \t]*$", text.replace("\r\n", "\n"), maxsplit=1, flags=re.M)[0]
    match = re.search(r"^title:(.*)$", head, flags=re.M)
    engine()
    from lib.inline import plain

    title = plain(match.group(1), math="text") if match else ""
    return title or fallback


def assets(essay, text):
    folder = essay.parent
    alone = not any(other != essay and not other.name.startswith(".") for other in folder.glob("*.txt"))
    for name in FOLDERS:
        base = folder / name
        if not base.is_dir() or base.is_symlink():
            continue
        for file in sorted(base.rglob("*")):
            relative = file.relative_to(folder).as_posix()
            if file.is_file() and not file.is_symlink() and (alone or relative in text):
                yield relative, file


def references(essay, text):
    engine()
    from lib.parse import compile_text

    return compile_text(essay, text, True)[0].bases.seen


def system_roots():
    if sys.platform == "win32":
        return [Path(os.environ[name]) for name in WINDOWS if os.environ.get(name)]
    return [Path(name) for name in SYSTEM]


def junction(path):
    return path.is_symlink() or bool(getattr(os.path, "isjunction", lambda _: False)(path))


def barred(found, folder):
    found = Path(found)
    home = Path.home()
    real = found.resolve()
    if real in {home, Path(real.anchor)} or not real.is_file():
        return True
    places = (real, Path(os.path.abspath(found)))
    if any(place == root or root in place.parents for place in places for root in system_roots()):
        return True
    trusted = {folder, *folder.parents, home, *home.parents}
    current = Path(found.anchor)
    for part in found.parts[1:]:
        current = current.parent if part == ".." else current / part
        if current not in trusted and junction(current):
            return True
    return False


def readable(path):
    try:
        with open(path, "rb") as handle:
            handle.read(1)
    except OSError:
        return False
    return True


def gather(essay, text, packed):
    folder = essay.parent
    links, linked, problems, numbers = {}, {}, {}, {}
    for key, found in references(essay, text):
        if not key or key in links or key in problems:
            continue
        if found is None:
            problems[key] = "missing"
            continue
        place = Path(os.path.abspath(found))
        relative = place.relative_to(folder).as_posix() if folder in place.parents else None
        if relative in packed:
            if key != relative:
                links[key] = relative
            continue
        if barred(found, folder) or not readable(found):
            problems[key] = "blocked"
            continue
        real = Path(found).resolve()
        if real not in numbers:
            numbers[real] = f"{LINKED}/{len(numbers) + 1}/{leaf(real.name)}"
            linked[numbers[real]] = real
        links[key] = numbers[real]
    return links, linked, list(problems.items())


def replace(temp, target):
    for attempt in range(20):
        try:
            os.replace(temp, target)
            return
        except PermissionError:
            time.sleep(0.05)
    os.replace(temp, target)


def pack(essay_path, out_path, anyway=False):
    essay = Path(essay_path).resolve()
    out = Path(out_path)
    raw = essay.read_bytes()
    text = raw.decode("utf-8-sig", "replace")
    essay_sha = sha(raw)
    paths = sidecars(essay)
    if paths["received.json"].is_file():
        raise ValueError("A file you received cannot be shared again")
    extra = dict(assets(essay, text))
    links, linked, problems = gather(essay, text, set(extra))
    if problems and not anyway:
        raise Missing(problems)
    extra.update(linked)
    if paths["evidence"].is_dir():
        for file in sorted(paths["evidence"].rglob("*")):
            if file.is_file() and not file.is_symlink():
                extra[f"evidence/{file.relative_to(paths['evidence']).as_posix()}"] = file
    if len(raw) + sum(file.stat().st_size for file in extra.values()) > LIMIT:
        raise ValueError(TOO_LARGE)
    with anchor.GUARD:
        anchor.now(essay)
        known = record.events(record.read(paths["record.jsonl"]))
        log = record.append(essay, {"kind": "milestone", "words": known[-1].get("words", 0) if known else 0, "delta": 0, "detail": {"sealed": essay_sha, "text": text}}, log=True)[1]
    state = record.check(log.decode("utf-8", "replace"))
    stamps = anchor.final(state["head"])
    board = paths["board.json"].read_bytes() if paths["board.json"].is_file() else dumps(BOARD)
    files = {"essay.txt": raw, "board.json": board, "record.jsonl": log, **extra}
    maphistory.settle(essay)
    if paths["maps.jsonl"].is_file():
        files["maps.jsonl"] = paths["maps.jsonl"].read_bytes()
    manifest = {"format": "eb", "version": 1, "title": essay_title(text, essay.stem), "created": stamp(), "app": app_version()}
    if links:
        manifest["links"] = dict(sorted(links.items()))
    files["manifest.json"] = dumps(manifest)
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_name(f".{out.name}.saving")
    hashes = {}
    try:
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as bundle:
            for name, content in files.items():
                if isinstance(content, Path):
                    bundle.write(content, name)
                    with open(content, "rb") as handle:
                        hashes[name] = sha_stream(iter(lambda: handle.read(1 << 20), b""))
                else:
                    bundle.writestr(name, content)
                    hashes[name] = sha(content)
            seal = {
                "head": state["head"],
                "events": state["count"],
                "sealed": stamp(),
                "essay_sha256": essay_sha,
                "code": record.code(state["head"]),
                "files": dict(sorted(hashes.items())),
                "stamps": stamps,
            }
            bundle.writestr("seal.json", dumps(seal))
        replace(temp, out)
    finally:
        temp.unlink(missing_ok=True)
    return seal


def safe(name):
    if not name or "\\" in name or ":" in name or "\0" in name or name.startswith("/"):
        return False
    return all(part not in {"", ".", ".."} for part in PurePosixPath(name.rstrip("/")).parts)


def leaf(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).rstrip(" .") or "file"


def clean_stem(stem):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "", stem).strip(" .") or "Document"


def destination(name, stem):
    if name == "essay.txt":
        return f"{stem}.txt"
    if name == "board.json":
        return f"{stem}.board.json"
    if name == "record.jsonl":
        return f"{stem}.record.jsonl"
    if name == "maps.jsonl":
        return f"{stem}.maps.jsonl"
    top, _, rest = name.partition("/")
    if top == "evidence" and rest:
        return f"{stem}.evidence/{rest}"
    if top == LINKED and re.fullmatch(r"\d+/[^/]+", rest):
        return f"{stem}.linked/{rest}"
    if top in FOLDERS and rest:
        return name
    return None


def unique_folder(parent, stem):
    folder = parent / stem
    number = 2
    while folder.exists():
        folder = parent / f"{stem} ({number})"
        number += 1
    return folder


def unpack(eb_path, dest_parent):
    source = Path(eb_path)
    parent = Path(dest_parent)
    stem = clean_stem(source.stem)
    with opened(source) as bundle:
        infos = bundle.infolist()
        if any(not safe(info.filename) for info in infos):
            raise ValueError("This file is not safe to open")
        names = {info.filename for info in infos}
        if "essay.txt" not in names or "manifest.json" not in names:
            raise ValueError(NOT_OURS)
        manifest = load_json(b"".join(chunks(bundle, "manifest.json"))) or {}
        if manifest.get("format") != "eb":
            raise ValueError(NOT_OURS)
        if sum(info.file_size for info in infos) > LIMIT:
            raise ValueError("This file is too large to open")
        parent.mkdir(parents=True, exist_ok=True)
        temp = Path(tempfile.mkdtemp(prefix=".opening-", dir=parent))
        try:
            root = temp.resolve()
            for info in infos:
                relative = None if info.is_dir() else destination(info.filename, stem)
                if relative is None:
                    continue
                target = (temp / relative).resolve()
                if root not in target.parents:
                    raise ValueError("This file is not safe to open")
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with open(target, "wb") as writer:
                        writer.writelines(chunks(bundle, info))
                except Damaged:
                    if info.filename == "essay.txt":
                        raise
                    target.unlink()
            links = carried(manifest.get("links"), names, stem)
            if links:
                mapped = temp / f"{stem}.linked" / "map.json"
                mapped.parent.mkdir(parents=True, exist_ok=True)
                mapped.write_bytes(dumps(links))
            folder = unique_folder(parent, stem)
            replace(temp, folder)
        except BaseException:
            shutil.rmtree(temp, ignore_errors=True)
            raise
    return folder / f"{stem}.txt"


def carried(links, names, stem):
    kept = {}
    for key, value in links.items() if isinstance(links, dict) else ():
        if isinstance(key, str) and isinstance(value, str) and value in names and value.partition("/")[0] in (LINKED, *FOLDERS) and destination(value, stem):
            kept[key] = value
    return kept


def load_json(data):
    try:
        found = json.loads(data) if data is not None else None
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def verify(eb_path):
    try:
        bundle = opened(eb_path)
    except (OSError, ValueError):
        return {"ok": False, "code": "", "reasons": [NOT_OURS]}
    reasons = []
    with bundle:
        names = {info.filename for info in bundle.infolist() if not info.is_dir()}
        if any(not safe(name) for name in bundle.namelist()):
            reasons.append("The file contains unsafe paths")
        reasons += [f"{name} is missing" for name in REQUIRED if name not in names]

        def whole(name, take):
            try:
                return take(chunks(bundle, name))
            except Damaged:
                if f"{name} is damaged" not in reasons:
                    reasons.append(f"{name} is damaged")

        def read(name):
            return whole(name, b"".join) if name in names else None

        manifest = load_json(read("manifest.json"))
        if manifest is not None and manifest.get("format") != "eb":
            reasons.append(NOT_OURS)
        seal = load_json(read("seal.json")) or {}
        essay = read("essay.txt")
        log = read("record.jsonl")
        text = log.decode("utf-8", "replace") if log is not None else None
        state = record.check(text) if text is not None else None
        if state and not state["ok"]:
            reasons.append(f"The writing record is broken at line {state['bad']}")
        if state and seal and (state["head"] != seal.get("head") or state["count"] != seal.get("events")):
            reasons.append("The writing record does not match this copy")
        if not seal and "seal.json" in names:
            reasons.append("The verification code is missing")
        if seal and str(seal.get("code")) not in record.codes(seal.get("head")):
            reasons.append("The verification code does not match this copy")
        if essay is not None and seal:
            essay_sha = sha(essay)
            final = record.events(text)[-1:] if text else []
            detail = final[0].get("detail") if final else None
            if essay_sha != seal.get("essay_sha256"):
                reasons.append("The document was edited after it was shared")
            elif not isinstance(detail, dict) or detail.get("sealed") != essay_sha:
                reasons.append("The writing record goes on after it was shared")
        sealed = seal.get("files") if isinstance(seal.get("files"), dict) else None
        if sealed is not None:
            for name, value in sealed.items():
                if name in SPECIAL:
                    continue
                if name not in names:
                    if name not in REQUIRED:
                        reasons.append(f"{name} is missing")
                    continue
                if whole(name, sha_stream) not in (None, value):
                    reasons.append(f"{name} was changed after it was shared")
            reasons += [f"{name} was added after it was shared" for name in sorted(names - set(sealed) - {"seal.json"})]
        elif seal:
            reasons.append("The list of files is missing")
        outside = [item for item in seal.get("stamps") or [] if isinstance(item, dict)] if isinstance(seal.get("stamps"), list) else []
        timed = anchor.assess(record.events(text) if text else [], bool(state and state["ok"]), outside)
        if timed["bad"] or any(item.get("head") != seal.get("head") for item in outside):
            reasons.append("A date confirmed online does not match")
    head = state["head"] if state else seal.get("head", "")
    code = seal["code"] if str(seal.get("code")) in record.codes(head) else record.code(head)
    return {"ok": not reasons, "code": code, "reasons": reasons, "stamps": timed}
