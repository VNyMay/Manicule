import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

import anchor
import record

STUDIO = Path(__file__).resolve().parent
FOLDERS = ("images", "data", "assets")
REQUIRED = ("manifest.json", "essay.txt", "board.json", "record.jsonl", "seal.json")
SPECIAL = ("essay.txt", "record.jsonl")
BOARD = {"version": 1, "nodes": [], "inbox": []}
LIMIT = 2_000_000_000
EXTENSION = ".manicule"
EXTENSIONS = (EXTENSION, ".eb")
NOT_OURS = "This is not a Manicule file"


def is_bundle(path):
    return Path(path).suffix.lower() in EXTENSIONS


def waiting(bundle, essays):
    bundle = Path(bundle)
    stem = clean_stem(bundle.stem)
    return not bundle.with_suffix(".txt").exists() and not (Path(essays) / stem / f"{stem}.txt").exists()


def title(path):
    try:
        with zipfile.ZipFile(path) as bundle:
            manifest = load_json(bundle.read("manifest.json"))
    except (OSError, KeyError, zipfile.BadZipFile):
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
        "record.jsonl": record.path_for(essay),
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
        checked = {"ok": False, "code": "", "reasons": ["The seal could not be checked"]}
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


def sha_stream(handle):
    hashed = hashlib.sha256()
    for chunk in iter(lambda: handle.read(1 << 20), b""):
        hashed.update(chunk)
    return hashed.hexdigest()


def essay_title(text, fallback):
    head = re.split(r"^---[ \t]*$", text.replace("\r\n", "\n"), maxsplit=1, flags=re.M)[0]
    match = re.search(r"^title:(.*)$", head, flags=re.M)
    engine = str(Path(__file__).resolve().parents[1] / "engine")
    if engine not in sys.path:
        sys.path.insert(0, engine)
    from lib.inline import plain

    title = plain(match.group(1)) if match else ""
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


def replace(temp, target):
    for attempt in range(20):
        try:
            os.replace(temp, target)
            return
        except PermissionError:
            time.sleep(0.05)
    os.replace(temp, target)


def pack(essay_path, out_path):
    essay = Path(essay_path).resolve()
    out = Path(out_path)
    raw = essay.read_bytes()
    text = raw.decode("utf-8-sig", "replace")
    essay_sha = sha(raw)
    paths = sidecars(essay)
    if paths["received.json"].is_file():
        raise ValueError("A received file cannot be sealed again")
    with anchor.GUARD:
        anchor.now(essay)
        known = record.events(record.read(paths["record.jsonl"]))
        log = record.append(essay, {"kind": "milestone", "words": known[-1].get("words", 0) if known else 0, "delta": 0, "detail": {"sealed": essay_sha, "text": text}}, log=True)[1]
    state = record.check(log.decode("utf-8"))
    stamps = anchor.final(state["head"])
    board = paths["board.json"].read_bytes() if paths["board.json"].is_file() else dumps(BOARD)
    files = {"essay.txt": raw, "board.json": board, "record.jsonl": log}
    for relative, file in assets(essay, text):
        files[relative] = file
    if paths["evidence"].is_dir():
        for file in sorted(paths["evidence"].rglob("*")):
            if file.is_file() and not file.is_symlink():
                files[f"evidence/{file.relative_to(paths['evidence']).as_posix()}"] = file
    files["manifest.json"] = dumps({"format": "eb", "version": 1, "title": essay_title(text, essay.stem), "created": stamp(), "app": app_version()})
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_name(f".{out.name}.saving")
    hashes = {}
    try:
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as bundle:
            for name, content in files.items():
                if isinstance(content, Path):
                    bundle.write(content, name)
                    with open(content, "rb") as handle:
                        hashes[name] = sha_stream(handle)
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


def clean_stem(stem):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "", stem).strip(" .") or "Document"


def destination(name, stem):
    if name == "essay.txt":
        return f"{stem}.txt"
    if name == "board.json":
        return f"{stem}.board.json"
    if name == "record.jsonl":
        return f"{stem}.record.jsonl"
    top, _, rest = name.partition("/")
    if top == "evidence" and rest:
        return f"{stem}.evidence/{rest}"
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
    try:
        bundle = zipfile.ZipFile(source)
    except zipfile.BadZipFile:
        raise ValueError(NOT_OURS) from None
    with bundle:
        infos = bundle.infolist()
        if any(not safe(info.filename) for info in infos):
            raise ValueError("This file is not safe to open")
        names = {info.filename for info in infos}
        if "essay.txt" not in names or "manifest.json" not in names:
            raise ValueError(NOT_OURS)
        try:
            manifest = json.loads(bundle.read("manifest.json"))
        except ValueError:
            manifest = {}
        if not isinstance(manifest, dict) or manifest.get("format") != "eb":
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
                with bundle.open(info) as reader, open(target, "wb") as writer:
                    shutil.copyfileobj(reader, writer)
            folder = unique_folder(parent, stem)
            replace(temp, folder)
        except BaseException:
            shutil.rmtree(temp, ignore_errors=True)
            raise
    return folder / f"{stem}.txt"


def load_json(data):
    try:
        found = json.loads(data) if data is not None else None
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def verify(eb_path):
    try:
        bundle = zipfile.ZipFile(eb_path)
    except (OSError, zipfile.BadZipFile):
        return {"ok": False, "code": "", "reasons": [NOT_OURS]}
    reasons = []
    with bundle:
        names = {info.filename for info in bundle.infolist() if not info.is_dir()}
        if any(not safe(name) for name in bundle.namelist()):
            reasons.append("The file contains unsafe paths")
        reasons += [f"{name} is missing" for name in REQUIRED if name not in names]

        def read(name):
            return bundle.read(name) if name in names else None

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
            reasons.append("The writing record does not match the seal")
        if seal and seal.get("code") not in record.codes(seal.get("head")):
            reasons.append("The code does not match the seal")
        if essay is not None and seal:
            essay_sha = sha(essay)
            final = record.events(text)[-1:] if text else []
            detail = final[0].get("detail") if final else None
            if essay_sha != seal.get("essay_sha256"):
                reasons.append("The document was edited after it was sealed")
            elif not isinstance(detail, dict) or detail.get("sealed") != essay_sha:
                reasons.append("The seal is not the last entry in the writing record")
        sealed = seal.get("files") if isinstance(seal.get("files"), dict) else None
        if sealed is not None:
            for name, value in sealed.items():
                if name in SPECIAL:
                    continue
                if name not in names:
                    if name not in REQUIRED:
                        reasons.append(f"{name} is missing")
                    continue
                with bundle.open(name) as handle:
                    if sha_stream(handle) != value:
                        reasons.append(f"{name} was changed after sealing")
            reasons += [f"{name} was added after sealing" for name in sorted(names - set(sealed) - {"seal.json"})]
        elif seal:
            reasons.append("The seal has no file list")
        outside = [item for item in seal.get("stamps") or [] if isinstance(item, dict)] if isinstance(seal.get("stamps"), list) else []
        timed = anchor.assess(record.events(text) if text else [], bool(state and state["ok"]), outside)
        if timed["bad"] or any(item.get("head") != seal.get("head") for item in outside):
            reasons.append("A timestamp does not verify")
    head = state["head"] if state else seal.get("head", "")
    code = seal.get("code") if seal.get("code") in record.codes(head) else record.code(head)
    return {"ok": not reasons, "code": code, "reasons": reasons, "stamps": timed}
