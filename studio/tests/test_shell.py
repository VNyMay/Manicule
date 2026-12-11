import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, right_click


def move_to(app, selector):
    x, y = app.js(f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    return x, y


def park(app):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 720, "y": 480})
    time.sleep(0.5)


def test_menu_keys_never_outlive_their_menu(app):
    app.fresh()
    stale = app.js("""(() => {
      const picks = [];
      const drop = dropdown({ choices: ['Alpha', 'Beta', 'Gamma'], value: 'Alpha', onPick: (value) => picks.push(value) });
      document.body.append(drop);
      for (let i = 0; i < 3; i += 1) {
        drop.click();
        openMenu.node.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
        closeMenu();
      }
      drop.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
      const open = Boolean(openMenu && openMenu.button === drop);
      closeMenu();
      drop.remove();
      return { picks, open };
    })()""")
    assert stale["picks"] == [] and stale["open"], f"Enter on a closed dropdown should open it, not pick an old row: {stale}"
    typed = app.js("""(() => {
      const picks = [];
      const box = numberBox({ value: '11', choices: [{ value: '9', label: '9' }, { value: '24', label: '24' }], onPick: (value) => picks.push(value) });
      document.body.append(box);
      box.querySelector('.numbox-arrow').click();
      openMenu.node.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
      closeMenu();
      box.input.value = '15';
      box.input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
      box.remove();
      return picks;
    })()""")
    assert typed == ["15"], f"a typed size must win over a row highlighted in an earlier opening: {typed}"
    roles = app.js("""(() => {
      const drop = dropdown({ choices: ['One', 'Two'], value: 'Two', onPick: () => {} });
      document.body.append(drop);
      drop.click();
      const node = openMenu.node;
      const out = [node.getAttribute('role'), ...[...node.querySelectorAll('.menu-list button')].map((b) => `${b.getAttribute('role')}:${b.getAttribute('aria-checked')}`), drop.getAttribute('aria-expanded')];
      closeMenu();
      drop.remove();
      return out;
    })()""")
    assert roles == ["menu", "menuitemradio:false", "menuitemradio:true", "true"], f"menus should carry menu roles: {roles}"
    wraps = app.js("""(() => {
      const drop = dropdown({ choices: ['One', 'Two', 'Three'], value: 'One', onPick: () => {} });
      document.body.append(drop);
      drop.click();
      const node = openMenu.node;
      node.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowUp', bubbles: true }));
      const up = node.querySelector('.menu-list button.active').textContent.trim();
      node.dispatchEvent(new KeyboardEvent('keydown', { key: 'Home', bubbles: true }));
      const home = node.querySelector('.menu-list button.active').textContent.trim();
      closeMenu();
      drop.remove();
      return [up, home];
    })()""")
    assert wraps == ["Three", "One"], f"menu arrows should wrap and Home should jump to the top: {wraps}"


def test_tooltips_stay_on_screen_and_glide(app):
    app.fresh()
    time.sleep(0.8)
    height = app.js("innerHeight")
    width = app.js("innerWidth")
    for selector in ("#zoomIn", "#zoomOut", "#dock .view-opt[data-view=preview]", "#statusPill > button"):
        park(app)
        move_to(app, selector)
        time.sleep(0.8)
        box = app.js("(() => { const t = document.getElementById('tip'); if (t.hidden) return null; const r = t.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()")
        assert box, f"hovering {selector} should show its tooltip"
        assert box[0] >= 0 and box[1] >= 0 and box[2] <= width and box[3] <= height, f"the tooltip for {selector} must stay on screen: {box} in {width}x{height}"
    park(app)
    move_to(app, "#searchBtn")
    time.sleep(0.8)
    move_to(app, "#outlineBtn")
    time.sleep(0.12)
    glide = app.js("(() => { const t = document.getElementById('tip'); return { shown: !t.hidden && !t.classList.contains('leaving'), glide: t.classList.contains('glide'), text: t.textContent }; })()")
    assert glide["shown"] and glide["glide"] and "Document tabs" in glide["text"], f"a neighbour's tooltip should glide in at once: {glide}"
    park(app)
    move_to(app, "#searchBtn")
    time.sleep(0.2)
    keys = app.js("[...document.getElementById('tip').children].map((c) => c.tagName + ':' + c.textContent)")
    assert keys == ["SPAN:Search actions", "KBD:Ctrl+Shift+K"], f"shortcuts in tooltips should be set apart from the words: {keys}"
    ink = app.js("getComputedStyle(document.getElementById('tip')).backgroundColor === getComputedStyle(document.body).color")
    assert ink, "the tooltip should use the theme ink"


def test_status_pill_is_buttons_in_the_ui_face(app):
    app.fresh()
    time.sleep(0.6)
    parts = app.js("[...document.getElementById('statusPill').children].map((el) => el.tagName)")
    assert parts and all(tag == "BUTTON" for tag in parts), f"every status pill segment should be a real button: {parts}"
    faces = app.js("(() => { const hand = getComputedStyle(document.documentElement).getPropertyValue('--f-hand').split(',')[0].replace(/['\\\"]/g, '').trim(); const face = getComputedStyle(document.querySelector('#statusPill .state')).fontFamily; return { hand, face, nums: getComputedStyle(document.querySelector('#statusPill .state')).fontVariantNumeric }; })()")
    assert faces["hand"] not in faces["face"] and "tabular-nums" in faces["nums"], f"the save time should use the UI face with tabular numbers: {faces}"
    app.js("updatePill('bad'); 0")
    time.sleep(0.3)
    title = app.js("document.querySelector('#statusPill > button').dataset.tip || document.querySelector('#statusPill > button').title")
    app.js("document.querySelector('#statusPill > button').focus()")
    enter = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13}
    app.browser.send("Input.dispatchKeyEvent", dict(enter, type="keyDown", text="\r"))
    app.browser.send("Input.dispatchKeyEvent", dict(enter, type="keyUp"))
    time.sleep(0.8)
    opened = app.js("typeof CHECK !== 'undefined' && CHECK.open")
    assert opened and "fix" in title.lower(), f"Fix needed should open Check from the keyboard: open={opened} title={title!r}"
    app.js("checkClose(); updatePill(); 0")


def test_context_menu_picks_the_word_and_dims_what_it_cannot_do(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    spot = app.js("(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'paragraph' && n.textContent.startsWith('Newcomen')) at = p + 3; }); ed.commands.setTextSelection(at); const c = ed.view.coordsAtPos(at); return [c.left + 1, (c.top + c.bottom) / 2]; })()")
    right_click(app, *spot)
    picked = app.js("FLOW.editor.state.doc.textBetween(FLOW.editor.state.selection.from, FLOW.editor.state.selection.to)")
    rows = app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-list button')].map((b) => [b.querySelector('.menu-label').textContent, b.disabled, (b.querySelector('.menu-hint') || {}).textContent || ''])")
    assert picked == "Newcomen's", f"right-click on a word should select that word: {picked!r}"
    assert rows[:3] == [["Cut", False, "Ctrl+X"], ["Copy", False, "Ctrl+C"], ["Paste", False, "Ctrl+V"]], f"edit rows with shortcut hints: {rows}"
    app.browser.key("Escape")
    time.sleep(0.4)
    end = app.js("(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'paragraph' && n.textContent.startsWith('Newcomen')) at = p + n.nodeSize - 1; }); const c = ed.view.coordsAtPos(at); return [c.right + 60, (c.top + c.bottom) / 2]; })()")
    right_click(app, *end)
    rows = app.js("[...document.querySelectorAll('.menu.ctx-menu:not(.leaving) .menu-list button')].map((b) => [b.querySelector('.menu-label').textContent, b.disabled])")
    assert rows[:3] == [["Cut", True], ["Copy", True], ["Paste", False]], f"with nothing to act on, Cut and Copy should be dimmed, not missing: {rows}"
    app.browser.key("ArrowDown")
    active = app.js("(document.querySelector('.menu.ctx-menu:not(.leaving) .menu-list button.active .menu-label') || {}).textContent")
    assert active == "Paste", f"arrow keys should skip dimmed rows: {active}"
    app.browser.key("Escape")
    time.sleep(0.3)


def test_toast_ticks_only_success_and_waits_under_the_pointer(app):
    app.fresh()
    plain = app.js("toast('Press Ctrl+V to paste'); getComputedStyle(document.getElementById('toast'), '::before').content")
    good = app.js("toast('Saved', 'ok'); getComputedStyle(document.getElementById('toast'), '::before').content")
    assert plain == "none" and good != "none", f"only a success toast should carry the tick: plain={plain} ok={good}"
    app.js("toast('Deleted', false, [{ label: 'Undo', run() {} }]); 0")
    act = app.js("document.querySelector('#toast .toast-act').className")
    assert "pill" in act and "ghost" in act and "small" in act, f"toast actions should use the shared ghost pill: {act}"
    app.js("toast('Still here'); 0")
    time.sleep(0.6)
    move_to(app, "#toast")
    time.sleep(3.4)
    held = app.js("!document.getElementById('toast').hidden && !document.getElementById('toast').classList.contains('leaving')")
    park(app)
    time.sleep(2.4)
    gone = app.js("document.getElementById('toast').hidden")
    assert held and gone, f"hovering a toast should hold it and leaving should let it go: held={held} gone={gone}"


def test_command_search_wraps_remembers_and_keeps_line_icons(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.cmdRecent'); cmdOpen(); 0")
    time.sleep(0.5)
    app.browser.key("ArrowUp")
    time.sleep(0.2)
    last = app.js("[document.querySelector('.cmd-row.on').dataset.i, document.querySelectorAll('.cmd-row').length - 1]")
    assert int(last[0]) == last[1], f"ArrowUp on the first row should wrap to the last: {last}"
    look = app.js("(() => { const back = getComputedStyle(document.querySelector('.cmd-back')); const icon = getComputedStyle(document.querySelector('.cmd-icon')); const input = getComputedStyle(document.querySelector('.cmd-input')); return { blur: back.backdropFilter, fill: icon.backgroundColor, font: input.fontFamily, ui: getComputedStyle(document.body).fontFamily }; })()")
    assert look["blur"] in ("none", ""), f"the scrim should be a plain dim colour: {look}"
    assert look["fill"] in ("rgba(0, 0, 0, 0)", "transparent"), f"row icons should be bare line icons: {look}"
    assert look["font"].split(",")[0] == look["ui"].split(",")[0], f"the search input should use the UI face: {look}"
    rows = app.js("[...document.querySelectorAll('.cmd-row')].map((r) => [r.querySelector('.cmd-label').textContent, r.querySelector('.cmd-icon').innerHTML])")
    assert not any("M11.017" in html for _, html in rows), "no command should use the sparkle icon"
    keys = next((html for label, html in rows if label == "Keyboard shortcuts"), "")
    assert "M7 16h10" in keys, f"Keyboard shortcuts should show a keyboard: {keys[:120]}"
    app.js("cmdClose(); 0")
    time.sleep(0.3)
    app.js("cmdOpen(); 0")
    time.sleep(0.3)
    app.browser.type("zoom 100")
    time.sleep(0.3)
    app.browser.key("Enter")
    time.sleep(0.8)
    app.js("cmdOpen(); 0")
    time.sleep(0.4)
    first = app.js("document.querySelector('.cmd-row .cmd-label').textContent")
    app.js("cmdClose(); 0")
    assert first == "Zoom 100%", f"an empty search should start with what was run last: {first}"


def test_shell_copy_and_leftovers(app):
    app.fresh()
    app.js("document.querySelector('#designBtn').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); 0")
    time.sleep(0.5)
    menu = app.js("[FLOW.pop.getAttribute('role'), FLOW.pop.querySelectorAll('.frow-hint').length, [...FLOW.pop.querySelectorAll('.frow')].map((r) => r.getAttribute('role'))]")
    app.js("flowPopClose(); 0")
    assert menu[0] == "menu" and menu[1] == 0 and set(menu[2]) == {"menuitem"}, f"the Design menu should be a plain labelled menu: {menu}"
    app.js("flowShow(false); 0")
    time.sleep(1.2)
    words = app.js("document.body.innerText")
    app.js("flowShow(true); 0")
    assert "Double-click to edit" not in words, "Preview should not show guidance text"
    gone = app.js("['issues', 'issueList', 'settingsBtn', 'writeBtn', 'zoomVeil'].filter((id) => document.getElementById(id))")
    assert not gone, f"dead shell nodes should be gone: {gone}"
    blur = app.js("[...document.querySelectorAll('#bar, #statusPill, #dock, #toast, #tip')].map((el) => getComputedStyle(el).backdropFilter).filter((value) => value && value !== 'none')")
    assert not blur, f"no backdrop blur on the shell: {blur}"
    order = app.js("document.getElementById('homeBtn').nextElementSibling.id")
    assert order == "filesBtn", f"Files should sit beside Home: {order}"
    app.js("setHeader('title', 'Steam Power and the Growth of British Industrial Cities in the North of England'); syncTitle(); 0")
    time.sleep(1.0)
    tight = app.js("document.getElementById('bar').classList.contains('tk-tight')")
    assert not tight, "a long title should shorten before the mode labels collapse"


def test_focus_mode_moves_instead_of_jumping(app):
    app.fresh()
    time.sleep(0.6)
    frames = app.js("""new Promise((done) => {
      const scroll = document.getElementById('scroll');
      const seen = [];
      flowFocusMode(true);
      const began = performance.now();
      const step = () => {
        seen.push(Math.round(parseFloat(getComputedStyle(scroll).paddingTop)));
        if (performance.now() - began < 700) requestAnimationFrame(step);
        else done(seen);
      };
      requestAnimationFrame(step);
    })""")
    distinct = sorted(set(frames))
    assert len(distinct) > 4, f"entering focus mode should move the page over several frames: {distinct}"
    app.js("flowFocusMode(false); 0")
    time.sleep(0.8)
    back = app.js("[document.documentElement.classList.contains('focus-mode'), getComputedStyle(document.getElementById('scroll')).boxShadow]")
    assert not back[0] and back[1] in ("none", ""), f"leaving focus mode should leave nothing behind: {back}"


TESTS = [
    test_menu_keys_never_outlive_their_menu,
    test_tooltips_stay_on_screen_and_glide,
    test_status_pill_is_buttons_in_the_ui_face,
    test_context_menu_picks_the_word_and_dims_what_it_cannot_do,
    test_toast_ticks_only_success_and_waits_under_the_pointer,
    test_command_search_wraps_remembers_and_keeps_line_icons,
    test_shell_copy_and_leftovers,
    test_focus_mode_moves_instead_of_jumping,
]


def main():
    words = sys.argv[1:]
    app = App()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            name = test.__name__[5:]
            if words and not any(word in name for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {name}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {name}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
