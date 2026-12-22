import re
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
    assert glide["shown"] and glide["glide"] and "Outline" in glide["text"], f"a neighbour's tooltip should glide in at once: {glide}"
    park(app)
    move_to(app, "#searchBtn")
    time.sleep(0.2)
    keys = app.js("[...document.getElementById('tip').children].map((c) => c.tagName + ':' + c.textContent)")
    assert keys == ["SPAN:Search", "KBD:Ctrl+Shift+K"], f"shortcuts in tooltips should be set apart from the words: {keys}"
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
    picked = app.js("flowPrintSourceBetween(FLOW.editor.state.doc, FLOW.editor.state.selection.from, FLOW.editor.state.selection.to)")
    rows = app.js("[...document.querySelectorAll('.menu.ctx-menu .list-row')].map((b) => [b.querySelector('.menu-label').textContent, b.disabled, (b.querySelector('.menu-hint') || {}).textContent || ''])")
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


def test_a_message_that_holds_a_file_stays_until_it_is_used(app):
    app.fresh()
    app.settled(60)
    up = "(() => { const t = document.querySelector('#toast'); return !t.hidden && !t.classList.contains('leaving'); })()"
    app.js("window.__saved = 0; toast('Essay.docx', 'ok', [{ label: 'Save', run: () => { __saved += 1; } }], 60000); 0")
    time.sleep(0.6)
    app.js("(() => { const t = document.querySelector('#toast'); ['pointerenter', 'pointerleave'].forEach((kind) => t.dispatchEvent(new PointerEvent(kind))); return 1; })()")
    time.sleep(8)
    assert app.js(up), "the message should still be there after 8 seconds and a passing pointer"
    app.js("document.querySelector('#toast .toast-act').click(); 0")
    time.sleep(0.6)
    assert app.js("__saved") == 1 and not app.js(up), "Save should run once and close the message"
    app.js("toast('Copied'); 0")
    time.sleep(4.2)
    assert not app.js(up), "an ordinary message should still leave on its own"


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
    soft = re.search(r"blur\(([\d.]+)px\)", look["blur"] or "")
    assert look["blur"] in ("none", "") or (soft and float(soft.group(1)) <= 8), f"the scrim should dim with at most a soft, even blur: {look}"
    assert look["fill"] in ("rgba(0, 0, 0, 0)", "transparent"), f"row icons should be bare line icons: {look}"
    assert look["font"].split(",")[0] == look["ui"].split(",")[0], f"the search input should use the UI face: {look}"
    app.browser.type("keyboard")
    time.sleep(0.3)
    rows = app.js("[...document.querySelectorAll('.cmd-row')].map((r) => [r.querySelector('.cmd-label').textContent, r.querySelector('.cmd-icon').innerHTML])")
    assert not any("M11.017" in html for _, html in rows), "no command should use the sparkle icon"
    keys = [html for label, html in rows if label == "Keyboard shortcuts"]
    assert any("M7 16h10" in html for html in keys), f"Keyboard shortcuts should show a keyboard: {keys}"
    picked = app.js("[CMD.shown[CMD.index].label, CMD.shown[CMD.index].group]")
    assert picked == ["Keyboard shortcuts", "Help"], f"the shortcut list should win over the block with the same name: {picked}"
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
    first = app.js("CMD.groups.map((group) => [group.title, group.items[0].label])")
    app.js("cmdClose(); 0")
    assert first[-1] == ["Actions", "Zoom: 100%"] and all(group[0] in ("Recent documents", "Actions") for group in first), f"an empty search should show recent documents, then what was run last: {first}"


def test_search_groups_come_in_one_order_and_stay_short(app):
    app.fresh()
    app.js("cmdOpen(); 0")
    app.wait("!!CMD.known || CMD.docs.length > 0", 8, "the documents")
    most = {"Documents": 4, "In this document": 4, "Actions": 6, "Help": 3}
    for word in ("steam", "cite", "page", "the", "st"):
        app.js(f"CMD.input.value = {json.dumps(word)}; CMD.input.dispatchEvent(new Event('input')); 0")
        time.sleep(0.25)
        groups = app.js("CMD.groups.map((group) => [group.title, group.items.length])")
        order = [name for name, _ in groups]
        assert order and order == [name for name in most if name in order], f"the groups for {word} should keep one order: {groups}"
        assert all(count <= most[name] for name, count in groups), f"the groups for {word} should stay short: {groups}"
    drawn = app.js("(() => { const row = document.querySelector('.cmd-row.on'); return { bold: document.querySelectorAll('.cmd-label b').length, ink: getComputedStyle(row).color, title: getComputedStyle(document.querySelector('.cmd-title')).fontSize }; })()")
    app.js("cmdClose(); 0")
    assert drawn["bold"] > 0 and drawn["ink"] == "rgb(255, 255, 255)" and drawn["title"] == "12px", f"matched letters are bold, the picked row is white on the accent: {drawn}"


def test_search_families_open_and_go_back(app):
    app.fresh()
    app.js("cmdOpen(); 0")
    time.sleep(0.4)
    app.browser.type("citation style")
    time.sleep(0.3)
    label = app.js("CMD.shown[CMD.index].label")
    assert label == "Citation style", f"one row should stand for every citation style: {label}"
    app.browser.key("Enter")
    time.sleep(0.4)
    inside = app.js("[CMD.open, CMD.shown.map((item) => item.name), CMD.input.value]")
    assert inside[0] and "MLA" in inside[1] and len(inside[1]) >= 4 and inside[2] == "", f"Enter should open the values in place: {inside}"
    app.browser.key("Backspace")
    time.sleep(0.4)
    back = app.js("[CMD.open, !!CMD.family]")
    assert back == [True, False], f"Backspace should go back to every result: {back}"
    app.js("CMD.input.value = 'APA'; CMD.input.dispatchEvent(new Event('input')); 0")
    time.sleep(0.3)
    direct = app.js("CMD.shown[CMD.index].label")
    app.js("cmdClose(); 0")
    assert direct.startswith("Citation style: APA"), f"typing a value should find it directly: {direct}"


def test_search_jumps_to_words_in_the_document(app):
    app.fresh()
    app.js("cmdOpen(); 0")
    time.sleep(0.4)
    app.browser.type("Newcomen")
    time.sleep(0.4)
    group = app.js("CMD.groups.find((item) => item.items.includes(CMD.shown[CMD.index])).title")
    assert group == "In this document", f"a word only the document has should be picked there: {group}"
    app.browser.key("Enter")
    app.wait("!CMD.open && !FLOW.editor.state.selection.empty", 6, "the word to be selected on the page")
    app.wait("(() => { const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); return at.top > 60 && at.top < innerHeight - 40; })()", 6, "the page to scroll to the word")
    seen = app.js("(() => { const { from, to } = FLOW.editor.state.selection; const at = FLOW.editor.view.coordsAtPos(from); return [FLOW.editor.state.doc.textBetween(from, to), at.top > 60 && at.top < innerHeight - 40]; })()")
    assert seen[0].lower() == "newcomen" and seen[1], f"Enter should go to the word and show it: {seen}"


def test_shell_copy_and_leftovers(app):
    app.fresh()
    app.js("floatbarMore(document.querySelector('#fbar .fbtn.more')); 0")
    time.sleep(0.5)
    menu = app.js("[FLOW.pop.getAttribute('role'), [...FLOW.pop.querySelectorAll('.frow')].map((r) => r.getAttribute('role'))]")
    app.js("flowPopClose(); 0")
    assert menu[0] == "menu" and set(menu[1]) == {"menuitem"}, f"the More menu should be a plain labelled menu: {menu}"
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


def test_title_rename_keys_commit_or_cancel_and_return_to_the_page(app):
    app.fresh()
    time.sleep(0.4)
    before = app.js("headerValue('title')")
    app.js("(() => { const t = document.getElementById('title'); t.focus(); t.select(); })()")
    app.browser.type("Changed my mind")
    app.browser.key("Escape")
    time.sleep(0.5)
    cancelled = app.js("[headerValue('title'), document.getElementById('title').value, document.activeElement && document.activeElement.classList.contains('ProseMirror')]")
    assert cancelled == [before, before, True], f"Escape in the title should drop the typed name and go back to the page: {cancelled} (was {before!r})"
    app.js("(() => { const t = document.getElementById('title'); t.focus(); t.select(); })()")
    app.browser.type("A New Title")
    app.browser.key("Enter")
    time.sleep(0.5)
    kept = app.js("[headerValue('title'), document.activeElement && document.activeElement.classList.contains('ProseMirror')]")
    assert kept == ["A New Title", True], f"Enter in the title should keep the name and go back to the page: {kept}"


def test_app_colours_follow_a_theme_picked_elsewhere(app):
    app.fresh()
    time.sleep(0.4)
    start = app.js("[UI.theme, UI.size]")
    try:
        app.js("const pick = (family, name) => cmdItems().find((item) => item.label === family).values.find((value) => value.name === name).run(); pick('Theme', 'Midnight'); pick('Interface size', 'Large'); 0")
        time.sleep(0.8)
        app.js("openColours(); 0")
        time.sleep(0.6)
        marked = app.js("[[...document.querySelectorAll('#panel .theme.on')].map((b) => b.textContent.trim()), [...document.querySelectorAll('#panel .set-page:not([hidden]) .set-row:not(.more-body *) .segments button.on')].map((b) => b.textContent.trim())]")
        assert marked == [["Midnight"], ["L"]], f"App settings should mark the theme and size in use: {marked}"
    finally:
        app.js(f"closeSettings(); UI.theme = {json.dumps(start[0])}; UI.size = {start[1]}; applyAppearance(); 0")


def test_closing_a_layer_hands_the_caret_back(app):
    app.fresh()
    where = "(() => { const a = document.activeElement; return a ? (a.classList.contains('ProseMirror') ? 'page' : a.id || a.className || a.tagName) : null; })()"
    openers = {
        "search": lambda: app.browser.key("k", 2 | 8),
        "help": lambda: app.browser.key("F1"),
        "source": lambda: app.js("openSourcesPanel(); document.querySelector('#panel .srcs-add').focus(); 0"),
        "outline": lambda: app.js("localStorage.setItem('studio.outline', '0'); toggleOutline(); document.querySelector('#outline .ol').focus(); 0"),
    }
    lost = {}
    for name, opener in openers.items():
        at = app.caret_to_paragraph("Newcomen")
        time.sleep(0.4)
        opener()
        time.sleep(0.8)
        inside = app.js(where)
        app.browser.key("Escape")
        time.sleep(0.8)
        after = app.js(where)
        caret = app.js("FLOW.editor.state.selection.from")
        if inside == "page" or after != "page" or caret != at:
            lost[name] = [inside, after, caret, at]
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline(); 0")
    assert not lost, f"closing a layer with Escape should put the caret back where it was: {lost}"


def test_help_and_search_draw_one_action_with_one_icon(app):
    app.fresh()
    app.js("helpOpen(); 0")
    time.sleep(0.6)
    helps = app.js("Object.fromEntries([...document.querySelectorAll('#helpSheet .help-act')].map((b) => [b.textContent.trim(), b.querySelector('svg').innerHTML]))")
    app.js("helpClose(); 0")
    time.sleep(0.5)
    app.js("cmdOpen(); 0")
    time.sleep(0.5)
    cmds = app.js("Object.fromEntries([...document.querySelectorAll('.cmd-row')].map((r) => [r.querySelector('.cmd-label').textContent, r.querySelector('.cmd-icon svg').innerHTML]))")
    app.js("cmdClose(); 0")
    pairs = {"Keyboard shortcuts": "Keyboard shortcuts", "What's new": "What's new", "Learn Manicule": "Learn Manicule"}
    odd = [help for help, cmd in pairs.items() if help in helps and cmd in cmds and helps[help] != cmds[cmd]]
    assert not odd, f"an action offered in Help and in Search actions should use the same icon: {odd}"


def test_help_search_walks_its_answers_with_arrow_keys(app):
    app.fresh()
    app.browser.key("F1")
    time.sleep(0.6)
    app.browser.type("cite")
    time.sleep(0.5)
    where = "(() => { const a = document.activeElement; return a.tagName === 'SUMMARY' ? a.textContent : a.classList.contains('help-search') ? 'search' : a.className || a.tagName; })()"
    first = app.js("document.querySelector('#helpSheet .help-q summary').textContent")
    second = app.js("document.querySelectorAll('#helpSheet .help-q summary')[1].textContent")
    app.browser.key("ArrowDown")
    time.sleep(0.2)
    down = app.js(where)
    app.browser.key("ArrowDown")
    time.sleep(0.2)
    again = app.js(where)
    app.browser.key("ArrowUp")
    app.browser.key("ArrowUp")
    time.sleep(0.2)
    back = app.js(where)
    app.browser.key("Enter")
    time.sleep(0.4)
    opened = app.js("[document.activeElement.textContent, document.querySelector('#helpSheet .help-q').open]")
    app.browser.key("Escape")
    time.sleep(0.5)
    assert [down, again, back] == [first, second, "search"], f"arrows should move between the search box and the answers: {[down, again, back]}"
    assert opened == [first, True], f"Enter in the search box should open the top answer: {opened}"


def test_document_tabs_and_outline_work_from_the_keyboard(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '0'); toggleOutline(); 0")
    time.sleep(0.6)
    app.js("tabsAdd(); 0")
    time.sleep(0.8)
    app.browser.key("Escape")
    time.sleep(0.8)
    made = app.js("[tabsActive().index, [...document.querySelectorAll('#outline .tab-row')].map((r) => r.tabIndex)]")
    app.js("document.querySelector('#outline .tab-row[data-i=\"0\"]').focus(); 0")
    app.browser.key("Enter")
    time.sleep(1.0)
    picked = app.js("tabsActive().index")
    app.wait("!document.querySelector('#outline .leaving') && typeof FLOW !== 'undefined' && !S.dirty", 10, "the outline to settle")
    time.sleep(1.2)
    app.js("document.querySelector('#outline .tab-row[data-i=\"0\"]').focus(); 0")
    walk = []
    for key in ("ArrowDown", "ArrowDown", "ArrowUp", "End", "Home"):
        app.browser.key(key)
        time.sleep(0.15)
        walk.append(app.js("(() => { const a = document.activeElement; return a.classList.contains('tab-row') ? 'tab' + a.dataset.i : a.classList.contains('ol') ? 'ol' : a.className || a.tagName; })()"))
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline(); 0")
    assert made[0] == 1 and made[1] == [0, 0], f"every document tab should be reachable with Tab: {made}"
    assert picked == 0, f"Enter on a document tab should open it: {picked}"
    assert walk == ["ol", "ol", "ol", "tab1", "tab0"], f"arrow keys should walk the tabs and headings: {walk}"


HEADER_CLASH = """(() => {
  const bar = document.getElementById('bar');
  const shown = [...bar.children].flatMap((el) => (el.classList.contains('right') ? [...el.children] : [el])).filter((el) => el.getClientRects().length && el.getBoundingClientRect().width > 0);
  const boxes = shown.map((el) => [el.id || el.className, el.getBoundingClientRect()]);
  const edge = bar.getBoundingClientRect();
  const bad = [];
  boxes.forEach(([name, rect], i) => {
    if (rect.left < edge.left - 0.5 || rect.right > edge.right + 0.5) bad.push(`${name} outside`);
    boxes.slice(i + 1).forEach(([other, next]) => {
      if (rect.left < next.right - 0.5 && next.left < rect.right - 0.5) bad.push(`${name} over ${other}`);
    });
  });
  const clipped = [...bar.querySelectorAll('.right button')].filter((el) => el.getClientRects().length && el.scrollWidth > el.clientWidth + 1).map((el) => el.id);
  const zoom = Number((bar.style.zoom.match(/\\*\\s*([\\d.]+)/) || [0, 1])[1]);
  if (zoom < 0.9) bad.push(`zoom ${zoom}`);
  return bad.concat(clipped.map((id) => `${id} clipped`));
})()"""

HEADER_STATE = """(() => {
  const bar = document.getElementById('bar');
  const seen = (selector) => Boolean(document.querySelector(selector) && document.querySelector(selector).getClientRects().length);
  return { fit: [...bar.classList].filter((name) => name.startsWith('fit-')), zoom: bar.style.zoom, height: bar.style.height, files: seen('#filesBtn'), export: seen('#export span'), design: seen('#designBtn > span'), check: seen('#checkBtn > span:not(.check-alert)') };
})()"""


def header_at(app, size, width):
    app.js(f"UI.size = {size}; applyAppearance(); 0")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    app.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")
    app.js("thinkFitTitle(); 0")
    return app.js(HEADER_STATE)


def test_header_never_overlaps_at_any_width_or_size(app):
    app.fresh()
    app.js("document.head.append(Object.assign(document.createElement('style'), { textContent: '#bar, #bar * { transition: none !important; }' })); 0")
    clashes = []
    try:
        for title in ("", "Steam Power and the Growth of British Industrial Cities in the North of England"):
            if title:
                app.js(f"setHeader('title', {json.dumps(title)}); syncTitle(); 0")
            for size in (1, 1.12, 1.25, 1.4):
                app.js(f"UI.size = {size}; applyAppearance(); 0")
                for width in range(700, 2561, 10):
                    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 760, "deviceScaleFactor": 1, "mobile": False})
                    app.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")
                    app.js("thinkFitTitle(); 0")
                    bad = app.js(HEADER_CLASH)
                    if bad:
                        clashes.append((size, width, bad))
    finally:
        app.js("UI.size = 1.12; applyAppearance(); 0")
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    assert not clashes, f"header controls overlap or clip: {clashes[:6]} ({len(clashes)} in all)"


def test_header_hides_only_what_it_must_and_resets_on_home(app):
    app.fresh()
    app.js("document.head.append(Object.assign(document.createElement('style'), { textContent: '#bar, #bar * { transition: none !important; }' })); 0")
    try:
        roomy = header_at(app, 1.12, 960)
        assert roomy["files"] and roomy["export"] and not roomy["zoom"], f"at the default size and 960 px Files and the Export label fit and must stay: {roomy}"
        wide = header_at(app, 1.4, 1300)
        assert wide["design"] and wide["files"] and wide["export"] and not wide["zoom"], f"at XL and 1300 px the Design label, Files and Export label fit and must stay: {wide}"
        narrow = header_at(app, 1.4, 720)
        assert narrow["fit"] and narrow["zoom"], f"XL at 720 px should need the fallback for this test to mean anything: {narrow}"
        app.js("goHome(); 0")
        app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 10, "Home")
        time.sleep(0.8)
        home = app.js(HEADER_STATE)
        assert not home["fit"] and not home["zoom"] and not home["height"], f"Home must drop the narrow-editor fit at once, with no resize: {home}"
        app.js(f"openPath({json.dumps(str(app.essay))}); 0")
        app.wait("!document.documentElement.classList.contains('home') && !!S.name && typeof FLOW !== 'undefined' && !!FLOW.editor", 15, "the essay to reopen")
        time.sleep(1.5)
        back = app.js(HEADER_STATE)
        clash = app.js(HEADER_CLASH)
        assert back["fit"] and back["zoom"] and not clash, f"reopening at the same narrow width must fit the bar again on its own: {back} {clash}"
    finally:
        app.js("UI.size = 1.12; applyAppearance(); 0")
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})


OPEN_SETTLED = """(() => {
  const root = document.documentElement;
  const bar = document.getElementById('bar');
  if (root.classList.contains('home') || !S.name || ['bar-in', 'bar-hold', 'bar-out', 'mode-in'].some((name) => root.classList.contains(name))) return false;
  return !bar.getAnimations({ subtree: true }).some((run) => run.playState === 'running' && Number.isFinite(run.effect.getComputedTiming().endTime));
})()"""

REVEAL_WATCH = """(() => {
  window.__reveal = null;
  window.__held = false;
  new MutationObserver(() => {
    const root = document.documentElement;
    if (root.classList.contains('bar-hold')) __held = true;
    if (__reveal === null && root.classList.contains('bar-in')) __reveal = CLASH.filter((item) => item.includes('modeSwitch'));
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
})()""".replace("CLASH", HEADER_CLASH)


def test_header_fits_after_opening_straight_into_each_mode(app):
    app.fresh()
    path = app.js("S.path")
    seen = {}
    try:
        for index, mode in enumerate(("think", "proof", "write")):
            app.js("goHome(); 0")
            app.wait("document.documentElement.classList.contains('home') && !!document.querySelector('#homeHero:not([hidden]) .home-go')", 15, "Home")
            app.js(f"localStorage.setItem('studio.mode', JSON.stringify({{ [{json.dumps(path)}]: '{mode}' }})); 0")
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700 - 60 * index, "height": 1060, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(2.5)
            app.js(REVEAL_WATCH)
            x, y = move_to(app, "#homeHero .home-go")
            app.browser.click(x, y)
            app.wait(f"!document.documentElement.classList.contains('home') && !!S.name && modeNow() === '{mode}'", 30, f"the essay to open in {mode}")
            app.wait(OPEN_SETTLED, 20, f"the {mode} open to settle")
            time.sleep(0.6)
            seen[mode] = (app.js("__held"), app.js("__reveal"), app.js(HEADER_CLASH))
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1480, "height": 1060, "deviceScaleFactor": 1, "mobile": False})
        app.js(f"localStorage.setItem('studio.mode', JSON.stringify({{ [{json.dumps(path)}]: 'think' }})); 0")
        app.browser.go(app.url)
        app.wait("document.readyState === 'complete' && typeof modeNow === 'function' && !!S.name && modeNow() === 'think'", 30, "a fresh start straight into Think")
        app.wait(OPEN_SETTLED, 20, "the fresh start to settle")
        time.sleep(0.6)
        seen["fresh think"] = (True, [], app.js(HEADER_CLASH))
    finally:
        app.js("localStorage.removeItem('studio.mode'); 0")
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    assert all(held for held, _, _ in seen.values()), f"opening from the Home card should hold the bar while the card flies, or this test means nothing: {seen}"
    assert not any(reveal for _, reveal, _ in seen.values()), f"the mode switch must already fit when the held bar comes in: {seen}"
    assert not any(clash for _, _, clash in seen.values()), f"header controls overlap after opening straight into a mode: {seen}"


TESTS = [
    test_menu_keys_never_outlive_their_menu,
    test_tooltips_stay_on_screen_and_glide,
    test_status_pill_is_buttons_in_the_ui_face,
    test_context_menu_picks_the_word_and_dims_what_it_cannot_do,
    test_a_message_that_holds_a_file_stays_until_it_is_used,
    test_toast_ticks_only_success_and_waits_under_the_pointer,
    test_command_search_wraps_remembers_and_keeps_line_icons,
    test_search_groups_come_in_one_order_and_stay_short,
    test_search_families_open_and_go_back,
    test_search_jumps_to_words_in_the_document,
    test_shell_copy_and_leftovers,
    test_focus_mode_moves_instead_of_jumping,
    test_title_rename_keys_commit_or_cancel_and_return_to_the_page,
    test_app_colours_follow_a_theme_picked_elsewhere,
    test_closing_a_layer_hands_the_caret_back,
    test_help_and_search_draw_one_action_with_one_icon,
    test_help_search_walks_its_answers_with_arrow_keys,
    test_document_tabs_and_outline_work_from_the_keyboard,
    test_header_never_overlaps_at_any_width_or_size,
    test_header_hides_only_what_it_must_and_resets_on_home,
    test_header_fits_after_opening_straight_into_each_mode,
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
