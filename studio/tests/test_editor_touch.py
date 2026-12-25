import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

STUDIO = Path(__file__).resolve().parent.parent
OWNED = ["flow-toolbar.js", "flow-insert.js", "flow-view.js", "flow-blocks.js", "flow-writing.js", "floatbar.js", "context.js", "comments.js"]

CHROME_TOP = "Math.min(...['statusPill', 'dock'].map((id) => document.getElementById(id)).filter((el) => el && !el.hidden && el.getClientRects().length).map((el) => el.getBoundingClientRect().top))"
SLASH_GAP = "(() => { const s = FLOW.slash; if (!s) return null; const c = FLOW.editor.view.coordsAtPos(s.from); const b = s.box.getBoundingClientRect(); return Math.round(s.box.classList.contains('up') ? c.top - b.bottom : b.top - c.bottom); })()"
POP_GAP = "(() => { const p = FLOW.pop; if (!p) return null; const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); const b = p.getBoundingClientRect(); return Math.round(p.classList.contains('up') ? c.top - b.bottom : b.top - c.bottom); })()"


def source(name):
    return (STUDIO / name).read_text(encoding="utf-8")


def new_line(app, start="Newcomen"):
    app.caret_to_paragraph(start)
    time.sleep(0.3)
    app.browser.key("Enter")
    time.sleep(0.3)


def close_slash(app):
    app.browser.key("Escape")
    app.js("(() => { const ed = FLOW.editor; const { $from } = ed.state.selection; const text = $from.parent.textBetween(0, $from.parentOffset); const m = text.match(/\\/[\\w-]*$/); if (m) ed.view.dispatch(ed.state.tr.delete($from.pos - m[0].length, $from.pos)); })()")


def right_click_word(app, start):
    app.caret_to_paragraph(start)
    time.sleep(0.4)
    return app.js(
        f"""(() => {{ const ed = FLOW.editor; let at = null;
        ed.state.doc.descendants((n, p) => {{ if (at === null && n.type.name === 'paragraph' && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) at = p + 4; }});
        const c = ed.view.coordsAtPos(at); const x = c.left; const y = (c.top + c.bottom) / 2;
        document.elementFromPoint(x, y).dispatchEvent(new MouseEvent('contextmenu', {{ bubbles: true, cancelable: true, clientX: x, clientY: y, button: 2 }}));
        return [...openMenu.node.querySelectorAll('.menu-list button')].map((b) => b.title || b.textContent); }})()"""
    )


def test_popups_measure_the_real_bottom_chrome():
    bad = [name for name in OWNED if re.search(r"getElementById\('statusbar'\)[^;]*getBoundingClientRect", source(name))]
    check(not bad, f"popups must stop above the status pill and dock (use flowFloor), not the old status bar: {bad}")
    check("flowFloor()" in source("flow-insert.js"), "the slash menu should stop above the bottom pills")


def test_context_menu_escape_returns_to_the_page(app):
    app.fresh()
    labels = right_click_word(app, "Newcomen")
    check("Comment (Ctrl+Alt+M)" in labels and "Link (Ctrl+K)" in labels, f"Comment and Link should show their shortcuts: {labels}")
    time.sleep(0.4)
    app.browser.key("Escape")
    time.sleep(0.4)
    check(app.js("FLOW.editor.view.hasFocus()"), "closing the context menu should hand the caret back to the page")
    before = app.js("FLOW.editor.state.doc.textContent")
    app.browser.type("x")
    time.sleep(0.3)
    check(app.js("FLOW.editor.state.doc.textContent") != before, "typing straight after closing the context menu should reach the page")
    app.js("FLOW.editor.commands.undo(); 0")


def test_slash_menu_clears_the_bottom_pills(app):
    app.fresh()
    app.js("document.querySelector('#scroll').scrollTop = 0; 0")
    for start in ["Newcomen", "The consequence", "Early mechanised"]:
        new_line(app, start)
        app.js("(() => { const s = document.querySelector('#scroll'); const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); s.scrollTop += c.bottom - (innerHeight - 260); })()")
        time.sleep(0.5)
        app.browser.type("/")
        app.wait("!!FLOW.slash", 5, "the slash menu")
        time.sleep(0.5)
        bottom = app.js("FLOW.slash.box.getBoundingClientRect().bottom")
        floor = app.js(CHROME_TOP)
        close_slash(app)
        app.browser.key("Backspace")
        time.sleep(0.2)
        check(bottom <= floor + 0.5, f"the slash menu should end above the bottom pills ({bottom} > {floor}) after {start!r}")


def test_slash_menu_and_link_box_follow_the_page(app):
    app.fresh()
    new_line(app)
    app.browser.type("/")
    app.wait("!!FLOW.slash", 5, "the slash menu")
    time.sleep(0.5)
    before = app.js(SLASH_GAP)
    app.js("document.querySelector('#scroll').scrollTop += 90; 0")
    time.sleep(0.3)
    after = app.js(SLASH_GAP)
    check(before is not None and after is not None and abs(after - before) <= 2, f"the slash menu should stay with its line while the page scrolls ({before} -> {after})")
    close_slash(app)
    app.browser.key("Backspace")
    time.sleep(0.2)
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const at = FLOW.editor.state.selection.from; FLOW.editor.commands.setTextSelection({ from: at - 12, to: at - 4 }); })()")
    time.sleep(0.3)
    app.js("flowLinkPop(flowCaretAnchor()); 0")
    time.sleep(0.5)
    before = app.js(POP_GAP)
    app.js("document.querySelector('#scroll').scrollTop -= 90; 0")
    time.sleep(0.3)
    after = app.js(POP_GAP)
    check(before is not None and after is not None and abs(after - before) <= 2, f"the link box should stay with its words while the page scrolls ({before} -> {after})")
    app.js("document.querySelector('#scroll').scrollTop += 700; 0")
    time.sleep(0.3)
    clear = app.js("FLOW.pop.getBoundingClientRect().top - document.getElementById('fbar').getBoundingClientRect().bottom")
    check(clear >= 0, f"the link box should never ride over the toolbar ({clear}px)")
    app.js("flowPopClose(); 0")


def test_slash_puts_text_types_first(app):
    app.fresh()
    new_line(app)
    expect = {"he": "Heading", "li": "Bulleted list", "q": "Quote", "t": "Text"}
    for term, first in expect.items():
        app.browser.type("/" + term)
        app.wait(f"!!FLOW.slash && FLOW.slash.term === {json.dumps(term)}", 5, f"the slash menu for {term}")
        time.sleep(0.2)
        got = app.js("FLOW.slash.list[0].label")
        close_slash(app)
        time.sleep(0.2)
        check(got == first, f"/{term} should offer {first} first, got {got}")


def test_two_comments_on_the_same_words_both_show(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const at = FLOW.editor.state.selection.from; FLOW.editor.commands.setTextSelection({ from: at - 30, to: at - 20 }); })()")
    pick = app.js("[FLOW.editor.state.selection.from, FLOW.editor.state.selection.to]")
    for text in ["First thought", "Second thought"]:
        app.js(f"FLOW.editor.commands.setTextSelection({{ from: {pick[0]}, to: {pick[1]} }}); flowNoteAdd(); 0")
        time.sleep(0.5)
        app.js(f"(() => {{ const note = NOTES.all[NOTES.all.length - 1]; note.text = {json.dumps(text)}; delete note.fresh; notesWriteSoon(); }})()")
        app.js("notesFocus(null); 0")
        time.sleep(0.6)
    cards = app.js("[...document.querySelectorAll('.note-card')].filter((c) => !c.classList.contains('away') && !c.classList.contains('note-going')).map((c) => { const r = c.getBoundingClientRect(); return [c.dataset.id, Math.round(r.top), Math.round(r.bottom)]; })")
    check(len(cards) == 2, f"both comments on the same words should have a card: {cards}")
    cards.sort(key=lambda card: card[1])
    check(cards[1][1] >= cards[0][2], f"the two cards should stack, not overlap: {cards}")


def test_closing_find_leaves_the_match_selected(app):
    app.fresh()
    app.caret_to_paragraph("The consequence was")
    app.js("flowFindOpen(false)")
    app.js("(() => { const i = document.querySelector('#ffind .ffind-in'); i.value = 'steam'; i.dispatchEvent(new Event('input')); })()")
    time.sleep(0.3)
    match = app.js("(() => { const s = FLOW_FIND_KEY.getState(FLOW.editor.state); return [s.matches[s.index].from, s.matches[s.index].to]; })()")
    app.browser.key("Escape")
    time.sleep(0.4)
    picked = app.js("[FLOW.editor.state.selection.from, FLOW.editor.state.selection.to]")
    check(picked == match, f"Escape from find should leave the found word selected, like Docs and Pages ({picked} != {match})")
    check(app.js("FLOW.editor.view.hasFocus()"), "the page should have the caret after find closes")


def test_pressing_the_grip_hides_its_tooltip(app):
    app.fresh()
    app.caret_to_paragraph("The consequence was")
    time.sleep(0.3)
    spot = app.js("(() => { const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); return [c.left + 40, (c.top + c.bottom) / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.4)
    grip = app.js("(() => { const g = document.querySelector('.flow-handle .fh-grip'); const r = g.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": grip[0], "y": grip[1]})
    app.wait("!document.querySelector('#tip').hidden && !document.querySelector('#tip').classList.contains('leaving')", 5, "the grip tooltip")
    app.browser.click(grip[0], grip[1])
    time.sleep(0.4)
    check(app.js("!!FLOW.pop"), "clicking the grip should open the block menu")
    check(app.js("document.querySelector('#tip').hidden || document.querySelector('#tip').classList.contains('leaving')"), "the grip tooltip should not cover the block menu")
    app.js("flowPopClose(); 0")


HOVER_EASED = r"""((files) => {
  const watched = ['color', 'background-color', 'box-shadow', 'opacity', 'transform', 'translate', 'scale', 'border-top-color'];
  const out = [];
  [...document.styleSheets].filter((sheet) => files.some((name) => (sheet.href || '').split('?')[0].endsWith('/' + name))).forEach((sheet) => {
    const walk = (rules) => [...rules].forEach((rule) => {
      if (rule.cssRules && !rule.selectorText) return walk(rule.cssRules);
      if (!rule.selectorText || !/:hover/.test(rule.selectorText)) return;
      rule.selectorText.replace(/:where\(:not\((?:[^()]|\([^()]*\))*\)\)/g, '').split(',').filter((part) => part.includes(':hover')).forEach((part) => {
        const base = part.replace(/:hover/g, '').trim();
        let els = [];
        try { els = [...document.querySelectorAll(base)].filter((el) => el.getClientRects().length); } catch (error) { return; }
        const changed = watched.filter((name) => rule.style.getPropertyValue(name));
        els.slice(0, 3).forEach((el) => {
          const style = getComputedStyle(el);
          const props = style.transitionProperty.split(',').map((x) => x.trim());
          const times = style.transitionDuration.split(',').map((x) => parseFloat(x));
          const eased = (name) => props.some((prop, i) => (prop === 'all' || prop === name || (name === 'border-top-color' && prop === 'border-color')) && times[i % times.length] > 0);
          changed.filter((name) => !eased(name)).forEach((name) => out.push(`${base} ${name}`));
        });
      });
    });
    walk(sheet.cssRules);
  });
  return [...new Set(out)];
})"""


def test_hover_changes_are_eased(app):
    app.fresh()
    app.caret_to_paragraph("The consequence was")
    time.sleep(0.4)
    spot = app.js("(() => { const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); return [c.left + 40, (c.top + c.bottom) / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.4)
    scan = f"{HOVER_EASED}({json.dumps(['flow.css', 'floatbar.css', 'comments.css'])})"
    bad = app.js(scan)
    new_line(app, "The consequence was")
    app.browser.type("/")
    app.wait("!!FLOW.slash", 5, "the slash menu")
    time.sleep(0.4)
    bad += app.js(scan)
    close_slash(app)
    app.js("document.querySelector('#fbar .fcaret').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); 0")
    time.sleep(0.5)
    bad += app.js(scan)
    app.js("flowPopClose(); 0")
    check(not bad, f"hover changes in the writing surface should ease, not jump: {bad}")


def test_escape_after_the_plus_leaves_a_clean_line(app):
    app.fresh()
    app.caret_to_paragraph("The consequence was")
    time.sleep(0.3)
    spot = app.js("(() => { const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); return [c.left + 40, (c.top + c.bottom) / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.4)
    before = app.js("FLOW.editor.state.doc.childCount")
    app.js("document.querySelector('.flow-handle .fh-btn:not(.fh-grip)').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); 0")
    app.wait("!!FLOW.slash", 5, "the slash menu from the plus")
    time.sleep(0.3)
    app.browser.key("Escape")
    time.sleep(0.4)
    line = app.js("FLOW.editor.state.selection.$from.parent.textContent")
    check(app.js("FLOW.editor.state.doc.childCount") == before + 1, "the plus should add a line below")
    check(line == "", f"Escape should leave the new line empty, not a stray slash: {line!r}")
    check(app.js("!FLOW.slash"), "the menu should be shut")


STATIC = [test_popups_measure_the_real_bottom_chrome]
LIVE = [
    test_context_menu_escape_returns_to_the_page,
    test_slash_menu_clears_the_bottom_pills,
    test_slash_menu_and_link_box_follow_the_page,
    test_slash_puts_text_types_first,
    test_two_comments_on_the_same_words_both_show,
    test_closing_find_leaves_the_match_selected,
    test_pressing_the_grip_hides_its_tooltip,
    test_hover_changes_are_eased,
    test_escape_after_the_plus_leaves_a_clean_line,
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
