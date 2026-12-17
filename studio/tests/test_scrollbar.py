import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from e2e import App

MEASURE = "(() => { const s = document.querySelector('#scroll'); const c = getComputedStyle(s); return [c.scrollbarWidth, c.scrollbarColor, s.offsetWidth - s.clientWidth]; })()"


def test_main_scroller_keeps_the_drawn_bar_in_every_theme(app):
    app.fresh("write")
    themes = app.js("THEMES.map((t) => t.id)")
    wrong = []
    for theme in themes:
        app.js(f"themePick('{theme}'); 0")
        app.js("document.querySelector('#scroll').scrollTop += 600; 0")
        time.sleep(0.3)
        during = app.js(MEASURE)
        time.sleep(1.4)
        after = app.js(MEASURE)
        for moment, (width, color, gutter) in (("while scrolling", during), ("after scrolling", after)):
            if width != "auto" or color != "auto" or gutter != 11:
                wrong.append(f"{theme} {moment}: {width} {color} {gutter}px")
    assert not wrong, "the writing area should always draw the 11px website bar: " + "; ".join(wrong)


def main():
    app = App()
    try:
        test_main_scroller_keeps_the_drawn_bar_in_every_theme(app)
        print("PASS test_main_scroller_keeps_the_drawn_bar_in_every_theme")
    except AssertionError as error:
        print("FAIL test_main_scroller_keeps_the_drawn_bar_in_every_theme\n    ", error)
        sys.exit(1)
    finally:
        app.close()


if __name__ == "__main__":
    main()
