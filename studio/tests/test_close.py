import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
ROOT = STUDIO.parent
TEMP = Path(tempfile.mkdtemp(prefix="manicule-close-")).resolve()
for key in [key for key in os.environ if key.startswith(("MANICULE_", "ESSAY_BUILDER_"))]:
    os.environ.pop(key)
os.environ["MANICULE_DATA"] = str(TEMP / "data")
os.environ["MANICULE_ESSAYS"] = str(TEMP / "essays")
(TEMP / "data").mkdir()
(TEMP / "essays").mkdir()
sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(ROOT / "engine"))

import serve  # noqa: E402


class Gone:
    def poll(self):
        return 0


class Open:
    def poll(self):
        return None


def fresh(now):
    serve.STATE.clients = {}
    serve.STATE.anonymous = 0
    serve.STATE.touched = 0
    serve.STATE.empty = None
    serve.STATE.seen = True
    serve.STATE.last_ping = now
    serve.STATE.farewell = 0
    serve.WINDOWS[:] = []


def test_last_goodbye_closes_soon_and_open_windows_keep_it():
    now = 1000.0
    fresh(now)
    serve.STATE.clients = {"a": now, "b": now}
    assert not serve.quiet(now)
    serve.STATE.clients.pop("a")
    assert not serve.quiet(now + 1), "one window is still open"
    serve.STATE.clients.pop("b")
    serve.STATE.touched = now + 1
    assert not serve.quiet(now + 1.5)
    assert serve.quiet(now + 1.5 + serve.CLOSE_GRACE), "closing the last window must stop the app within seconds"
    fresh(now)
    serve.WINDOWS[:] = [Open()]
    assert not serve.quiet(now + 500), "a launched window that is still running keeps the app"
    serve.WINDOWS[:] = [Gone()]
    assert serve.quiet(now + 500) or serve.quiet(now + 500 + serve.CLOSE_GRACE)


def test_reload_inside_the_grace_keeps_the_app():
    now = 2000.0
    fresh(now)
    serve.STATE.touched = now
    assert not serve.quiet(now + 1)
    serve.STATE.touched = now + 1.5
    serve.STATE.clients["new"] = now + 1.8
    assert not serve.quiet(now + 1 + serve.CLOSE_GRACE)


def test_silent_or_old_pages_still_get_the_long_wait():
    now = 3000.0
    fresh(now)
    serve.STATE.anonymous = now
    assert not serve.quiet(now + 60), "a page that pings without an id is still open"
    assert not serve.quiet(now + serve.LONGEST_QUIET - 1)
    assert serve.quiet(now + serve.LONGEST_QUIET + 1) or serve.quiet(now + serve.LONGEST_QUIET + 1 + serve.CLOSE_GRACE)
    fresh(now)
    serve.STATE.clients = {"crashed": now}
    assert not serve.quiet(now + 100)
    assert serve.quiet(now + serve.LONGEST_QUIET + 1) or serve.quiet(now + serve.LONGEST_QUIET + 1 + serve.CLOSE_GRACE)
    fresh(now)
    serve.STATE.seen = False
    assert not serve.quiet(now + 1000), "never opened in a window: keep waiting"


class Lingering:
    def __init__(self):
        self.ended = False

    def poll(self):
        return 0 if self.ended else None

    def terminate(self):
        self.ended = True


def test_a_mac_browser_left_running_after_the_goodbye_still_lets_the_app_stop():
    now = 4000.0
    platform = serve.sys.platform
    try:
        for system, stops in (("darwin", True), ("linux", False), ("win32", False)):
            fresh(now)
            serve.sys.platform = system
            window = Lingering()
            serve.WINDOWS[:] = [window]
            serve.STATE.clients = {"page": now}
            assert not serve.quiet(now + 1)
            serve.STATE.clients.pop("page")
            serve.STATE.farewell = now + 1
            serve.STATE.touched = now + 1
            assert not serve.quiet(now + 1.5)
            stopped = serve.quiet(now + 1.5 + serve.CLOSE_GRACE)
            assert stopped == stops, f"{system}: a window process still running after the last goodbye should {'not ' if not stops else ''}keep the app"
            assert serve.lingering() == ([window] if stops else [])
            fresh(now)
            serve.sys.platform = system
            serve.WINDOWS[:] = [Lingering()]
            assert not serve.quiet(now + 500), f"{system}: a window that never said goodbye keeps the app"
    finally:
        serve.sys.platform = platform


def test_every_close_path_says_goodbye():
    page = (STUDIO / "studio.js").read_text(encoding="utf-8")
    leave = re.search(r"async function nativeLeave\(\) \{[\s\S]*?\n\}", page).group(0)
    assert "sayBye()" in leave and leave.index("sayBye()") < leave.index("win.close()"), "the native close must say goodbye after saving"
    assert re.search(r"addEventListener\('pagehide', \(event\) => \{\s*if \(!event\.persisted\) sayBye\(\);", page), "browser and app windows must say goodbye on close"
    assert "/api/ping?c=${PING_ID}" in page
    native = (STUDIO / "native.py").read_text(encoding="utf-8")
    assert "farewell(url, api._client)" in native and "events.loaded.is_set()" in native
    launcher = (ROOT / "Manicule.pyw").read_text(encoding="utf-8")
    assert "serve.anchor.drain()" in launcher


def test_live_server_exits_within_seconds_of_the_last_goodbye():
    essay = TEMP / "essays" / "Close.txt"
    essay.write_text("title: Close\n---\n\nText.\n", encoding="utf-8")
    process = subprocess.Popen([sys.executable, str(STUDIO / "serve.py"), str(essay), "--no-window"], stdout=subprocess.PIPE, text=True, env=dict(os.environ))
    try:
        url = process.stdout.readline().split()[-1].rstrip("/")

        def call(route, post=False):
            request = urllib.request.Request(url + route, data=b"{}" if post else None, headers={"Content-Type": "application/json"})
            return urllib.request.urlopen(request, timeout=10).read()

        call("/api/ping?c=one")
        call("/api/ping?c=two")
        call("/api/bye?c=one", True)
        time.sleep(serve.CLOSE_GRACE + 2)
        assert process.poll() is None, "closed while a window was still open"
        call("/api/bye?c=two", True)
        started = time.time()
        process.wait(15)
        assert time.time() - started < serve.CLOSE_GRACE + 4, f"took {time.time() - started:.1f}s to exit"
    finally:
        if process.poll() is None:
            process.kill()


TESTS = [
    test_last_goodbye_closes_soon_and_open_windows_keep_it,
    test_reload_inside_the_grace_keeps_the_app,
    test_silent_or_old_pages_still_get_the_long_wait,
    test_a_mac_browser_left_running_after_the_goodbye_still_lets_the_app_stop,
    test_every_close_path_says_goodbye,
    test_live_server_exits_within_seconds_of_the_last_goodbye,
]


def main():
    wanted = sys.argv[1:]
    failed = 0
    for test in TESTS:
        if wanted and not any(word in test.__name__ for word in wanted):
            continue
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__.removeprefix('test_')}  ({time.time() - started:.1f}s)")
        except (AssertionError, subprocess.TimeoutExpired) as error:
            failed += 1
            print(f"  FAIL  {test.__name__.removeprefix('test_')}  {error}")
    print(f"{'all passed' if not failed else f'{failed} failed'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
