import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STUDIO = ROOT / "studio"
HOLD = Path(tempfile.mkdtemp(prefix="manicule-quiet-"))
for name in ("data", "essays", "home", "trash"):
    (HOLD / name).mkdir()
os.environ.update(ESSAY_BUILDER_DATA=str(HOLD / "data"), ESSAY_BUILDER_ESSAYS=str(HOLD / "essays"), MANICULE_HOME=str(HOLD / "home"), MANICULE_TRASH=str(HOLD / "trash"), MANICULE_STAMPS="off")
os.environ.pop("MANICULE_DATA", None)
sys.path[:0] = [str(HERE), str(STUDIO), str(ROOT / "engine")]

import opening  # noqa: E402
import serve  # noqa: E402

FIRST = {"app": None}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def app():
    if FIRST["app"] is None:
        from e2e import App

        FIRST["app"] = App()
    return FIRST["app"]


def port_of(door):
    return door.getsockname()[1]


def test_the_address_stays_the_same_between_starts():
    memory = HOLD / "port.json"
    first = opening.usual_door(memory)
    port = port_of(first)
    beside = opening.usual_door(memory)
    check(port_of(beside) != port, "two copies running at once need two addresses")
    first.close()
    beside.close()
    kept = json.loads(memory.read_text(encoding="utf-8"))["port"]
    for _ in range(3):
        again = opening.usual_door(memory)
        check(port_of(again) == kept, f"the address should stay {kept} so the window can reuse what it kept, got {port_of(again)}")
        again.close()
    memory.write_text(json.dumps({"port": kept, "app": "older"}), encoding="utf-8")
    fresh = opening.usual_door(memory)
    fresh.close()
    check(json.loads(memory.read_text(encoding="utf-8"))["app"] == opening.mark(), "an update should start on a clean address")
    for broken in ("", "[]", '{"port": "x", "app": 1}', '{"port": 99999999, "app": "%s"}' % opening.mark()):
        memory.write_text(broken, encoding="utf-8")
        opening.usual_door(memory).close()


def test_two_servers_never_share_one_address():
    server, url = serve.create(watching=False)
    try:
        try:
            serve.create(port=server.server_port, watching=False)[0].server_close()
            shared = True
        except OSError:
            shared = False
        check(not shared, "a second server on a taken address must fail, not answer half of the requests")
    finally:
        server.server_close()


def served(work):
    server, url = serve.create(watching=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        return work(server.server_port)
    finally:
        server.shutdown()
        server.server_close()


def ask(line, path, body=None):
    line.request("POST" if body is not None else "GET", path, body, {"Content-Type": "application/json"} if body is not None else {})
    answer = line.getresponse()
    return answer, answer.read()


def test_one_connection_carries_many_requests():
    def work(port):
        line = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        line.connect()
        mine = line.sock.getsockname()
        for path, body in (("/", None), ("/studio.js", None), ("/api/state", None), ("/nothing-here", None), ("/api/prefs", "{}"), ("/api/nothing", "{}"), ("/api/state", None)):
            answer, text = ask(line, path, body)
            check(len(text) == int(answer.headers["Content-Length"]), f"{path}: the length should be exact")
            check(line.sock is not None and line.sock.getsockname() == mine, f"{path}: the connection should stay open")
        answer, _ = ask(line, "/api/prefs", "not json")
        check(answer.status == 400 and line.sock is None, "a broken request should end its connection")

    served(work)


def test_the_window_keeps_scripts_and_styles():
    def work(port):
        line = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        page = ask(line, "/")[1].decode("utf-8")
        assets = re.findall(r'(?:src|href)="([^"]+\.(?:js|css)[^"]*)"', page)
        plain = [asset for asset in assets if not re.search(r"\?v=[0-9a-f]{8}$", asset)]
        check(len(assets) > 150 and not plain, f"every script and style should name its version: {plain[:4]}")
        for asset in assets:
            answer, _ = ask(line, "/" + asset.lstrip("/"))
            check(answer.status == 200, f"{asset}: {answer.status}")
            check(answer.headers.get_all("Cache-Control") == [opening.FOREVER], f"{asset} should be kept: {answer.headers.get_all('Cache-Control')}")
        for asset in ("/studio.js", "/studio.js?v=00000000", "/", "/api/state"):
            answer, _ = ask(line, asset)
            check(answer.headers.get_all("Cache-Control") == ["no-store"], f"{asset} should always be fresh: {answer.headers.get_all('Cache-Control')}")
        answer, _ = ask(line, "/starters/essay.webp")
        check(len(answer.headers.get_all("Cache-Control")) == 1, "a picture should carry one rule about keeping it, not two that disagree")

    served(work)


def test_a_changed_file_gets_a_new_version():
    file = STUDIO / "lite.css"
    facts = file.stat()
    before = opening.mark()
    try:
        os.utime(file, ns=(facts.st_atime_ns, facts.st_mtime_ns + 1_000_000_000))
        check(opening.mark() != before, "a changed style must be fetched again")
    finally:
        os.utime(file, ns=(facts.st_atime_ns, facts.st_mtime_ns))
    check(opening.mark() == before, "nothing changed, nothing should be fetched again")


def test_a_closed_connection_is_not_an_error_in_the_log():
    import contextlib
    import io
    import socket
    import struct

    def work(port):
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            for path in ("/studio.js", "/kit-bundle.js", "/api/state"):
                line = socket.create_connection(("127.0.0.1", port))
                line.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
                line.sendall(f"GET {path} HTTP/1.1\r\nHost: x\r\n\r\n".encode() * 4)
                line.close()
            time.sleep(1)
        check(not said.getvalue(), f"a window that stops listening should not fill the log: {said.getvalue()[-300:]}")

    served(work)


class Window:
    def __init__(self, open_):
        self.open = open_

    def poll(self):
        return None if self.open else 0


def test_waking_up_keeps_an_open_window():
    now = time.time()
    state = serve.STATE
    kept = state.seen, state.clients, state.anonymous, state.empty, state.touched, state.last_ping
    try:
        serve.WINDOWS[:] = [Window(False)]
        state.seen, state.clients, state.anonymous, state.empty, state.touched = True, {"page": now - 3600}, 0, None, now - 3600
        serve.woke(now)
        check(not serve.quiet(now) and not serve.quiet(now + serve.CLOSE_GRACE + 1), "a second window must survive the laptop sleeping")
        state.seen, state.clients, state.last_ping, state.empty, state.touched = False, {}, now, None, now
        check(not serve.quiet(now + 60), "a slow first start should be waited for")
        late = now + serve.LONGEST_QUIET + 1
        check(serve.quiet(late) or serve.quiet(late + serve.CLOSE_GRACE), "a window closed before it ever loaded must not leave the app running unseen")
        serve.WINDOWS[:] = [Window(True)]
        check(not serve.quiet(now + 5000), "a window that is still open keeps the app")
    finally:
        serve.WINDOWS[:] = []
        state.seen, state.clients, state.anonymous, state.empty, state.touched, state.last_ping = kept


LAUNCHER = """
import http.server, json, os, runpy, sys, threading, time
app = runpy.run_path(sys.argv[1], run_name="launcher")
said = {}
def seen(name):
    began = time.time()
    said[name] = [*app["running"](), time.time() - began < 1]
def note(file, **facts):
    app[file].write_text(json.dumps(facts), encoding="utf-8")
seen("nothing")
free = app["opening"].door(0)
port = free.getsockname()[1]
free.close()
note("LOCK", port=port, pid=1)
seen("stale")
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *args):
        pass
server = http.server.HTTPServer(("127.0.0.1", 0), Answer)
threading.Thread(target=server.serve_forever, daemon=True).start()
note("LOCK", port=server.server_port, pid=1)
seen("running")
app["let_go"]()
said["kept"] = app["LOCK"].is_file()
note("LOCK", port=server.server_port, pid=os.getpid())
app["let_go"]()
said["gone"] = not app["LOCK"].exists()
note("DOOR", port=server.server_port, app="x")
seen("starting")
said["port"] = server.server_port
sys.__stdout__.write(json.dumps(said))
"""


def test_a_second_start_finds_the_running_app():
    folder = HOLD / "launcher"
    folder.mkdir()
    done = subprocess.run([sys.executable, "-c", LAUNCHER, str(ROOT / "Manicule.pyw")], env={**os.environ, "ESSAY_BUILDER_DATA": str(folder)}, capture_output=True, text=True, encoding="utf-8", timeout=60)
    check(done.returncode == 0, done.stderr[-600:] or (folder / "studio.log").read_text(encoding="utf-8")[-600:])
    said = json.loads(done.stdout)
    check(said["nothing"] == [None, False, True] and said["stale"] == [None, False, True], f"a start with nothing running should not wait: {said}")
    check(said["running"] == [said["port"], True, True], f"a second start should find the first: {said}")
    check(said["starting"] == [said["port"], False, True], f"a copy that is still opening shows its own window: {said}")
    check(said["kept"] and said["gone"], f"a copy that closes late must leave the newer copy's note alone: {said}")


def test_many_documents_are_looked_at_once():
    import io

    folder = serve.ESSAYS / "Many"
    folder.mkdir(parents=True)
    files = [folder / f"Paper {number}.txt" for number in range(60)]
    for number, file in enumerate(files):
        file.write_text(f"title: Paper {number}\n---\n\nText.\n", encoding="utf-8")
        os.utime(file, (1_700_000_000 + number, 1_700_000_000 + number))
    counts = {"opened": 0, "resolved": 0, "folders": 0}

    def counted(owner, name, key):
        base = getattr(owner, name)

        def run(*args, **more):
            counts[key] += str(HOLD) in str(args[0] if args else "")
            return base(*args, **more)

        setattr(owner, name, run)
        return lambda: setattr(owner, name, base)

    back = [counted(io, "open", "opened"), counted(os.path, "realpath", "resolved"), counted(os, "scandir", "folders")]
    try:
        items = serve.STATE.library()
        check([item["path"] for item in items][:60] == [str(file) for file in reversed(files)], "the newest document comes first")
        check(items[0]["title"] == items[0]["name"] == "Paper 59", f"every document keeps its title: {items[0]}")
        check(counts["opened"] <= 63, f"60 documents should be read once each, not {counts['opened']} times")
        check(counts["resolved"] <= 66, f"60 documents should be found once each, not {counts['resolved']} times")
        counts.update(opened=0)
        files[0].write_text("title: Another name\n---\n\nText.\n", encoding="utf-8")
        again = {item["path"]: item["title"] for item in serve.STATE.library()}
        check(again[str(files[0])] == "Another name" and again[str(files[1])] == "Paper 1", "a changed title shows at once")
        check(counts["opened"] <= 4, f"a document that did not change should not be read again: {counts['opened']} reads")
        os.utime(files[0], (1_700_000_000, 1_700_000_000))
        serve.RECENT.write_text(json.dumps([str(file) for file in files[:9]]), encoding="utf-8")
        counts.update(opened=0, resolved=0, folders=0)
        check(serve.STATE.recent() == [str(file) for file in files[:8]], "the recent list keeps its order")
        check(counts["folders"] == 0, f"with enough recent documents no folder needs to be searched: {counts['folders']}")
        serve.RECENT.write_text(json.dumps([str(files[0])]), encoding="utf-8")
        check(serve.STATE.recent() == [str(files[0])] + [str(file) for file in reversed(files[-7:])], "a short recent list is filled with the newest documents")
    finally:
        for undo in back:
            undo()
        serve.RECENT.unlink(missing_ok=True)
        shutil.rmtree(folder, ignore_errors=True)


BUILD = """
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
import build, serve
from lib import cdp, diagrams
counts = {"prints": 0, "drawings": 0}
def counted(owner, name, key):
    base = getattr(owner, name)
    def run(*args, **more):
        counts[key] += 1
        return base(*args, **more)
    setattr(owner, name, run)
counted(cdp, "print_pdf", "prints")
for name in ("draw_mermaid", "draw_charts"):
    counted(diagrams, name, "drawings")
serve.STATE.open(sys.argv[3])
made = serve.STATE.render(open(sys.argv[3], encoding="utf-8").read())
cdp.SESSION.stop()
print(json.dumps({**counts, "pages": [page["label"] for page in made["pages"]], "regions": made["regions"], "words": made["words"]}))
"""


def test_the_next_start_builds_the_pages_once():
    folder = HOLD / "essays" / "Demo Essay"
    shutil.copytree(HERE / "demo" / "Demo Essay", folder)
    essay = next(folder.glob("*.txt"))

    def build():
        done = subprocess.run([sys.executable, "-c", BUILD, str(STUDIO), str(ROOT / "engine"), str(essay)], capture_output=True, text=True, encoding="utf-8", timeout=100)
        check(done.returncode == 0, done.stderr[-600:])
        return json.loads(done.stdout.splitlines()[-1])

    first, again = build(), build()
    check(first["drawings"] >= 1 and again["drawings"] == 0, f"drawings that did not change should be kept between starts: {first['drawings']} then {again['drawings']}")
    check(again["prints"] == 1 and first["prints"] > 1, f"an unchanged document should be laid out once: {first['prints']} then {again['prints']}")
    check(all(again[key] == first[key] for key in ("pages", "regions", "words")), "the kept hints must give exactly the same pages")
    text = essay.read_text(encoding="utf-8")
    essay.write_text(text + "\n\nOne more paragraph at the end.\n", encoding="utf-8")
    check(build()["prints"] > 1, "a changed document should be laid out in full on the next start")


def test_a_frozen_helper_never_stops_the_pages():
    import build

    patience, said = getattr(build, "PATIENCE", None), []

    def ask():
        try:
            build.WORKER.ask(("one", "two", "html", "pages"))
        except Exception as error:
            said.append(error)

    frozen = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    build.PATIENCE, build.WORKER.process = 1, frozen
    try:
        waiting = threading.Thread(target=ask, daemon=True)
        waiting.start()
        waiting.join(10)
        check(said and frozen.wait(5) is not None, "a helper that stops answering must be ended, not waited for without end")
        check(build.WORKER.process is None, "the next page should get a fresh helper")
    finally:
        frozen.kill()
        build.PATIENCE, build.WORKER.process = patience, None


def test_kept_drawings_never_grow_without_end():
    from lib import diagrams

    folder, room = diagrams.SHELF["folder"], diagrams.ROOM
    diagrams.SHELF.update(folder=HOLD / "shelf", swept=False)
    diagrams.CACHE.clear()
    diagrams.ROOM = 5000
    try:
        for number in range(40):
            made = diagrams.memo("chart", [{"n": number}], lambda items: [{"svg": "x" * 1000}])
            check(made == [{"svg": "x" * 1000}], "every drawing should come back")
        check(len(diagrams.CACHE) <= 5, f"old drawings should leave the memory: {len(diagrams.CACHE)}")
        diagrams.SHELF["swept"] = False
        diagrams.memo("chart", [{"n": 99}], lambda items: [{"svg": "x" * 1000}])
        check(sum(file.stat().st_size for file in (HOLD / "shelf").iterdir()) <= 5000, "old drawings should leave the disk")
        diagrams.CACHE.clear()
        back = diagrams.memo("chart", [{"n": 99}], lambda items: [{"svg": "drawn again"}])
        check(back == [{"svg": "x" * 1000}], "a kept drawing should be read back")
        failed = diagrams.memo("mmd", ["bad"], lambda items: [(False, "no")])
        check(failed == [(False, "no")] and diagrams.memo("mmd", ["bad"], lambda items: [(True, "<svg/>")]) == [(True, "<svg/>")], "a failed drawing must be tried again")
        diagrams.CACHE.clear()
        check(diagrams.memo("mmd", ["bad"], lambda items: [(False, "no")]) == [(True, "<svg/>")], "a kept diagram should come back in the same shape")
    finally:
        diagrams.CACHE.clear()
        diagrams.ROOM = room
        diagrams.SHELF.update(folder=folder, swept=False)


FRAMES = """new Promise((done) => {
  const base = window.requestAnimationFrame;
  let count = 0;
  window.requestAnimationFrame = (fn) => { count += 1; return base.call(window, fn); };
  setTimeout(() => { window.requestAnimationFrame = base; done(count); }, 2000);
})"""


def layouts(page):
    return next(item["value"] for item in page.browser.send("Performance.getMetrics")["metrics"] if item["name"] == "LayoutCount")


def test_nothing_runs_while_nothing_happens():
    page = app()
    page.fresh()
    page.browser.send("Performance.enable")
    time.sleep(3)
    before = layouts(page)
    frames = page.js(FRAMES)
    check(frames <= 6, f"an open document should rest: {frames} frames asked for in 2 s")
    check(layouts(page) - before <= 4, f"an open document should not be laid out again: {layouts(page) - before}")
    page.js("goHome(); 0")
    page.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 15, "the home screen")
    time.sleep(4)
    frames = page.js(FRAMES)
    check(frames <= 6, f"Home should rest after leaving a document: {frames} frames asked for in 2 s")


NATIVE = """(() => {
  window.__asked = 0;
  window.__mode = 'maximized';
  window.pywebview = { api: { minimize() {}, maximize_toggle: async () => 'normal', fullscreen_toggle: async () => 'fullscreen', state: async () => { window.__asked += 1; return window.__mode; }, start_drag() {}, start_resize() {}, close() {} } };
  S.nativeBound = false;
  bindNative();
  return 0;
})()"""


LOOKED = """(async () => {
  const view = FLOW.editor.view, base = view.nodeDOM;
  let spot = 0;
  view.state.doc.forEach((node, offset, index) => { if (!spot && index > view.state.doc.childCount / 2 && node.type.name === 'paragraph' && node.textContent.length > 200) spot = offset + 60; });
  FLOW.editor.commands.focus(spot);
  await new Promise((done) => setTimeout(done, 800));
  let looked = 0;
  view.nodeDOM = function (at) { looked += 1; return base.call(this, at); };
  for (const letter of 'steam') {
    view.dispatch(view.state.tr.insertText(letter));
    await new Promise((done) => setTimeout(done, 60));
  }
  delete view.nodeDOM;
  return { each: looked / 5, blocks: view.state.doc.childCount };
})()"""


def test_a_key_in_a_long_document_looks_only_nearby():
    from test_write_trust import lengthen

    page = app()
    page.fresh()
    lengthen(page.essay, 8000)
    page.js(f"openPath({json.dumps(str(page.essay))}); 0")
    page.wait("FLOW.on && !!FLOW.editor && FLOW.editor.state.doc.textContent.split(/\\s+/).length > 7000", 60, "the long document")
    page.settled(180)
    time.sleep(1)
    seen = page.js(LOOKED)
    check(seen["blocks"] > 100 and seen["each"] < 40, f"one key should look at the paragraphs around it, not at all of them: {seen}")


def test_the_window_state_is_asked_only_when_it_can_change():
    page = app()
    page.fresh()
    page.js(NATIVE)
    page.wait("S.winMode === 'maximized'", 3, "the state at the start")
    page.js("window.__asked = 0; 0")
    time.sleep(2.5)
    check(page.js("window.__asked") <= 1, f"a resting window should not be asked again and again: {page.js('window.__asked')} times in 2.5 s")
    page.js("window.__mode = 'normal'; 0")
    size = {"width": 1100, "height": 700, "deviceScaleFactor": 1, "mobile": False}
    page.browser.send("Emulation.setDeviceMetricsOverride", size)
    page.wait("S.winMode === 'normal'", 3, "the button to follow the window")
    page.browser.send("Emulation.setDeviceMetricsOverride", {**size, "width": 1280, "height": 760})


def held(page):
    for _ in range(3):
        page.browser.send("HeapProfiler.collectGarbage")
        time.sleep(0.2)
    found = {item["name"]: item["value"] for item in page.browser.send("Performance.getMetrics")["metrics"]}
    return int(found["Nodes"]), int(found["JSEventListeners"])


def test_opening_panels_again_leaves_nothing_behind():
    page = app()
    page.fresh()
    page.browser.send("Performance.enable")
    page.browser.send("HeapProfiler.enable")
    bad = []
    for name, opened, closed in (
        ("App settings", "openAppSettings()", "closeSettings()"),
        ("Design", "openDesign()", "closeSettings()"),
        ("Sources", "openSourcesPanel()", "closePanel()"),
        ("Check", "checkOpen()", "checkClose()"),
        ("History", "openHistory()", "closeHistory()"),
    ):

        def turn(times):
            for _ in range(times):
                page.js(f"(() => {{ {opened}; return 0; }})()")
                time.sleep(0.25)
                page.js(f"(() => {{ {closed}; return 0; }})()")
                time.sleep(0.25)
            time.sleep(0.8)
            return held(page)

        turn(2)
        first, last = turn(1), turn(6)
        patience = time.time() + 12
        while (last[0] - first[0] > 300 or last[1] - first[1] > 40) and time.time() < patience:
            time.sleep(1)
            last = held(page)
        if last[0] - first[0] > 300 or last[1] - first[1] > 40:
            bad.append(f"{name}: {last[0] - first[0]} nodes and {last[1] - first[1]} listeners more after 6 turns")
    check(not bad, "; ".join(bad))


def test_a_new_start_uses_the_saved_settings_not_old_ones():
    page = app()
    page.fresh()
    page.js("localStorage.setItem('studio.probe', 'today'); 0")
    page.wait("fetch('/').then((r) => r.text()).then((t) => t.includes('studio.probe'))", 5, "the setting to be saved")
    page.browser.go(page.url + "nothing-here")
    page.wait("location.pathname === '/nothing-here' && document.readyState === 'complete'", 10, "an empty page")
    page.js("localStorage.setItem('run', 'essay-studio-1-older'); localStorage.setItem('studio.left', '1'); localStorage.setItem('manicule.unsaved:a page that never reached the file', JSON.stringify({ source: 'the writing', at: Date.now() + 60000 })); 0")
    page.browser.go(page.url)
    page.wait("document.readyState === 'complete' && typeof S !== 'undefined'", 20, "the page")
    seen = page.js("({ probe: localStorage.getItem('studio.probe'), left: localStorage.getItem('studio.left'), run: localStorage.getItem('run') === window.SAVED_RUN })")
    check(seen == {"probe": "today", "left": None, "run": True}, f"a new start should begin from the saved settings only: {seen}")
    kept = page.js("(JSON.parse(localStorage.getItem('manicule.unsaved:a page that never reached the file')) || {}).source")
    check(kept == "the writing", "writing that never reached its file must outlive a new start")
    page.browser.go(page.url)
    page.js("localStorage.setItem('studio.probe', 'later'); 0")
    page.browser.go(page.url)
    check(page.js("localStorage.getItem('studio.probe')") == "later", "a reload in the same start keeps what was just set")
    page.browser.go(page.url + "nothing-here")
    page.js("localStorage.clear(); localStorage.setItem('studio.probe', 'new'); localStorage.setItem('studio.prefs-changed', String(Date.now() + 60000)); 0")
    page.browser.go(page.url)
    check(page.js("localStorage.getItem('studio.probe')") == "new", "settings without a start of their own are never thrown away")


TESTS = [
    test_the_address_stays_the_same_between_starts,
    test_two_servers_never_share_one_address,
    test_one_connection_carries_many_requests,
    test_the_window_keeps_scripts_and_styles,
    test_a_changed_file_gets_a_new_version,
    test_a_closed_connection_is_not_an_error_in_the_log,
    test_waking_up_keeps_an_open_window,
    test_a_second_start_finds_the_running_app,
    test_many_documents_are_looked_at_once,
    test_a_frozen_helper_never_stops_the_pages,
    test_the_next_start_builds_the_pages_once,
    test_kept_drawings_never_grow_without_end,
    test_nothing_runs_while_nothing_happens,
    test_a_key_in_a_long_document_looks_only_nearby,
    test_the_window_state_is_asked_only_when_it_can_change,
    test_opening_panels_again_leaves_nothing_behind,
    test_a_new_start_uses_the_saved_settings_not_old_ones,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    failed = 0
    try:
        for test in chosen:
            began = time.time()
            try:
                test()
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {type(error).__name__} {str(error)[:600]}", flush=True)
    finally:
        if FIRST["app"] is not None:
            FIRST["app"].close()
        shutil.rmtree(serve.STATE.folder, ignore_errors=True)
        shutil.rmtree(HOLD, ignore_errors=True)
    print(f"{len(chosen) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
