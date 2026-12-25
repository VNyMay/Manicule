import base64
import hashlib
import json
import threading

import record
import tsa

EVERY = 10 * 60 * 1000
IDLE = 3 * 60 * 1000
RETRY = (30, 60, 120, 300)
TICK = 15
TIGHT = 20 * 60 * 1000
SKEW = 10 * 60 * 1000
RATE = 120
ALLOW = 60
LATE = 0.5
FULL = 0.9
SHARE_WAIT = 2.5
ENABLED = False
WANTED = True
AUTO = True
LOCK = threading.Lock()
GUARD = threading.RLock()
WAKE = threading.Event()
WANT = {}
STATE = {"thread": None, "offline": 0}
URGENT = ("open", "close", "milestone")


def clock():
    return int(record.CLOCK() * 1000)


def on():
    return ENABLED and WANTED


def nudge(essay_path, kind):
    if not on():
        return
    now = clock()
    fresh = None
    with LOCK:
        item = WANT.get(str(essay_path))
        if item is None:
            item = WANT[str(essay_path)] = {"first": now, "fails": 0, "after": 0, "urgent": now}
        item["last"] = now
        if kind in URGENT:
            item["urgent"] = now
        if AUTO and STATE["thread"] is None:
            fresh = STATE["thread"] = threading.Thread(target=loop, daemon=True)
    if fresh is not None:
        fresh.start()
    if AUTO:
        WAKE.set()


def move(old, new):
    with LOCK:
        item = WANT.pop(str(old), None)
        if item is not None:
            WANT[str(new)] = item


def loop():
    while True:
        WAKE.wait(TICK)
        WAKE.clear()
        try:
            tick()
        except Exception:
            pass


def due(item, now):
    return now >= item["after"] and (item["urgent"] or now - item["first"] >= EVERY or now - item["last"] >= IDLE)


def tick(now=None):
    if not on():
        return
    now = clock() if now is None else now
    with LOCK:
        ready = [path for path, item in WANT.items() if due(item, now)]
    for path in ready:
        try:
            done = anchor(path)
            event = tail(record.path_for(path))
        except Exception:
            done, event = None, None
        with LOCK:
            item = WANT.get(path)
            if item is None:
                continue
            if done is None:
                item["fails"] += 1
                item["after"] = clock() + RETRY[min(item["fails"], len(RETRY)) - 1] * 1000
            elif event is None or record.stamped(event):
                WANT.pop(path, None)
            else:
                item.update(first=clock(), fails=0, after=0, urgent=0)


def drain(wait=3):
    if not on():
        return
    with LOCK:
        paths = list(WANT)
    for path in paths:
        if clock() < STATE["offline"]:
            return
        try:
            anchor(path, wait)
        except Exception:
            return


def known_certs(items):
    return {hashlib.sha256(base64.b64decode(cert)).hexdigest() for event in items if record.stamped(event) for cert in event["detail"]["stamp"].get("certs") or [] if isinstance(cert, str)}


def tail(target):
    with record.LOCK:
        line = record.last(target)[0]
    try:
        event = json.loads(line) if line.strip() else None
    except ValueError:
        return None
    return event if isinstance(event, dict) and event.get("hash") else None


def pack(found, have=()):
    fresh = [cert for cert in found["certs"] if hashlib.sha256(cert).hexdigest() not in have]
    item = {"tsa": found["tsa"], "head": found["head"], "token": base64.b64encode(found["token"]).decode("ascii")}
    if fresh:
        item["certs"] = [base64.b64encode(cert).decode("ascii") for cert in fresh]
    return item


def anchor(essay_path, wait=tsa.WAIT, race=False):
    target = record.path_for(essay_path)
    event = tail(target)
    if event is None:
        return "gone"
    if record.stamped(event):
        return "done"
    found = (tsa.race if race else tsa.stamp)(event["hash"], wait=wait)
    if not found:
        STATE["offline"] = clock() + 20000
        return None
    STATE["offline"] = 0
    with GUARD:
        with record.LOCK:
            have = known_certs(record.events(record.read(target)))
        made = record.append(essay_path, {"kind": "milestone", "words": event.get("words"), "delta": 0, "detail": {"stamp": pack(found, have)}}, exists=True)
    return "gone" if made is None else "done"


def now(essay_path, wait=SHARE_WAIT):
    if not on() or clock() < STATE["offline"]:
        return False
    try:
        return anchor(essay_path, wait, race=True) == "done"
    except Exception:
        return False


def final(head, wait=SHARE_WAIT):
    if not on() or not head or clock() < STATE["offline"]:
        return []
    return [pack(found) for found in tsa.each(head, wait=wait)]


def unpack(item):
    try:
        token = base64.b64decode(str(item.get("token") or ""), validate=True)
        certs = [base64.b64decode(cert, validate=True) for cert in item.get("certs") or [] if isinstance(cert, str)]
    except (ValueError, TypeError):
        return b"", []
    return token, certs


def blank(status):
    return {"status": status, "stamps": 0, "bad": 0, "words": None, "time": None, "flags": [], "jumps": [], "grown": 0, "early": 0, "offset": 0, "first": None, "last": None, "by": []}


def assess(items, ok=True, outside=()):
    if not ok:
        return blank("failed")
    if not items:
        return blank("none")
    count = len(items)
    where = {event.get("hash"): index for index, event in enumerate(items)}
    found = [(index, event["detail"]["stamp"]) for index, event in enumerate(items) if record.stamped(event)] + [(count, item) for item in outside if isinstance(item, dict)]
    pool = list(dict.fromkeys(cert for _, item in found for cert in unpack(item)[1]))
    good, bad = [], 0
    for at, item in found:
        token = unpack(item)[0]
        spot = where.get(item.get("head"))
        result = tsa.check(token, item.get("head"), pool) if token and spot is not None and spot < at else {"ok": False}
        if result["ok"]:
            good.append({"at": at, "head": spot, "time": result["time"], "by": result["by"]})
        else:
            bad += 1
    if not good and not bad:
        return blank("none")
    upper, lower = [None] * count, [None] * count
    for item in good:
        upper[item["head"]] = item["time"] if upper[item["head"]] is None else min(upper[item["head"]], item["time"])
    running = None
    for index in range(count - 1, -1, -1):
        running = upper[index] if running is None else running if upper[index] is None else min(running, upper[index])
        upper[index] = running
    marks = {item["at"]: item["time"] for item in good if item["at"] < count}
    running = None
    for index in range(count):
        lower[index] = running
        if index in marks:
            running = marks[index] if running is None else max(running, marks[index])
    flags = set()
    chain = sorted((item for item in good if item["at"] < count), key=lambda item: item["at"])
    for before, after in zip(chain, chain[1:]):
        if after["time"] + SKEW < before["time"]:
            flags.add("clock")
    offsets = sorted(item["time"] - record.whole(items[item["at"]].get("t")) for item in chain)
    offset = offsets[len(offsets) // 2] if offsets else 0
    if any(abs(value - offset) > SKEW for value in offsets):
        flags.add("clock")
    rows, previous, last_t = [], 0, None
    for index, event in enumerate(items):
        if record.stamped(event):
            continue
        words, moment = record.whole(event.get("words")), record.whole(event.get("t"))
        if last_t is None or event.get("kind") == "open":
            previous = words
        shifted = moment + offset
        if (upper[index] is not None and shifted > upper[index] + SKEW) or (lower[index] is not None and shifted < lower[index] - SKEW):
            flags.add("clock")
        spent = moment - last_t if last_t is not None and 0 < moment - last_t <= record.GAP else 0
        pasted = event.get("kind") == "paste" and not record.slight(event)
        rows.append({"index": index, "grow": words - previous, "spent": spent, "pasted": pasted, "low": lower[index], "high": upper[index]})
        previous, last_t = words, moment
    total = sum(max(0, row["grow"]) for row in rows)
    active = sum(row["spent"] for row in rows)
    pinned = [row for row in rows if row["low"] is not None and row["high"] is not None and row["high"] - row["low"] <= TIGHT]
    covered = sum(max(0, row["grow"]) for row in pinned)
    timed = sum(row["spent"] for row in pinned)
    groups = {}
    for row in rows:
        if row["low"] is not None and row["high"] is not None and not row["pasted"]:
            groups[(row["low"], row["high"])] = groups.get((row["low"], row["high"]), 0) + row["grow"]
    jumps = [{"words": grown, "minutes": round(max(0, high - low) / 60000, 1)} for (low, high), grown in groups.items() if grown > ALLOW + RATE * max(0, high - low) / 60000]
    if jumps:
        flags.add("jump")
    first = min((item["head"] for item in good), default=None)
    early = sum(max(0, row["grow"]) for row in rows if first is not None and row["index"] <= first)
    if total >= ALLOW and early >= LATE * total:
        flags.add("late")
    if total >= ALLOW and len(chain) < max(2, active / (30 * 60000)):
        flags.add("few")
    share = round(covered / total, 3) if total else None
    spread = round(timed / active, 3) if active else None
    if bad:
        status = "failed"
    elif not good:
        status = "none"
    elif not flags and (share is None or share >= FULL) and (spread is None or spread >= FULL):
        status = "verified"
    else:
        status = "partial" if (share is None or share >= LATE) and (spread is None or spread >= LATE) else "unverified"
    times = [item["time"] for item in good]
    return {
        "status": status,
        "stamps": len(good),
        "bad": bad,
        "words": share,
        "time": spread,
        "flags": sorted(flags),
        "jumps": sorted(jumps, key=lambda jump: -jump["words"])[:5],
        "grown": total,
        "early": early,
        "offset": offset,
        "first": min(times) if times else None,
        "last": max(times) if times else None,
        "by": sorted({item["by"] for item in good}),
    }


def waiting(essay_path):
    with LOCK:
        item = WANT.get(str(essay_path))
        return {"pending": item is not None, "offline": clock() < STATE["offline"] or bool(item and item["fails"])}


def report(essay_path):
    text = record.read(record.path_for(essay_path))
    return {**assess(record.events(text), record.check(text)["ok"]), **waiting(essay_path), "off": not on()}
