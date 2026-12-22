import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
FIXTURE = STUDIO / "tests" / "demo" / "Demo Essay"
ESSAY_NAME = "Industrial Revolution Essay.txt"
PIXEL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
CODE = re.compile(r"^RC-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$")
FILE_URI = re.compile(r"file:///[^\"'&<>\s)]+")
LINKED_TEXT = """title: Linked report
---

# Method

The listing lives in a code folder.

:::code
src: code/main.py
:::

:::table
src: ../scores.csv
caption: Scores
:::

![Photo]({photo})

![Logo](assets/logo.png)

:::include ../shared/part.txt
"""

sys.path.insert(0, str(STUDIO))

import ebfile  # noqa: E402
import record  # noqa: E402
import storage  # noqa: E402


class Clock:
    def __init__(self, start=1_800_000_000.0):
        self.now = start

    def __call__(self):
        return self.now


def at(clock, seconds, essay, kind, words=0, delta=0, detail=None):
    clock.now += seconds
    return record.append(essay, {"kind": kind, "words": words, "delta": delta, "detail": detail})


def writing(essay, clock):
    at(clock, 0, essay, "open", 0)
    at(clock, 30, essay, "type", 40, 220)
    at(clock, 60, essay, "paste", 70, 180, {"ref": "allen2009"})
    at(clock, 60, essay, "type", 90, 120)
    at(clock, 30, essay, "paste", 120, 160)
    at(clock, 20, essay, "cite", 121, 12, {"ref": "mokyr2009"})
    at(clock, 40, essay, "milestone", 121, 0, "Introduction done")
    at(clock, 3600, essay, "type", 160, 230)
    at(clock, 300, essay, "paste", 180, 90)
    at(clock, 300, essay, "close", 175, -30)


def demo(folder):
    target = folder / "Demo Essay"
    shutil.copytree(FIXTURE, target)
    essay = target / ESSAY_NAME
    (target / f"{essay.stem}.board.json").write_text(
        json.dumps(
            {"version": 1, "nodes": [{"id": "n1", "kind": "claim", "text": "Steam decided where", "ref": "", "x": 10, "y": 20, "parent": None}], "inbox": []}
        ),
        encoding="utf-8",
    )
    evidence = target / f"{essay.stem}.evidence"
    evidence.mkdir()
    (evidence / "e1.json").write_text(
        json.dumps({"id": "e1", "ref": "allen2009", "text": "High wages and cheap energy", "page": 2, "origin": "pdf", "captured": "2026-12-01T10:00:00Z"}),
        encoding="utf-8",
    )
    (evidence / "e1.png").write_bytes(PIXEL)
    return essay


def rewrite(source, target, change):
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new:
        for info in old.infolist():
            data = change(info.filename, old.read(info.filename))
            if data is not None:
                new.writestr(info.filename, data)


def test_chain(folder, clock):
    failures = []
    essay = folder / "Chain.txt"
    essay.write_text("title: Chain\n---\n\n# One\n", encoding="utf-8")
    writing(essay, clock)
    state = record.verify(record.path_for(essay))
    if not state["ok"] or state["count"] != 10 or state["bad"] is not None:
        failures.append(f"fresh record does not verify: {state}")
    lines = record.path_for(essay).read_text(encoding="utf-8").split("\n")[:-1]
    first = json.loads(lines[0])
    if first["prev"] != "" or first["hash"] != record.digest(first):
        failures.append("first event does not start the chain")
    if not CODE.match(record.code(state["head"])):
        failures.append(f"code has the wrong shape: {record.code(state['head'])}")
    if record.code(state["head"]) == record.code(json.loads(lines[-2])["hash"]):
        failures.append("code does not follow the head")
    if not record.verify(folder / "missing.record.jsonl")["ok"]:
        failures.append("a missing record should verify as empty")
    return failures


def test_tamper_record(folder, clock):
    failures = []
    essay = folder / "Tamper.txt"
    essay.write_text("title: Tamper\n---\n", encoding="utf-8")
    writing(essay, clock)
    target = record.path_for(essay)
    original = target.read_text(encoding="utf-8")
    lines = original.split("\n")[:-1]
    edited = json.loads(lines[1])
    edited["words"] = 4000
    cases = {
        "edited line": [lines[0], record.canonical(edited), *lines[2:]],
        "removed line": [lines[0], *lines[2:]],
        "swapped lines": [lines[0], lines[2], lines[1], *lines[3:]],
        "garbage line": [lines[0], "not json", *lines[2:]],
    }
    for name, changed in cases.items():
        target.write_text("\n".join(changed) + "\n", encoding="utf-8")
        state = record.verify(target)
        if state["ok"] or state["bad"] != 2:
            failures.append(f"{name}: expected a break at line 2, got {state}")
    rehashed = dict(edited, hash=record.digest(edited))
    target.write_text("\n".join([lines[0], record.canonical(rehashed), *lines[2:]]) + "\n", encoding="utf-8")
    if record.verify(target)["bad"] != 3:
        failures.append("rehashing one line should still break the next one")
    target.write_text(original + '{"t":1,"kind":"ty', encoding="utf-8")
    at(clock, 5, essay, "type", 180, 10)
    state = record.verify(target)
    if not state["ok"] or state["count"] != 11:
        failures.append(f"a torn last line should be dropped on append: {state}")
    return failures


def test_summary(folder, clock):
    failures = []
    essay = folder / "Summary.txt"
    essay.write_text("title: Summary\n---\n", encoding="utf-8")
    writing(essay, clock)
    found = record.summary(essay)
    expected = {"ok": True, "events": 10, "words": 175, "typed": 570, "pasted": 430, "pastes": 3, "cited": 2, "minutes": 14.0}
    for key, value in expected.items():
        if found[key] != value:
            failures.append(f"summary {key}: expected {value}, got {found[key]}")
    sessions = [(item["minutes"], item["words"]) for item in found["sessions"]]
    if sessions != [(4.0, 121), (10.0, 54)]:
        failures.append(f"sessions: {sessions}")
    if [item["detail"] for item in found["milestones"]] != ["Introduction done"]:
        failures.append(f"milestones: {found['milestones']}")
    if found["code"] != record.code(found["head"]):
        failures.append("summary code does not match the head")
    if [point[1] for point in found["points"]] != [0, 40, 70, 90, 120, 121, 121, 160, 180, 175]:
        failures.append(f"points: {found['points']}")
    if [(mark["chars"], mark["cited"]) for mark in found["marks"]] != [(180, True), (160, True), (90, False)]:
        failures.append(f"marks: {found['marks']}")
    if not CODE.match(found["milestones"][0]["code"]):
        failures.append(f"milestone code: {found['milestones'][0]}")
    if len(record.thin([[n, n] for n in range(2000)])) != 600 or record.thin([[n, n] for n in range(2000)])[-1] != [1999, 1999]:
        failures.append("thin should keep 600 points ending at the last one")
    return failures


def test_round_trip(folder, clock):
    failures = []
    essay = demo(folder)
    writing(essay, clock)
    out = essay.with_suffix(".eb")
    seal = ebfile.pack(essay, out)
    if not CODE.match(seal["code"]) or seal["events"] != 11:
        failures.append(f"seal: {seal}")
    checked = ebfile.verify(out)
    if not checked["ok"] or checked["code"] != seal["code"]:
        failures.append(f"fresh .eb does not verify: {checked}")
    with zipfile.ZipFile(out) as bundle:
        names = set(bundle.namelist())
        manifest = json.loads(bundle.read("manifest.json"))
    wanted = {"manifest.json", "essay.txt", "board.json", "record.jsonl", "seal.json", "evidence/e1.json", "evidence/e1.png", "data/population.csv"}
    wanted |= {f"images/{file.name}" for file in (FIXTURE / "images").iterdir()}
    if names != wanted:
        failures.append(f"entries: missing {sorted(wanted - names)}, extra {sorted(names - wanted)}")
    if manifest["format"] != "eb" or manifest["version"] != 1 or manifest["title"] != "Steam Power and the Growth of British Industrial Cities":
        failures.append(f"manifest: {manifest}")
    if manifest["app"] != (STUDIO / "version.txt").read_text(encoding="utf-8").strip():
        failures.append("manifest app version is wrong")
    landing = folder / "Opened"
    first = ebfile.unpack(out, landing)
    second = ebfile.unpack(out, landing)
    if first.parent.name != essay.stem or second.parent.name != f"{essay.stem} (2)":
        failures.append(f"unpacked folders: {first.parent.name}, {second.parent.name}")
    if first.read_bytes() != essay.read_bytes():
        failures.append("essay text changed in the round trip")
    for name in ("images/coalbrookdale.jpg", "data/population.csv"):
        if (first.parent / name).read_bytes() != (essay.parent / name).read_bytes():
            failures.append(f"{name} changed in the round trip")
    if json.loads((first.parent / f"{essay.stem}.board.json").read_text(encoding="utf-8"))["nodes"][0]["id"] != "n1":
        failures.append("board did not come back")
    if (first.parent / f"{essay.stem}.evidence" / "e1.png").read_bytes() != PIXEL:
        failures.append("evidence did not come back")
    state = record.verify(record.path_for(first))
    if not state["ok"] or state["head"] != seal["head"]:
        failures.append(f"unpacked record: {state}")
    at(clock, 60, first, "type", 200, 50)
    if not record.verify(record.path_for(first))["ok"]:
        failures.append("writing after opening breaks the chain")
    if [entry.name for entry in landing.iterdir() if entry.name.startswith(".")]:
        failures.append("unpack left a temporary folder behind")
    return failures


def test_tamper_eb(folder, clock):
    failures = []
    essay = demo(folder)
    writing(essay, clock)
    out = essay.with_suffix(".eb")
    ebfile.pack(essay, out)

    def essay_edit(name, data):
        return data.replace(b"steam power", b"STEAM POWER") if name == "essay.txt" else data

    def record_edit(name, data):
        if name != "record.jsonl":
            return data
        lines = data.decode("utf-8").split("\n")
        event = json.loads(lines[2])
        event["delta"] = 1
        lines[2] = record.canonical(event)
        return "\n".join(lines).encode("utf-8")

    def record_cut(name, data):
        return b"\n".join(data.split(b"\n")[:3]) + b"\n" if name == "record.jsonl" else data

    def image_gone(name, data):
        return None if name == "images/manchester.jpg" else data

    def image_swap(name, data):
        return PIXEL if name == "images/manchester.jpg" else data

    def seal_gone(name, data):
        return None if name == "seal.json" else data

    def extra(name, data):
        return data

    cases = {
        "essay edited after seal": (essay_edit, "edited after it was shared"),
        "record line edited": (record_edit, "broken at line 3"),
        "record cut short": (record_cut, "does not match this copy"),
        "image removed": (image_gone, "images/manchester.jpg is missing"),
        "image replaced": (image_swap, "images/manchester.jpg was changed"),
        "seal removed": (seal_gone, "seal.json is missing"),
    }
    for name, (change, reason) in cases.items():
        target = folder / f"{name}.eb"
        rewrite(out, target, change)
        checked = ebfile.verify(target)
        if checked["ok"] or not any(reason in item for item in checked["reasons"]):
            failures.append(f"{name}: expected '{reason}', got {checked}")
    target = folder / "added.eb"
    rewrite(out, target, extra)
    with zipfile.ZipFile(target, "a") as bundle:
        bundle.writestr("evidence/fake.json", "{}")
    checked = ebfile.verify(target)
    if checked["ok"] or "evidence/fake.json was added after it was shared" not in checked["reasons"]:
        failures.append(f"added file: {checked}")
    junk = folder / "junk.eb"
    junk.write_bytes(b"not a zip")
    if ebfile.verify(junk)["ok"]:
        failures.append("a non-zip file verified")
    return failures


def test_old_codes_still_verify(folder, clock):
    failures = []
    essay = demo(folder)
    writing(essay, clock)
    out = essay.with_suffix(ebfile.EXTENSION)
    seal = ebfile.pack(essay, out)
    old_code = record.code(seal["head"], record.OLD_PREFIX)
    if "EB" in seal["code"].split("-")[0] or not old_code.startswith("EB-"):
        failures.append(f"new codes should not carry the old name: {seal['code']}")

    def relabel(code):
        def change(name, data):
            if name != "seal.json":
                return data
            sealed = json.loads(data)
            sealed["code"] = code
            return json.dumps(sealed).encode("utf-8")

        return change

    older = folder / "older.manicule"
    rewrite(out, older, relabel(old_code))
    checked = ebfile.verify(older)
    if not checked["ok"] or checked["code"] != old_code:
        failures.append(f"a file sealed with an old code should still verify and keep its code: {checked}")
    forged = folder / "forged.manicule"
    rewrite(out, forged, relabel("EB-AAAA-AAAA"))
    if ebfile.verify(forged)["ok"]:
        failures.append("a code that does not match the record must fail")
    return failures


def test_traversal(folder, clock):
    failures = []
    manifest = json.dumps({"format": "eb", "version": 1, "title": "Evil", "created": "", "app": ""})
    for bad in ("../evil.txt", "images/../../evil.txt", "/evil.txt", "C:/evil.txt", "images\\..\\..\\evil.txt", "evidence/../../evil.txt"):
        source = folder / "Evil.eb"
        with zipfile.ZipFile(source, "w") as bundle:
            bundle.writestr("manifest.json", manifest)
            bundle.writestr("essay.txt", "title: Evil\n---\n")
            bundle.writestr(bad, "owned")
        landing = folder / "Landing"
        try:
            ebfile.unpack(source, landing)
            failures.append(f"{bad}: unpack did not refuse")
        except ValueError:
            pass
        escaped = [file for file in folder.rglob("evil.txt")]
        if escaped or (landing.is_dir() and any(landing.iterdir())):
            failures.append(f"{bad}: files were written ({escaped})")
        if ebfile.verify(source)["ok"]:
            failures.append(f"{bad}: verify passed")
    for good in ("images/a.png", "evidence/e1.json", "essay.txt"):
        if not ebfile.safe(good):
            failures.append(f"{good} was treated as unsafe")
    return failures


def test_storage_move_into_own_subfolder(folder, clock):
    failures = []
    old = folder / "Manicule"
    (old / "Essay").mkdir(parents=True)
    (old / "Essay" / "Essay.txt").write_text("title: Essay\n---\n", encoding="utf-8")
    (old / "Loose.txt").write_text("title: Loose\n---\n", encoding="utf-8")
    new = old / "Synced" / "Manicule"
    try:
        moved = storage.Storage(folder / "data", None).move(old, new)
    except Exception as error:
        return [f"moving into a folder inside the old one failed with {type(error).__name__}"]
    if not (new / "Essay" / "Essay.txt").is_file() or not (new / "Loose.txt").is_file():
        failures.append(f"documents were not moved: {sorted(str(path.relative_to(folder)) for path in folder.rglob('*.txt'))}")
    if len(moved) != 2:
        failures.append(f"moved paths were not all reported: {moved}")
    return failures


def test_broken_bundle(folder, clock):
    failures = []
    essay = folder / "Whole" / "Whole.txt"
    essay.parent.mkdir()
    essay.write_text("title: Whole\n---\n\nHello\n", encoding="utf-8")
    ebfile.pack(essay, folder / "Whole.manicule")
    whole = (folder / "Whole.manicule").read_bytes()
    for name, data in (("garbage", b"not a zip at all"), ("half", whole[: len(whole) // 2]), ("empty", b"")):
        source = folder / f"{name}.manicule"
        source.write_bytes(data)
        try:
            ebfile.unpack(source, folder / "Landing")
            failures.append(f"{name}: unpack did not refuse")
        except ValueError as error:
            if str(error) != ebfile.NOT_OURS:
                failures.append(f"{name}: refused with {error!r}")
        except Exception as error:
            failures.append(f"{name}: refused with {type(error).__name__} instead of words")
    return failures


def test_manicule_round_trip(folder, clock):
    failures = []
    essay = demo(folder)
    writing(essay, clock)
    out = essay.with_suffix(ebfile.EXTENSION)
    seal = ebfile.pack(essay, out)
    if out.suffix != ".manicule" or not ebfile.is_bundle(out) or not ebfile.is_bundle(folder / "Old.EB") or ebfile.is_bundle(essay):
        failures.append(f"bundle names: {out.name}")
    checked = ebfile.verify(out)
    if not checked["ok"] or checked["code"] != seal["code"]:
        failures.append(f"fresh .manicule does not verify: {checked}")
    with zipfile.ZipFile(out) as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
    if manifest["format"] != "eb" or manifest["version"] != 1:
        failures.append(f"the container format should stay the same: {manifest}")
    if ebfile.title(out) != "Steam Power and the Growth of British Industrial Cities":
        failures.append(f"title from the manifest: {ebfile.title(out)!r}")
    opened = ebfile.unpack(out, folder / "Opened")
    if opened.read_bytes() != essay.read_bytes() or opened.suffix != ".txt":
        failures.append("a .manicule file should open into the same essay")
    if ebfile.verify(folder / "missing.manicule")["ok"] or ebfile.title(folder / "missing.manicule") != "":
        failures.append("a missing file should not verify or have a title")
    return failures


def test_eb_resaves_as_manicule(folder, clock):
    failures = []
    essay = demo(folder)
    writing(essay, clock)
    old = essay.with_suffix(".eb")
    ebfile.pack(essay, old)
    original = old.read_bytes()
    opened = ebfile.unpack(old, folder / "Opened")
    if opened.read_bytes() != essay.read_bytes() or not record.verify(record.path_for(opened))["ok"]:
        failures.append("an old .eb should still open with its writing record")
    fresh = essay.with_suffix(ebfile.EXTENSION)
    ebfile.pack(essay, fresh)
    kept = ebfile.retire(old, fresh)
    if old.exists() or kept != old.with_name(f"{old.name}.old") or kept.read_bytes() != original:
        failures.append(f"the old .eb should be renamed byte for byte: {kept}")
    if not ebfile.verify(fresh)["ok"]:
        failures.append("the new .manicule should verify")
    ebfile.pack(essay, old)
    second = ebfile.retire(old, fresh)
    if second is None or second.name != f"{essay.stem} 2.eb.old" or not kept.is_file():
        failures.append(f"a second retire should not replace the first: {second}")
    ebfile.pack(essay, old)
    broken = folder / "broken.manicule"
    broken.write_bytes(b"not a zip")
    if ebfile.retire(old, broken) is not None or not old.is_file():
        failures.append("the .eb must stay when the new file does not verify")
    if ebfile.retire(folder / "none.eb", fresh) is not None:
        failures.append("retiring a missing .eb should do nothing")
    return failures


def test_folder_migration(folder, clock):
    failures = []
    old, new = folder / "Essay Builder", folder / "Manicule"
    (old / "Essays").mkdir(parents=True)
    (old / "Essays" / "a.txt").write_text("kept", encoding="utf-8")
    found, note = storage.migrate(old, new)
    if found != new or old.exists() or (new / "Essays" / "a.txt").read_text(encoding="utf-8") != "kept" or not note:
        failures.append(f"move: {found}, {note}")
    old.mkdir()
    (old / "b.txt").write_text("old", encoding="utf-8")
    found, note = storage.migrate(old, new)
    if found != new or note or (old / "b.txt").read_text(encoding="utf-8") != "old" or (new / "b.txt").exists():
        failures.append(f"both exist: the new folder wins and the old one is left alone: {found}, {note}")
    lone = folder / "Lone"
    lone.mkdir()

    def refuse(*args):
        raise PermissionError("in use")

    real = storage.os.rename
    storage.os.rename = refuse
    try:
        found, note = storage.migrate(lone, folder / "Lone new")
    finally:
        storage.os.rename = real
    if found != lone or not lone.is_dir() or (folder / "Lone new").exists() or "in use" not in (note or ""):
        failures.append(f"failure should keep the old folder and say why: {found}, {note}")
    found, note = storage.migrate(folder / "Nothing", folder / "Nothing new")
    if found != folder / "Nothing new" or note:
        failures.append(f"nothing to move: {found}, {note}")
    return failures


def test_essays_folder_migration(folder, clock):
    failures = []
    home = folder / "home"
    docs = home / "Documents"
    saved = {key: os.environ.get(key) for key in ("USERPROFILE", "HOME")}
    real = storage.documents
    os.environ["USERPROFILE"] = os.environ["HOME"] = str(home)
    storage.documents = lambda: docs
    try:
        if Path.home() != home:
            return ["the test must never touch the real home folder"]
        (docs / "Essay Builder" / "Draft").mkdir(parents=True)
        (docs / "Essay Builder" / "Draft" / "Draft.txt").write_text("words", encoding="utf-8")
        plain = storage.Storage(folder / "data", None)
        if plain.initial() != docs / "Manicule" or not (docs / "Manicule" / "Draft" / "Draft.txt").is_file() or (docs / "Essay Builder").exists():
            failures.append("the default essays folder should move to Documents/Manicule")
        if plain.moved != {str(docs / "Essay Builder"): str(docs / "Manicule")}:
            failures.append(f"the move should be reported so recent files follow: {plain.moved}")
        shutil.move(str(docs / "Manicule"), str(docs / "Essay Builder"))
        chosen = storage.Storage(folder / "chosen", None)
        chosen.choose(docs / "Essay Builder")
        if chosen.initial() != docs / "Manicule" or chosen.chosen() != docs / "Manicule":
            failures.append(f"a chosen default folder should move and be remembered: {chosen.chosen()}")
        cloud = folder / "OneDrive" / "Essay Builder"
        cloud.mkdir(parents=True)
        custom = storage.Storage(folder / "custom", None)
        custom.choose(cloud)
        if custom.initial() != cloud or not cloud.is_dir() or custom.chosen() != cloud:
            failures.append("a custom folder should stay as it is")
        (docs / "Essay Builder").mkdir()
        both = storage.Storage(folder / "both", None)
        both.choose(docs / "Essay Builder")
        if both.initial() != docs / "Essay Builder":
            failures.append("a chosen old folder should be kept when the new one already exists")
        given = storage.Storage(folder / "given", folder / "elsewhere")
        if given.initial() != folder / "elsewhere":
            failures.append("an essays folder from the environment should be used as it is")
    finally:
        storage.documents = real
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    return failures


LIBRARY = """
import json, serve
print(json.dumps({"data": str(serve.DATA), "essays": str(serve.ESSAYS), "items": [[item["path"], item["name"]] for item in serve.STATE.library()]}))
"""


def test_library_finds_both_extensions(folder, clock):
    failures = []
    essays = folder / "essays"
    essay = demo(essays)
    writing(essay, clock)
    ebfile.pack(essay, essay.with_suffix(".manicule"))
    ebfile.pack(essay, essays / "From a friend.eb")
    ebfile.pack(essay, essays / "Shared.manicule")
    ebfile.pack(essay, essays / "Opened.eb")
    ebfile.unpack(essays / "Opened.eb", essays)
    ebfile.pack(essay, essays / "Retired.eb")
    (essays / "Retired.eb").rename(essays / "Retired.eb.old")
    for names in (("MANICULE_DATA", "MANICULE_ESSAYS"), ("ESSAY_BUILDER_DATA", "ESSAY_BUILDER_ESSAYS")):
        data = folder / names[0].lower()
        data.mkdir()
        env = {key: value for key, value in os.environ.items() if not key.startswith(("MANICULE_", "ESSAY_BUILDER_"))}
        env.update({names[0]: str(data), names[1]: str(essays)})
        run = subprocess.run([sys.executable, "-c", LIBRARY], cwd=STUDIO, env=env, capture_output=True, text=True)
        if run.returncode:
            return [f"serve did not start: {run.stderr[-800:]}"]
        found = json.loads(run.stdout.strip().splitlines()[-1])
        if found["data"] != str(data) or found["essays"] != str(essays):
            failures.append(f"{names}: the environment folders should be used: {found['data']}, {found['essays']}")
        paths = {Path(path).relative_to(essays).as_posix(): name for path, name in found["items"]}
        wanted = {"Demo Essay/Industrial Revolution Essay.txt", "From a friend.eb", "Shared.manicule", "Opened/Opened.txt"}
        if set(paths) != wanted:
            failures.append(f"{names}: library should list essays and unopened shares: {sorted(paths)}")
        if paths.get("Shared.manicule") != "Steam Power and the Growth of British Industrial Cities":
            failures.append(f"a share should show its title: {paths.get('Shared.manicule')!r}")
    return failures


SHIFT = """
import json, sys, serve
serve.shift_paths({sys.argv[1]: sys.argv[2]})
"""


def test_settings_follow_moved_essays(folder, clock):
    failures = []
    data, essays = folder / "data", folder / "essays"
    data.mkdir()
    essays.mkdir()
    old, new = str(folder / "Essay Builder"), str(folder / "Manicule")
    draft, other = rf"{old}\Draft\Draft.txt" if sys.platform == "win32" else f"{old}/Draft/Draft.txt", str(folder / "Elsewhere" / "Other.txt")
    moved = draft.replace(old, new, 1)
    prefs = {"studio.where": json.dumps({draft: {"pos": 4}, other: {"pos": 2}}), "studio.mode": json.dumps({draft: "think"}), "studio.theme": "periwinkle", "studio.title": "[Works Cited]{font=Cambria}"}
    (data / "prefs.json").write_text(json.dumps(prefs), encoding="utf-8")
    (data / "recent.json").write_text(json.dumps([draft, other]), encoding="utf-8")
    (data / "exports.json").write_text(json.dumps({draft: {"pdf": "x.pdf"}}), encoding="utf-8")
    env = {key: value for key, value in os.environ.items() if not key.startswith(("MANICULE_", "ESSAY_BUILDER_"))}
    env.update({"MANICULE_DATA": str(data), "MANICULE_ESSAYS": str(essays)})
    run = subprocess.run([sys.executable, "-c", SHIFT, old, new], cwd=STUDIO, env=env, capture_output=True, text=True)
    if run.returncode:
        return [f"serve did not start: {run.stderr[-800:]}"]
    saved = json.loads((data / "prefs.json").read_text(encoding="utf-8"))
    if json.loads(saved["studio.where"]) != {moved: {"pos": 4}, other: {"pos": 2}}:
        failures.append(f"where you stopped should follow the moved folder: {saved['studio.where']}")
    if json.loads(saved["studio.mode"]) != {moved: "think"}:
        failures.append(f"the remembered mode should follow the moved folder: {saved['studio.mode']}")
    if saved["studio.theme"] != "periwinkle" or saved["studio.title"] != "[Works Cited]{font=Cambria}":
        failures.append("plain settings must stay unchanged")
    if json.loads((data / "recent.json").read_text(encoding="utf-8")) != [moved, other]:
        failures.append("recent files should follow the moved folder")
    if list(json.loads((data / "exports.json").read_text(encoding="utf-8"))) != [moved]:
        failures.append("export records should follow the moved folder")
    return failures


def fingerprint(html):
    def swap(match):
        path = Path(url2pathname(urlparse(match.group(0)).path))
        return f"sha256:{hashlib.sha256(path.read_bytes()).hexdigest()}" if path.is_file() else f"gone:{path.name}"

    return FILE_URI.sub(swap, html)


def rendered(essay):
    ebfile.engine()
    from lib.parse import compile_text

    compiler, head, body, title, report = compile_text(essay, essay.read_text(encoding="utf-8-sig"), True)
    return fingerprint(body), report.errors, report.warnings


def linked_project(folder):
    project = folder / "author" / "Project"
    report = project / "Report"
    for place in (report / "code", report / "assets", project / "shared", folder / "author" / "Pictures"):
        place.mkdir(parents=True)
    (report / "code" / "main.py").write_text("def main():\n    return 'linked listing'\n", encoding="utf-8")
    (report / "code" / "other.py").write_text("print('not referenced')\n", encoding="utf-8")
    (report / "assets" / "logo.png").write_bytes(PIXEL)
    (report / "assets" / "unused.png").write_bytes(PIXEL)
    (report / "Notes.txt").write_text("title: Notes\n---\n", encoding="utf-8")
    (project / "scores.csv").write_text("Name,Score\nAda,3\nGrace,5\n", encoding="utf-8")
    (project / "shared" / "part.txt").write_text("Included from a shared folder.\n", encoding="utf-8")
    photo = folder / "author" / "Pictures" / "photo.png"
    photo.write_bytes(PIXEL)
    essay = report / "Report.txt"
    essay.write_text(LINKED_TEXT.format(photo=photo.as_posix()), encoding="utf-8")
    return essay, photo.as_posix()


DEVICE = """
import json, sys, threading, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
import ebfile, record, serve
from lib.parse import compile_text
bundle = Path(sys.argv[1])
serve.STATE.open(bundle)
essay = serve.STATE.path
compiler, head, body, title, report = compile_text(essay, essay.read_text(encoding="utf-8-sig"), True)
server = ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
listing = urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}/file/code/main.py", timeout=20).read().decode("utf-8")
server.shutdown()
print(json.dumps({"essay": str(essay), "home": str(Path.home()), "verify": ebfile.verify(bundle), "record": record.verify(record.path_for(essay)), "body": body, "errors": report.errors, "warnings": report.warnings, "listing": listing}))
"""


def another_device(folder, bundle):
    device = folder / "device"
    for name in ("home", "data", "essays"):
        (device / name).mkdir(parents=True)
    env = {key: value for key, value in os.environ.items() if not key.startswith(("MANICULE_", "ESSAY_BUILDER_"))}
    env.update({"HOME": str(device / "home"), "USERPROFILE": str(device / "home"), "MANICULE_DATA": str(device / "data"), "MANICULE_ESSAYS": str(device / "essays")})
    run = subprocess.run([sys.executable, "-c", DEVICE, str(bundle)], cwd=STUDIO, env=env, capture_output=True, text=True, encoding="utf-8")
    if run.returncode:
        raise RuntimeError(run.stderr[-800:])
    return device, json.loads(run.stdout.strip().splitlines()[-1])


def test_linked_files_travel(folder, clock):
    failures = []
    essay, photo = linked_project(folder)
    writing(essay, clock)
    original = essay.read_bytes()
    body, errors, warnings = rendered(essay)
    if errors:
        return [f"the author's document should render cleanly first: {errors}"]
    out = folder / "Report.manicule"
    seal = ebfile.pack(essay, out)
    with zipfile.ZipFile(out) as bundle:
        names = set(bundle.namelist())
        manifest = json.loads(bundle.read("manifest.json"))
        sealed = bundle.read("essay.txt")
    links = manifest.get("links") or {}
    wanted = {"code/main.py": "main.py", "../scores.csv": "scores.csv", photo: "photo.png", "../shared/part.txt": "part.txt"}
    if set(links) != set(wanted):
        failures.append(f"every outside reference should be in the map, nothing else: {links}")
    for key, name in wanted.items():
        value = links.get(key, "")
        if not re.fullmatch(rf"linked/\d+/{re.escape(name)}", value) or value not in names:
            failures.append(f"{key} should be packed under linked/: {value!r}")
    if "assets/logo.png" not in names or any(name in names for name in ("assets/unused.png", "linked/code/other.py")) or any(name.endswith("other.py") for name in names):
        failures.append(f"only referenced files should be packed: {sorted(names)}")
    if sealed != original or b"linked/" in sealed:
        failures.append("the sealed text must stay byte for byte what was written")
    if str(folder) in json.dumps({key: value for key, value in manifest.items() if key != "links"}) or any(str(folder) in value for value in links.values()):
        failures.append(f"author paths may only appear as map keys: {manifest}")
    if not ebfile.verify(out)["ok"]:
        failures.append(f"the sealed file should verify: {ebfile.verify(out)}")
    shutil.rmtree(folder / "author")
    try:
        device, found = another_device(folder, out)
    except RuntimeError as error:
        return failures + [f"the other device could not open it: {error}"]
    opened = Path(found["essay"])
    if found["home"] != str(device / "home") or device not in opened.parents:
        failures.append(f"the other device should be a fresh home: {found['home']}, {opened}")
    if not found["verify"]["ok"] or found["verify"]["code"] != seal["code"]:
        failures.append(f"the seal should verify on the other device: {found['verify']}")
    if not found["record"]["ok"] or found["record"]["head"] != seal["head"]:
        failures.append(f"the record should verify on the other device: {found['record']}")
    if opened.read_bytes() != original:
        failures.append("the received text should be byte for byte the author's")
    if found["listing"].splitlines() != ["def main():", "    return 'linked listing'"]:
        failures.append(f"the studio should serve a linked file by its original reference: {found['listing']!r}")
    if found["errors"] or found["warnings"] != warnings:
        failures.append(f"the received document should report what the author saw: {found['errors']}, {found['warnings']}")
    shown = fingerprint(found["body"])
    if shown != body:
        failures.append("every block should render exactly as it did for the author")
    for piece in ("linked listing", "Grace", "Included from a shared folder."):
        if piece not in shown:
            failures.append(f"{piece!r} should be on the received page")
    if shown.count("<img") != 2 or "gone:" in shown or "not found" in shown:
        failures.append("both pictures should render from the packed copies")
    from lib import util

    mapped = util.linked(opened)
    if set(mapped) != set(wanted) or not all(path.is_file() and opened.parent in path.parents for path in mapped.values()):
        failures.append(f"the studio should find every linked file next to the document: {mapped}")
    if not (opened.parent / f"{opened.stem}.linked" / "map.json").is_file() or "linked" not in ebfile.sidecars(opened):
        failures.append("the linked files should sit in the document's own linked folder")
    return failures


def test_missing_file_asks_first(folder, clock):
    failures = []
    essay = folder / "Gone" / "Gone.txt"
    essay.parent.mkdir()
    (essay.parent / "here.png").write_bytes(PIXEL)
    essay.write_text("title: Gone\n---\n\n:::code\nsrc: code/gone.py\n:::\n\n![Here](here.png)\n", encoding="utf-8")
    writing(essay, clock)
    log = record.path_for(essay).read_bytes()
    seen = rendered(essay)[1]
    out = folder / "Gone.manicule"
    try:
        ebfile.pack(essay, out)
        failures.append("sealing with a missing file must stop and ask first")
    except ebfile.Missing as missing:
        if str(missing) != "gone.py is missing" or missing.problems != [("code/gone.py", "missing")]:
            failures.append(f"the warning should be one short line naming the file: {missing!r}, {missing.problems}")
    if out.exists() or record.path_for(essay).read_bytes() != log:
        failures.append("a stopped seal must not write the file or touch the record")
    seal = ebfile.pack(essay, out, anyway=True)
    with zipfile.ZipFile(out) as bundle:
        links = json.loads(bundle.read("manifest.json")).get("links")
    if not ebfile.verify(out)["ok"] or seal["events"] != 11 or links != {"here.png": "linked/1/here.png"}:
        failures.append(f"sealing anyway should still seal what is there: {links}")
    opened = ebfile.unpack(out, folder / "Opened")
    errors = rendered(opened)[1]
    if errors != seen or len(errors) != 1 or "code/gone.py" not in errors[0]:
        failures.append(f"the received copy should show the same missing file the author sealed with: {errors}, {seen}")
    two = folder / "Two" / "Two.txt"
    two.parent.mkdir()
    two.write_text("title: Two\n---\n\n![A](a.png)\n\n![B](b.png)\n", encoding="utf-8")
    try:
        ebfile.pack(two, folder / "Two.manicule")
        failures.append("two missing pictures must stop the seal")
    except ebfile.Missing as missing:
        if str(missing) != "a.png and 1 more are missing":
            failures.append(f"several missing files should still be one line: {missing}")
    return failures


def test_linked_files_are_safe(folder, clock):
    failures = []
    system = Path(os.environ.get("SystemRoot", "C:/Windows")) / "win.ini" if sys.platform == "win32" else Path("/etc/hosts")
    if system.is_file():
        essay = folder / "System" / "System.txt"
        essay.parent.mkdir()
        essay.write_text(f"title: System\n---\n\n:::code\nsrc: {system.as_posix()}\n:::\n", encoding="utf-8")
        try:
            ebfile.pack(essay, folder / "System.manicule")
            failures.append("a system file must never be packed")
        except ebfile.Missing as missing:
            if str(missing) != f"{system.name} can't be included":
                failures.append(f"a refused file should be named in one line: {missing}")
    elsewhere = folder / "Elsewhere"
    elsewhere.mkdir()
    (elsewhere / "main.py").write_text("print('outside')\n", encoding="utf-8")
    essay = folder / "Linky" / "Linky.txt"
    essay.parent.mkdir()
    essay.write_text("title: Linky\n---\n\n:::code\nsrc: code/main.py\n:::\n", encoding="utf-8")
    try:
        if sys.platform == "win32":
            import _winapi

            _winapi.CreateJunction(str(elsewhere), str(essay.parent / "code"))
        else:
            os.symlink(elsewhere, essay.parent / "code")
        made = True
    except OSError:
        made = False
    if made:
        try:
            ebfile.pack(essay, folder / "Linky.manicule")
            failures.append("a file reached through a link must not be packed")
        except ebfile.Missing as missing:
            if missing.problems != [("code/main.py", "blocked")]:
                failures.append(f"a linked folder should be refused: {missing.problems}")
        os.rmdir(essay.parent / "code") if sys.platform == "win32" else (essay.parent / "code").unlink()
    big = folder / "Big" / "Big.txt"
    big.parent.mkdir()
    (big.parent / "data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    big.write_text("title: Big\n---\n\n:::table\nsrc: data.csv\n:::\n", encoding="utf-8")
    log = record.path_for(big).read_bytes() if record.path_for(big).is_file() else b""
    limit = ebfile.LIMIT
    ebfile.LIMIT = 20
    try:
        ebfile.pack(big, folder / "Big.manicule")
        failures.append("a seal over the size limit must be refused")
    except ebfile.Missing:
        failures.append("the size limit is not a missing file")
    except ValueError as error:
        if str(error) != ebfile.TOO_LARGE:
            failures.append(f"the size limit should say so: {error}")
    finally:
        ebfile.LIMIT = limit
    if (folder / "Big.manicule").exists() or (record.path_for(big).read_bytes() if record.path_for(big).is_file() else b"") != log:
        failures.append("a refused seal must not write the file or touch the record")
    manifest = {
        "format": "eb",
        "version": 1,
        "title": "Evil",
        "created": "",
        "app": "",
        "links": {"a": "../../owned.txt", "b": "linked/1/x.txt", "c": "linked/x.txt", "d": "essay.txt", "e": "images/ok.png"},
    }
    source = folder / "Evil.manicule"
    with zipfile.ZipFile(source, "w") as bundle:
        bundle.writestr("manifest.json", json.dumps(manifest))
        bundle.writestr("essay.txt", "title: Evil\n---\n")
        bundle.writestr("images/ok.png", PIXEL)
        bundle.writestr("linked/x.txt", "skipped")
    opened = ebfile.unpack(source, folder / "Landing")
    stored = json.loads((opened.parent / f"{opened.stem}.linked" / "map.json").read_text(encoding="utf-8"))
    if stored != {"e": "images/ok.png"} or (opened.parent / "x.txt").exists() or list(folder.rglob("owned.txt")):
        failures.append(f"only safe map entries to packed files may be kept: {stored}")
    (opened.parent / f"{opened.stem}.linked" / "map.json").write_text(json.dumps({"a": "../owned.txt", "b": "linked/../../owned.txt", "c": "C:/owned.txt", "d": "linked/1/fine.txt"}), encoding="utf-8")
    from lib import util

    if set(util.linked(opened)) != {"d"} or util.linked(opened)["d"] != opened.parent / f"{opened.stem}.linked" / "1" / "fine.txt":
        failures.append(f"the engine must ignore unsafe map entries: {util.linked(opened)}")
    return failures


def test_old_mapless_files_still_open(folder, clock):
    failures = []
    essay, photo = linked_project(folder)
    writing(essay, clock)
    gather = ebfile.gather
    ebfile.gather = lambda essay, text, packed: ({}, {}, [])
    try:
        ebfile.pack(essay, folder / "Old.manicule")
    finally:
        ebfile.gather = gather
    with zipfile.ZipFile(folder / "Old.manicule") as bundle:
        names = set(bundle.namelist())
        manifest = json.loads(bundle.read("manifest.json"))
    if "links" in manifest or any(name.startswith("linked/") for name in names):
        failures.append(f"an old file has no map: {manifest}")
    original = essay.read_bytes()
    shutil.rmtree(folder / "author")
    checked = ebfile.verify(folder / "Old.manicule")
    opened = ebfile.unpack(folder / "Old.manicule", folder / "Opened")
    if not checked["ok"] or opened.read_bytes() != original or not record.verify(record.path_for(opened))["ok"]:
        failures.append(f"an old file should verify and open as before: {checked}")
    if (opened.parent / f"{opened.stem}.linked").exists():
        failures.append("an old file should not grow a linked folder")
    errors = rendered(opened)[1]
    if len(errors) != 4 or "image not found" not in " ".join(errors) or "logo" in " ".join(errors):
        failures.append(f"an old file should render as before, outside files missing and folder files present: {errors}")
    plain = demo(folder / "Plain")
    writing(plain, clock)
    ebfile.pack(plain, folder / "Plain.manicule")
    with zipfile.ZipFile(folder / "Plain.manicule") as bundle:
        if "links" in json.loads(bundle.read("manifest.json")):
            failures.append("a document with no outside files should seal exactly as before")
    reopened = ebfile.unpack(folder / "Plain.manicule", folder / "Plain opened")
    if rendered(reopened)[0] != rendered(plain)[0]:
        failures.append("a document with no outside files should render the same after opening")
    return failures


TESTS = [
    test_chain,
    test_tamper_record,
    test_summary,
    test_round_trip,
    test_tamper_eb,
    test_old_codes_still_verify,
    test_traversal,
    test_broken_bundle,
    test_storage_move_into_own_subfolder,
    test_manicule_round_trip,
    test_eb_resaves_as_manicule,
    test_folder_migration,
    test_essays_folder_migration,
    test_library_finds_both_extensions,
    test_settings_follow_moved_essays,
    test_linked_files_travel,
    test_missing_file_asks_first,
    test_linked_files_are_safe,
    test_old_mapless_files_still_open,
]


def main():
    failures, passed = [], 0
    try:
        for test in TESTS:
            with tempfile.TemporaryDirectory() as temp:
                record.CLOCK = Clock()
                found = test(Path(temp), record.CLOCK)
            if found:
                failures += [f"{test.__name__}: {line}" for line in found]
                print(f"FAIL {test.__name__}")
            else:
                passed += 1
                print(f"ok   {test.__name__}")
    finally:
        record.CLOCK = record.time.time
    print(f"{passed}/{len(TESTS)} passed")
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print("OK: record chain, .manicule and .eb seal, unpack guard and folder moves all hold")


if __name__ == "__main__":
    main()
