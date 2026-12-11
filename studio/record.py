import hashlib
import json
import os
import threading
import time
import zlib
from pathlib import Path

KINDS = ("open", "close", "type", "paste", "cite", "milestone")
GAP = 10 * 60 * 1000
SLIGHT = 3
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
PREFIX = "RC"
OLD_PREFIX = "EB"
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


def append(essay_path, event, exists=False, log=False):
    kind = str(event.get("kind") or "")
    if kind not in KINDS:
        raise ValueError(f"Unknown record event: {kind}")
    target = path_for(essay_path)
    with LOCK:
        if exists and not target.is_file():
            return None
        line, keep, end = last(target)
        if keep < end:
            with open(target, "r+b") as file:
                file.truncate(keep)
        try:
            prev = str(json.loads(line).get("hash", "")) if line.strip() else ""
        except (ValueError, AttributeError):
            prev = ""
        detail = event.get("detail")
        if isinstance(detail, dict) and "text" in detail:
            detail = settle(events(read(target)), kind, detail)
        entry = {
            "t": int(CLOCK() * 1000),
            "kind": kind,
            "words": whole(event.get("words")),
            "delta": whole(event.get("delta")),
            "detail": mend(detail),
            "prev": prev,
        }
        entry["hash"] = digest(entry)
        with open(target, "a", encoding="utf-8", newline="\n") as file:
            file.write(canonical(entry) + "\n")
            file.flush()
            os.fsync(file.fileno())
        if log:
            return entry, target.read_bytes()
    return entry


def tidy(text):
    plain = str(text).replace("\r\n", "\n").replace("\r", "\n")
    return plain.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def mend(value):
    if isinstance(value, str):
        return value.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")
    if isinstance(value, list):
        return [mend(item) for item in value]
    if isinstance(value, dict):
        return {str(key): mend(item) for key, item in value.items()}
    return value


def units(text):
    return str(text).encode("utf-16-le", "surrogatepass")


def crc(data):
    return zlib.crc32(bytes(data)) & 0xFFFFFFFF


def shared(a, b, most):
    low, high = 0, most
    while low < high:
        mid = (low + high + 1) // 2
        if a[:mid] == b[:mid]:
            low = mid
        else:
            high = mid - 1
    return low - low % 2


def tail(a, b, most):
    low, high = 0, most
    while low < high:
        mid = (low + high + 1) // 2
        if a[len(a) - mid :] == b[len(b) - mid :]:
            low = mid
        else:
            high = mid - 1
    return low - low % 2


def cut(old, new):
    head = shared(old, new, min(len(old), len(new)))
    if head and 0xD8 <= old[head - 1] <= 0xDB:
        head -= 2
    end = tail(old, new, min(len(old), len(new)) - head)
    if end and 0xDC <= old[len(old) - end + 1] <= 0xDF:
        end -= 2
    return [head // 2, (len(old) - head - end) // 2, new[head : len(new) - end].decode("utf-16-le", "replace"), 0, 0]


def fits(state, op):
    if not isinstance(op, list) or len(op) < 3 or not isinstance(op[2], str):
        return False
    if any(isinstance(item, bool) or not isinstance(item, int) or item < 0 for item in op[:2]):
        return False
    return (op[0] + op[1]) * 2 <= len(state)


def put(state, op):
    state[op[0] * 2 : (op[0] + op[1]) * 2] = units(op[2])


def facts(event):
    detail = event.get("detail")
    detail = detail if isinstance(detail, dict) else {}
    ops = detail.get("ops")
    return detail, ops if isinstance(ops, list) else []


def advance(state, event):
    detail, ops = facts(event)
    if isinstance(detail.get("base"), str):
        state = bytearray(units(detail["base"]))
    if state is None:
        return None
    for op in ops:
        if not fits(state, op):
            return None
        put(state, op)
    total = detail.get("sum")
    if total is not None and crc(state) != total:
        return None
    return state


def final(items):
    state = None
    for event in items:
        state = advance(state, event)
    return state


def settle(items, kind, detail):
    rest = {key: value for key, value in detail.items() if key != "text"}
    if not isinstance(detail.get("text"), str):
        return rest
    text = tidy(detail["text"])
    fresh = units(text)
    state = final(items)
    if state is None:
        return {**rest, "base": text, "sum": crc(fresh)} if kind == "open" else rest
    if bytes(state) == fresh:
        return {**rest, "sum": crc(fresh)}
    return {**rest, "ops": [cut(bytes(state), fresh)], "sum": crc(fresh), "outside": True}


def story(essay_path):
    items = events(read(path_for(essay_path)))
    steps, state, known, began = [], None, False, None
    for index, event in enumerate(items):
        detail, ops = facts(event)
        moment = whole(event.get("t"))
        made = []
        if isinstance(detail.get("base"), str):
            made.append([moment, 0, 0, 0, detail["base"], "b"])
        state = advance(state, event)
        if state is None:
            if known:
                steps.append([moment, 0, 0, 0, "", "l"])
            known = False
            continue
        how = "x" if detail.get("outside") else ("c" if cited(items, index) else "p") if event.get("kind") == "paste" and not slight(event) else ""
        for op in ops:
            at = whole(op[3]) if len(op) > 3 else 0
            span = whole(op[4]) if len(op) > 4 else 0
            made.append([moment - max(0, at), max(0, span), op[0], op[1], op[2], how or ("o" if len(op) > 5 and op[5] else "t")])
        began = moment if began is None else began
        known = True
        steps += made
    return {"steps": steps, "from": began}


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


def slight(event):
    if event.get("kind") != "paste":
        return False
    detail = event.get("detail") if isinstance(event.get("detail"), dict) else {}
    chars = detail.get("chars")
    size = whole(chars) if isinstance(chars, (int, float)) and not isinstance(chars, bool) else whole(event.get("delta"))
    if max(0, size) <= SLIGHT:
        return True
    ops = detail.get("ops") if isinstance(detail.get("ops"), list) else []
    added = "".join(op[2] for op in ops if isinstance(op, list) and len(op) > 2 and isinstance(op[2], str))
    return bool(added.strip()) and not any(char.isalnum() for char in added)


def cited(items, index):
    detail = items[index].get("detail")
    if isinstance(detail, dict) and detail.get("ref"):
        return True
    for event in items[index + 1 :]:
        if (event.get("kind") == "paste" and not slight(event)) or whole(event.get("t")) - whole(items[index].get("t")) > GAP:
            return False
        if event.get("kind") == "cite":
            return True
    return False


def stamped(event):
    detail = event.get("detail")
    return event.get("kind") == "milestone" and isinstance(detail, dict) and isinstance(detail.get("stamp"), dict)


def sealed(event):
    detail = event.get("detail")
    return event.get("kind") == "milestone" and isinstance(detail, dict) and bool(detail.get("sealed"))


def inserted(event):
    detail, ops = facts(event)
    if not detail.get("outside"):
        return 0
    return sum(len(op[2]) for op in ops if isinstance(op, list) and len(op) > 2 and isinstance(op[2], str))


def summary(essay_path):
    text = read(path_for(essay_path))
    state = check(text)
    items = events(text)
    sessions, milestones, points, marks = [], [], [], []
    typed = pasted = pastes = linked = outside = changed = 0
    earlier = before = None
    for index, event in enumerate(items):
        if stamped(event):
            continue
        moment, words, delta, kind = whole(event.get("t")), whole(event.get("words")), whole(event.get("delta")), event.get("kind")
        moved = inserted(event)
        if earlier is None:
            earlier = words
        elif kind == "open" and before is not None and words != before:
            changed += max(0, words - before)
            moved = moved or 1
        before = words
        outside += inserted(event)
        points.append([moment, words])
        if kind == "milestone":
            milestones.append({"t": moment, "words": words, "detail": event.get("detail"), "code": code(event.get("hash"))})
            if sealed(event):
                continue
        if not sessions or moment - sessions[-1]["end"] > GAP:
            sessions.append({"start": moment, "end": moment, "base": sessions[-1]["words"] if sessions and kind != "open" else words, "words": words, "busy": False, "moved": False})
        sessions[-1]["end"] = moment
        sessions[-1]["words"] = words
        if kind in ("type", "paste", "cite"):
            sessions[-1]["busy"] = True
        if moved:
            sessions[-1]["moved"] = True
        if kind == "type" or slight(event):
            typed += max(0, delta)
        elif kind == "paste":
            pasted += max(0, delta)
            pastes += 1
            hit = cited(items, index)
            linked += hit
            marks.append({"t": moment, "words": words, "chars": max(0, delta), "cited": hit})
    busy = [item for item in sessions if item["busy"]]
    listed = [{"start": item["start"], "minutes": round((item["end"] - item["start"]) / 60000, 1), "words": item["words"] - item["base"]} for item in busy]
    return {
        "ok": state["ok"],
        "bad": state["bad"],
        "events": state["count"],
        "head": state["head"],
        "code": code(state["head"]),
        "minutes": round(sum((item["end"] - item["start"]) / 60000 for item in busy), 1),
        "sessions": listed,
        "spans": [item["start"] for item in sessions if item["busy"] or item["moved"]],
        "started": whole(items[0].get("t")) if items else None,
        "words": whole(items[-1].get("words")) if items else 0,
        "earlier": earlier or 0,
        "changed": changed,
        "typed": typed,
        "pasted": pasted,
        "outside": outside,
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


def code(head, prefix=PREFIX):
    try:
        raw = bytes.fromhex(str(head or ""))
    except ValueError:
        raw = b""
    number = int.from_bytes(raw[:5].ljust(5, b"\0"), "big")
    chars = "".join(ALPHABET[(number >> shift) & 31] for shift in range(35, -1, -5))
    return f"{prefix}-{chars[:4]}-{chars[4:]}"


def codes(head):
    return {code(head), code(head, OLD_PREFIX)}
