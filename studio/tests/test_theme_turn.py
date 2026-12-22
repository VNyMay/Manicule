import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

OPEN = "S.settingsOpen && !!document.querySelector('#panel .themes .theme')"


def spot(app, name):
    return app.js(f"(() => {{ const r = document.querySelector('#panel .themes .theme[data-pick=\"{name}\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")


def open_menu(app):
    app.fresh()
    app.js("UI.theme = 'periwinkle'; applyAppearance(); openColours(); 0")
    time.sleep(1)


def test_fast_clicks_never_close_the_colour_menu(app):
    open_menu(app)
    places = {name: spot(app, name) for name in ("docs", "dark", "aqua")}
    for name in ("docs", "docs", "dark", "aqua", "aqua"):
        app.browser.click(*places[name])
        time.sleep(0.09)
    time.sleep(1.1)
    check(app.js(OPEN), "the menu should stay open while someone tries themes quickly")
    check(app.js("document.documentElement.dataset.theme") == "aqua", "the last theme clicked should win")


def test_the_new_theme_pours_from_the_click(app):
    open_menu(app)
    x, y = spot(app, "paper")
    app.browser.click(x, y)
    seen = None
    for _ in range(20):
        seen = app.js("(() => { const a = document.getAnimations().find((a) => a.effect && a.effect.pseudoElement === '::view-transition-new(root)'); return a ? a.effect.getKeyframes()[0].clipPath : null; })()")
        if seen:
            break
        time.sleep(0.02)
    check(seen and f"{int(x)}." in seen and f"{int(y)}." in seen, f"the theme should grow from the click at {x}, {y}: {seen}")
    time.sleep(1.1)
    left = app.js("document.getAnimations().filter((a) => a.effect && (a.effect.pseudoElement || '').includes('view-transition')).length")
    check(left == 0, f"the change should leave nothing behind: {left}")
    app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")


TESTS = [test_fast_clicks_never_close_the_colour_menu, test_the_new_theme_pours_from_the_click]


def main():
    app = App()
    failed = 0
    try:
        for test in TESTS:
            start = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__[5:]}  ({time.time() - start:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
    finally:
        app.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
