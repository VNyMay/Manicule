import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from hands import SIZES, normal_window, window

LONG = "Fiche_Eleve_Transports_Mobilite_Sans_Corrige_Sans_Modele_Version_Finale_2026.txt"


def hover(app, finder):
    where = app.js(f"(() => {{ const node = {finder}; if (!node) return null; const box = node.getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; }})()")
    check(where, f"nothing to hover: {finder}")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 2, "y": 2})
    time.sleep(0.2)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": where[0], "y": where[1]})


def test_a_long_unbroken_name_stays_inside_its_tooltip(app):
    app.fresh()
    try:
        for width, height, scale in SIZES:
            window(app, width, height, scale)
            target = "[...document.querySelectorAll('#bar [data-tip], #bar [title]')].find((node) => node.getClientRects().length && node.getBoundingClientRect().width > 0)"
            app.js(f"(() => {{ const node = {target}; node.removeAttribute('title'); node.dataset.tip = {LONG!r}; return 0; }})()")
            hover(app, target)
            app.wait("(() => { const tip = document.getElementById('tip'); return tip && !tip.hidden && !tip.classList.contains('leaving') && tip.textContent.length > 20; })()", 6, "the tooltip")
            time.sleep(0.4)
            fit = app.js(
                "(() => { const tip = document.getElementById('tip'); const text = tip.querySelector('span'); const box = tip.getBoundingClientRect(); const inner = text.getBoundingClientRect(); return { spill: text.scrollWidth - text.clientWidth, right: inner.right - box.right, left: box.left - inner.left, out: box.right - innerWidth, lines: Math.round(inner.height / parseFloat(getComputedStyle(text).lineHeight || '16')) }; })()"
            )
            check(fit["spill"] <= 1 and fit["right"] <= 1 and fit["left"] <= 1, f"{width}x{height}: the name must stay inside the tooltip: {fit}")
            check(fit["out"] <= 0, f"{width}x{height}: the tooltip must stay on screen: {fit}")
            check(app.js("document.getElementById('tip').textContent.replace(/\\u200b/g, '')") == LONG, "the tooltip must show the whole name")
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 2, "y": 400})
            time.sleep(0.4)
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        normal_window(app)


TESTS = [
    test_a_long_unbroken_name_stays_inside_its_tooltip,
]


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            if words and not any(word in test.__name__ for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
