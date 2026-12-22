import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from test_home import UNSTUB, home, stub

STUDIO = Path(__file__).resolve().parent.parent

SPOTS = """(() => {
  const r = (sel) => { const el = document.querySelector(sel); if (!el || !el.getClientRects().length) return null; const b = el.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
  return { go: r('#homeHero .home-go'), desk: r('#homeHero .home-desk'), hello: r('#homeHello'), name: r('#startTiles .home-tile-name'), wide: document.getElementById('start').scrollWidth, vw: innerWidth, vh: innerHeight };
})()"""


def size(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.5)


def first_run(app):
    app.js("showStart({ ...S.startState, recent: [] }); 0")
    time.sleep(1.2)


def test_a_narrow_window_stacks_the_hero(app):
    app.fresh()
    home(app)
    try:
        for width, height in ((560, 900), (420, 800)):
            size(app, width, height)
            for first in (False, True):
                if first:
                    first_run(app)
                else:
                    home(app)
                seen = app.js(SPOTS)
                check(seen["go"] and seen["go"][2] <= seen["vw"] - 8, f"the main button must stay on screen at {width}px: {seen}")
                check(seen["go"][1] >= seen["desk"][3] - 40, f"at {width}px the button should sit under the page, not beside it: {seen}")
                check(seen["wide"] <= seen["vw"], f"home must not scroll sideways at {width}px: {seen}")
                check(seen["hello"][3] - seen["hello"][1] < 70, f"the greeting should stay on one line at {width}px: {seen}")
    finally:
        size(app, 1280, 760)
        home(app)


def test_a_short_window_shows_the_template_names(app):
    app.fresh()
    home(app)
    try:
        size(app, 1280, 720)
        first_run(app)
        seen = app.js(SPOTS)
        check(seen["name"] and seen["name"][3] <= seen["vh"], f"on first run at 1280x720 the template names should be in view: {seen}")
    finally:
        size(app, 1280, 760)
        home(app)


def test_start_writing_answers_the_press(app):
    app.fresh()
    home(app)
    first_run(app)
    stub(app, {"/api/new": "never"})
    try:
        app.js("document.querySelector('#homeHero .home-go').click(); 0")
        time.sleep(0.5)
        seen = app.js("(() => { const hero = document.getElementById('homeHero'); const sheet = hero.querySelector('.home-sheet.front'); return { going: hero.classList.contains('home-going'), lift: getComputedStyle(sheet).translate }; })()")
        check(seen["going"], f"Start writing should lift the page while the document is made: {seen}")
        check(seen["lift"] not in ("none", "0px", "0px 0px"), f"the page should visibly rise: {seen}")
    finally:
        app.js(UNSTUB)
        app.js("GALLERY.busy = false; document.querySelectorAll('.opening, .picked, .busy').forEach((el) => el.classList.remove('opening', 'picked', 'busy')); 0")
        home(app)


def test_a_picked_template_holds_until_home_leaves(app):
    app.fresh()
    home(app)
    app.js(
        """(() => {
      window.__early = null;
      const tile = document.querySelector('#startTiles .home-tile[data-template="extended-essay"]');
      const start = document.getElementById('start');
      const watch = new MutationObserver(() => {
        if (window.__early !== null || tile.classList.contains('opening')) return;
        window.__early = !start.hidden && !document.documentElement.classList.contains('home');
        watch.disconnect();
      });
      watch.observe(tile, { attributes: true, attributeFilter: ['class'] });
      tile.click();
      return 0;
    })()"""
    )
    app.wait("window.__early !== null", 15, "the picked tile to settle")
    check(app.js("window.__early") is False, "the picked template must stay lifted until Home has gone, not drop back while the document opens")
    app.wait("!document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && !!FLOW.editor", 15, "the new document")


def test_template_names_answer_hover(app):
    app.fresh()
    home(app)
    app.js("document.getElementById('startTiles').scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.4)
    spot = app.js("(() => { const r = document.querySelector('#startTiles .home-tile:not(.more) .home-tile-page').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0] - 6, "y": spot[1] - 6})
    before = app.js("getComputedStyle(document.querySelector('#startTiles .home-tile:not(.more) .home-tile-name')).textDecorationColor")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.5)
    after = app.js("getComputedStyle(document.querySelector('#startTiles .home-tile:not(.more) .home-tile-name')).textDecorationColor")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 4, "y": 300})
    check(before != after and after not in ("rgba(0, 0, 0, 0)", "transparent"), f"a template name should mark itself on hover like the gallery: {before} then {after}")
    fade = app.js("(() => { const style = getComputedStyle(document.querySelector('#startTiles .home-tile:not(.more) .home-tile-name')); const names = style.transitionProperty.split(',').map((item) => item.trim()); const times = style.transitionDuration.split(',').map((item) => parseFloat(item)); const at = names.findIndex((name) => name === 'text-decoration-color' || name === 'all'); return at >= 0 && times[at % times.length] > 0; })()")
    check(fade, "the name mark should fade in, not snap")


def test_write_with_ai_labels_and_copied_state(app):
    app.fresh()
    home(app)
    app.js("aiOpen(document.getElementById('aiStart')); 0")
    app.wait("document.querySelectorAll('#aiHub .ai-kinds > button').length > 3", 10, "the AI kinds")
    names = app.js("[...document.querySelectorAll('#aiHub .ai-kinds > button')].map((b) => b.textContent.trim())")
    check(len(names) == len(set(names)), f"AI kinds must have distinct names: {names}")
    check(not ("Anything" in names and "Everything" in names), f"Anything and Everything read as the same choice: {names}")
    app.wait("!!document.querySelector('#aiHub .ai-copy-text')", 10, "the copy button")
    idle = app.js("document.querySelector('#aiHub .ai-copy-text').textContent")
    app.js("const b = document.querySelector('#aiHub .ai-copy-text'); aiCopied(b, 'Copied'); setTimeout(() => aiCopied(b, 'Copied'), 300); 0")
    time.sleep(0.5)
    check(app.js("document.querySelector('#aiHub .ai-copy-text').textContent") == "Copied", "the button should say Copied")
    time.sleep(2.0)
    back = app.js("document.querySelector('#aiHub .ai-copy-text').textContent")
    check(back == idle, f"two quick copies must still return to the label: {back!r} vs {idle!r}")
    app.js("aiClose(); 0")
    time.sleep(0.4)


def test_write_with_ai_fits_a_narrow_window(app):
    app.fresh()
    home(app)
    old = app.js("UI.size")
    try:
        for width in (480, 400):
            size(app, width, 820)
            app.js("UI.size = 1.12; applyAppearance(); 0")
            app.js("document.getElementById('aiStart').scrollIntoView({ block: 'center' }); aiOpen(document.getElementById('aiStart')); 0")
            app.wait("aiShown() && !!document.querySelector('#aiHub .ai-card')", 10, "Write with AI")
            time.sleep(0.8)
            box = app.js("(() => { const r = document.getElementById('aiHub').getBoundingClientRect(); return [r.left, r.right, innerWidth]; })()")
            check(box[0] >= 0 and box[1] <= box[2], f"Write with AI must fit a {width}px window at a larger UI size: {box}")
            app.js("aiClose(); 0")
            time.sleep(0.4)
    finally:
        app.js(f"UI.size = {old}; applyAppearance(); 0")
        size(app, 1280, 760)


def test_home_steps_back_for_the_gallery(app):
    app.fresh()
    home(app)
    app.js("openGallery(); 0")
    app.wait("galleryOpen()", 5, "the gallery")
    time.sleep(0.6)
    under = app.js("getComputedStyle(document.querySelector('#start .hero')).opacity")
    check(under == "0", f"Home should step back while the gallery is open, not show through it: {under}")
    app.js("closeGallery(); 0")
    time.sleep(0.6)
    back = app.js("getComputedStyle(document.querySelector('#start .hero')).opacity")
    check(back == "1", f"Home should return when the gallery closes: {back}")
    try:
        size(app, 480, 820)
        app.js("openGallery(); 0")
        app.wait("galleryOpen()", 5, "the gallery")
        time.sleep(0.6)
        seen = app.js("(() => { const t = document.querySelector('#gallery .g-title').getBoundingClientRect(); const s = document.querySelector('#gallery .g-search').getBoundingClientRect(); return { title: [t.top, t.bottom, t.height], search: [s.top, s.width], wide: document.getElementById('gallery').scrollWidth, vw: innerWidth }; })()")
        check(seen["title"][2] < 40, f"the gallery title should stay on one line in a narrow window: {seen}")
        check(seen["search"][0] >= seen["title"][1] and seen["search"][1] > 300, f"the search should take its own full row in a narrow window: {seen}")
        check(seen["wide"] <= seen["vw"], f"the gallery must not scroll sideways: {seen}")
        app.js("closeGallery(); 0")
        time.sleep(0.5)
    finally:
        size(app, 1280, 760)


def test_home_headings_line_up_with_their_rows(app):
    app.fresh()
    home(app)
    seen = app.js("(() => { const range = document.createRange(); const title = document.querySelector('#start .home-start .recent-title'); range.selectNodeContents(title); return [range.getBoundingClientRect().left, document.querySelector('#startTiles .home-tile').getBoundingClientRect().left]; })()")
    check(abs(seen[0] - seen[1]) <= 2, f"the New heading should start where the first template starts: {seen}")


TESTS = [
    test_a_narrow_window_stacks_the_hero,
    test_a_short_window_shows_the_template_names,
    test_start_writing_answers_the_press,
    test_a_picked_template_holds_until_home_leaves,
    test_template_names_answer_hover,
    test_write_with_ai_labels_and_copied_state,
    test_write_with_ai_fits_a_narrow_window,
    test_home_steps_back_for_the_gallery,
    test_home_headings_line_up_with_their_rows,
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
