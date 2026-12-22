import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from test_write_trust import lengthen

WORDS = 8000

COUNT = """(() => {
  window.__calls = {};
  ['flowFitBatch', 'flowFitPages', 'flowDocFrom', 'flowSpellBuild'].forEach((name) => {
    const f = window[name];
    if (typeof f !== 'function' || f.__counted) return;
    window[name] = function () { __calls[name] = (__calls[name] || 0) + 1; return f.apply(this, arguments); };
    window[name].__counted = true;
  });
  return 1;
})()"""


def open_long(app):
    app.fresh()
    lengthen(app.essay, WORDS)
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("FLOW.on && !!FLOW.editor && FLOW.editor.state.doc.textContent.split(/\\s+/).length > 7000", 60, "the long document to open")
    app.settled(180)
    time.sleep(1)


def paragraph_on(app, page):
    return app.js(f"""(() => {{
      let k = 0, found = null;
      FLOW.editor.state.doc.forEach((node) => {{
        if (!flowNodeLines(node).length) return;
        const rects = FLOW.lastRects[k] || [];
        k += 1;
        if (found === null && node.type.name === 'paragraph' && rects.length && rects[0].page >= {page}) found = node.textContent.slice(0, 30);
      }});
      return found;
    }})()""")


def test_a_rebuild_keeps_every_unchanged_page_gap(app):
    open_long(app)
    kept = app.js("""(() => {
      const before = new Set(FLOW.gaps.map((gap) => gap.el));
      FLOW.pageSign = null;
      flowAfterRender(S.source);
      const after = FLOW.gaps.map((gap) => gap.el);
      return { total: after.length, kept: after.filter((el) => before.has(el)).length, live: after.filter((el) => el.isConnected).length };
    })()""")
    check(kept["total"] > 100, f"a long document should have many page gaps: {kept}")
    check(kept["kept"] == kept["total"], f"rebuilding unchanged pages should keep every gap element instead of recreating them: {kept}")
    check(kept["live"] == kept["total"], f"every page gap should stay in the page: {kept}")


def test_unchanged_figures_and_styles_are_not_redrawn(app):
    open_long(app)
    touched = app.js("""(() => {
      const views = [...FLOW.root.querySelectorAll('.fb .fb-view')];
      const first = views.map((view) => view.firstChild);
      const look = document.getElementById('flow-look');
      let writes = 0;
      const watch = new MutationObserver((list) => { writes += list.length; });
      watch.observe(look, { childList: true, characterData: true, subtree: true });
      watch.observe(FLOW.root, { attributes: true, attributeFilter: ['style', 'class'] });
      flowAfterRender(S.source);
      const records = watch.takeRecords().length;
      watch.disconnect();
      return { figures: views.length, redrawn: views.filter((view, i) => view.firstChild !== first[i]).length, writes: writes + records };
    })()""")
    check(touched["figures"] > 3, f"the document should have figures: {touched}")
    check(touched["redrawn"] == 0, f"a render with no changes should not redraw any figure: {touched}")
    check(touched["writes"] == 0, f"a render with no changes should not rewrite the document styles: {touched}")


def test_opening_builds_the_document_once_and_spells_later(app):
    app.fresh()
    lengthen(app.essay, WORDS)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20)
    time.sleep(1)
    app.js(COUNT)
    app.js("""(() => {
      __calls = {};
      const load = flowLoad;
      window.__atLoad = null;
      flowLoad = function () { const r = load.apply(this, arguments); window.__atLoad = Object.assign({}, __calls); flowLoad = load; return r; };
      return 1;
    })()""")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("FLOW.on && !!FLOW.editor && FLOW.editor.state.doc.textContent.length > 20000 && !!window.__atLoad", 60, "the long document to open")
    sync = app.js("window.__atLoad")
    check(sync.get("flowDocFrom", 0) == 1, f"opening should build the document once, not twice: {sync}")
    check(sync.get("flowSpellBuild", 0) == 0, f"spelling should be built after the document shows, not inside the opening task: {sync}")
    app.settled(180)
    later = app.js("Object.assign({}, __calls)")
    check(later.get("flowSpellBuild", 0) >= 1, f"spelling should still be built once the document is open: {later}")


def test_a_long_document_at_rest_needs_no_extra_space(app):
    open_long(app)
    time.sleep(1.5)
    app.js("FLOW.pageSign = null; FLOW.gaps = null; flowAfterRender(S.source); 0")
    added = app.js("[...(FLOW.spillSeen || [])].map((el) => Math.round(parseFloat(el.style.height) || 0)).filter((height) => height > 8)")
    check(not added, f"pages that match the print should not get blank space: {added}")


def test_moving_every_page_break_fits_in_a_few_passes(app):
    open_long(app)
    start = paragraph_on(app, 1)
    check(start, "a paragraph on page 1 should exist")
    app.caret_to_paragraph(start)
    time.sleep(0.8)
    app.js(COUNT)
    app.js("__calls = {}; 0")
    app.js("(() => { const ed = FLOW.editor; ed.chain().focus().insertContentAt(ed.state.selection.from, '<p>' + 'Canals and mills pushed every later page down by a few lines. '.repeat(6) + '</p>').run(); return 1; })()")
    app.wait("S.lastSent === S.source && !S.dirty && !S.building", 120, "the edit to render")
    time.sleep(1.5)
    calls = app.js("Object.assign({}, __calls)")
    check(calls.get("flowFitBatch", 0) < 80, f"moving every page break should refit in a few batched passes, not gap by gap: {calls}")
    tops = """(() => {
      const base = FLOW.sheet.getBoundingClientRect().top;
      const zoom = flowSeenZoom();
      const out = [];
      FLOW.editor.state.doc.forEach((node, offset) => {
        const dom = FLOW.editor.view.nodeDOM(offset);
        if (dom && dom.nodeType === 1) out.push((dom.getBoundingClientRect().top - base) / zoom);
      });
      return out;
    })()"""
    kept = app.js(tops)
    app.js("FLOW.pageSign = null; FLOW.gaps = null; flowAfterRender(S.source); 0")
    time.sleep(0.5)
    fresh = app.js(tops)
    worst = max(abs(a - b) for a, b in zip(kept, fresh))
    check(len(kept) == len(fresh) and worst <= 1, f"keeping unchanged gaps must place every block exactly where a rebuild from scratch does, worst difference {worst:.1f}px")


BLOCKED = """(() => {
  window.BLOCK = { worst: 0, last: performance.now() };
  clearInterval(window.BLOCK_TIMER);
  window.BLOCK_TIMER = setInterval(() => { const now = performance.now(); BLOCK.worst = Math.max(BLOCK.worst, now - BLOCK.last); BLOCK.last = now; }, 20);
  return 1;
})()"""

SPOTS = "JSON.stringify(FLOW.gaps.filter((gap) => gap.el.isConnected).map((gap) => Math.round((gap.el.getBoundingClientRect().bottom - FLOW.sheet.getBoundingClientRect().top) / 4)))"


def test_leaving_a_long_document_never_freezes_the_app(app):
    open_long(app)
    before = json.loads(app.js(SPOTS))
    for name, leave, there in (
        ("Think", "modeSet('think'); 0", "modeNow() === 'think'"),
        ("Proof", "modeSet('proof'); 0", "modeNow() === 'proof'"),
        ("Write", "modeSet('write'); 0", "modeNow() === 'write' && !!FLOW.sheet.getClientRects().length"),
        ("Home", "goHome(); 0", "document.documentElement.classList.contains('home')"),
    ):
        app.js(BLOCKED)
        app.js(leave)
        app.wait(there, 60, f"{name} to show")
        time.sleep(1.5)
        worst = app.js("BLOCK.worst")
        check(worst < 1500, f"going to {name} blocked the app for {worst / 1000:.1f} s")
        if name == "Write":
            app.settled(60)
            after = json.loads(app.js(SPOTS))
            off = sum(abs(a - b) > 1 for a, b in zip(before, after)) + abs(len(before) - len(after))
            check(off == 0, f"{off} page gaps moved after a visit to Think and Proof")
    app.js("clearInterval(BLOCK_TIMER); 0")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("FLOW.on && !!FLOW.editor && !!FLOW.sheet.getClientRects().length", 60, "the document to open again")
    app.settled(180)
    time.sleep(1)
    after = json.loads(app.js(SPOTS))
    off = sum(abs(a - b) > 1 for a, b in zip(before, after)) + abs(len(before) - len(after))
    check(off == 0, f"{off} page gaps moved after going Home and back")


TESTS = [
    test_a_rebuild_keeps_every_unchanged_page_gap,
    test_unchanged_figures_and_styles_are_not_redrawn,
    test_opening_builds_the_document_once_and_spells_later,
    test_a_long_document_at_rest_needs_no_extra_space,
    test_moving_every_page_break_fits_in_a_few_passes,
    test_leaving_a_long_document_never_freezes_the_app,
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
