import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, add_comment, check
from hands import CTRL, SHIFT, SIZES, click, key, normal_window, window, write

STUDIO = Path(__file__).resolve().parent.parent
SHEETS = ["flow.css", "floatbar.css", "swipe.css", "comments.css", "callouts.css", "sectionpill.css", "pager.css", "format.css", "rich.css", "insert.css"]
NOT_MINE = re.compile(r"\.(keys|help|stat)")


def rules(name):
    text = (STUDIO / name).read_text(encoding="utf-8")
    return re.findall(r"([^{}]+)\{([^{}]*)\}", text)


def press(app, key):
    code, text = {"Enter": (13, "\r"), " ": (32, " ")}[key]
    base = {"key": key, "code": "Enter" if key == "Enter" else "Space", "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=text))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


def new_line(app):
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    app.browser.key("Enter")
    time.sleep(0.3)


def test_sheets_have_no_dead_font_shorthands():
    bad = []
    for name in SHEETS:
        for selector, body in rules(name):
            if NOT_MINE.search(selector):
                continue
            for line in body.split(";"):
                if re.match(r"\s*font\s*:\s*\S.*\binherit\s*$", line) and not re.match(r"\s*font\s*:\s*inherit\s*$", line):
                    bad.append(f"{name}: {selector.strip()} {line.strip()}")
    check(not bad, f"font shorthands ending in inherit are dropped by the browser: {bad}")


def test_sheets_have_no_glass():
    bad = [f"{name}: {selector.strip()}" for name in SHEETS for selector, body in rules(name) if "backdrop-filter" in body and not NOT_MINE.search(selector)]
    check(not bad, f"no backdrop blur in the Write area: {bad}")


MIDDLES = """(() => {
  const mid = (el) => { const r = el.getBoundingClientRect(); return r.left + r.width / 2; };
  return [mid(document.querySelector('#fbar')) - mid(document.querySelector('.flow-doc')), document.querySelector('#scroll').offsetWidth - document.querySelector('#scroll').clientWidth];
})()"""


def test_the_toolbar_sits_in_the_middle_of_the_page(app):
    app.fresh()
    app.settled(60)
    states = (
        ("nothing open", "0", "0"),
        ("page settings", "openSettings('page'); 0", "closeSettings(); 0"),
        ("outline", "toggleOutline(); 0", "toggleOutline(); 0"),
        ("check", "document.getElementById('checkBtn').click(); 0", "document.getElementById('checkBtn').click(); 0"),
    )
    off = {}
    for notes in (False, True):
        if notes:
            add_comment(app, "Newcomen", 4, 20, "Check the date")
        for width, height, scale in SIZES:
            window(app, width, height, scale)
            for name, opens, shuts in states:
                app.js(opens)
                time.sleep(1.4)
                gap, bar = app.js(MIDDLES)
                if abs(gap) > 1:
                    off[f"{name}{' with notes' if notes else ''} at {width}"] = round(gap, 1)
                app.js(shuts)
                time.sleep(0.8)
    normal_window(app)
    check(bar > 0, "this test needs a scrollbar that takes room")
    check(not off, f"the toolbar is off the middle of the page by: {off}")


def test_an_upright_tablet_keeps_the_toolbar_over_the_page(app):
    try:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 834, "height": 1194, "deviceScaleFactor": 1, "mobile": True})
        app.fresh()
        app.settled(60)
        app.js("openSettings('page'); 0")
        app.wait("document.documentElement.classList.contains('side-sheet')", 6, "the settings to rise from the bottom")
        time.sleep(1.4)
        gap = app.js(MIDDLES)[0]
        app.js("closeSettings(); 0")
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 5})
        normal_window(app)
    check(abs(gap) <= 1, f"settings below the page should not push the toolbar aside: {gap}")


def test_slash_escape_keeps_the_panel_and_stays_shut(app):
    app.fresh()
    app.settled(60)
    app.js("openSettings('page'); 0")
    app.wait("S.settingsOpen", 5, "settings")
    time.sleep(0.6)
    new_line(app)
    app.browser.type("/fi")
    app.wait("!!FLOW.slash", 5, "the slash menu")
    app.browser.key("Escape")
    time.sleep(0.4)
    check(not app.js("!!FLOW.slash"), "Escape should close the slash menu")
    check(app.js("!!S.settingsOpen"), "Escape on the slash menu must not also close the side panel")
    app.browser.type("g")
    time.sleep(0.4)
    check(not app.js("!!FLOW.slash"), "after Escape, typing more letters must not reopen the slash menu")
    app.browser.type(" /")
    app.wait("!!FLOW.slash", 5, "a new slash menu after a space")


def test_slash_menu_rows_are_plain_and_the_highlight_glides(app):
    app.fresh()
    app.settled(60)
    new_line(app)
    app.browser.type("/")
    app.wait("!!FLOW.slash && document.querySelectorAll('.fslash .frow').length > 4", 5, "the slash menu")
    time.sleep(0.4)
    looks = app.js("(() => { const icon = document.querySelector('.fslash .frow-icon'); const hints = [...document.querySelectorAll('.fslash .frow-hint')].map((h) => h.textContent); return { fill: getComputedStyle(icon).backgroundColor, hints, groups: document.querySelectorAll('.fslash .fslash-group').length }; })()")
    check(looks["fill"] in ("rgba(0, 0, 0, 0)", "transparent"), f"slash icons should not sit in tinted squares: {looks}")
    check(not any(hint in ("Text", "Media", "Data", "Layout") for hint in looks["hints"]), f"the hint column should hold shortcuts only: {looks['hints']}")
    check(looks["groups"] >= 1, "an unfiltered slash menu should show group names as headers")
    app.js("document.querySelector('.fslash .frow').dataset.keep = '1'; 0")
    before = app.js("getComputedStyle(document.querySelector('.fslash .menu-hl')).transform")
    app.browser.key("ArrowDown")
    time.sleep(0.05)
    mid = app.js("getComputedStyle(document.querySelector('.fslash .menu-hl')).transform")
    time.sleep(0.4)
    after = app.js("getComputedStyle(document.querySelector('.fslash .menu-hl')).transform")
    check(app.js("!!document.querySelector('.fslash .frow[data-keep]')"), "arrow keys must move the highlight, not rebuild the rows")
    check(app.js("document.querySelector('.fslash .frow.kb') === document.querySelectorAll('.fslash .frow')[1]"), "ArrowDown should mark the second row")
    check(before != after and mid != after, f"the highlight should glide to the next row: {before} / {mid} / {after}")
    app.browser.key("Escape")


def test_find_and_comment_buttons_answer_the_keyboard(app):
    app.fresh()
    app.settled(60)
    app.js("flowFindOpen(false); 0")
    time.sleep(0.5)
    app.js("document.querySelector('#ffind [title=\"Match case\"]').focus(); 0")
    press(app, "Enter")
    time.sleep(0.3)
    check(app.js("FLOW.find.cs === true && document.querySelector('#ffind [title=\"Match case\"]').getAttribute('aria-pressed') === 'true'"), "Enter on Match case should switch it on")
    app.js("document.querySelector('#ffind [title^=\"Close\"]').focus(); 0")
    press(app, " ")
    time.sleep(0.6)
    check(app.js("FLOW.find.box.hidden || FLOW.find.box.classList.contains('leaving')"), "Space on Close should close the find bar")
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const { from } = FLOW.editor.state.selection; FLOW.editor.commands.setTextSelection({ from: from - 12, to: from - 2 }); flowNoteAdd(); })()")
    app.wait("!!document.querySelector('.note-card.on .note-done')", 5, "the comment card")
    count = app.js("notesOpen().length")
    app.js("document.querySelector('.note-card.on .note-done').focus(); 0")
    press(app, "Enter")
    time.sleep(0.6)
    check(app.js("notesOpen().length") == count - 1, "Enter on Resolve should resolve the comment")


def test_picker_keeps_the_active_row_in_view(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    app.js("flowPickList(flowCaretAnchor(), Array.from({ length: 40 }, (_, i) => ({ label: `Source ${i}` })), { empty: 'None', onPick: () => {} }); 0")
    app.wait("!!document.querySelector('.fpick-rows .frow') && !!document.activeElement && !!document.activeElement.closest('.fpick-list')", 5, "the picker with its search focused")
    for _ in range(20):
        app.browser.key("ArrowDown")
    time.sleep(0.3)
    seen = app.js("(() => { const list = document.querySelector('.fpick-rows'); const on = list.querySelector('.frow.kb'); const a = list.getBoundingClientRect(); const b = on.getBoundingClientRect(); const hl = document.querySelector('.fpick-list > .menu-hl.on').getBoundingClientRect(); return { inside: b.top >= a.top - 1 && b.bottom <= a.bottom + 1, lit: Math.abs(hl.top - b.top) < 3, text: on.textContent }; })()")
    check(seen["inside"] and seen["lit"] and seen["text"].startswith("Source 20"), f"the active picker row must stay visible and lit: {seen}")
    app.browser.key("Escape")


def test_resize_cancel_leaves_nothing_behind(app):
    app.fresh()
    app.settled(60)
    app.js("(() => { const dom = document.querySelector('.fb[data-kind=figure], .fb[data-kind=chart]'); dom.scrollIntoView({ block: 'center' }); dom.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); })()")
    time.sleep(0.5)
    started = app.js("(() => { const grip = document.querySelector('.fb.on .fb-size.right'); if (!grip) return false; const r = grip.getBoundingClientRect(); grip.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true, clientX: r.left + 2, clientY: r.top + 5, pointerId: 1 })); return !!document.querySelector('.fb.sizing .fb-frame'); })()")
    check(started, "dragging a resize grip should show the size frame")
    app.js("window.dispatchEvent(new PointerEvent('pointercancel', { pointerId: 1 })); 0")
    time.sleep(0.2)
    check(app.js("!document.querySelector('.fb.sizing, .fb-frame')"), "a cancelled resize must not leave the frame or the sizing state behind")


def test_pasted_images_keep_their_order(app):
    app.fresh()
    app.settled(60)
    new_line(app)
    app.js("window.__upload = upload; upload = (file) => new Promise((done) => setTimeout(() => done(`${file.name}.png`), file.name === 'first' ? 400 : 20)); flowInsertImages([{ name: 'first' }, { name: 'second' }]); 0")
    time.sleep(1.2)
    order = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((node) => { const m = node.type.name === 'figureBlock' && String(node.attrs.src).match(/src: (first|second)\\.png/); if (m) out.push(m[1]); }); upload = window.__upload; return out; })()")
    check(order == ["first", "second"], f"images should land in the order they were chosen: {order}")


def test_typing_and_scrolling_do_not_recount_sections(app):
    app.fresh()
    app.settled(60)
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline(); window.__secs = 0; window.__baseSections = flowSections; flowSections = function () { window.__secs += 1; return window.__baseSections.apply(this, arguments); }; 0")
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.5)
    app.js("window.__secs = 0; 0")
    for char in "words":
        app.browser.type(char)
        time.sleep(0.08)
    time.sleep(0.3)
    typed = app.js("window.__secs")
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline(); 0")
    app.settled(60)
    time.sleep(0.8)
    app.js("window.__secs = 0; 0")
    for _ in range(12):
        app.js("document.getElementById('scroll').scrollTop += 120; 0")
        time.sleep(0.05)
    time.sleep(0.3)
    scrolled = app.js("window.__secs")
    app.js("flowSections = window.__baseSections; localStorage.setItem('studio.outline', '0'); renderOutline(); 0")
    check(typed == 0, f"typing with section word counts off must not count every section: {typed} recounts")
    check(scrolled == 0, f"scrolling must not recount the sections to light the outline: {scrolled} recounts")


def test_find_counts_caption_hits(app):
    app.fresh()
    app.settled(60)
    term = app.js("(() => { const body = FLOW.editor.state.doc.textContent.toLowerCase(); let found = ''; FLOW.editor.state.doc.forEach((node) => { if (found || node.type.name !== 'figureBlock') return; const m = String(node.attrs.src).match(/^\\s*caption\\s*:\\s*(.+)$/im); if (!m) return; const words = m[1].replace(/[{}#*]/g, '').split(/\\s+/); for (let i = 0; i + 2 < words.length; i += 1) { const t = words.slice(i, i + 3).join(' '); if (t.length > 8 && !body.includes(t.toLowerCase())) { found = t; break; } } }); return found; })()")
    check(term, "the sample should have a caption phrase that is not in the body")
    app.js(f"flowFindOpen(false); const i = document.querySelector('#ffind .ffind-in'); i.value = {term!r}; i.dispatchEvent(new Event('input')); 0")
    time.sleep(0.4)
    said = app.js("document.querySelector('#ffind .ffind-count').textContent")
    app.js("flowFindClose(); 0")
    check("caption" in said, f"find must say when its only hits are in captions, as Replace All will change them: {said!r}")


def test_replace_moves_past_a_longer_word(app):
    app.fresh()
    app.settled(60)
    app.js("(() => { const ed = FLOW.editor; ed.view.dispatch(ed.state.tr.insert(0, ed.schema.nodes.paragraph.create(null, ed.schema.text('zork one, zork two')))); })()")
    app.js("flowFindOpen(true); const i = document.querySelector('#ffind .ffind-in'); i.value = 'zork'; i.dispatchEvent(new Event('input')); document.querySelector('#ffind .ffind-row.swap .ffind-in').value = 'zorks'; 0")
    time.sleep(0.3)
    one = "[...document.querySelectorAll('#ffind .pill')].find((b) => b.textContent === 'Replace').dispatchEvent(new MouseEvent('mousedown'))"
    app.js(one)
    time.sleep(0.2)
    app.js(one)
    time.sleep(0.2)
    first = app.js("FLOW.editor.state.doc.firstChild.textContent")
    app.js("flowFindClose(); 0")
    check(first == "zorks one, zorks two", f"Replace should move on to the next hit, not replace its own result again: {first!r}")


def test_find_lands_on_the_word_after_a_dotted_capital_i(app):
    app.fresh()
    app.settled(60)
    hit = app.js("(() => { const ed = FLOW.editor; ed.view.dispatch(ed.state.tr.insert(0, ed.schema.nodes.paragraph.create(null, ed.schema.text('İstanbul zork')))); const m = flowFindMatches(ed.state.doc, 'zork', false)[0]; return m ? ed.state.doc.textBetween(m.from, m.to) : null; })()")
    check(hit == "zork", f"case-blind find must mark the word itself even when lowercasing changes the text length: {hit!r}")


def test_block_handle_follows_edits(app):
    app.fresh()
    app.settled(60)
    found = app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((node, offset) => { if (at === null && node.type.name === 'paragraph' && node.textContent.startsWith('Newcomen')) at = offset; }); FLOW.handlePos = at; const ed = FLOW.editor; ed.view.dispatch(ed.state.tr.insert(0, ed.schema.nodes.paragraph.create(null, ed.schema.text('New first line')))); const pos = flowHandleAt(); return pos === null ? null : ed.state.doc.nodeAt(pos).textContent.slice(0, 8); })()")
    check(found == "Newcomen", f"the block handle should still point at its block after the text above changes: {found!r}")


def test_focus_mode_scroll_is_still_with_reduced_motion(app):
    app.fresh()
    app.settled(60)
    app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    try:
        app.js("flowFocusMode(true); 0")
        time.sleep(0.8)
        moved = app.js("(() => { const ed = FLOW.editor; const s = document.getElementById('scroll'); const before = s.scrollTop; ed.commands.setTextSelection(ed.state.doc.content.size - 2); flowFocusPaint(); return Math.abs(s.scrollTop - before) > 100; })()")
        app.js("flowFocusMode(false); 0")
    finally:
        app.browser.send("Emulation.setEmulatedMedia", {"features": []})
    check(moved, "with reduced motion the focus-mode scroll should jump, not glide")


def test_caret_glides_and_shows_bold_and_italic(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    check(app.js("document.querySelector('.flow-sheet').classList.contains('own-caret') && document.querySelector('.flow-caret').classList.contains('on')"), "the page should draw its own caret while writing")
    glide = app.js("""new Promise((done) => { const ed = FLOW.editor; const caret = document.querySelector('.flow-caret'); const before = caret.style.transform; ed.commands.setTextSelection(ed.state.selection.from - 20); let frames = 0; const look = () => { frames += 1; const moving = caret.getAnimations().some((a) => a.transitionProperty === 'transform' && a.playState === 'running'); if (moving || frames > 6) done({ moving, changed: caret.style.transform !== before }); else requestAnimationFrame(look); }; requestAnimationFrame(look); })""")
    check(glide["moving"] and glide["changed"], f"the caret should glide to its new place: {glide}")
    app.js("FLOW.editor.chain().focus().toggleBold().toggleItalic().run(); 0")
    time.sleep(0.3)
    look = app.js("(() => { const c = document.querySelector('.flow-caret'); return { bold: c.classList.contains('bold'), skew: c.style.transform.includes('skewX') }; })()")
    check(look["bold"] and look["skew"], f"the caret should show bold and italic: {look}")
    app.js("document.documentElement.classList.add('lite'); FLOW.editor.chain().focus().toggleBold().toggleItalic().run(); 0")
    time.sleep(0.3)
    check(app.js("!document.querySelector('.flow-sheet').classList.contains('own-caret')"), "the light effects mode should use the plain caret")
    app.js("document.documentElement.classList.remove('lite'); FLOW.editor.view.dom.dispatchEvent(new CompositionEvent('compositionstart')); 0")
    time.sleep(0.3)
    app.js("FLOW.editor.view.dom.dispatchEvent(new CompositionEvent('compositionend')); 0")


def test_comment_on_the_word_at_the_caret(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => { if (at === null && n.isText && n.text.startsWith('Newcomen')) at = p + 3; }); ed.commands.setTextSelection(at); ed.commands.focus(); })()")
    time.sleep(0.3)
    app.browser.key("m", 3)
    app.wait("NOTES.all.length > 0", 5, "a comment")
    quote = app.js("NOTES.all[NOTES.all.length - 1].quote")
    check(quote.startswith("Newcomen"), f"Ctrl+Alt+M with no selection should comment on the word at the caret: {quote!r}")


def test_block_bar_waits_for_a_click(app):
    app.fresh()
    app.settled(60)
    x, y = app.js("(() => { const dom = document.querySelector('.fb[data-kind=chart], .fb[data-kind=figure]'); dom.scrollIntoView({ block: 'center' }); const r = dom.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.4)
    check(app.js("getComputedStyle(document.querySelector('.fb[data-kind=chart] .fb-bar, .fb[data-kind=figure] .fb-bar')).opacity") == "0", "hovering a figure should only show the left handle")
    check(app.js("document.querySelector('.flow-handle').classList.contains('on')"), "hovering a block should show its handle")
    app.caret_to_paragraph("Newcomen")
    app.browser.key("a")
    time.sleep(0.3)
    check(app.js("document.querySelector('.flow-handle').classList.contains('typing')"), "the handle should step aside while typing")


def test_insert_and_page_quiet(app):
    app.fresh()
    app.settled(60)
    insert = app.js("(() => { const b = document.querySelector('#fbar .fpick.addmenu'); return { shared: b.matches('.pill.solid.small'), image: getComputedStyle(b).backgroundImage }; })()")
    check(insert["shared"] and insert["image"] == "none", f"Insert should be the shared solid pill with no gradient: {insert}")
    new_line(app)
    hint = app.js("(() => { const p = document.querySelector('.flow-doc p.is-empty'); return p ? getComputedStyle(p, '::before').content : 'none'; })()")
    check(hint in ("none", '""', "normal"), f"empty lines should not carry guidance text: {hint!r}")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.8)
    tile = app.js("(() => { const svg = document.querySelector('#palette .iv-chip svg'); const group = document.querySelector('#palette .iv-head'); return { fill: getComputedStyle(svg).backgroundColor, font: getComputedStyle(group).fontFamily }; })()")
    app.js("conceal(document.getElementById('palette')); 0")
    check(tile["fill"] in ("rgba(0, 0, 0, 0)", "transparent"), f"palette icons should not sit in tinted squares: {tile}")
    check("Caveat" not in tile["font"], f"palette group names should use the UI face: {tile}")


def test_tabs_arrive_with_motion(app):
    app.fresh()
    app.settled(30)
    state = """(() => { const turn = FLOW.sheet.getAnimations().find((a) => a.id === 'tab-turn'); const from = turn ? turn.effect.getKeyframes()[0].transform.replace('translateX(', '') : '';
        const rows = [...document.querySelectorAll('#outline .tab-row')]; return { turn: !!turn, from, paper: getComputedStyle(FLOW.sheet).opacity, rows: rows.length, moving: rows.filter((r) => r.getAnimations().length).map((r) => r.dataset.key), now: TABS.index }; })()"""
    app.js("tabsAdd(); 0")
    time.sleep(0.12)
    added = app.js(state)
    check(added["turn"] and added["from"].startswith("28px"), f"a new tab should slide its page in from the right: {added}")
    check(added["paper"] == "1", f"the paper should stay solid while its page changes: {added}")
    check(added["rows"] >= 2 and added["moving"], f"the new tab should ease into the outline: {added}")
    app.browser.key("Escape")
    time.sleep(0.7)
    check(not app.js("FLOW.sheet.getAnimations().some((a) => a.id === 'tab-turn')"), "the page should come to rest")
    app.js("tabsOpen(0); 0")
    time.sleep(0.12)
    back = app.js(state)
    check(back["turn"] and back["from"].startswith("-28px") and back["now"] == 0, f"going back to an earlier tab should slide the other way: {back}")
    time.sleep(0.6)
    box = app.js("(() => { const s = getComputedStyle(FLOW.sheet); return [s.opacity, s.transform]; })()")
    check(box[0] == "1" and box[1] in ("none", "0px"), f"the page should end exactly in place: {box}")


def new_blank(app, slow_render=0):
    if slow_render:
        app.js(f"(() => {{ if (!window.__api) window.__api = api; api = (path, body) => path === '/api/drawn' ? Promise.resolve(null) : path === '/api/render' ? new Promise((done) => setTimeout(() => done(window.__api(path, body)), {int(slow_render * 1000)})) : window.__api(path, body); return 0; }})()")
    app.js("createFrom({ id: '', name: 'Blank' }); 0")
    app.wait("!document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && FLOW.on && !!FLOW.editor && /^Untitled document/.test(S.name || '')", 15, "a new blank document")


def fast_api(app):
    app.js("(() => { if (window.__api) api = window.__api; return 0; })()")


def drop_blanks(app):
    fast_api(app)
    for path in app.essays.glob("Untitled document*.txt"):
        try:
            path.unlink()
        except OSError:
            pass


LOOK = "({ scale: S.scale, title: document.getElementById('title').value, pill: document.getElementById('statusPill').textContent, rendered: S.pages.length })"


def test_a_blank_document_opens_at_its_final_zoom_with_its_title(app):
    app.fresh()
    try:
        for width, height, scale in SIZES:
            window(app, width, height, scale)
            new_blank(app, slow_render=3)
            first = app.js(LOOK)
            check(first["rendered"] == 0, f"this check must run before the first render: {first}")
            app.settled(60)
            later = app.js(LOOK)
            check(abs(first["scale"] - later["scale"]) < 0.005, f"the page must not rescale after the first render: {first} then {later} at {width}x{height}")
            check(first["title"] and first["title"] == later["title"], f"the title should show from the start: {first} then {later}")
            check("page" in first["pill"], f"the page count should show from the start: {first}")
            drop_blanks(app)
            app.js("goHome()")
            app.wait("document.documentElement.classList.contains('home')", 10, "home")
    finally:
        drop_blanks(app)
        normal_window(app)


def test_a_document_opens_with_its_header_in_place(app):
    app.fresh()
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "home")
    time.sleep(1)
    app.js("(() => { if (!window.__api) window.__api = api; api = (path, body) => path === '/api/drawn' ? Promise.resolve(null) : path === '/api/render' ? new Promise((done) => setTimeout(() => done(window.__api(path, body)), 3000)) : window.__api(path, body); return 0; })()")
    try:
        app.js(f"openPath({json.dumps(str(app.essay))}); 0")
        app.wait("!document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor.state.doc.textContent.includes('Newcomen')", 15, "the essay")
        time.sleep(0.3)
        first = app.js(LOOK)
        check(first["rendered"] == 0, f"this check must run before the first render: {first}")
        app.settled(60)
        later = app.js(LOOK)
        check(first["title"] == later["title"] and first["title"].startswith("Steam Power"), f"the title should be there before the first render: {first} then {later}")
        check(abs(first["scale"] - later["scale"]) < 0.005, f"the zoom should be final before the first render: {first} then {later}")
        check("pages" in first["pill"] and first["pill"] == later["pill"], f"the status pill should not change after the first render: {first} then {later}")
    finally:
        fast_api(app)


def test_a_heading_in_a_blank_document_stays_on_the_page_and_in_view(app):
    app.fresh()
    window(app, *SIZES[0])
    try:
        new_blank(app)
        app.settled(60)
        app.js("FLOW.editor.commands.focus('end'); 0")
        write(app, "My plan")
        app.js("flowSetBlock('h1'); 0")
        app.settled(60)
        key(app, "Enter")
        write(app, "First step")
        app.settled(60)
        seen = app.js("""(() => {
          const ed = FLOW.editor;
          const box = document.getElementById('scroll').getBoundingClientRect();
          const caret = ed.view.coordsAtPos(ed.state.selection.head);
          return { pages: S.pages.length, inView: caret.top >= box.top && caret.bottom <= box.bottom, text: ed.state.doc.textContent };
        })()""")
        check(seen["pages"] == 1, f"a heading in a short blank document should not start a new page: {seen}")
        check(seen["inView"], f"the caret should stay in view after choosing Heading: {seen}")
        check("My plan" in seen["text"] and "First step" in seen["text"], f"typing should land in the document: {seen}")
    finally:
        drop_blanks(app)
        normal_window(app)


def test_escape_from_statistics_gives_the_caret_back(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    before = app.js("FLOW.editor.state.selection.from")
    click(app, "[...document.querySelectorAll('#statusPill button')].find((b) => /words/.test(b.textContent))")
    app.wait("!!document.querySelector('#statsSheet:not(.leaving)')", 5, "the statistics")
    time.sleep(0.4)
    key(app, "Escape")
    app.wait("!document.querySelector('#statsSheet')", 5, "the statistics to close")
    time.sleep(0.3)
    key(app, "Q")
    time.sleep(0.4)
    seen = app.js(f"({{ focus: FLOW.editor.view.hasFocus(), at: FLOW.editor.state.doc.textBetween({before} - 3, {before} + 1) }})")
    check(seen["focus"] and seen["at"].endswith("Q"), f"after Escape the next key should type where the caret was: {seen}")


def test_fast_typing_undoes_in_steps(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    before = app.js("FLOW.editor.state.doc.textContent")
    write(app, " Rail came later than the canals. Coal moved by water first", 0.03)
    key(app, "Enter")
    write(app, "Then the engines came to town", 0.03)
    time.sleep(0.2)
    typed = app.js("FLOW.editor.state.doc.textContent")
    key(app, "z", CTRL)
    time.sleep(0.4)
    once = app.js("FLOW.editor.state.doc.textContent")
    check(once != before, "one undo after fast typing must not throw away everything typed")
    check(len(before) < len(once) < len(typed), f"one undo should take back only the last words: {len(before)} < {len(once)} < {len(typed)}")
    for _ in range(14):
        key(app, "z", CTRL)
        time.sleep(0.15)
    check(app.js("FLOW.editor.state.doc.textContent") == before, "undo should still walk all the way back")


def test_redo_with_nothing_to_redo_changes_nothing(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    write(app, " Zed.", 0.08)
    time.sleep(0.8)
    typed = app.js("FLOW.editor.state.doc.textContent")
    key(app, "z", CTRL)
    time.sleep(0.4)
    check("Zed." not in app.js("FLOW.editor.state.doc.textContent"), "Ctrl+Z should take the words back")
    key(app, "z", CTRL | SHIFT)
    time.sleep(0.4)
    check(app.js("FLOW.editor.state.doc.textContent") == typed, "Ctrl+Shift+Z should bring them back")
    app.js("window.__keys = []; window.addEventListener('keydown', (event) => setTimeout(() => __keys.push([event.key, event.defaultPrevented])), true); 0")
    for _ in range(2):
        key(app, "z", CTRL | SHIFT)
        time.sleep(0.4)
        check(app.js("FLOW.editor.state.doc.textContent") == typed, "Ctrl+Shift+Z with nothing left to redo must not change the page")
    key(app, "y", CTRL)
    time.sleep(0.4)
    check(app.js("FLOW.editor.state.doc.textContent") == typed, "Ctrl+Y with nothing left to redo must not change the page")
    keys = app.js("__keys")
    check(len(keys) == 3 and all(prevented for _, prevented in keys), f"undo keys with nothing to do must not fall through to the browser's own undo: {keys}")


def test_save_and_print_keys_stay_in_the_app(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    app.js("window.__keys = []; window.addEventListener('keydown', (event) => setTimeout(() => __keys.push([event.key, event.defaultPrevented])), true); window.__exported = 0; exportPdf = () => { window.__exported += 1; }; 0")
    key(app, "s", CTRL)
    key(app, "p", CTRL)
    time.sleep(0.5)
    seen = app.js("({ keys: __keys, exported: __exported })")
    check(all(prevented for _, prevented in seen["keys"]) and len(seen["keys"]) == 2, f"Ctrl+S and Ctrl+P must not reach the browser: {seen}")
    check(seen["exported"] == 1, f"Ctrl+P should export the PDF: {seen}")


def test_the_zoom_menu_ticks_the_zoom_you_see(app):
    app.fresh()
    click(app, "document.getElementById('zoomIn')")
    time.sleep(0.8)
    shown = app.js("Math.round(S.scale / (96 / 72) * 100)")
    click(app, "document.querySelector('#zoomHolder .drop')")
    app.wait("!!document.querySelector('.menu:not(.leaving) .list-row')", 5, "the zoom menu")
    ticked = app.js("[...document.querySelectorAll('.menu:not(.leaving) .list-row.on')].map((row) => row.textContent.trim())")
    key(app, "Escape")
    check(ticked == [f"{shown}%"], f"the zoom menu should tick {shown}%, not Fit width: {ticked}")


def test_the_blank_tile_makes_a_blank_page(app):
    app.fresh()
    try:
        new_blank(app)
        app.settled(60)
        seen = app.js("({ text: FLOW.editor.state.doc.textContent, blocks: FLOW.editor.state.doc.childCount })")
        check(seen["text"] == "" and seen["blocks"] == 1, f"a Blank document should start empty: {seen}")
    finally:
        drop_blanks(app)


def test_zooming_in_preview_keeps_your_place_in_write(app):
    app.fresh()
    window(app, *SIZES[0])
    spot = """(() => {
      const scroll = document.getElementById('scroll');
      const line = scroll.getBoundingClientRect().top + Math.min(140, scroll.clientHeight / 4);
      if (!FLOW.on) {
        const sheets = [...document.getElementById('pages').children];
        const at = sheets.findIndex((sheet) => sheet.getBoundingClientRect().bottom > line);
        const box = sheets[at].getBoundingClientRect();
        return [at, (line - box.top) / box.height];
      }
      const zoom = FLOW.zoomer.getBoundingClientRect().width / FLOW.zoomer.offsetWidth;
      const y = (line - FLOW.sheet.getBoundingClientRect().top) / zoom;
      let page = FLOW.frontCount || 0;
      while (page < S.pages.length - 1 && flowPageTop(page + 1) <= y) page += 1;
      return [page, (y - flowPageTop(page)) / (S.pages[page].h * flowPageK(page) * FLOW_L)];
    })()"""
    try:
        app.js("(() => { const h = [...document.querySelectorAll('.flow-doc h1')][2]; const s = document.getElementById('scroll'); s.scrollTop += h.getBoundingClientRect().top - s.getBoundingClientRect().top - 100; return 0; })()")
        time.sleep(0.8)
        for round in range(2):
            before = app.js(spot)
            key(app, "p", CTRL | SHIFT)
            app.wait("!FLOW.on && document.querySelectorAll('#pages > *').length > 0", 10, "Preview")
            time.sleep(1.0)
            shown = app.js(spot)
            check(shown[0] == before[0] and abs(shown[1] - before[1]) < 0.03, f"Preview should open where Write was: {before} then {shown}")
            for _ in range(2):
                click(app, "document.getElementById('zoomIn')")
                time.sleep(0.7)
            zoomed = app.js(spot)
            key(app, "p", CTRL | SHIFT)
            app.wait("FLOW.on", 10, "Write")
            time.sleep(1.2)
            back = app.js(spot)
            check(back[0] == zoomed[0] and abs(back[1] - zoomed[1]) < 0.03, f"after zooming in Preview, Write should show the same place (round {round + 1}): {zoomed} then {back}")
    finally:
        normal_window(app)
        app.js("setZoom('fit'); 0")


STATIC = [test_sheets_have_no_dead_font_shorthands, test_sheets_have_no_glass]
LIVE = [
    test_tabs_arrive_with_motion,
    test_the_toolbar_sits_in_the_middle_of_the_page,
    test_an_upright_tablet_keeps_the_toolbar_over_the_page,
    test_slash_escape_keeps_the_panel_and_stays_shut,
    test_slash_menu_rows_are_plain_and_the_highlight_glides,
    test_find_and_comment_buttons_answer_the_keyboard,
    test_picker_keeps_the_active_row_in_view,
    test_resize_cancel_leaves_nothing_behind,
    test_pasted_images_keep_their_order,
    test_typing_and_scrolling_do_not_recount_sections,
    test_find_counts_caption_hits,
    test_replace_moves_past_a_longer_word,
    test_find_lands_on_the_word_after_a_dotted_capital_i,
    test_block_handle_follows_edits,
    test_focus_mode_scroll_is_still_with_reduced_motion,
    test_caret_glides_and_shows_bold_and_italic,
    test_comment_on_the_word_at_the_caret,
    test_block_bar_waits_for_a_click,
    test_insert_and_page_quiet,
    test_a_blank_document_opens_at_its_final_zoom_with_its_title,
    test_a_document_opens_with_its_header_in_place,
    test_a_heading_in_a_blank_document_stays_on_the_page_and_in_view,
    test_escape_from_statistics_gives_the_caret_back,
    test_fast_typing_undoes_in_steps,
    test_redo_with_nothing_to_redo_changes_nothing,
    test_save_and_print_keys_stay_in_the_app,
    test_the_zoom_menu_ticks_the_zoom_you_see,
    test_the_blank_tile_makes_a_blank_page,
    test_zooming_in_preview_keeps_your_place_in_write,
]


def main():
    only = sys.argv[1:]
    chosen = [test for test in STATIC + LIVE if not only or any(word in test.__name__ for word in only)]
    failed = []
    app = None
    started = time.time()
    try:
        for test in chosen:
            began = time.time()
            try:
                if test in LIVE:
                    app = app or App()
                    test(app)
                else:
                    test()
                print(f"  pass  {test.__name__[5:]}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed.append(test.__name__)
                print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"\n{len(chosen) - len(failed)} passed, {len(failed)} failed in {time.time() - started:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
