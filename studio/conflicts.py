import os
import re
from collections import Counter
from pathlib import Path

import cloudsync
import history
import record
import storage

SURE = [
    re.compile(pattern, re.I)
    for pattern in (
        r" \((?:(?P<who>[^()]+?)(?:'s|\u2019s) )?conflicted copy[^()]*\)(?: \(\d+\))?",
        r" \((?:case clash from|case conflict)[^()]*\)",
        r" \(# ?(?:name clash|edit conflict|delete conflict)[^()]*\)",
        r"_conflict-\d{8}-\d{6}",
        r"_(?P<who>.+)_[a-z]{3}-\d{2}-\d{4}-\d{4}_(?:case)?conflict(?:_\d+)?",
        r"\.sync-conflict-\d{8}-\d{6}(?:-\w+)?",
        r" \((?P<who>this computer)(?: \d+)?\)",
    )
]
LIKELY = [
    re.compile(pattern)
    for pattern in (
        r"-(?P<who>(?=[A-Z0-9-]*[A-Z])[A-Z0-9][A-Z0-9-]{2,14}?)(?:-\d{1,2})?",
        r"-(?P<who>[^()]*(?:MacBook|iMac|Mac mini|Mac-mini|Mac Studio|Mac-Studio)[^()]*?)",
        r" \((?P<who>[^()@\s]+@[^()\s]+)\)",
        r" \([^()\d]{6,}\d{4}-\d{2}-\d{2}[^()]*\)",
        r" \(\d{1,2}\)",
    )
]
DEVICE = re.compile(r"(?i)(?:desktop|laptop|win)-|.*mac|.+@.+\..+")
OWN_WORDS = re.compile(r"(?i)-(?:final|draft|copy|old|new|backup|edited|v\d+|part|\d+)(?:-?\d+)?")
STRAY = re.compile(r"(?i)(?P<stem>.+)\.(?P<kind>record|maps|board|received)(?P<rest>[ (_.-].*)(?P<ending>\.jsonl?)")


def told(rest, likely):
    for pattern in SURE + (LIKELY if likely and not OWN_WORDS.fullmatch(rest) else []):
        found = pattern.fullmatch(rest)
        if found:
            return True, pattern in SURE, (found.groupdict().get("who") or "").strip()
    return False, False, ""


def names(folder):
    try:
        with os.scandir(folder) as found:
            return [entry.name for entry in found]
    except OSError:
        return []


def owner(name):
    found = STRAY.fullmatch(name)
    return found["stem"] if found and told(found["rest"], True)[0] else ""


def strays(essay, listed=None):
    essay = Path(essay)
    out = []
    for name in names(essay.parent) if listed is None else listed:
        found = STRAY.fullmatch(name)
        if found and found["stem"].lower() == essay.stem.lower() and told(found["rest"], True)[0]:
            out.append((essay.with_name(name), found["kind"].lower(), found["rest"], found["ending"]))
    return out


def follow(source, target):
    target = Path(target)
    return [(item, target.with_name(f"{target.stem}.{kind}{rest}{ending}")) for item, kind, rest, ending in strays(source)]


def read(path):
    cloudsync.fetch(path)
    text = Path(path).read_text(encoding="utf-8-sig")
    return text.replace("\r\n", "\n").rstrip()


def alike(one, two):
    one, two = (Counter(line.strip() for line in text.split("\n") if line.strip()) for text in (one, two))
    return 2 * sum((one & two).values()) >= min(sum(one.values()), sum(two.values())) > 0


def alone(essay):
    return not any(essay.with_name(f"{essay.stem}{ending}").exists() for ending in cloudsync.COMPANIONS)


def pairs(essay, listed, likely):
    essay = Path(essay)
    for name in listed:
        path = essay.with_name(name)
        if path.suffix.lower() != ".txt" or path.stem.lower() == essay.stem.lower():
            continue
        for base, copy in ((essay, path), (path, essay)):
            if copy.stem.lower().startswith(base.stem.lower()):
                yes, sure, who = told(copy.stem[len(base.stem) :], likely)
                if yes and (sure or copy == essay or DEVICE.match(who) or alone(copy)):
                    yield base, copy, sure, who


def look(essay, pair=None):
    essay = Path(essay)
    listed = names(essay.parent)
    if not any(name.lower().endswith(".txt") and name.lower() != essay.name.lower() for name in listed):
        return None
    likely = storage.cloud_of(essay) is not None
    for base, copy, sure, who in pairs(essay, listed, likely):
        if pair and {base, copy} != pair:
            continue
        try:
            mine, other = read(base), read(copy)
        except (OSError, ValueError):
            continue
        if mine == other or not (sure or alike(mine, other)):
            continue
        versions = [
            {"id": mode, "path": str(path), "modified": int(path.stat().st_mtime), "words": history.words(text), "open": path == essay}
            for mode, path, text in (("this", base, mine), ("other", copy, other))
        ]
        return {"path": str(base), "copy": str(copy), "who": who, "versions": versions}
    return None


def ending_text(path):
    try:
        cloudsync.fetch(path)
        state = record.final(record.events(record.read(path)))
    except (OSError, ValueError):
        return None
    return None if state is None else bytes(state).decode("utf-16-le", "replace").replace("\r\n", "\n").rstrip()


def swap(*couples):
    done = []
    try:
        for one, two in couples:
            spare = one.with_name(f".{one.name}.swap")
            for old, new in ((one, spare), (two, one), (spare, two)) if one.exists() else ((two, one),):
                os.rename(old, new)
                done.append((old, new))
    except OSError:
        for old, new in reversed(done):
            os.rename(new, old)
        raise


def settle_record(essay):
    essay = Path(essay)
    kept = record.path_for(essay)
    aside = [path for path, kind, _, _ in strays(essay) if kind == "record"]
    if not aside or not kept.is_file():
        return False
    text = read(essay)
    if ending_text(kept) == text:
        return False
    match = next((path for path in aside if ending_text(path) == text), None)
    if match is None:
        return False
    with record.LOCK:
        swap((kept, match))
    return True


def adopt(base, copy):
    rest = copy.stem[len(base.stem) :].lower()
    for path, kind, tag, ending in strays(base):
        target = copy.with_name(f"{copy.stem}.{kind}{ending}")
        if tag.lower() == rest and not target.exists():
            os.rename(path, target)
    mine, other = record.path_for(base), record.path_for(copy)
    if mine.is_file() and other.is_file() and (ending_text(mine) == read(copy) or ending_text(other) == read(base)):
        swap((mine, other))


def choose(app, base, copy, mode):
    state = app.STATE
    base, copy = Path(base), Path(copy)
    found = look(copy, {base, copy})
    if not found or mode not in ("this", "other", "both"):
        raise ValueError("There is nothing to choose any more")
    who = f" from {found['who']}" if found["who"] else ""
    with state.lock, state.save_lock:
        with record.LOCK:
            adopt(base, copy)
        if mode == "both":
            number, target = 2, base.with_name(f"{base.stem} (other version).txt")
            while target.exists() or not alone(target):
                number, target = number + 1, base.with_name(f"{base.stem} (other version {number}).txt")
        else:
            mine, other = base.read_text(encoding="utf-8-sig"), copy.read_text(encoding="utf-8-sig")
            left, kept = (other, mine) if mode == "this" else (mine, other)
            with state.history_lock:
                folder = app.versions_folder(base)
                name = history.snapshot(folder, left, force=True)
                if name not in history.load(folder)["names"]:
                    history.rename(folder, name, f"Other version{who}" if mode == "this" else "Version not kept")
                history.snapshot(folder, kept, force=True)
            if mode == "other":
                with record.LOCK:
                    beside = [tuple(path.with_name(f"{path.stem}{ending}") for path in (base, copy)) for ending in cloudsync.COMPANIONS]
                    swap((base, copy), *(couple for couple in beside if couple[1].exists()))
                state.follow({str(copy): str(base)})
            if state.path is not None and Path(state.path) in (base, copy):
                state.path = base
                (state.book(base).wrote if mode == "other" else state.book(base).note)(kept)
    return {"path": str(base), **({"copy": str(target)} if mode == "both" else {})}
