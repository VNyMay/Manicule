import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from hands import CTRL, SHIFT, key
from test_write_trust import trace

ROOT_MARKS = ["home", "flow-mode", "think-mode", "proof-open", "mode-in", "view-in", "bar-in", "bar-out", "bar-hold", "flow-holding", "with-panel", "with-check", "side-sheet", "kbd"]

SPOT = "(() => {{ const box = document.querySelector({0}).getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; }})()"


def open_maths(app):
    if app.js("typeof S !== 'undefined' && document.querySelectorAll('.flow-doc .katex').length > 200 && !document.documentElement.classList.contains('home')"):
        app.js("modeNow() !== 'write' && modeSet('write'); FLOW.on || flowShow(true); closeSettings(); closePanel(); 0")
        time.sleep(1)
        return
    app.fresh()
    source = app.essay.read_text(encoding="utf-8").rstrip()
    line = "The next value $x_{n+1} = r x_n (1 - x_n)$ comes from the last one, and $\\delta \\approx \\frac{a_n - a_{n-1}}{a_{n+1} - a_n}$ says how fast the steps shrink."
    more = [f"# Added section {n // 10 + 1}\n\n{line}" if n % 10 == 0 else line for n in range(120)]
    app.essay.write_text(source + "\n\n" + "\n\n".join(more) + "\n", encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("FLOW.on && !!FLOW.editor && document.querySelectorAll('.flow-doc .katex').length > 200", 60, "the long maths document")
    app.settled(180)
    app.caret_to_paragraph("Early mechanised")
    time.sleep(1.5)


def nodes(app):
    return app.js("document.querySelectorAll('.flow-doc *').length")


def restyled(app, run, wait=1.0):
    def go():
        run()
        time.sleep(wait)

    events = trace(app, go)
    return sum(event.get("args", {}).get("elementCount", 0) for event in events if event.get("name") == "UpdateLayoutTree" and event.get("ph") in ("X", "B"))


def click(app, selector):
    x, y = app.js(SPOT.format(json.dumps(selector)))
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    for kind in ("mousePressed", "mouseReleased"):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1})


def test_a_mark_on_the_root_never_restyles_the_document(app):
    open_maths(app)
    whole = nodes(app)
    check(whole > 6000, f"the test document should be big enough to notice a full restyle, it has {whole} elements")
    heavy = {}
    for mark in [*ROOT_MARKS, "[data-hover-still]"]:
        name = mark.strip("[]")
        flip = f"document.documentElement.toggleAttribute('{name}')" if mark[0] == "[" else f"document.documentElement.classList.toggle('{name}')"
        count = restyled(app, lambda: app.js(f"{flip}; document.body.offsetHeight; {flip}; document.body.offsetHeight; 0"), 0.1)
        if count > whole * 0.5:
            heavy[mark] = count
    check(not heavy, f"these marks on <html> restyle the whole document of {whole} elements: {heavy}. A selector that ends in '> *', ':not(...)' or ':nth-child' with nothing in front does this")


def test_menus_coming_and_going_leave_the_document_alone(app):
    open_maths(app)
    whole = nodes(app)
    act = """(() => { const menu = document.createElement('div'); menu.className = 'fmenu'; menu.innerHTML = '<button class="frow">One</button>'; document.body.prepend(menu); document.body.offsetHeight;
      const later = document.createElement('div'); document.body.append(later); document.body.offsetHeight; menu.remove(); document.body.offsetHeight; later.remove(); document.body.offsetHeight; return 0; })()"""
    count = restyled(app, lambda: app.js(act), 0.2)
    check(count < whole * 0.3, f"adding and removing one menu restyled {count} elements of a document with {whole}")


def test_focus_and_picking_a_figure_leave_the_document_alone(app):
    open_maths(app)
    whole = nodes(app)
    count = restyled(app, lambda: app.js("(async () => { for (let i = 0; i < 3; i += 1) { FLOW.editor.view.dom.blur(); await new Promise((r) => setTimeout(r, 80)); FLOW.editor.commands.focus(null, { scrollIntoView: false }); await new Promise((r) => setTimeout(r, 80)); } return 0; })()"), 0.3)
    check(count < whole * 0.5, f"leaving and entering the page three times restyled {count} elements of {whole}")
    count = restyled(app, lambda: app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((node, offset) => { if (at === null && node.type.name === 'figureBlock') at = offset; }); FLOW.editor.commands.setNodeSelection(at); document.body.offsetHeight; FLOW.editor.commands.setTextSelection(3); document.body.offsetHeight; return 0; })()"), 0.3)
    check(count < whole * 0.5, f"picking a figure and going back to text restyled {count} elements of {whole}")
    app.js("closePanel(); 0")


def test_switching_views_and_modes_restyles_little(app):
    open_maths(app)
    whole = nodes(app)
    steps = [
        ("Print view", lambda: key(app, "p", CTRL | SHIFT), "!FLOW.on"),
        ("Edit", lambda: key(app, "p", CTRL | SHIFT), "FLOW.on"),
        ("Think", lambda: click(app, "#modeSwitch [data-mode=think]"), "modeNow() === 'think'"),
        ("Write", lambda: click(app, "#modeSwitch [data-mode=write]"), "modeNow() === 'write'"),
        ("Design", lambda: click(app, "#designBtn"), "S.settingsOpen"),
        ("closing Design", lambda: click(app, "#designBtn"), "!S.settingsOpen"),
    ]
    heavy = {}
    for name, run, done in steps:
        count = restyled(app, run, 1.4)
        check(app.js(f"Boolean({done})"), f"{name} should be on")
        if count > whole * 0.9:
            heavy[name] = count
    check(not heavy, f"a switch should not restyle the document of {whole} elements: {heavy}")


def test_the_page_keeps_its_place_through_think_and_print(app):
    open_maths(app)
    app.js("document.querySelector('#scroll').scrollTop = 4200; 0")
    time.sleep(0.6)
    before = app.js("[document.querySelector('#scroll').scrollTop, document.querySelector('#scroll').scrollHeight]")
    click(app, "#modeSwitch [data-mode=think]")
    app.wait("modeNow() === 'think' && !document.querySelector('#scroll').classList.contains('mode-leaving')", 5, "Think")
    hidden = app.js("(() => { const page = document.querySelector('.flow-doc p'); return [page.checkVisibility({ visibilityProperty: true, contentVisibilityAuto: true }), document.querySelector('#scroll').scrollTop, document.querySelector('#scroll').scrollHeight]; })()")
    check(hidden[0] is False, "the page should not show behind Think")
    check(hidden[1:] == before, f"the page should keep its place while Think is open: {before} -> {hidden[1:]}")
    click(app, "#modeSwitch [data-mode=write]")
    app.wait("modeNow() === 'write'", 5, "Write")
    time.sleep(1)
    check(app.js("[document.querySelector('#scroll').scrollTop, document.querySelector('#scroll').scrollHeight]") == before, "Write should come back where it was")
    app.js("flowShow(false); 0")
    time.sleep(0.8)
    check(app.js("getComputedStyle(FLOW.root).contentVisibility") == "hidden" and app.js("FLOW.root.offsetHeight") == 0, "the edit page should wait, taking no room, while Print view shows")
    check(not app.js("flowSeen()"), "the waiting page should not count as shown")
    app.js("flowShow(true); 0")
    time.sleep(0.8)
    after = app.js("document.querySelector('#scroll').scrollTop")
    check(abs(after - before[0]) < 30, f"Edit should come back to the same lines: {before[0]} -> {after}")


def test_the_press_shows_before_the_heavy_work(app):
    open_maths(app)
    app.js(
        """(() => { window.__order = []; const base = flowShow; flowShow = function (on) { __order.push(['work', document.querySelector('#dock .view-opt.on').dataset.view, window.__frames]); return base.apply(this, arguments); };
        const swap = modeSwap; modeSwap = function (mode) { __order.push(['work', document.querySelector('#modeSwitch .tk-mode.on').dataset.mode, window.__frames]); return swap.apply(this, arguments); };
        window.__frames = 0; const tick = () => { __frames += 1; requestAnimationFrame(tick); }; ['keydown', 'pointerdown'].forEach((name) => window.addEventListener(name, () => { __frames = 0; }, true)); requestAnimationFrame(tick); return 0; })()"""
    )
    key(app, "p", CTRL | SHIFT)
    app.wait("!FLOW.on", 5, "Print view")
    key(app, "p", CTRL | SHIFT)
    app.wait("FLOW.on", 5, "Edit")
    time.sleep(0.8)
    click(app, "#modeSwitch [data-mode=think]")
    app.wait("modeNow() === 'think'", 5, "Think")
    time.sleep(0.8)
    click(app, "#modeSwitch [data-mode=write]")
    app.wait("modeNow() === 'write'", 5, "Write")
    order = app.js("__order")
    check([item[1] for item in order] == ["preview", "write", "think", "write"], f"the pressed button should already be lit when the work starts: {order}")
    check(all(item[2] >= 1 for item in order), f"a frame should be painted between the press and the work: {order}")


def test_zooming_moves_the_page_without_restyling_it(app):
    open_maths(app)
    whole = nodes(app)
    before = app.js("S.zoom")
    count = restyled(app, lambda: app.js("setZoom(1.6); 0"), 0.9)
    app.js(f"setZoom({json.dumps(before)}); 0")
    time.sleep(0.8)
    check(count < whole * 0.9, f"one zoom step restyled {count} elements of a document with {whole}")


def test_an_open_table_follows_the_zoom(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((item) => item.id === 'table')); 0")
    app.wait("!!SHEET.root && SHEET.root.isConnected", 20, "the table editor")
    time.sleep(1)
    said = "[Number(getComputedStyle(SHEET.root).getPropertyValue('--doc-zoom')), flowZoom()]"
    first = app.js(said)
    app.js("setZoom(1.6); 0")
    time.sleep(0.8)
    second = app.js(said)
    app.js("closeSheet(); setZoom('fit'); 0")
    time.sleep(0.8)
    check(abs(first[0] - first[1]) < 0.001 and abs(second[0] - second[1]) < 0.001 and abs(second[1] - first[1]) > 0.01, f"the table tools should know the zoom when they open and after it changes: {first}, {second}")


def test_a_resting_page_draws_nothing(app):
    open_maths(app)
    app.js("FLOW.editor.commands.focus(null, { scrollIntoView: false }); 0")
    time.sleep(2.4)
    endless = app.js("document.getAnimations().filter((run) => run.playState === 'running' && run.effect.getComputedTiming().iterations === Infinity).map((run) => String(run.effect.target.className))")
    check(not endless, f"an endless animation keeps the screen drawing while nothing happens: {endless}")
    seen = app.js("(async () => { const el = document.querySelector('.flow-caret'); const out = new Set(); for (let i = 0; i < 24; i += 1) { out.add(getComputedStyle(el).opacity); await new Promise((r) => setTimeout(r, 60)); } return [...out].sort(); })()")
    check(seen == ["0", "1"], f"the caret should still blink, fully on and fully off: {seen}")


def test_print_view_measures_the_pages_once(app):
    open_maths(app)
    app.browser.send("Performance.enable")
    app.js("flowShow(false); 0")
    time.sleep(0.8)

    def layouts():
        return next(item["value"] for item in app.browser.send("Performance.getMetrics")["metrics"] if item["name"] == "LayoutCount")

    pages = app.js("S.pages.length")
    before = layouts()
    app.js("layout(); document.body.offsetHeight; 0")
    count = layouts() - before
    check(pages >= 12, f"the test needs many pages, got {pages}")
    check(count <= 6, f"drawing {pages} pages in Print view forced {count} layouts")
    app.js("flowShow(true); 0")


def test_moving_inside_a_paragraph_looks_up_nothing(app):
    open_maths(app)
    app.js("document.querySelector('#scroll').scrollTop = 0; 0")
    app.caret_to_paragraph("Early mechanised")
    time.sleep(0.6)
    box = app.js("(() => { const p = [...document.querySelectorAll('.flow-doc p')].find((n) => n.textContent.startsWith('Early mechanised')); const r = p.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    check(box[3] > 60, f"the paragraph should have some lines: {box}")
    move = lambda x, y: app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    move(box[0] + 40, box[1] + 30)
    time.sleep(0.5)
    app.js("window.__looks = 0; ['elementFromPoint', 'elementsFromPoint', 'caretPositionFromPoint', 'caretRangeFromPoint'].forEach((name) => { const base = document[name]; if (base) document[name] = function () { __looks += 1; return base.apply(document, arguments); }; }); 0")
    for step in range(20):
        move(box[0] + 40 + step * 9, box[1] + 28 + step % 3)
        time.sleep(0.02)
    time.sleep(0.2)
    looks = app.js("__looks")
    app.js("['elementFromPoint', 'elementsFromPoint', 'caretPositionFromPoint', 'caretRangeFromPoint'].forEach((name) => delete document[name]); 0")
    check(looks == 0, f"20 small moves inside one paragraph searched the page {looks} times")
    check(app.js("FLOW.handle.classList.contains('on') && FLOW.editor.state.doc.nodeAt(FLOW.handlePos).textContent.startsWith('Early mechanised')"), "the handle should still stand beside the paragraph under the pointer")


def test_the_block_under_the_pointer_is_found_right(app):
    open_maths(app)
    wrong = app.js(
        """(() => { const old = (x, y) => { const { view, state } = FLOW.editor; const rect = view.dom.getBoundingClientRect(); const spot = view.posAtCoords({ left: Math.max(rect.left + 4, Math.min(x, rect.right - 4)), top: y }); if (!spot) return null; const $pos = state.doc.resolve(spot.inside >= 0 ? spot.inside : spot.pos); return $pos.depth ? $pos.before(1) : spot.inside >= 0 ? spot.inside : null; };
        const out = []; const scroll = document.querySelector('#scroll'); let points = 0;
        for (const top of [0, 700, 1500, 2600, 3900, 6000]) { scroll.scrollTop = top; const box = FLOW.sheet.getBoundingClientRect(); for (let y = 130; y < innerHeight - 60; y += 19) for (const x of [box.left + 12, box.left + box.width * 0.3, box.left + box.width / 2, box.right - 12]) { const target = document.elementFromPoint(x, y); if (!target || !FLOW.sheet.contains(target)) continue; points += 1; const a = old(x, y); const b = flowBlockUnder({ target, clientX: x, clientY: y }); if (a !== b) out.push([Math.round(x), y, a, b]); } }
        return { points, out: out.slice(0, 6) }; })()"""
    )
    check(wrong["points"] > 150, f"the page should offer many points: {wrong['points']}")
    check(not wrong["out"], f"the block under the pointer differs from what the page says: {wrong['out']}")


def test_selection_colours_come_from_above(app):
    open_maths(app)
    seen = app.js("['.flow-doc p', '.flow-doc .katex', '#statusPill span', 'body'].map((name) => getComputedStyle(document.querySelector(name), '::selection').backgroundColor)")
    check(seen[0] == seen[1] == "rgba(255, 255, 255, 0.004)", f"text on the page should hide the browser's own selection: {seen}")
    check(seen[2] == seen[3] and seen[2] not in ("rgba(0, 0, 0, 0)", seen[0]), f"the rest of the app should use the accent colour: {seen}")
    wide = app.js(
        """(() => { const out = []; const walk = (rules) => [...rules].forEach((rule) => { if (rule.selectorText && /(^|[ ,>*])::selection/.test(rule.selectorText)) out.push(rule.selectorText); if (rule.cssRules && !rule.selectorText) walk(rule.cssRules); });
        [...document.styleSheets].forEach((sheet) => { try { walk(sheet.cssRules); } catch (error) { return; } }); return out; })()"""
    )
    check(not wide, f"a ::selection rule for every element makes each restyle a third slower: {wide}")


def test_few_rules_are_tried_on_every_element(app):
    open_maths(app)
    wide = app.js(
        """(() => { const cut = (text, marks) => { const out = []; let depth = 0; let from = 0; for (let at = 0; at < text.length; at += 1) { const char = text[at]; if (char === '(' || char === '[') depth += 1; else if (char === ')' || char === ']') depth -= 1; else if (!depth && marks.includes(char)) { out.push(text.slice(from, at).trim()); from = at + 1; } } out.push(text.slice(from).trim()); return out.filter(Boolean); };
        const out = []; const walk = (rules) => [...rules].forEach((rule) => { if (rule.selectorText) cut(rule.selectorText, ',').forEach((part) => { const last = cut(part, ' >+~').pop(); const group = last.match(/^:(?:is|where)\\((.*?)\\)(?=[:.[#]|$)/); let bare = ''; let depth = 0; for (const char of last) { if (char === '(') depth += 1; if (!depth) bare += char; if (char === ')') depth -= 1; } if (group && !/[#.[]/.test(bare) && cut(group[1], ',').length > 1) out.push(part); }); if (rule.cssRules && !rule.selectorText) walk(rule.cssRules); });
        [...document.styleSheets].forEach((sheet) => { try { walk(sheet.cssRules); } catch (error) { return; } }); return out; })()"""
    )
    check(len(wide) <= 84, f"{len(wide)} selectors end in a group like :is(.a, .b), so the browser tries them on every letter box of an equation. Write such groups out as a list: {wide[-12:]}")


def test_a_quiet_page_stays_out_of_reach_while_it_opens(app):
    open_maths(app)
    box = app.js("(() => { const p = [...document.querySelectorAll('.flow-doc p')].find((n) => { const r = n.getBoundingClientRect(); return r.top > 160 && r.bottom < innerHeight - 80; }); const r = p.getBoundingClientRect(); return [r.left + 60, r.top + r.height / 2]; })()")
    app.js("FLOW.editor.commands.setTextSelection(3); flowHush(true); 0")
    app.browser.click(*box)
    time.sleep(0.3)
    check(app.js("FLOW.editor.state.selection.from") == 3 and not app.js("FLOW.editor.view.hasFocus()"), "a press should not reach a page that is still opening")
    app.js("flowHush(false); 0")
    app.browser.click(*box)
    time.sleep(0.3)
    check(app.js("FLOW.editor.state.selection.from") != 3 and app.js("FLOW.editor.view.hasFocus()"), "a press should work again as soon as the page is ready")


TESTS = [
    test_a_mark_on_the_root_never_restyles_the_document,
    test_menus_coming_and_going_leave_the_document_alone,
    test_focus_and_picking_a_figure_leave_the_document_alone,
    test_switching_views_and_modes_restyles_little,
    test_the_page_keeps_its_place_through_think_and_print,
    test_zooming_moves_the_page_without_restyling_it,
    test_a_resting_page_draws_nothing,
    test_print_view_measures_the_pages_once,
    test_moving_inside_a_paragraph_looks_up_nothing,
    test_the_block_under_the_pointer_is_found_right,
    test_selection_colours_come_from_above,
    test_few_rules_are_tried_on_every_element,
    test_a_quiet_page_stays_out_of_reach_while_it_opens,
    test_the_press_shows_before_the_heavy_work,
    test_an_open_table_follows_the_zoom,
]


def main():
    only = sys.argv[1:]
    app = App()
    failed = 0
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
