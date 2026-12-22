import atexit
import hashlib
import json
import math
import os
import threading
import time
from datetime import datetime
from pathlib import Path

IDLE = 45
MOVED = 40
LOCK = threading.RLock()
PENDING = {}
KNOWN = set()
GENESIS = "0" * 64


def path_for(essay_path):
    essay = Path(essay_path)
    return essay.with_name(f"{essay.stem}.maps.jsonl")


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def shape(board):
    if not isinstance(board, dict):
        return {"nodes": [], "inbox": []}
    nodes = [node for node in board.get("nodes") or [] if isinstance(node, dict) and node.get("id")]
    inbox = [str(ident) for ident in board.get("inbox") or []]
    return {"nodes": nodes, "inbox": inbox}


def read(essay_path):
    target = path_for(essay_path)
    try:
        lines = target.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    entries = []
    for line in lines:
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            entries.append(None)
            continue
        entries.append(entry if isinstance(entry, dict) else None)
    return entries


def seal(entry):
    body = {key: value for key, value in entry.items() if key != "hash"}
    return sha(canonical(body))


def verify(essay_path):
    entries = read(essay_path)
    previous = GENESIS
    for index, entry in enumerate(entries):
        if (
            entry is None
            or entry.get("prev") != previous
            or entry.get("n") != index + 1
            or entry.get("digest") != sha(canonical(shape(entry.get("board"))))
            or entry.get("hash") != seal(entry)
        ):
            return {"ok": False, "count": len(entries), "broken": index + 1}
        previous = entry["hash"]
    return {"ok": True, "count": len(entries), "broken": None}


def versions(essay_path):
    checked = verify(essay_path)
    broken = checked["broken"] or math.inf
    out = []
    for index, entry in enumerate(read(essay_path)):
        if entry is None:
            continue
        out.append(
            {
                "n": entry.get("n"),
                "at": entry.get("at"),
                "time": entry.get("time"),
                "board": shape(entry.get("board")),
                "hash": entry.get("hash"),
                "ok": index + 1 < broken,
            }
        )
    return out


def placed(board):
    board = shape(board)
    inbox = set(board["inbox"])
    return {str(node["id"]): node for node in board["nodes"] if str(node["id"]) not in inbox}


def brief(node):
    return {"id": str(node["id"]), "kind": node.get("kind", ""), "text": str(node.get("text") or "")}


def spot(node):
    return {"x": node.get("x", 0), "y": node.get("y", 0), "parent": node.get("parent")}


def diff(old_board, new_board):
    old, new = placed(old_board), placed(new_board)
    added = [brief(node) for ident, node in new.items() if ident not in old]
    dropped = [brief(node) for ident, node in old.items() if ident not in new]
    moved, reworded = [], []
    for ident, node in new.items():
        before = old.get(ident)
        if before is None:
            continue
        far = math.hypot(float(node.get("x", 0)) - float(before.get("x", 0)), float(node.get("y", 0)) - float(before.get("y", 0)))
        if far > MOVED or (node.get("parent") or None) != (before.get("parent") or None):
            moved.append({**brief(node), "from": spot(before), "to": spot(node)})
        if str(node.get("text") or "").strip() != str(before.get("text") or "").strip():
            reworded.append({"id": ident, "kind": node.get("kind", ""), "old": str(before.get("text") or ""), "new": str(node.get("text") or "")})
    return {"added": added, "dropped": dropped, "moved": moved, "reworded": reworded}


def changed(found):
    return any(found[key] for key in ("added", "dropped", "moved", "reworded"))


def last(essay_path):
    entries = [entry for entry in read(essay_path) if entry is not None]
    return entries[-1] if entries else None


def save(essay_path, board, force=False):
    essay = Path(essay_path)
    board = shape(board)
    with LOCK:
        if not essay.is_file():
            return None
        entries = read(essay)
        head = next((entry for entry in reversed(entries) if entry is not None), None)
        digest = sha(canonical(board))
        if head is not None:
            if head.get("digest") == digest:
                return None
            if not force and not changed(diff(head.get("board"), board)):
                return None
        elif not placed(board):
            return None
        now = time.time()
        entry = {
            "n": len(entries) + 1,
            "at": datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"),
            "time": round(now, 3),
            "prev": head.get("hash") if head is not None and head.get("hash") else GENESIS,
            "digest": digest,
            "board": board,
        }
        entry["hash"] = seal(entry)
        with open(path_for(essay), "a", encoding="utf-8", newline="\n") as handle:
            handle.write(canonical(entry) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return entry


def baseline(essay_path, board):
    key = str(Path(essay_path).resolve())
    with LOCK:
        if key in KNOWN:
            return
        if last(key) is None and board is not None:
            save(key, board, force=True)
        KNOWN.add(key)


def observe(essay_path, board, before=None):
    key = str(Path(essay_path).resolve())
    with LOCK:
        if key not in KNOWN:
            baseline(key, before() if callable(before) else before)
        held = PENDING.pop(key, None)
        if held:
            held["timer"].cancel()
        timer = threading.Timer(IDLE, settle, args=(key,))
        timer.daemon = True
        PENDING[key] = {"board": board, "timer": timer}
        timer.start()


def settle(essay_path=None):
    keys = [str(Path(essay_path).resolve())] if essay_path else list(PENDING)
    saved = []
    with LOCK:
        for key in keys:
            held = PENDING.pop(key, None)
            if not held:
                continue
            held["timer"].cancel()
            made = save(key, held["board"])
            if made:
                saved.append(made)
    return saved


atexit.register(settle)
