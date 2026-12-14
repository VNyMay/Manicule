import base64
import binascii
import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

import browse

BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
SIDECARS = (".board.json", ".record.jsonl", ".evidence")
COPY_CAP = 5000
ASSET_SCAN = 4000
TAKE_CAP = 200 * 1024 * 1024
OUTSIDE = "Only your Manicule folder can be changed here"


class Refused(ValueError):
    pass


def root(app):
    base = Path(app.ESSAYS)
    base.mkdir(parents=True, exist_ok=True)
    return base.resolve()


def kept_out(app):
    return {Path(app.DATA).resolve(), Path(app.BACKUPS).resolve()}


def unseen(path):
    try:
        info = os.stat(path, follow_symlinks=False)
    except OSError:
        return True
    return browse.unseen(path.name, info)


def inside(app, path):
    base = root(app)
    return path == base or base in path.parents


def guarded(app, raw, want="any", allow_root=False):
    try:
        path = browse.clean(raw, want)
    except ValueError as error:
        raise Refused(str(error))
    base = root(app)
    if path == base:
        if allow_root:
            return path
        raise Refused(OUTSIDE)
    if base not in path.parents:
        raise Refused(OUTSIDE)
    blocked = kept_out(app)
    for step in [path, *path.parents]:
        if step == base:
            break
        if step in blocked or unseen(step):
            raise Refused(OUTSIDE)
    return path


def readable(raw, want="any"):
    try:
        path = browse.clean(raw, want)
    except ValueError as error:
        raise Refused(str(error))
    if unseen(path):
        raise Refused("That file is hidden")
    return path


def clean_name(raw):
    name = BAD_NAME.sub("", str(raw or "")).strip().rstrip(". ")[:120].strip()
    if not name or name.startswith(".") or name.split(".")[0].strip().lower() in RESERVED:
        raise Refused("Choose another name")
    return name


def essay(path):
    return path.suffix.lower() == ".txt"


def sidecar(path, names):
    lower = path.name.lower()
    for ending in SIDECARS:
        if lower.endswith(ending) and f"{lower[: -len(ending)]}.txt" in names:
            return True
    return False


def free(folder, stem, suffix=""):
    target = folder / f"{stem}{suffix}"
    number = 2
    while target.exists():
        target = folder / f"{stem} {number}{suffix}"
        number += 1
    return target


def split(path):
    if path.is_dir():
        return path.name, ""
    return path.stem, path.suffix


def essays_in(path):
    if path.is_dir():
        return sorted(path.rglob("*.txt"))
    return [path] if essay(path) else []


def describe(app, item, mine):
    path = Path(item["path"])
    item["mine"] = mine
    if not item.get("dir") and essay(path):
        item["title"] = app.essay_title(path)
        item["thumb"] = app.thumb_url(path)
    return item


def listing(app, raw):
    answer = browse.listing(raw)
    base = root(app)
    here = Path(answer["path"])
    mine = here == base or base in here.parents
    names = {item["name"].lower() for item in answer["items"]}
    blocked = kept_out(app)
    items = []
    for item in answer["items"]:
        path = Path(item["path"])
        if path in blocked or sidecar(path, names):
            continue
        items.append(describe(app, item, mine))
    answer["items"] = items
    answer["mine"] = mine
    answer["root"] = str(base)
    answer["crumbs"] = [dict(crumb, mine=inside(app, Path(crumb["path"])) and Path(crumb["path"]) not in blocked) for crumb in answer["crumbs"]]
    return answer


def recent(app):
    base = root(app)
    items = []
    seen = set()
    for raw in app.STATE.everything()[:60]:
        try:
            path = browse.clean(raw, "file")
            info = path.stat()
        except (ValueError, OSError):
            continue
        key = os.path.normcase(str(path))
        if key in seen:
            continue
        seen.add(key)
        item = {
            "name": path.name,
            "path": str(path),
            "dir": False,
            "modified": int(info.st_mtime),
            "size": info.st_size,
            "kind": browse.kind_of(path),
            "ext": path.suffix.lower().lstrip("."),
        }
        items.append(describe(app, item, base in path.parents))
        if len(items) >= 30:
            break
    return {"path": "", "name": "Recent", "parent": "", "crumbs": [], "items": items, "more": False, "mine": False, "root": str(base), "virtual": "recent"}


def places(app):
    base = root(app)
    found = browse.places(base)
    wanted = {"desktop": 2, "documents": 3, "downloads": 4}
    out = [{"id": "essays", "name": "Manicule", "path": str(base), "icon": "essays"}, {"id": "recent", "name": "Recent", "path": "", "icon": "clock"}]
    out += sorted((item for item in found["places"] if item["id"] in wanted), key=lambda item: wanted[item["id"]])
    return {"places": out, "root": str(base), "open": str(app.STATE.path or "")}


def move_thumb(app, old, new):
    before, after = app.thumb_name(old), app.thumb_name(new)
    for name, fresh in ((before, after), (before.replace(".png", "-at.png"), after.replace(".png", "-at.png"))):
        source = app.THUMBS / name
        if not source.is_file():
            continue
        try:
            source.replace(app.THUMBS / fresh)
        except OSError:
            pass


def move_versions(app, old, new):
    source = app.versions_folder(old)
    target = app.versions_folder(new)
    if source.is_dir() and not target.exists():
        try:
            shutil.move(str(source), str(target))
        except OSError:
            pass


def walked(folder):
    for where, folders, files in os.walk(folder):
        folders[:] = [name for name in folders if not link(Path(where) / name)]
        for name in files:
            yield Path(where) / name


def carry_assets(source, target):
    if source.parent == target.parent:
        return
    try:
        text = target.read_text(encoding="utf-8-sig")
    except OSError:
        return
    count = 0
    for file in walked(source.parent):
        count += 1
        if count > ASSET_SCAN:
            break
        if not file.is_file() or essay(file) or link(file) or file.name.startswith("."):
            continue
        rel = file.relative_to(source.parent)
        if any(part.lower().endswith(SIDECARS) or part.startswith(".") for part in rel.parts):
            continue
        if rel.as_posix() not in text and str(rel) not in text:
            continue
        dest = target.parent / rel
        if dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, dest)


def rename_path(source, target):
    try:
        os.rename(source, target)
    except OSError:
        if target.exists():
            raise
        shutil.move(str(source), str(target))


def relocate(app, source, target):
    state = app.STATE
    lone = source.is_file()
    found = [(old, target / old.relative_to(source)) for old in essays_in(source)] if not lone else ([(source, target)] if essay(source) else [])
    with state.lock, state.save_lock:
        rename_path(source, target)
        for old, new in found:
            move_versions(app, old, new)
            move_thumb(app, old, new)
        if lone and essay(source):
            app.carry(source, target, move=True)
            carry_assets(source, target)
        if state.path is not None:
            current = Path(state.path)
            if current == source or source in current.parents:
                state.path = target / current.relative_to(source) if current != source else target
    moved = {str(source): str(target)}
    alias = Path(app.ESSAYS) / source.relative_to(root(app))
    if str(alias) != str(source):
        moved[str(alias)] = str(Path(app.ESSAYS) / target.relative_to(root(app)))
    app.shift_paths(moved)
    return moved


def new_folder(app, parent, name=None):
    folder = guarded(app, parent, "dir", allow_root=True)
    wanted = clean_name(name) if name else "New folder"
    target = free(folder, wanted)
    target.mkdir()
    return {"made": str(target)}


def take(app, parent, name, data):
    folder = guarded(app, parent, "dir", allow_root=True)
    clean = clean_name(name)
    try:
        raw = base64.b64decode(str(data or ""), validate=True)
    except (ValueError, binascii.Error):
        raise Refused("Could not read that file")
    if len(raw) > TAKE_CAP:
        raise Refused("That file is too big to bring in")
    stem, suffix = os.path.splitext(clean)
    target = free(folder, stem, suffix)
    with open(target, "xb") as out:
        out.write(raw)
    return {"made": str(target)}


def rename(app, raw, name):
    source = guarded(app, raw)
    clean = clean_name(name)
    if essay(source) and clean.lower().endswith(".txt"):
        clean = clean[:-4].strip()
        clean = clean_name(clean)
    if essay(source):
        target = source.with_name(f"{clean}.txt")
    elif source.is_file() and not Path(clean).suffix and source.suffix:
        target = source.with_name(f"{clean}{source.suffix}")
    else:
        target = source.with_name(clean)
    if target == source:
        return {"moved": {}, "path": str(source)}
    if target.exists() and os.path.normcase(str(target)) != os.path.normcase(str(source)):
        raise Refused(f"There is already something called {target.name if not essay(target) else target.stem} here")
    return {"moved": relocate(app, source, target), "path": str(target)}


def move(app, paths, dest):
    folder = guarded(app, dest, "dir", allow_root=True)
    picked = [guarded(app, raw) for raw in paths or []]
    tops = [path for path in picked if not any(other in path.parents for other in picked)]
    if any(source == folder or source in folder.parents for source in tops):
        raise Refused("A folder can't go inside itself")
    moved = {}
    for source in tops:
        if source.parent == folder:
            continue
        stem, suffix = split(source)
        try:
            moved.update(relocate(app, source, free(folder, stem, suffix)))
        except OSError as error:
            if not moved:
                raise
            return {"moved": moved, "failed": plain(error)}
    return {"moved": moved}


def link(path):
    try:
        return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())
    except OSError:
        return True


def left_out(where, names):
    return [name for name in names if name.startswith(".") or unseen(Path(where) / name) or link(Path(where) / name)]


def count_files(path):
    total = 0
    for where, folders, files in os.walk(path):
        folders[:] = [name for name in folders if name not in left_out(where, [name])]
        total += len(folders) + len(files)
        if total > COPY_CAP:
            raise Refused("That folder is too big to copy here")
    return total


def copy_one(app, source, folder):
    stem, suffix = split(source)
    if source.parent == folder:
        base = re.sub(r" copy( \d+)?$", "", stem)
        target = free(folder, f"{base} copy", suffix)
    else:
        target = free(folder, stem, suffix)
    if source.is_dir():
        count_files(source)
        try:
            shutil.copytree(source, target, ignore=left_out, symlinks=True)
        except OSError:
            shutil.rmtree(target, ignore_errors=True)
            raise
        for item in target.rglob("*.txt"):
            app.fresh_versions(item)
    else:
        shutil.copy2(source, target)
        if essay(source):
            app.carry(source, target)
            app.fresh_versions(target)
            carry_assets(source, target)
    return str(target)


def copy(app, paths, dest):
    folder = guarded(app, dest, "dir", allow_root=True)
    sources = [readable(raw) for raw in paths or []]
    if any(source == folder or source in folder.parents for source in sources):
        raise Refused("A folder can't go inside itself")
    made = []
    for source in sources:
        try:
            made.append(copy_one(app, source, folder))
        except OSError as error:
            if not made:
                raise
            return {"made": made, "failed": plain(error)}
    return {"made": made}


def hold(app, path):
    state = app.STATE
    token = f"{int(time.time() * 1000)}-{secrets.token_hex(3)}"
    place = Path(app.DATA) / "deleted" / token
    place.mkdir(parents=True, exist_ok=True)
    (place / "origin.json").write_text(json.dumps({"path": str(path)}), encoding="utf-8")
    found = essays_in(path)
    lone = path.is_file()
    with state.lock, state.save_lock:
        try:
            shutil.move(str(path), str(place / path.name))
        except OSError:
            shutil.rmtree(place, ignore_errors=True)
            raise
        if lone and essay(path):
            versions = app.versions_folder(path)
            if versions.is_dir():
                shutil.move(str(versions), str(place / "versions"))
            app.carry(path, place / "sidecars" / path.name, move=True)
    gone = {str(item) for item in found}
    if lone and essay(path):
        state.forget(path)
    elif gone:
        app.RECENT.write_text(json.dumps([item for item in state.stored() if item not in gone]), encoding="utf-8")
    return token


def trash(app, paths):
    state = app.STATE
    picked = [guarded(app, raw) for raw in paths or []]
    if state.path is not None:
        current = Path(state.path)
        if any(current == path or path in current.parents for path in picked):
            raise Refused("Close this document before deleting it")
    picked = [path for path in picked if not any(other in path.parents for other in picked)]
    tokens = []
    for path in picked:
        try:
            tokens.append(hold(app, path))
        except OSError as error:
            if not tokens:
                raise
            return {"undo": tokens, "failed": plain(error)}
    return {"undo": tokens}


def answer(app, handler, route, body):
    if not browse.local(handler):
        return {"error": "Not allowed"}, 403
    try:
        if route == "/api/files_places":
            return places(app), 200
        if route == "/api/files_list":
            if body.get("virtual") == "recent":
                return recent(app), 200
            return listing(app, body.get("path") or str(root(app))), 200
        if route == "/api/files_folder":
            return new_folder(app, body.get("parent"), body.get("name")), 200
        if route == "/api/files_take":
            return take(app, body.get("parent"), body.get("name"), body.get("data")), 200
        if route == "/api/files_rename":
            return rename(app, body.get("path"), body.get("name")), 200
        if route == "/api/files_move":
            return move(app, body.get("paths"), body.get("to")), 200
        if route == "/api/files_copy":
            return copy(app, body.get("paths"), body.get("to")), 200
        if route == "/api/files_trash":
            return trash(app, body.get("paths")), 200
    except Refused as error:
        return {"error": str(error), "refused": True}, 403
    except OSError as error:
        return {"error": plain(error)}, 200
    except ValueError as error:
        return {"error": str(error) or "Could not do that"}, 200
    return {"error": "Unknown"}, 404


def plain(error):
    if isinstance(error, FileNotFoundError):
        return "That is not there any more"
    if isinstance(error, FileExistsError):
        return "There is already something with that name here"
    if getattr(error, "winerror", None) in (32, 33):
        return "That is open in another program"
    if isinstance(error, PermissionError):
        return "No access to that"
    return "Could not do that"
