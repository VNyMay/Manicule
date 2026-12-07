import hashlib
import json
import os
import threading
import time
from pathlib import Path

KINDS = ("open", "close", "type", "paste", "cite", "milestone")
GAP = 10 * 60 * 1000
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
LOCK = threading.Lock()
CLOCK = time.time


def path_for(essay_path):
    essay = Path(essay_path)
    return essay.with_name(f"{essay.stem}.record.jsonl")


def canonical(event):
    return json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(event):
    body = {key: value for key, value in event.items() if key != "hash"}
    return hashlib.sha256((str(body.get("prev", "")) + canonical(body)).encode("utf-8")).hexdigest()


def whole(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return int(value)


def last(target):
    try:
        with open(target, "rb") as file:
            end = file.seek(0, os.SEEK_END)
            size = 8192
            while True:
                start = max(0, end - size)
                file.seek(start)
                lines = file.read(end - start).split(b"\n")
                if start and len(lines) < 3:
                    size *= 4
                    continue
                return (lines[-2] if len(lines) > 1 else b""), end - len(lines[-1]), end
    except FileNotFoundError:
        return b"", 0, 0


def append(essay_path, event):
    kind = str(event.get("kind") or "")
    if kind not in KINDS:
        raise ValueError(f"Unknown record event: {kind}")
    target = path_for(essay_path)
    with LOCK:
        line, keep, end = last(target)
        if keep < end:
            with open(target, "r+b") as file:
                file.truncate(keep)
        try:
            prev = str(json.loads(line).get("hash", "")) if line.strip() else ""
        except (ValueError, AttributeError):
            prev = ""
        entry = {
            "t": int(CLOCK() * 1000),
            "kind": kind,
            "words": whole(event.get("words")),
            "delta": whole(event.get("delta")),
            "detail": event.get("detail"),
            "prev": prev,
        }
        entry["hash"] = digest(entry)
        with open(target, "a", encoding="utf-8", newline="\n") as file:
            file.write(canonical(entry) + "\n")
            file.flush()
            os.fsync(file.fileno())
    return entry


def lines_of(text):
    lines = text.split("\n")
    return lines[:-1] if lines and lines[-1] == "" else lines


def check(text):
    prev, count = "", 0
    for number, line in enumerate(lines_of(text), 1):
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if not isinstance(event, dict) or event.get("kind") not in KINDS or event.get("prev") != prev or event.get("hash") != digest(event):
            return {"ok": False, "count": count, "head": prev, "bad": number}
        prev = event["hash"]
        count += 1
    return {"ok": True, "count": count, "head": prev, "bad": None}


def read(record_path):
    try:
        return Path(record_path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def verify(record_path):
    return check(read(record_path))


def events(text):
    found = []
    for line in lines_of(text):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            found.append(event)
    return found


def cited(items, index):
    detail = items[index].get("detail")
    if isinstance(detail, dict) and detail.get("ref"):
        return True
    for event in items[index + 1 :]:
        if event.get("kind") == "paste" or whole(event.get("t")) - whole(items[index].get("t")) > GAP:
            return False
        if event.get("kind") == "cite":
            return True
    return False


def summary(essay_path):
    text = read(path_for(essay_path))
    state = check(text)
    items = events(text)
    sessions, milestones, points, marks = [], [], [], []
    typed = pasted = pastes = linked = 0
    for index, event in enumerate(items):
        moment, words, delta, kind = whole(event.get("t")), whole(event.get("words")), whole(event.get("delta")), event.get("kind")
        if not sessions or moment - sessions[-1]["end"] > GAP:
            sessions.append({"start": moment, "end": moment, "base": sessions[-1]["words"] if sessions and kind != "open" else words, "words": words})
        sessions[-1]["end"] = moment
        sessions[-1]["words"] = words
        points.append([moment, words])
        if kind == "type":
            typed += max(0, delta)
        elif kind == "paste":
            pasted += max(0, delta)
            pastes += 1
            hit = cited(items, index)
            linked += hit
            marks.append({"t": moment, "words": words, "chars": max(0, delta), "cited": hit})
        elif kind == "milestone":
            milestones.append({"t": moment, "words": words, "detail": event.get("detail"), "code": code(event.get("hash"))})
    listed = [{"start": item["start"], "minutes": round((item["end"] - item["start"]) / 60000, 1), "words": item["words"] - item["base"]} for item in sessions]
    return {
        "ok": state["ok"],
        "bad": state["bad"],
        "events": state["count"],
        "head": state["head"],
        "code": code(state["head"]),
        "minutes": round(sum((item["end"] - item["start"]) / 60000 for item in sessions), 1),
        "sessions": listed,
        "words": whole(items[-1].get("words")) if items else 0,
        "typed": typed,
        "pasted": pasted,
        "pastes": pastes,
        "cited": linked,
        "milestones": milestones,
        "points": thin(points),
        "marks": marks,
    }


def thin(points, most=600):
    if len(points) <= most:
        return points
    step = len(points) / (most - 1)
    return [points[int(index * step)] for index in range(most - 1)] + [points[-1]]


def code(head):
    try:
        raw = bytes.fromhex(str(head or ""))
    except ValueError:
        raw = b""
    number = int.from_bytes(raw[:5].ljust(5, b"\0"), "big")
    chars = "".join(ALPHABET[(number >> shift) & 31] for shift in range(35, -1, -5))
    return f"EB-{chars[:4]}-{chars[4:]}"
