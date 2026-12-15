import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, files_close, files_go, files_open, home_open, open_place

COUNT = "window.__menus = 0; if (!window.__counted) { const was = ctxOpen; ctxOpen = (...args) => { window.__menus += 1; return was(...args); }; window.__counted = true; } 0"
MENU = "[...document.querySelectorAll('.menu.ctx-menu:not(.leaving) .menu-list button .menu-label')].map((el) => el.textContent.trim())"
SHAPE = """(() => {
  const menu = document.querySelector('.menu.ctx-menu:not(.leaving)');
  if (!menu) return null;
  const rows = [...menu.querySelectorAll('.menu-list > button')];
  return { grow: getComputedStyle(menu).animationName, staggered: rows.length > 0 && rows.every((row) => row.classList.contains('mrow')), origin: menu.style.transformOrigin, open: document.querySelectorAll('.menu.ctx-menu:not(.leaving)').length };
})()"""
CENTRE = "(() => {{ const el = {}; if (!el) return null; el.scrollIntoView({{ block: 'nearest' }}); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 40)]; }})()"


def touch(app, on):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": on, "maxTouchPoints": 5})


def hold(app, x, y, wait=0.75, move=0):
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 1}]})
    for step in range(1, 7 if move else 1):
        time.sleep(0.02)
        app.browser.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + move * step / 6, "y": y, "id": 1}]})
    time.sleep(wait)
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    time.sleep(0.5)


def centre(app, selector):
    at = app.js(CENTRE.format(f"document.querySelector({json.dumps(selector)})"))
    check(at, f"{selector} should be on screen")
    return at


def opened(app, where, x, y):
    look = app.js(SHAPE)
    check(look, f"a long press on {where} should open its menu")
    check(app.js("window.__menus") == 1, f"a long press on {where} should open the menu once, not {app.js('window.__menus')} times")
    check(look["open"] == 1, f"only one menu should be open on {where}: {look}")
    check(look["grow"] == "ctx-in" and look["staggered"], f"the {where} menu should grow in with its rows staggered: {look}")
    grow = app.js("(() => { const menu = document.querySelector('.menu.ctx-menu:not(.leaving)'); const r = menu.getBoundingClientRect(); const k = r.width / menu.offsetWidth; const [ox, oy] = menu.style.transformOrigin.split(' ').map(parseFloat); return [r.left + ox * k, r.top + oy * k]; })()")
    check(abs(grow[0] - x) < 3 and abs(grow[1] - y) < 3, f"the {where} menu should grow from the finger ({x:.0f}, {y:.0f}), not {grow}")
    return app.js(MENU)


def shut(app):
    app.browser.key("Escape")
    app.wait("!document.querySelector('.menu.ctx-menu:not(.leaving)')", 5, "the menu to close")
    time.sleep(0.3)


def fresh(app):
    app.fresh()
    touch(app, True)
    app.js(COUNT)


def test_long_press_on_a_misspelled_word_offers_fixes(app):
    fresh(app)
    app.js("localStorage.removeItem('studio.words'); spellPick('auto'); SPELL.skipped.clear(); 0")
    app.wait("typeof SPELL !== 'undefined' && SPELL.known.size > 50 && !spellBusy()", 30, "the document to be checked")
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    app.browser.type("We recieve the report ")
    app.wait("!spellBusy() && [...document.querySelectorAll('.flow-doc .sp-miss')].some((el) => el.textContent === 'recieve')", 20, "recieve to be marked")
    time.sleep(0.5)
    x, y = app.js("(() => { const el = [...document.querySelectorAll('.flow-doc .sp-miss')].find((node) => node.textContent === 'recieve'); el.scrollIntoView({ block: 'center' }); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    time.sleep(0.3)
    hold(app, x, y)
    labels = opened(app, "a misspelled word", x, y)
    check(labels[0] == "receive" and "Add to dictionary" in labels, f"the spelling menu should lead with the fix: {labels}")
    app.js("[...document.querySelectorAll('.menu.ctx-menu .list-row')].find((row) => row.querySelector('.menu-label').textContent === 'receive').click(); 0")
    time.sleep(0.6)
    check("We receive the report" in app.js("FLOW.editor.state.doc.textContent"), "tapping the fix should replace the word")
    app.js("window.__menus = 0")
    x, y = app.js("(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'paragraph' && n.textContent.startsWith('Newcomen')) at = p + 3; }); const c = ed.view.coordsAtPos(at); return [c.left + 1, (c.top + c.bottom) / 2]; })()")
    hold(app, x, y)
    check(app.js("window.__menus") == 0 and not app.js("!!document.querySelector('.menu.ctx-menu:not(.leaving)')"), "a long press on a correct word should leave the native selection alone")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_long_press_on_a_recent_essay_offers_its_actions(app):
    fresh(app)
    home_open(app)
    app.js("document.getElementById('homeAll').click()")
    app.wait("document.getElementById('start').classList.contains('home-all') && !!document.querySelector('#recent button.sheet[data-path]')", 10, "the full essay list")
    time.sleep(0.8)
    app.js("window.__menus = 0")
    x, y = centre(app, "#recent button.sheet[data-path]")
    hold(app, x, y)
    labels = opened(app, "a recent essay", x, y)
    check(labels == ["Open", "Rename", "Duplicate", "Show in folder", "Remove from list", "Delete"], f"the card menu should offer the card actions: {labels}")
    check(app.js("document.documentElement.classList.contains('home')"), "lifting the finger after the menu opens must not open the essay")
    check(app.js("getComputedStyle(document.querySelector('#recent button.sheet[data-path]')).userSelect") == "none", "a long press on the card should not select its text")
    shut(app)
    app.js("window.__menus = 0")
    hold(app, x, y, wait=0.15)
    check(app.js("window.__menus") == 0, "a quick tap should not open the menu")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_long_press_in_files_offers_file_actions(app):
    fresh(app)
    home_open(app)
    files_open(app)
    files_go(app, app.essays)
    app.js("window.__menus = 0")
    x, y = app.js(CENTRE.format("FV.cards[0]"))
    hold(app, x, y)
    check(app.js("window.__menus") == 0, "the first long press on a file starts selecting instead of a menu")
    check(app.js("FV.selecting && FV.picked.size === 1 && FV.ui.selbar.classList.contains('shown')"), "a long press should select the file and show the selection bar")
    app.js("window.__menus = 0")
    hold(app, x, y)
    labels = opened(app, "a file", x, y)
    check("Open" in labels and "Copy" in labels, f"a long press while selecting should offer the file actions: {labels}")
    check(app.js("!!FV.node"), "Files should stay open")
    shut(app)
    app.js("fvClear(); window.__menus = 0")
    hold(app, x, y, move=30)
    check(app.js("window.__menus") == 0 and not app.js("FV.selecting"), "moving the finger should cancel the long press")
    files_close(app)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_long_press_on_think_and_shape_cards(app):
    fresh(app)
    for where, selector, first in (("think", "#think .tk-card", "Edit"), ("shape", "#shape .sh-thumb", "View")):
        open_place(app, where)
        app.js("window.__menus = 0")
        x, y = centre(app, selector)
        hold(app, x, y)
        labels = opened(app, f"a {where} card", x, y)
        check(labels and labels[0] == first, f"the {where} card menu should start with {first}: {labels}")
        shut(app)
    app.js("modeSet('write'); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_long_press_on_an_insert_card_opens_it_bigger(app):
    fresh(app)
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    app.wait("document.querySelectorAll('#palette .iv-card').length > 3", 10, "the Insert cards")
    time.sleep(0.8)
    card = "(() => { const scroll = document.querySelector('#palette .iv-scroll').getBoundingClientRect(); return [...document.querySelectorAll('#palette .iv-card')].find((c) => { const r = c.getBoundingClientRect(); return r.top > scroll.top + 40 && r.bottom < scroll.bottom; }); })()"
    name = app.js(f"{card}.title")
    before = app.js("FLOW.editor.state.doc.textContent")
    x, y = app.js(f"(() => {{ const r = {card}.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 3]; }})()")
    hold(app, x, y)
    app.wait("!!document.querySelector('.help-view:not(.leaving)')", 5, "the bigger view after a long press")
    shown = app.js("document.querySelector('.help-view .help-title').textContent.trim()")
    check(shown == name, f"the bigger view should show {name}, got {shown}")
    check(app.js("!document.getElementById('palette').hidden"), "the Insert menu should stay open behind the bigger view")
    check(app.js("FLOW.editor.state.doc.textContent") == before, "the long press must not insert the block")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.help-view:not(.leaving)')", 5, "Escape to close the bigger view")
    app.js("conceal(document.getElementById('palette')); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_mouse_hold_does_not_open_a_menu(app):
    fresh(app)
    touch(app, False)
    home_open(app)
    app.js("document.getElementById('homeAll').click()")
    app.wait("!!document.querySelector('#recent button.sheet[data-path]')", 10, "the essay list")
    time.sleep(0.8)
    app.js("window.__menus = 0")
    x, y = centre(app, "#recent button.sheet[data-path]")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": 1})
    time.sleep(0.8)
    check(app.js("window.__menus") == 0 and not app.js("!!document.querySelector('.menu.ctx-menu')"), "holding the mouse button should not open the menu")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + 400, "y": y + 400, "buttons": 1})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x + 400, "y": y + 400, "button": "left", "buttons": 0, "clickCount": 1})
    time.sleep(0.4)


BUZZ = "window.__buzz = []; if (!window.__buzzing) { navigator.vibrate = (ms) => { window.__buzz.push(ms); return true; }; window.__buzzing = true; } 0"


def test_long_press_ticks_only_when_a_menu_opens(app):
    fresh(app)
    home_open(app)
    app.js("document.getElementById('homeAll').click()")
    app.wait("document.getElementById('start').classList.contains('home-all') && !!document.querySelector('#recent button.sheet[data-path]')", 10, "the full essay list")
    time.sleep(0.8)
    app.js(BUZZ)
    app.browser.click(4, 300)
    x, y = centre(app, "#recent button.sheet[data-path]")
    hold(app, x, y)
    check(app.js("!!document.querySelector('.menu.ctx-menu:not(.leaving)')"), "a long press on a recent essay should open its menu")
    check(app.js("window.__buzz") == [12], f"opening a menu by touch should give one short tick: {app.js('window.__buzz')}")
    shut(app)
    app.js(BUZZ)
    hold(app, x, y, wait=0.15)
    hold(app, x, y, move=40)
    check(app.js("window.__buzz") == [], f"a tap or a drag should not tick: {app.js('window.__buzz')}")
    app.js("goHome(); 0")
    time.sleep(0.3)
    app.fresh()
    touch(app, True)
    app.js(BUZZ)
    at = app.js("(() => { const p = [...document.querySelectorAll('.flow-doc p')].find((n) => n.textContent.startsWith('Newcomen')); p.scrollIntoView({ block: 'center' }); const r = p.getBoundingClientRect(); return [r.left + 30, r.top + 8]; })()")
    time.sleep(0.4)
    hold(app, at[0], at[1])
    opened = app.js("!!document.querySelector('.menu:not(.leaving, [hidden])')")
    check(len(app.js("window.__buzz")) == (1 if opened else 0), f"a long press on a word should tick only if it opened a menu: {opened} {app.js('window.__buzz')}")
    app.browser.key("Escape")
    time.sleep(0.3)
    touch(app, False)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": at[0], "y": at[1], "button": "right", "buttons": 2, "clickCount": 1})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": at[0], "y": at[1], "button": "right", "buttons": 0, "clickCount": 1})
    time.sleep(0.5)
    check(len(app.js("window.__buzz")) == (1 if opened else 0), f"a mouse right click should never tick: {app.js('window.__buzz')}")
    app.browser.key("Escape")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_long_press_ticks_only_when_a_menu_opens,
    test_long_press_on_a_misspelled_word_offers_fixes,
    test_long_press_on_a_recent_essay_offers_its_actions,
    test_long_press_in_files_offers_file_actions,
    test_long_press_on_think_and_shape_cards,
    test_long_press_on_an_insert_card_opens_it_bigger,
    test_mouse_hold_does_not_open_a_menu,
]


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
                print(f"  FAIL  {test.__name__}  {str(error)[:600]}", flush=True)
            finally:
                touch(app, False)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
