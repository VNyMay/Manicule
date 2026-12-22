import importlib.util
import shutil
import sys
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, Browser, check  # noqa: E402

spec = importlib.util.spec_from_file_location("stamp_site", ROOT / ".github" / "scripts" / "stamp_site.py")
stamper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stamper)

LOOK = "[getComputedStyle(document.documentElement).getPropertyValue('--fresh-test').trim(), document.title, document.documentElement.dataset.build, (performance.getEntriesByType('navigation')[0] || {}).type]"


class Pages(SimpleHTTPRequestHandler):
    asked = []

    def end_headers(self):
        self.send_header("Cache-Control", "max-age=600")
        super().end_headers()

    def log_message(self, *args):
        Pages.asked.append(self.path)


def publish(home, mark):
    if home.exists():
        shutil.rmtree(home)
    shutil.copytree(ROOT / "site", home, ignore=shutil.ignore_patterns("app", "*.mp4"))
    (home / "media").mkdir(exist_ok=True)
    (home / "media" / "film-hq.mp4").write_bytes(mark.encode())
    (home / "media" / "film-lite.mp4").write_bytes(mark.encode())
    sheet = home / "home.css"
    sheet.write_text(f":root {{ --fresh-test: {mark}; }}\n" + sheet.read_text(encoding="utf-8"), encoding="utf-8")
    page = home / "index.html"
    page.write_text(page.read_text(encoding="utf-8").replace("<title>", f"<title>{mark} "), encoding="utf-8")
    return stamper.stamp(home)


def wait(browser, code, seconds, what):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if browser.js(code):
                return
        except Exception:
            pass
        time.sleep(0.15)
    raise AssertionError(f"timed out waiting for {what}: {browser.js(LOOK)}")


def shows(browser, mark, seconds=12):
    wait(browser, f"document.readyState === 'complete' && document.title.startsWith('{mark} ') && getComputedStyle(document.documentElement).getPropertyValue('--fresh-test').trim() === '{mark}'", seconds, mark)


def main():
    temp = Path(tempfile.mkdtemp(prefix="manicule-site-"))
    home = temp / "Manicule"
    browser = Browser()
    server = None
    failed = 0
    try:
        first = publish(home, "one")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Pages, directory=str(temp)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}/Manicule/"
        browser.start([])
        browser.go(url)
        shows(browser, "one")
        time.sleep(1)
        check(browser.js(LOOK)[3] != "reload", "a page that is already new must not load twice")
        film = browser.js("(() => { document.querySelector('#watch').click(); return document.querySelector('#filmVideo').src; })()")
        check("?v=" in film, f"the film address must change with the film: {film}")
        browser.js("document.querySelector('#film').close(); 0")

        second = publish(home, "two")
        check(first != second, "new content must give a new build")
        browser.go("about:blank")
        browser.go(url)
        shows(browser, "two")
        time.sleep(2)
        check(browser.js(LOOK)[2] == second, "the page should be the new one")
        turns = browser.js("sessionStorage.getItem('fresh')")
        check(turns and turns.startswith(second), "the old copy should have turned into the new one once")
        print("  pass  a returning visitor gets the new page without a hard refresh", flush=True)

        third = publish(home, "three")
        browser.js("Date.now = ((was) => () => was() + 60000)(Date.now); document.querySelector('#watch').click(); document.dispatchEvent(new Event('visibilitychange')); 0")
        time.sleep(2)
        check(browser.js("document.title").startswith("two "), "the page must not turn over while the film is open")
        browser.js("document.querySelector('#film').close(); 0")
        shows(browser, "three")
        check(browser.js(LOOK)[2] == third, "the page should be the third one")
        print("  pass  an open tab turns over when the visitor comes back, never during the film", flush=True)

        asked = [path for path in Pages.asked if "home.css" in path]
        check(len(set(asked)) == 3 and all("?v=" in path for path in asked), f"each build needs its own style address: {asked}")
        print("  pass  every build has its own file addresses", flush=True)
    except Exception as error:
        failed = 1
        print(f"  FAIL  the website does not stay fresh  {error}", flush=True)
    finally:
        browser.stop()
        if server:
            server.shutdown()
        shutil.rmtree(temp, ignore_errors=True)
    print(f"{failed} failed", flush=True)
    sys.exit(failed)


if __name__ == "__main__":
    main()
