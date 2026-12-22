import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

CARD = "(() => { const c = document.querySelector('.mani-card'); return c && !c.hidden && getComputedStyle(c).opacity > 0.5 ? c.innerText : ''; })()"


def new_line(app, text):
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    time.sleep(0.2)
    app.browser.type(text)


QUOTE = 'One owner wrote "the canal was dearer than the coal it carried" in his diary.'
WORDY = (
    "In order to grow, the very large mills were very, very busy and really quite loud. The growth was significant, the cost was significant and the effect was significant. "
    "The mills grew quickly across the north of the country as owners moved closer to coal, canals and growing towns, and the workers followed them from the villages into crowded streets where housing was poor and disease spread fast, but the towns kept growing because the wages were better."
)
TEXT = "flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size)"


def often(app, extra=""):
    app.js(f"localStorage.setItem('studio.mani', JSON.stringify({{ on: true, often: 2{extra} }})); MANI.lastShow = 0; MANI.dismissed.clear(); 1")


def press(app, label):
    app.js(f"[...document.querySelectorAll('.mani-card .mani-btn')].find((b) => b.textContent === {json.dumps(label)}).click(); 1")


def shown(app):
    return app.js("!!(window.MANI && MANI.shown)")


def test_api_guides_says_and_reacts(app):
    app.fresh()
    check(app.js("typeof Mani === 'object' && ['guide', 'say', 'point', 'hide', 'react'].every((k) => typeof Mani[k] === 'function') && typeof Mani.enabled === 'boolean' && typeof Mani.busy === 'boolean'"), "Mani should expose guide, say, point, hide, react, enabled and busy")
    app.js("window.__g = Mani.guide({ target: '.mode-btn, #modeSwitch button, button', text: 'Here.' }).then((v) => (window.__gv = v)); 1")
    app.wait(f"{CARD}.includes('Here.')", 15, "the guide card")
    check(app.js("Mani.busy && Mani.shown"), "Mani should be busy and shown while guiding")
    app.js("document.querySelector('.mani-card .mani-btn').click(); 1")
    app.wait("window.__gv === 'next'", 5, "the guide to resolve with next")
    app.js("window.__t = document.createElement('button'); __t.textContent = 'Target'; __t.style.cssText = 'position:fixed;left:300px;top:300px;width:120px;height:40px;z-index:5'; document.body.append(__t); window.__g2 = Mani.guide({ target: __t, text: 'Press it.' }).then((v) => (window.__gv2 = v)); 1")
    app.wait(f"{CARD}.includes('Press it.')", 15, "the second guide card")
    app.js("__t.click(); 1")
    app.wait("window.__gv2 === 'done'", 5, "the guide to resolve when the step is done")
    app.js("window.__s = Mani.say('Hello', { actions: [{ label: 'Nice' }] }).then((v) => (window.__sv = v)); 1")
    app.wait(f"{CARD}.includes('Hello')", 15, "the say card")
    app.js("[...document.querySelectorAll('.mani-card .mani-btn')].find((b) => b.textContent === 'Nice').click(); 1")
    app.wait("window.__sv === 'Nice'", 5, "say to resolve with the action label")
    app.js("window.__t2 = document.createElement('button'); __t2.textContent = 'Far'; __t2.style.cssText = 'position:fixed;left:900px;top:420px;width:100px;height:36px;z-index:5'; document.body.append(__t2); window.__p = Mani.point({ target: __t2, pose: 'point' }).then(() => (window.__pd = 1)); 1")
    app.wait("window.__pd === 1", 15, "point with an object to finish")
    near = json.loads(app.js("JSON.stringify((() => { const h = maniHandBox(); const r = __t2.getBoundingClientRect(); const gap = Math.max(0, r.left - h.right, h.left - r.right, r.top - h.bottom, h.top - r.bottom); return { gap, overlap: h.left < r.right && h.right > r.left && h.top < r.bottom && h.bottom > r.top }; })())"))
    check(not near["overlap"] and near["gap"] < 60, f"Mani should travel next to the target without covering it: {near}")
    app.js("Mani.react('thumbs'); 1")
    time.sleep(1.2)
    check(app.js("MANI.H.pose === 'thumbs'"), "react should play the named pose")
    app.js("Mani.hide(); 1")
    app.wait("!MANI.shown && !Mani.busy", 10, "Mani to leave")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


FRAMES = """(() => {
  window.__mf = [];
  const loop = () => {
    if (MANI.shown && MANI.hand) {
      const m = new DOMMatrix(getComputedStyle(MANI.hand).transform);
      const H = MANI.H;
      const rest = !MANI.tweens.length && !MANI.wobble && [H.x, H.y, H.r, H.sq, H.sc].every((s) => s.x === s.t && s.v === 0);
      const svg = MANI.layers[H.pose];
      const f = { pose: H.pose, rot: Math.atan2(m.b, m.a) * 180 / Math.PI, sx: Math.hypot(m.a, m.b), sy: Math.hypot(m.c, m.d), flipped: m.a * m.d - m.b * m.c < 0, rest, w: +svg.getAttribute('width') * Math.hypot(m.a, m.b), h: +svg.getAttribute('height') * Math.hypot(m.c, m.d) };
      if (rest) f.busy = maniBusyAt(maniHandBox());
      __mf.push(f);
    }
    if (!window.__mfStop) requestAnimationFrame(loop);
  };
  loop();
  return 1;
})()"""


def test_hand_keeps_its_drawn_shape_and_stands_in_clear_space(app):
    app.fresh()
    app.js(FRAMES)
    stops = []

    def settle(label):
        app.wait("!Mani.busy", 15, f"Mani to finish {label}")
        seen = app.js("__mf.length")
        app.wait(f"MANI.shown && __mf.length > {seen + 2} && __mf[__mf.length - 1].rest", 10, f"Mani to rest at {label}")
        stops.append((label, json.loads(app.js("JSON.stringify(__mf.filter((f) => f.rest).pop() || {})"))))

    started = time.time()
    app.js("Mani.point({ target: document.querySelector('#fbar button[title^=\"Bold\"]'), pose: 'point' }); 1")
    settle("a toolbar button")
    check(stops[-1][1]["pose"] == "up", f"a toolbar button should get the up pose from below: {stops[-1]}")
    app.js("Mani.point({ target: document.querySelector('#fbar .fpick.style'), pose: 'point', placement: 'below' }); 1")
    settle("a dropdown")
    check(stops[-1][1]["pose"] == "point", f"a dropdown should be pointed at from the side, where its menu will not open: {stops[-1]}")
    app.js("window.__arrive = null; Mani.point({ target: document.querySelector('#sourcesBtn'), pose: 'point' }); setTimeout(() => Mani.point({ target: document.querySelector('#fbar button[title^=\"Italic\"]'), pose: 'point' }).then(() => (window.__arrive = performance.now() - window.__t0)), 120); window.__t0 = performance.now() + 120; 1")
    app.wait("window.__arrive !== null", 10, "the second point to land")
    arrive = app.js("window.__arrive")
    check(arrive < 750, f"a new point should cut the old move and land fast, took {arrive:.0f} ms")
    from test_learn import press

    press(app, "#fbar .fpick.style")
    app.wait("[...document.querySelectorAll('.fmenu button')].some((b) => b.textContent.trim().startsWith('Heading') && b.getClientRects().length)", 10, "the text style menu")
    app.js("Mani.point({ target: [...document.querySelectorAll('.fmenu button')].find((b) => b.textContent.trim().startsWith('Heading')), pose: 'point', placement: 'right' }); 1")
    settle("a menu item")
    app.browser.key("Escape")
    app.js("Mani.point({ target: document.querySelector('.ProseMirror h1, .ProseMirror h2'), pose: 'hold' }); 1")
    settle("a heading on the page")
    check(stops[-1][1]["pose"] in ("point", "up"), f"after a gesture Mani should go back to pointing: {stops[-1]}")
    for kind in ("hello", "bye", "gun", "knock", "thumbs"):
        app.js(f"Mani.react('{kind}'); 1")
        time.sleep(1.6)
    app.js("Mani.hide(); 1")
    app.wait("!MANI.shown && !Mani.busy", 10, "Mani to leave")
    app.js("Mani.point(document.querySelector('#sourcesBtn')); 1")
    settle("a top bar button")
    app.js("Mani.hide(); 1")
    app.wait("!MANI.shown && !Mani.busy", 10, "Mani to leave again")
    frames = json.loads(app.js("window.__mfStop = 1; JSON.stringify(__mf)"))
    check(len(frames) > 60, f"too few frames recorded: {len(frames)}")
    tilt = max(abs(f["rot"]) for f in frames)
    check(tilt <= 15.01, f"Mani should never tilt a pose past 15 degrees, saw {tilt:.1f}")
    check(not any(f["flipped"] for f in frames), "Mani should never be mirrored by a scale passing through zero")
    squash = max(abs(f["sy"] / f["sx"] - 1) for f in frames if f["sx"] > 0.2)
    check(squash <= 0.12, f"squash and stretch should stay small, saw {squash:.2f}")
    rest = [f for f in frames if f["rest"]]
    check(rest and all(abs(f["sx"] - f["sy"]) < 1e-3 and abs(f["rot"]) <= 15.01 for f in rest), "at rest every pose should show at its true proportions")
    for label, f in stops:
        size = max(f["w"], f["h"])
        check(56 <= size <= 74, f"Mani at rest should be 56 to 74 px at {label}: {size:.1f}")
        check(f["busy"] == 0, f"Mani should rest in clear space, not on text or controls, at {label}: {f}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_mani_never_touches_or_judges_the_words(app):
    app.fresh()
    often(app, ", reads: { filler: true, repeat: true, long: true, cite: true, milestone: true, limit: true }")
    check(app.js("Object.keys(maniPrefs().reads).join()") == "cite,milestone,limit", f"old settings should load and the old rules be ignored: {app.js('JSON.stringify(maniPrefs())')}")
    check(not app.js("['filler', 'order', 'repeat', 'long', 'keep', 'undo'].some((kind) => kind in MANI_LINES)"), "Mani should have no lines about wording left")
    new_line(app, WORDY)
    time.sleep(1.5)
    before = app.js(TEXT)
    check(WORDY.split(".")[0] in before.replace("\n", " "), f"the paragraph should be on the page: {before[-300:]}")
    app.js("window.__cards = null; maniReady().then(() => { __cards = 0; new MutationObserver(() => { if (!MANI.card.hidden) __cards += 1; }).observe(MANI.card, { attributes: true, attributeFilter: ['hidden'] }); }); 1")
    app.wait("window.__cards === 0", 10, "Mani's card to be watched")
    for _ in range(5):
        app.js("MANI.lastShow = 0; MANI.typed = 0; maniPause(); 1")
        time.sleep(1.2)
        check(not app.js(CARD) and not shown(app), f"Mani should have nothing to say about wording: {app.js(CARD)}")
    check(app.js("window.__cards") == 0, "no Mani card should have flashed up")
    check(app.js(TEXT) == before, "the text must stay exactly as it was written")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_mani_has_no_way_to_edit_the_page(app):
    code = Path(__file__).resolve().parent.parent.joinpath("mani.js").read_text(encoding="utf-8")
    for word in ("insertText", "tr.delete", ".dispatch(", "insertContent", "setContent", "replaceWith(", ".commands.", ".chain("):
        check(word not in code, f"mani.js must not be able to change the document, but it holds {word}")


def test_a_quote_without_a_source_is_pointed_at(app):
    app.fresh()
    often(app)
    new_line(app, QUOTE)
    before = app.js(TEXT)
    app.wait(f"{CARD}.length > 0", 20, "Mani to notice the quote")
    check(app.js("[...document.querySelectorAll('.mani-card .mani-btn')].map((b) => b.textContent).join('|')") == "Got it|Open Sources", "the card should offer Got it and Open Sources")
    check(app.js(TEXT) == before, "pointing at a quote must not change it")
    press(app, "Open Sources")
    app.wait("[...document.querySelectorAll('.src-back, #panel:not([hidden])')].some((el) => el.getClientRects().length)", 10, "Sources to open")
    app.wait("!MANI.shown && !Mani.busy", 15, "Mani to leave")
    check(app.js(TEXT) == before, "opening Sources from Mani must not change the text")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_leaving_the_page_takes_mani_along(app):
    app.fresh()
    often(app)
    new_line(app, QUOTE)
    app.wait(f"{CARD}.length > 0", 20, "Mani to notice the quote after the pause")
    for mode in ("proof", "think"):
        app.js(f"modeSet('{mode}'); 0")
        app.wait(f"modeNow() === '{mode}'", 10, f"the {mode} view")
        time.sleep(0.5)
        check(app.js("!MANI.shown || getComputedStyle(MANI.layer).visibility === 'hidden'"), f"Mani should not float over {mode}")
        check(app.js("!MANI.hlState"), f"the highlight should not stay over {mode}")
    app.js("modeSet('write'); 0")
    app.wait("!MANI.shown && !MANI.offering && !MANI.layer.classList.contains('away')", 15, "Mani to be ready again")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_never_while_typing_and_card_clears_the_caret_line(app):
    app.fresh()
    often(app)
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    sentence = QUOTE
    seen = False
    for char in sentence:
        app.browser.type(char)
        time.sleep(0.12)
        seen = seen or shown(app)
    check(not seen, "Mani must never appear while the writer is typing")
    app.wait(f"{CARD}.length > 0", 20, "Mani to come after the pause")
    boxes = app.js(
        """JSON.stringify((() => { const line = maniCaretLine(); const c = document.querySelector('.mani-card').getBoundingClientRect(); const h = maniHandBox();
        return { line, card: [c.left, c.top, c.right, c.bottom], hand: [h.left, h.top, h.right, h.bottom] }; })())"""
    )
    data = json.loads(boxes)
    line = data["line"]
    if line:
        for name in ("card", "hand"):
            l, t, r, b = data[name]
            hit = l < line["right"] and r > line["left"] and t < line["bottom"] and b > line["top"]
            check(not hit, f"the {name} must not cover the line being typed: {data}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_off_switch_and_settings_persist(app):
    app.fresh()
    app.js("localStorage.setItem('studio.mani', JSON.stringify({ on: false, often: 2 })); MANI.lastShow = 0; MANI.dismissed.clear(); 1")
    new_line(app, QUOTE)
    time.sleep(5)
    check(not shown(app), "Mani must stay away when switched off")
    app.js("openSettings('mani'); 1")
    app.wait("!!document.querySelector('#set-page-mani:not([hidden])')", 10, "the Mani settings page")
    app.wait("!!document.querySelector('#set-page-mani .mani-look-hand svg')", 10, "the live preview")
    app.js("document.querySelector('#set-page-mani .set-mani-on input').click(); 1")
    app.js("[...document.querySelectorAll('#set-page-mani button')].find((b) => b.textContent === 'Dry wit').click(); 1")
    app.js("document.querySelectorAll('#set-page-mani .set-pic')[3].click(); 1")
    app.js("[...document.querySelectorAll('#set-page-mani .mani-read')].find((b) => b.textContent === 'Missing sources').click(); 1")
    prefs = json.loads(app.js("JSON.stringify(maniPrefs())"))
    check(prefs["on"] and prefs["pers"] == 2 and prefs["glove"] == 3 and prefs["reads"]["cite"] is False, f"settings should be saved: {prefs}")
    app.browser.go(app.url)
    app.wait("typeof maniPrefs === 'function'", 20, "the app to load again")
    prefs = json.loads(app.js("JSON.stringify(maniPrefs())"))
    check(prefs["on"] and prefs["pers"] == 2 and prefs["glove"] == 3 and prefs["reads"]["cite"] is False, f"settings should survive a reload: {prefs}")


def test_reading_rules_find_each_kind(app):
    app.fresh()
    look = "(() => { const f = maniFind(maniEditor(), { cite: true, milestone: true, limit: true }); return f ? f.kind : ''; })()"
    app.js("localStorage.setItem('studio.mani', JSON.stringify({ on: false })); MANI.dismissed.clear(); 1")
    cases = [
        (QUOTE, "quote"),
        ("The owner said \u201cwe never once stopped the wheel at night\u201d and then he left the room.", "quote"),
        ('The owner said "we never once stopped the wheel at night" (Ashton, 1948) and left.', ""),
        ('One owner wrote: "We never once stopped the wheel at night." (Ashton, 1948)', ""),
        ('The workers called the engine "the old iron horse" for many years.', ""),
        (WORDY, ""),
    ]
    for text, kind in cases:
        new_line(app, text)
        time.sleep(0.4)
        found = app.js(look)
        check(found == kind, f"expected '{kind}' for: {text[:70]} (got '{found}')")
    app.js("S.source = S.source + '\\n[@ashton1948]'; 1")
    new_line(app, "Studies show that 80% of the mills used steam by then in every large town.")
    time.sleep(0.4)
    found = app.js(look)
    check(found == "cite", f"an unsourced claim in a cited document should be noticed (got {found})")
    app.js("MANI.miles = {}; S.words = 480; 1")
    check(app.js("maniMilestone() === null"), "the first look at a document should set the baseline quietly")
    app.js("S.words = 512; 1")
    mile = app.js("JSON.stringify(maniMilestone())")
    check('"milestone"' in mile and "500" in mile, f"crossing 500 words should be a milestone: {mile}")
    lines = app.js("JSON.stringify([MANI_LINES.near, MANI_LINES.over])").lower()
    check(not any(word in lines for word in ("trim", "go.", "choose", "cut")), f"the word limit lines should only count: {lines}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def blank_from_home(app):
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 10, "the home screen")
    time.sleep(1.0)
    before = app.js("S.path")
    app.js("homeBlank(); 0")
    app.wait(f"S.path !== {json.dumps(before)} && !document.documentElement.classList.contains('home') && FLOW.editor && FLOW.editor.isEmpty", 15, "a blank document")


def test_an_empty_page_gets_mani_in_the_margin_not_the_old_hand(app):
    app.fresh()
    blank_from_home(app)
    app.wait("MANI.shown && MANI.marking && !MANI.tweens.length", 8, "Mani to point at the empty page")
    time.sleep(0.4)
    geo = json.loads(app.js("JSON.stringify((() => { const b = maniHandBox(); const col = FLOW.editor.view.dom.getBoundingClientRect(); const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); const m = new DOMMatrix(getComputedStyle(MANI.hand).transform); return { pose: MANI.H.pose, right: b.right, top: b.top, bottom: b.bottom, col: col.left, mid: (at.top + at.bottom) / 2, ratio: Math.hypot(m.c, m.d) / Math.hypot(m.a, m.b), old: document.querySelectorAll('.home-point, img[src$=\"hand.png\"]').length }; })())"))
    check(geo["old"] == 0, "the old hand image should be gone")
    check(geo["pose"] == "point", f"Mani should use the point pose: {geo}")
    check(geo["right"] < geo["col"], f"Mani should stand in the margin, clear of the placeholder text: {geo}")
    check(geo["top"] < geo["mid"] < geo["bottom"], f"Mani should point at the placeholder line: {geo}")
    check(abs(geo["ratio"] - 1) < 0.02, f"Mani should keep its drawn proportions: {geo}")
    app.browser.key("H")
    app.wait("!MANI.marking", 2, "Mani to step away the moment the user types")
    app.wait("!MANI.shown && !Mani.busy", 6, "Mani to leave")
    app.js("Mani.enabled = false; 0")
    blank_from_home(app)
    time.sleep(2.0)
    check(not app.js("!!(MANI.shown || MANI.marking)"), "with Mani off the empty page should show only the text placeholder")
    check(app.js("getComputedStyle(FLOW.editor.view.dom.querySelector('p.is-empty'), '::before').content") == '"Start writing"', "the text placeholder should stay")
    app.js("Mani.enabled = true; 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [test_api_guides_says_and_reacts, test_an_empty_page_gets_mani_in_the_margin_not_the_old_hand, test_hand_keeps_its_drawn_shape_and_stands_in_clear_space, test_reading_rules_find_each_kind, test_mani_never_touches_or_judges_the_words, test_mani_has_no_way_to_edit_the_page, test_a_quote_without_a_source_is_pointed_at, test_leaving_the_page_takes_mani_along, test_never_while_typing_and_card_clears_the_caret_line, test_off_switch_and_settings_persist]


def main():
    app = App()
    failed = 0
    only = sys.argv[1:]
    try:
        for test in TESTS:
            if only and not any(word in test.__name__ for word in only):
                continue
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
