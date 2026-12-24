import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent

CASES = [
    ("/api/prefs", b"not json", 400),
    ("/api/prefs", b"[1, 2]", 400),
    ("/api/open", b'"text"', 400),
    ("/api/render", b"{", 400),
    ("/api/open", b"{}", 400),
    ("/api/eb_open", b"{}", 400),
    ("/api/prefs", b'{"studio.zoom": "1"}', 200),
]


def post(url, data):
    request = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return answer.status, json.loads(answer.read() or b"null")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"null")


def locked_save(url, temp):
    from playwright.sync_api import sync_playwright

    essay = temp / "essays" / "Locked" / "Locked.txt"
    essay.parent.mkdir(parents=True)
    essay.write_text("title: Locked\n---\n\n# One\n\nHello\n", encoding="utf-8")
    post(url + "/api/open", json.dumps({"path": str(essay)}).encode("utf-8"))
    found = []
    with sync_playwright() as play:
        browser = play.chromium.launch(channel="msedge")
        try:
            page = browser.new_page()
            page.goto(url + "/")
            page.wait_for_function("() => typeof S !== 'undefined' && S.name", timeout=30000)
            os.chmod(essay, stat.S_IREAD)
            try:
                page.evaluate("async () => { S.source += '\\nMore'; await saveNow(); }")
                text = page.evaluate("() => document.querySelector('#toast').textContent")
                if "Not saved" not in text:
                    found.append(f"a failed save stayed silent (toast: {text!r})")
                if page.evaluate("() => savedSource === S.source"):
                    found.append("a failed save was marked as saved")
            finally:
                os.chmod(essay, stat.S_IREAD | stat.S_IWRITE)
        finally:
            browser.close()
    return found


def leaks(answer, temp):
    text = json.dumps(answer)
    return any(part in text for part in ("Error", "Errno", "Traceback", str(temp).replace("\\", "\\\\"), str(Path.home()).replace("\\", "\\\\")))


def bad_values(url, temp):
    found = []
    essay = temp / "essays" / "Values" / "Values.txt"
    essay.parent.mkdir(parents=True)
    essay.write_text("title: Values\n---\n\n# One\n\nHello\n", encoding="utf-8")
    post(url + "/api/open", json.dumps({"path": str(essay)}).encode("utf-8"))
    source = essay.read_text(encoding="utf-8")
    for route, body in (
        ("/api/save", {"source": source, "keep": "abc"}),
        ("/api/save", {"source": source, "keep": "2.5"}),
        ("/api/save", {"source": source, "stamp": "abc"}),
        ("/api/save", {"source": source, "stamp": "NaN"}),
        ("/api/peek_page", {"page": "abc"}),
        ("/api/sharpen", {"dpi": "abc"}),
    ):
        status, answer = post(url + route, json.dumps(body).encode("utf-8"))
        if status != 200 or leaks(answer, temp):
            found.append(f"{route} {body}: {status} {answer}")
    status, answer = post(url + "/api/open", json.dumps({"path": str(temp / "essays" / "Gone" / "Gone.txt")}).encode("utf-8"))
    if not (isinstance(answer, dict) and answer.get("error")) or leaks(answer, temp):
        found.append(f"a failed open showed internal details: {answer}")
    os.chmod(essay, stat.S_IREAD)
    try:
        status, answer = post(url + "/api/save", json.dumps({"source": source + "\nKept when locked\n"}).encode("utf-8"))
    finally:
        os.chmod(essay, stat.S_IREAD | stat.S_IWRITE)
    if not (isinstance(answer, dict) and answer.get("error")) or leaks(answer, temp):
        found.append(f"a failed save showed internal details: {answer}")
    if not any("Kept when locked" in file.read_text(encoding="utf-8") for file in (temp / "data" / "backups").rglob("*.txt")):
        found.append("a failed save left the text in no backup")
    if [file.name for file in essay.parent.iterdir() if file.name.endswith(".saving")]:
        found.append("a failed save left a .saving file behind")
    status, answer = post(url + "/api/storage_set", json.dumps({"path": "relative-storage-probe"}).encode("utf-8"))
    stray = Path.cwd() / "relative-storage-probe"
    if not (isinstance(answer, dict) and answer.get("error")) or stray.exists():
        found.append(f"a relative storage folder was accepted: {answer}")
    if stray.is_dir():
        stray.rmdir()
    status, made = post(url + "/api/export", b"{}")
    status, answer = post(url + "/api/copy_export", json.dumps({"name": made.get("name") or "Values.pdf", "path": "relative-export-probe.pdf"}).encode("utf-8"))
    stray = Path.cwd() / "relative-export-probe.pdf"
    if not (isinstance(answer, dict) and answer.get("error")) or stray.exists():
        found.append(f"a relative export path was accepted: {answer}")
    stray.unlink(missing_ok=True)
    kept = sorted((temp / "data" / "backups").rglob("*.txt"), key=lambda file: file.stat().st_mtime)
    if kept:
        kept[-1].write_bytes(b"\xff\xfe damaged \x81")
    status, answer = post(url + "/api/save", json.dumps({"source": source + "\nAfter damage\n"}).encode("utf-8"))
    if status != 200 or not answer.get("ok"):
        found.append(f"a damaged version broke saving: {status} {answer}")
    status, answer = post(url + "/api/versions", b"{}")
    if status != 200 or not answer.get("versions"):
        found.append(f"a damaged version broke the version list: {status} {answer}")
    return found


def get(url):
    with urllib.request.urlopen(url, timeout=20) as answer:
        return answer.status, json.loads(answer.read() or b"null")


def gone_and_facts(url, temp):
    found = []
    folder = temp / "essays" / "Facts"
    folder.mkdir(parents=True)
    empty = folder / "Empty subject.txt"
    empty.write_text("title: Empty subject\nsubject:\ncover: no\nword-limit:\ncontents: no\n---\n\n# One\n\nHello\n", encoding="utf-8")
    full = folder / "Full subject.txt"
    full.write_text("title: Full subject\nsubject: History\nword-limit: 2,500\n---\n\n# One\n\nHello\n", encoding="utf-8")
    for essay in (empty, full):
        post(url + "/api/open", json.dumps({"path": str(essay)}).encode("utf-8"))
    status, state = post(url + "/api/close", b"{}")
    details = {Path(key).name: value for key, value in (state.get("details") or {}).items()}
    facts = details.get(empty.name, {})
    if "subject" in facts or "limit" in facts:
        found.append(f"an empty subject or word limit borrowed the next line: {facts}")
    facts = details.get(full.name, {})
    if facts.get("subject") != "History" or facts.get("limit") != 2500:
        found.append(f"a filled subject and word limit were not read: {facts}")
    status, answer = post(url + "/api/rename_file", json.dumps({"path": str(empty), "name": "Full subject"}).encode("utf-8"))
    if answer.get("error") != "There is already a document called Full subject":
        found.append(f"a taken name was not refused with a plain sentence: {answer}")
    (folder / "my__notes__.txt").write_text("title: my__notes__\n---\n\nHello\n", encoding="utf-8")
    status, answer = post(url + "/api/rename_file", json.dumps({"path": str(empty), "name": "my__notes__"}).encode("utf-8"))
    if answer.get("error") != "There is already a document called my__notes__":
        found.append(f"a refusal that names a document with underscores lost its sentence: {answer}")
    doomed = folder / "Doomed.txt"
    doomed.write_text("title: Doomed\n---\n\n# One\n\nHello\n", encoding="utf-8")
    post(url + "/api/open", json.dumps({"path": str(doomed)}).encode("utf-8"))
    doomed.unlink()
    try:
        status, state = get(url + "/api/state")
    except Exception as error:
        return found + [f"a document deleted outside the app broke the state ({type(error).__name__})"]
    if status != 200 or state.get("open") is not False:
        found.append(f"a document deleted outside the app should send the app home: {status} {state}")
    status, again = get(url + "/api/state")
    if again.get("open") is not False:
        found.append(f"the state should stay at home after a vanished document: {again}")
    status, answer = post(url + "/api/save", json.dumps({"source": "title: Doomed\n---\n\n# One\n\nStill here\n", "path": str(doomed)}).encode("utf-8"))
    if not answer.get("ok") or not doomed.is_file() or "Still here" not in doomed.read_text(encoding="utf-8"):
        found.append(f"a save after the file vanished must write it again, not claim success: {answer} exists={doomed.is_file()}")
    post(url + "/api/close", b"{}")
    status, answer = post(url + "/api/save", json.dumps({"source": "title: Doomed\n---\n\nLast words\n", "path": str(doomed)}).encode("utf-8"))
    if not answer.get("ok") or "Last words" not in doomed.read_text(encoding="utf-8"):
        found.append(f"a save that arrives after going Home must still be written: {answer}")
    status, answer = post(url + "/api/save", json.dumps({"source": "title: Doomed\n---\n\nLost\n"}).encode("utf-8"))
    if answer.get("ok") or "Lost" in doomed.read_text(encoding="utf-8"):
        found.append(f"a save that names no document must not be answered as saved: {answer}")
    return found


def main():
    failures = []
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        env = dict(os.environ, MANICULE_DATA=str(temp / "data"), MANICULE_ESSAYS=str(temp / "essays"), MANICULE_STAMPS="off", ESSAY_BUILDER_SKIP_SETUP="1")
        server = subprocess.Popen(
            [sys.executable, str(STUDIO / "serve.py"), "--port", str(port), "--no-window", "--keep-running"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        url = f"http://127.0.0.1:{port}"
        try:
            for _ in range(120):
                try:
                    urllib.request.urlopen(url + "/", timeout=1)
                    break
                except OSError:
                    time.sleep(0.25)
            for route, data, wanted in CASES:
                try:
                    status, answer = post(url + route, data)
                except Exception as error:
                    failures.append(f"{route} {data!r}: no answer ({type(error).__name__})")
                    continue
                if status != wanted:
                    failures.append(f"{route} {data!r}: status {status}, wanted {wanted}")
                if wanted == 400 and not (isinstance(answer, dict) and answer.get("error")):
                    failures.append(f"{route} {data!r}: no error message")
            status, _ = post(url + "/api/prefs", b'{"studio.zoom": "1"}')
            if status != 200:
                failures.append("server stopped answering after bad requests")
            prefs = temp / "data" / "prefs.json"
            if not prefs.is_file() or json.loads(prefs.read_text(encoding="utf-8")).get("studio.zoom") != "1":
                failures.append("settings were not saved on a fresh data folder")
            failures += bad_values(url, temp)
            failures += gone_and_facts(url, temp)
            failures += locked_save(url, temp)
        finally:
            server.terminate()
            server.wait(timeout=20)
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print(f"OK: {len(CASES)} malformed and valid requests all answered with JSON")


if __name__ == "__main__":
    main()
