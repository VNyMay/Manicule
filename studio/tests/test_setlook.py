import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

THEMES = ["periwinkle", "light", "docs", "aqua", "notebook", "paper", "dark", "ink", "contrast", "classic"]


def open_part(app, part):
    app.js(f"closeSettings(); openSettings('{part}'); 0")
    app.wait(f"!!document.querySelector('#panel .set-page[data-section=\"{part}\"]:not([hidden]) .set-show > *')", 10, f"the {part} preview")
    time.sleep(0.5)


def test_every_theme_gets_a_faithful_live_preview(app):
    app.fresh()
    for theme in THEMES:
        app.js(f"UI.theme = '{theme}'; applyAppearance(); 0")
        open_part(app, "appearance")
        app.wait(f"[...document.querySelectorAll('#panel .sl-face')].some((f) => f.dataset.theme === '{theme}')", 5, f"the {theme} face")
        got = app.js(
            """(() => { const face = [...document.querySelectorAll('#panel .sl-face')].pop(); const desk = getComputedStyle(document.querySelector('#scroll')).backgroundColor;
            const page = face.querySelector('.sl-page').getBoundingClientRect(); const box = face.getBoundingClientRect();
            return { face: getComputedStyle(face).backgroundColor, desk, inside: page.width > 40 && page.left >= box.left && page.right <= box.right }; })()"""
        )
        check(got["face"] == got["desk"], f"{theme}: the preview desk should match the real desk colour: {got}")
        check(got["inside"], f"{theme}: the preview page should sit inside the preview: {got}")
    app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_hovering_a_theme_previews_it_with_an_opaque_wipe(app):
    app.fresh()
    app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")
    open_part(app, "appearance")
    app.js("document.querySelector('#panel .theme[data-pick=\"paper\"]').dispatchEvent(new PointerEvent('pointerover', { bubbles: true })); 0")
    seen = []
    for _ in range(8):
        seen.append(app.js("[...document.querySelectorAll('#panel .sl-face')].map((f) => [f.dataset.theme, getComputedStyle(f).opacity])"))
        time.sleep(0.05)
    check(any(any(theme == "paper" for theme, _ in faces) for faces in seen), f"hovering Kraft should preview it: {seen}")
    check(all(opacity == "1" for faces in seen for _, opacity in faces), f"preview faces must never be see-through: {seen}")
    time.sleep(0.6)
    check(app.js("[...document.querySelectorAll('#panel .sl-face')].map((f) => f.dataset.theme).join()") == "paper", "the old face should leave once the wipe ends")
    app.js("document.querySelector('#panel .themes').dispatchEvent(new PointerEvent('pointerleave')); 0")
    app.wait("[...document.querySelectorAll('#panel .sl-face')].pop().dataset.theme === 'periwinkle'", 3, "the preview to return to the chosen theme")
    check(app.js("UI.theme") == "periwinkle", "hovering must not change the theme")


DESIGN = ["page", "cover", "headings", "contents"]
SETTINGS = ["appearance", "editing", "mani", "record", "file", "about"]
SHOWN = {"appearance", "editing", "record", "contents"}


def open_section(app, part):
    app.js(f"closeSettings(); openSettings('{part}'); 0")
    app.wait(f"!!document.querySelector('#panel .set-page[data-section=\"{part}\"]:not([hidden])')", 10, f"the {part} section")
    app.js("document.querySelectorAll('#panel .set-page:not([hidden]) .rows-more > .more-head[aria-expanded=true]').forEach((b) => b.click()); 0")
    time.sleep(0.7)


def test_sections_fit_with_no_empty_area(app):
    app.fresh()
    app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
    try:
        for part in DESIGN + SETTINGS:
            open_section(app, part)
            got = app.js(
                f"""(() => {{ const stage = document.querySelector('#panel .set-stage'); const page = document.querySelector('#panel .set-page[data-section="{part}"]');
                const show = page.querySelector('.set-show'); const s = stage.getBoundingClientRect();
                const end = Math.max(...[...page.children].map((kid) => kid.getBoundingClientRect().bottom));
                const side = document.querySelector('#panel .set-foot').getBoundingClientRect().top - [...document.querySelectorAll('#panel .set-tab')].pop().getBoundingClientRect().bottom;
                return {{ two: !!document.querySelector('#panel .set-wrap.set-two'), dead: Math.round(s.bottom - end), side: Math.round(side), scroll: stage.scrollHeight - stage.clientHeight,
                  first: !!show && show === page.querySelector('.set-show, .set-group, .set-row'), tall: show ? Math.round(show.getBoundingClientRect().height) : 0, chips: document.querySelectorAll('#panel .set-tab .set-chip').length }}; }})()"""
            )
            check(got["chips"] >= 4, f"{part}: every section tab should carry its icon chip: {got}")
            if part in SHOWN:
                check(got["first"] and got["tall"] >= 60, f"{part}: a preview with real presence should lead the controls: {got}")
            if got["two"]:
                check(got["scroll"] <= 2, f"{part}: everything should fit without scrolling at 1707x1000: {got}")
                check(got["dead"] <= 40 or got["side"] <= 40, f"{part}: no large empty area under the content: {got}")
        open_part(app, "appearance")
        time.sleep(0.6)
        app.js("window.__h = []; const p = document.getElementById('panel'); const tick = () => { window.__h.push(p.getBoundingClientRect().height); if (window.__h.length < 40) requestAnimationFrame(tick); }; document.getElementById('set-tab-about').click(); requestAnimationFrame(tick); 0")
        time.sleep(1.2)
        heights = app.js("window.__h")
        steps = [b - a for a, b in zip(heights, heights[1:])]
        check(heights[0] - heights[-1] > 100 and all(step <= 0.5 for step in steps), f"the card should shrink smoothly to fit About: {heights[:12]}")
        check(sum(1 for step in steps if step < -0.5) >= 4, f"the height change should animate over several frames: {heights[:12]}")
    finally:
        app.launch()


def test_editing_sample_follows_the_switches(app):
    app.fresh()
    open_part(app, "editing")
    curly = lambda text: "\u201c" in text and "\u2019" in text
    before = app.js("document.querySelector('#panel .sl-sample').textContent")
    on = app.js("document.querySelector('#panel .set-smart input').checked")
    check(curly(before) == on, f"the sample should match the smart symbols switch ({on}): {before}")
    app.js("document.querySelector('#panel .set-smart input').click(); 0")
    time.sleep(0.3)
    after = app.js("document.querySelector('#panel .sl-sample').textContent")
    check(curly(after) == (not on), f"flipping smart symbols should flip the sample quotes: {after}")
    app.js("document.querySelector('#panel .set-smart input').click(); 0")
    check(app.js("!!document.querySelector('#panel .sl-sample .sl-bad')"), "the sample should show a spelling mark")


def test_bare_screens_show_their_art(app):
    app.fresh()
    app.js("stackBlank(); 0")
    app.wait("(S.source || '').trim().length < 400", 30, "a blank document")
    time.sleep(2)
    app.js("checkOpen(); 0")
    app.wait("!!document.querySelector('.check-score')", 20, "Check")
    if app.js("document.querySelector('.check-score').classList.contains('good')"):
        check(app.js("!!document.querySelector('.check-score.good .bk-art')"), "a clean Check should show its art")
    app.browser.key("Escape")
    time.sleep(0.5)
    app.js("modeSet('think'); 0")
    app.wait("!!(document.querySelector('.tk-inbox') && THINK.board && THINK.board.inbox)", 15, "Think")
    app.wait("THINK.board.inbox.length > 0 || !!document.querySelector('.tk-list .tk-blank .bk-art')", 8, "the empty inbox art")
    if not app.js("THINK.board.inbox.length"):
        check(app.js("!!document.querySelector('.tk-list .tk-blank .bk-art')"), "an empty Think inbox should show its art")
    app.js("modeSet('proof'); 0")
    app.wait("!!document.querySelector('.pf-sheet')", 20, "Proof")
    check(app.js("document.querySelectorAll('#proof .pf-plot .pf-dot').length === 1"), "a document with no writing yet should show its one true dot on the chart")
    app.js("modeSet('write'); 0")
    got = app.js(
        """(() => { const ui = { empty: document.createElement('div') }; fpEmptyPaint(ui, [], true, 'This folder is empty'); const a = !!ui.empty.querySelector('.bk-art');
        fpEmptyPaint(ui, [], true, 'No matches for x'); const b = !!ui.empty.querySelector('.bk-art'); return [a, b, ui.empty.textContent]; })()"""
    )
    check(got[0] and not got[1] and got[2] == "No matches for x", f"an empty folder shows art and a search miss does not: {got}")
    app.js("openSourcesPanel(); 0")
    app.wait("!!document.querySelector('#panel .srcs-start')", 10, "the empty Sources panel")
    time.sleep(0.5)
    empty = app.js("[document.querySelector('#panel .srcs-start').innerText.split('\\n').map((t) => t.trim()).filter(Boolean), document.querySelectorAll('#panel .srcs-page button').length]")
    check(empty[0][0] == "Add source" and len(empty[0]) <= 2 and empty[1] == 1, f"the empty Sources panel keeps one action and one line: {empty}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_every_theme_gets_a_faithful_live_preview,
    test_hovering_a_theme_previews_it_with_an_opaque_wipe,
    test_sections_fit_with_no_empty_area,
    test_editing_sample_follows_the_switches,
    test_bare_screens_show_their_art,
]


def main():
    app = App()
    failed = 0
    try:
        for test in TESTS:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
