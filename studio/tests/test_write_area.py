import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import TWO_TABS, App, check, right_click

THEMES = ["", "light", "docs", "aqua", "notebook", "paper", "dark", "ink", "contrast", "classic"]
CONTRAST = """((sel) => {
  const paint = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgb = (value) => { paint.clearRect(0, 0, 1, 1); paint.fillStyle = value; paint.fillRect(0, 0, 1, 1); return [...paint.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const lum = (value) => { const [r, g, b] = rgb(value).map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const node = document.querySelector(sel);
  const text = lum(getComputedStyle(node.querySelector('.toast-text') || node).color);
  const back = lum(getComputedStyle(node).backgroundColor);
  return (Math.max(text, back) + 0.05) / (Math.min(text, back) + 0.05);
})"""
PAGE = "(() => { const r = document.querySelector('.flow-sheet').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right)]; })()"


def pick(app, start, word=None):
    return app.js(f"""(() => {{
      const ed = FLOW.editor;
      const leaf = String.fromCharCode(0xfffc);
      let a = null;
      let z = null;
      ed.state.doc.descendants((n, p) => {{
        if (a !== null || !n.isTextblock || !n.textContent.startsWith({json.dumps(start)})) return;
        const word = {json.dumps(word)};
        const at = word ? n.textBetween(0, n.content.size, leaf, leaf).indexOf(word) : 0;
        a = p + 1 + at;
        z = a + (word ? word.length : 0);
      }});
      if (a === null) return null;
      ed.view.focus();
      ed.commands.setTextSelection({{ from: a, to: z }});
      const s = document.querySelector('#scroll');
      s.scrollTop += ed.view.coordsAtPos(a).top - s.getBoundingClientRect().top - 300;
      const c = ed.view.coordsAtPos(a);
      const d = ed.view.coordsAtPos(z);
      return [(c.left + d.left) / 2, (c.top + c.bottom) / 2];
    }})()""")


def outline(app, on):
    app.js(f"(() => {{ const o = document.getElementById('outline'); if ((!o.hidden && !o.classList.contains('leaving')) !== {json.dumps(on)}) toggleOutline(); }})(); 0")
    time.sleep(0.8)


def test_right_click_starts_with_a_strip_and_cites_after_the_words(app):
    app.fresh()
    spot = pick(app, "In 1801", "iron furnaces")
    check(spot, "the sentence about iron furnaces should be there")
    time.sleep(0.4)
    right_click(app, *spot)
    tools = app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-strip .menu-tool')].map((b) => b.getAttribute('aria-label'))")
    rows = app.js("[...document.querySelectorAll('.menu.ctx-menu .list-row .menu-label')].map((b) => b.textContent)")
    check(tools == ["Bold", "Italic", "Underline", "Highlight", "Link", "Comment"], f"the strip should hold the six tools: {tools}")
    check(rows[:4] == ["Cut", "Copy", "Paste", "Cite"] and not set(tools) & set(rows), f"no tool should be listed twice: {rows}")
    app.js("document.querySelector('.menu.ctx-menu .menu-tool').click(); 0")
    time.sleep(0.4)
    check(app.js("FLOW.editor.isActive('bold')"), "Bold in the strip should make the words bold")
    spot = pick(app, "In 1801", "iron furnaces")
    time.sleep(0.4)
    right_click(app, *spot)
    check(app.js("document.querySelector('.menu.ctx-menu .menu-tool').getAttribute('aria-checked')") == "true", "the strip should show that the words are bold")
    app.js("[...document.querySelectorAll('.menu.ctx-menu .list-row')].find((b) => b.textContent.startsWith('Cite')).click(); 0")
    time.sleep(0.8)
    after = app.js("(() => { const { $from, empty } = FLOW.editor.state.selection; return [empty, $from.parent.textBetween(0, $from.parentOffset, '', ' ').slice(-13), Boolean(FLOW.pop)]; })()")
    check(after == [True, "iron furnaces", True], f"Cite should open the source list with the caret after the words: {after}")
    app.browser.key("Escape")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_size_box_shows_the_real_size(app):
    app.fresh()
    shown = "document.querySelector('#fbar .fpick.size .numbox-in').value"
    real = "(() => { const { $from } = FLOW.editor.state.selection; const px = (node) => parseFloat(getComputedStyle(node).fontSize); const here = FLOW.editor.view.nodeDOM($from.before()); const body = [...FLOW.editor.view.dom.querySelectorAll('p')].find((p) => p.textContent.startsWith('Historians agree')); return Math.round((px(here) / px(body)) * flowBaseSize() * 10) / 10; })()"
    pick(app, "Historians agree")
    time.sleep(0.4)
    body = app.js(shown)
    check(float(body) == float(app.js(real)), f"body text should show its own size: {body}")
    pick(app, "Before steam")
    time.sleep(0.4)
    head = app.js(shown)
    check(float(head) == float(app.js(real)) and float(head) > float(body), f"a heading should show the heading's size, not the body's: {head} and {body}")
    app.js("(() => { const ed = FLOW.editor; const { $from } = ed.state.selection; ed.commands.setTextSelection({ from: $from.before() + 2, to: $from.after() + 12 }); })(); 0")
    time.sleep(0.4)
    check(app.js(shown) == "", f"a selection with two sizes should leave the box empty: {app.js(shown)}")


def test_word_limit_lives_in_the_document(app):
    app.fresh()
    app.js("setHeader('word-limit', ''); setHeader('deadline', ''); localStorage.setItem(`studio.goal.${S.name}`, JSON.stringify({ target: 1200, due: '2030-05-01' })); flowStats(); 0")
    time.sleep(0.8)
    kept = app.js("[headerValue('word-limit'), headerValue('deadline'), localStorage.getItem(`studio.goal.${S.name}`)]")
    check(kept == ["1200", "2030-05-01", None], f"an old goal should move into the document once: {kept}")
    labels = app.js("[...document.querySelectorAll('#statsSheet .stat-field > span:first-child')].map((n) => n.textContent)")
    check(labels == ["Word limit", "Deadline"], f"Statistics should ask for a word limit and a deadline: {labels}")
    app.browser.key("Escape")
    app.wait("/word-limit: *1200/.test(S.source)", 10, "the word limit in the document")
    app.wait("document.querySelector('#statusPill').textContent.includes('1,200')", 5, "the limit in the status bar")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_heading_menu_is_short_and_more_holds_the_rest(app):
    app.fresh()
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'heading' && n.textContent.startsWith('Before steam')) at = p; }); FLOW.editor.chain().focus().setTextSelection(at + 2).scrollIntoView().run(); window.__at = at; })(); 0")
    time.sleep(0.6)
    app.js("flowBlockMenu(__at, FLOW.editor.view.nodeDOM(__at)); 0")
    time.sleep(0.6)
    rows = "[...document.querySelectorAll('.fmenu:not(.leaving) .frow')].map((r) => r.textContent.trim())"
    first = app.js(rows)
    check(len(first) == 9 and "Start on a new page" not in first, f"the heading menu should stay short: {first}")
    app.js("[...document.querySelectorAll('.fmenu:not(.leaving) .frow')].find((r) => r.textContent.trim() === 'More').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); 0")
    time.sleep(0.8)
    more = app.js(rows)
    want = {"Start on a new page", "Numbered", "Show in contents", "Bulleted list", "Numbered list", "Quote"}
    check(want <= set(more), f"More should hold the heading options and the other kinds: {more}")
    app.browser.key("Escape")


def test_page_stands_still_for_the_outline(app):
    app.fresh()
    outline(app, False)
    rest = app.js(PAGE)
    outline(app, True)
    check(app.js(PAGE) == rest, f"opening the outline should not move the page: {rest} -> {app.js(PAGE)}")
    box = app.js("(() => { const r = document.querySelector('#outline').getBoundingClientRect(); return Math.round(r.right); })()")
    check(box <= rest[0], f"the outline should not lie on the page: {box} and {rest}")
    outline(app, False)
    check(app.js(PAGE) == rest, "closing the outline should not move the page")
    app.js("openCover(); 0")
    time.sleep(1)
    moved = app.js(PAGE)
    side = app.js("Math.round(document.querySelector('#panel').getBoundingClientRect().left)")
    check(moved[1] <= side and moved[0] >= 0, f"a side panel should leave the whole page in view: {moved} and {side}")
    app.js("closeSettings(); 0")
    time.sleep(1)
    check(app.js(PAGE) == rest, f"the page should come back when the panel closes: {rest} -> {app.js(PAGE)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_outline_has_one_name_and_shows_tabs_only_when_there_are_two(app):
    app.fresh()
    outline(app, True)
    state = "({ title: document.querySelector('#outline .outline-head > span').textContent, tabs: document.querySelectorAll('#outline .tab-row').length, now: document.querySelectorAll('#outline .ol.now').length, rows: document.querySelectorAll('#outline .ol').length })"
    one = app.js(state)
    check(one["title"] == "Outline" and one["tabs"] == 0 and one["rows"] > 3, f"one tab should show only its headings: {one}")
    check(app.js("document.querySelector('#outlineBtn').title || document.querySelector('#outlineBtn').getAttribute('aria-label')").startswith("Outline"), "the button should carry the same name")
    app.js(TWO_TABS + "; 0")
    time.sleep(1)
    two = app.js(state)
    check(two["title"] == "Outline" and two["tabs"] == 2 and two["rows"] == one["rows"], f"two tabs should show as two rows with the headings kept: {two}")
    outline(app, False)


def test_a_new_tab_opens_at_its_top_while_the_page_is_moving(app):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    try:
        app.fresh()
        outline(app, False)
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.4)
        app.js("new Promise((done) => { toggleOutline(); setTimeout(() => { tabsAdd(); done(0); }, 60); })")
        time.sleep(1.2)
        app.js("document.activeElement.blur(); FLOW.editor.commands.insertContent('<h1>Planning notes</h1><p>Visit the mill museum.</p>'); 0")
        time.sleep(0.6)
        first = "(() => { const r = FLOW.editor.view.dom.querySelector('h1, p').getBoundingClientRect(); return [TABS.index, Math.round(r.top), Math.round(document.querySelector('#scroll').scrollTop)]; })()"
        opened = app.js(first)
        app.js("tabsOpen(0); 0")
        time.sleep(0.9)
        app.js("tabsOpen(1); 0")
        time.sleep(0.9)
        again = app.js(first)
        check(all(60 < spot[1] < 700 for spot in (opened, again)), f"a new tab should show its first line, not an empty desk: {opened} {again}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
        outline(app, False)
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1, "mobile": False})


def test_insert_opens_on_the_most_used_blocks(app):
    app.fresh()
    app.js("['starred', 'recent'].forEach((key) => localStorage.removeItem(`studio.insert.${key}`)); 0")
    app.caret_to_paragraph("Newcomen")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.9)
    lead = app.js("(() => { const s = document.querySelector('#palette .iv-sec'); return [s.dataset.family, s.querySelectorAll('.iv-sub').length, s.querySelectorAll('.iv-card, .iv-chip').length]; })()")
    check(lead[0] == "For you" and lead[1] == 0 and 4 <= lead[2] <= 10, f"For you should be one short grid: {lead}")
    app.js("(() => { const card = [...document.querySelectorAll('#palette .iv-card')].find((c) => c.title === 'Timeline'); const r = card.getBoundingClientRect(); card.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: r.left + 5, clientY: r.top + 5 })); })(); 0")
    time.sleep(0.5)
    peek = app.js("(() => { const p = document.querySelector('#palette .iv-peek'); return [p.querySelector('.iv-title').textContent, Boolean(p.querySelector('.iv-look img')), p.textContent.includes('Insert')]; })()")
    check(peek == ["Timeline", True, True], f"the preview should show the block, its name and Insert: {peek}")
    best = app.js("['figure', 'photo', 'note', 'sql'].map((term) => (insertFind(insertItems(), term, 6)[0] || {}).label)")
    check(best[:3] == ["Image", "Image", "Note box"] and best[3], f"common words should find the plain block first: {best}")
    app.js("conceal(document.getElementById('palette')); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_comment_card_stays_above_the_dock(app):
    app.fresh()
    pick(app, "In 1801", "iron furnaces")
    app.js("(() => { const s = document.querySelector('#scroll'); const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from).top; s.scrollTop += at - (document.querySelector('#dock').getBoundingClientRect().top - 60); })(); 0")
    time.sleep(0.6)
    app.js("flowNoteAdd(); 0")
    time.sleep(1.6)
    boxes = app.js("(() => { const card = NOTES.cards.get(FLOW.noteOn).el.getBoundingClientRect(); const dock = document.querySelector('#dock').getBoundingClientRect(); return [card.right > dock.left && card.left < dock.right, card.bottom, dock.top]; })()")
    check(not boxes[0] or boxes[1] <= boxes[2] + 1, f"a new comment should not open under the dock: {boxes}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_messages_read_well_in_every_theme(app):
    app.fresh()
    weak = []
    before = app.js("UI.theme")
    for theme in THEMES:
        app.js(f"UI.theme = {json.dumps(theme)}; applyAppearance(); toast('Saved'); 0")
        time.sleep(0.5)
        ratio = app.js(CONTRAST + "('#toast')")
        if ratio < 4.5:
            weak.append(f"{theme or 'periwinkle'} {ratio:.2f}")
    app.js(f"UI.theme = {json.dumps(before)}; applyAppearance(); conceal(document.getElementById('toast')); 0")
    check(not weak, f"messages need contrast of 4.5 or more: {weak}")


TESTS = [
    test_right_click_starts_with_a_strip_and_cites_after_the_words,
    test_size_box_shows_the_real_size,
    test_word_limit_lives_in_the_document,
    test_heading_menu_is_short_and_more_holds_the_rest,
    test_page_stands_still_for_the_outline,
    test_outline_has_one_name_and_shows_tabs_only_when_there_are_two,
    test_a_new_tab_opens_at_its_top_while_the_page_is_moving,
    test_insert_opens_on_the_most_used_blocks,
    test_comment_card_stays_above_the_dock,
    test_messages_read_well_in_every_theme,
]


def main():
    words = sys.argv[1:]
    app = App()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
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
