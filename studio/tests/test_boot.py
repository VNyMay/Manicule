import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

READY = "document.readyState === 'complete' && typeof flowLoad === 'function'"


def loads(app):
    return int(app.js("Number(sessionStorage.getItem('test.loads') || 0)"))


def count(app):
    app.js("sessionStorage.setItem('test.loads', String(Number(sessionStorage.getItem('test.loads') || 0) + 1)); 0")


def test_a_script_that_fails_to_load_is_fetched_again(app):
    app.fresh()
    app.browser.send("Network.enable")
    app.js("sessionStorage.removeItem('studio.retried'); sessionStorage.removeItem('test.loads'); 0")
    app.browser.send("Page.addScriptToEvaluateOnNewDocument", {"source": "sessionStorage.setItem('test.loads', String(Number(sessionStorage.getItem('test.loads') || 0) + 1));"})
    app.browser.send("Network.setBlockedURLs", {"urls": ["*flow-pages.js"]})
    app.browser.go(app.url)
    time.sleep(2.5)
    app.wait("document.readyState === 'complete'", 20, "the page to stop loading")
    tried = app.js("sessionStorage.getItem('studio.retried') || ''")
    check("flow-pages.js" in tried, f"a script that failed to load should be remembered: {tried!r}")
    check(loads(app) == 2, f"the page should reload exactly once for a missing script, loads = {loads(app)}")
    check(app.js("typeof flowStyle") == "undefined", "the script is still blocked in this test")
    app.browser.send("Network.setBlockedURLs", {"urls": []})
    app.js("sessionStorage.removeItem('studio.retried'); 0")
    app.browser.go(app.url)
    app.wait(READY, 20, "the app scripts to load")
    check(app.js("typeof flowStyle") == "function", "with the script reachable the editor loads whole")
    check(not app.js("sessionStorage.getItem('studio.retried')"), "a clean load retries nothing")


def test_a_missing_picture_never_reloads_the_app(app):
    app.fresh()
    app.js("sessionStorage.removeItem('studio.retried'); 0")
    app.js("new Promise((done) => { const img = new Image(); img.onerror = () => done(0); img.src = '/no-such-picture.png'; document.body.append(img); })")
    time.sleep(0.8)
    check(not app.js("sessionStorage.getItem('studio.retried')"), "a broken picture is not a reason to reload")
    check(app.js("typeof FLOW !== 'undefined' && !!FLOW.editor"), "the editor should still be there")


FIRST_HOME = """(() => {
  window.__first = null;
  new MutationObserver(() => {
    if (window.__first !== null || !document.documentElement || !document.documentElement.classList.contains('home') || typeof showStart !== 'function') return;
    window.__first = { classic: String(showStart).includes('classicHome'), modes: document.documentElement.classList.contains('tk-has-modes') };
  }).observe(document, { attributes: true, attributeFilter: ['class'], subtree: true, childList: true });
})()"""


def test_every_part_starts_before_the_first_screen(app):
    from lib.setup import browser as find_browser
    from playwright.sync_api import sync_playwright

    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 15, "the home screen")
    time.sleep(1)

    def late(route):
        time.sleep(1.5)
        route.continue_()

    with sync_playwright() as play:
        browser = play.chromium.launch(executable_path=find_browser())
        try:
            page = browser.new_page()
            page.add_init_script(FIRST_HOME)
            page.route("**/classic.js", late)
            page.goto(app.url)
            page.wait_for_function("() => window.__first !== null", timeout=30000)
            first = page.evaluate("() => window.__first")
        finally:
            browser.close()
    check(first["classic"] and first["modes"], f"the first screen should wait until every part of the app has started, even when one script arrives late: {first}")


TESTS = [test_a_script_that_fails_to_load_is_fetched_again, test_a_missing_picture_never_reloads_the_app, test_every_part_starts_before_the_first_screen]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    app = App()
    failed = 0
    try:
        for test in chosen:
            began = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {str(error)[:500]}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
