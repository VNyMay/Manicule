import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

os.environ["MANICULE_REVEAL"] = "off"

from e2e import App, files_close, files_go, files_open

WIDE = {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False}


def size(app, width, height=760):
    app.browser.send("Emulation.setDeviceMetricsOverride", dict(WIDE, width=width, height=height))
    time.sleep(0.6)


def bench(app, name):
    folder = app.essays / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    return folder


def test_filter_tabs_fit_or_fold_into_a_menu(app):
    app.fresh()
    folder = bench(app, "Filter bench")
    (folder / "photo.png").write_bytes(b"x")
    (folder / "notes.txt").write_text("Notes\n\nA line.\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, folder)
        fits = app.js("(() => { const seg = FV.ui.filter.seg; return [FV.ui.filter.classList.contains('tight'), seg.scrollWidth - seg.clientWidth, getComputedStyle(FV.ui.filter.drop).display]; })()")
        assert fits[0] is False and fits[1] <= 1 and fits[2] == "none", f"every filter tab should show in full at 1280 px: {fits}"
        clipped = app.js("(() => { const box = FV.ui.filter.seg.getBoundingClientRect(); return [...FV.ui.filter.seg.querySelectorAll('button')].filter((b) => b.getBoundingClientRect().right > box.right + 0.5).map((b) => b.textContent); })()")
        assert not clipped, f"no filter tab may be cut off: {clipped}"
        size(app, 760, 900)
        app.wait("FV.ui.filter.classList.contains('tight')", 5, "the filter to fold into a menu")
        shown = app.js("[getComputedStyle(FV.ui.filter.seg).display, getComputedStyle(FV.ui.filter.drop).display, FV.ui.filter.drop.textContent.trim()]")
        assert shown[0] == "none" and shown[1] != "none" and shown[2] == "All types", f"a narrow window shows one type menu: {shown}"
        app.js("FV.ui.filter.drop.click(); 0")
        app.wait("!!document.querySelector('.menu')", 5, "the type menu")
        app.js("[...document.querySelectorAll('.menu button')].find((b) => b.textContent.trim() === 'Images').click(); 0")
        app.wait("FV.filter === 'Images'", 5, "the menu to filter")
        synced = app.js("[FV.shown.map((item) => item.name), FV.ui.filter.seg.querySelector('button.on').textContent.trim(), FV.ui.filter.drop.textContent.trim()]")
        assert synced[0] == ["photo.png"] and synced[1] == "Images" and synced[2] == "Images", f"the menu and the tabs should agree: {synced}"
        size(app, 1280)
        app.wait("!FV.ui.filter.classList.contains('tight')", 5, "the tabs to come back")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, 1280)
        shutil.rmtree(folder, ignore_errors=True)


def test_narrow_files_keep_close_and_the_current_folder(app):
    app.fresh()
    folder = bench(app, "Narrow bench")
    deep = folder / "Second level" / "Third level" / "Budget"
    deep.mkdir(parents=True)
    (deep / "plan.txt").write_text("Plan\n\nA line.\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, deep)
        for width in (1280, 1024, 860, 760, 640):
            size(app, width, 800)
            app.wait("Math.abs(FV.ui.crumbs.clientWidth - (FV.ui.crumbWidth || 0)) < 1", 5, f"the crumbs to refit at {width}")
            state = app.js(
                """(() => {
                  const sheet = FV.ui.sheet.getBoundingClientRect();
                  const close = FV.ui.close.getBoundingClientRect();
                  const here = FV.ui.crumbs.querySelector('.fp-crumb.here .fp-crumb-text');
                  return { bar: FV.ui.bar.scrollWidth - FV.ui.bar.clientWidth, close: close.right <= sheet.right + 0.5 && close.width > 0, here: here ? here.scrollWidth - here.clientWidth : -1, name: here ? here.textContent : '' };
                })()"""
            )
            assert state["bar"] <= 1, f"the bar should never overflow at {width} px: {state}"
            assert state["close"], f"Close should stay on screen at {width} px: {state}"
            assert state["name"] == "Budget" and state["here"] <= 1, f"the open folder should read in full at {width} px: {state}"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, 1280)
        shutil.rmtree(folder, ignore_errors=True)


CRUMB_CUT = """(() => {
  const here = document.querySelector('%s .fp-crumb.here .fp-crumb-text');
  if (!here) return { name: '', cut: 99 };
  const range = document.createRange();
  range.selectNodeContents(here);
  const crumbs = here.closest('.fp-crumbs');
  const shown = [...crumbs.children].filter((el) => el.matches('.fp-crumb')).length;
  return { name: here.textContent, cut: range.getBoundingClientRect().width - here.getBoundingClientRect().width, shown, search: (crumbs.parentNode.querySelector('.fp-search') || here).getBoundingClientRect().width };
})()"""


def crumb_sweep(app, where, settle, deep):
    cut = []
    for ui in (1, 1.12, 1.25):
        app.js(f"UI.size = {ui}; applyAppearance(); 0")
        for width in range(1000, 1501, 12):
            app.browser.send("Emulation.setDeviceMetricsOverride", dict(WIDE, width=width, height=820))
            app.wait(settle, 5, f"the crumbs to refit at {width}")
            state = app.js(CRUMB_CUT % where)
            if state["name"] != deep.name or state["cut"] > 0.01:
                cut.append((ui, width, state))
    app.js("UI.size = 1.12; applyAppearance(); 0")
    return cut


def test_the_open_folder_name_is_never_cut(app):
    app.fresh()
    folder = bench(app, "mc crumb bench")
    deep = folder / "essays and drafts" / "Benchmarks"
    deep.mkdir(parents=True)
    (deep / "plan.txt").write_text("Plan\n\nA line.\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, deep)
        settle = "(() => { const c = FV.ui.crumbs; return !!c.querySelector('.fp-crumb.here') && Math.abs(c.clientWidth - (FV.ui.crumbWidth || 0)) < 1; })()"
        cut = crumb_sweep(app, ".fv-back", settle, deep)
        assert not cut, f"the open folder in Files must read in full: {cut[:4]} ({len(cut)} cut)"
        files_close(app)
        app.js(f"localStorage.setItem('studio.pick.image', {json.dumps(str(deep))}); chooseFiles({{ accept: 'image/*', purpose: 'image' }}); 0")
        app.wait("FP.node && FP.listing", 10, "the picker")
        settle = "(() => { const c = FP.ui.crumbs; return !!c.querySelector('.fp-crumb.here') && Math.abs(c.clientWidth - (FP.ui.crumbWidth || 0)) < 1; })()"
        cut = crumb_sweep(app, ".fp-back", settle, deep)
        assert not cut, f"the open folder in the picker must read in full: {cut[:4]} ({len(cut)} cut)"
        app.browser.key("Escape")
        app.wait("!FP.node", 5, "the picker to close")
        assert app.errors() == "[]", app.errors()
    finally:
        app.js("UI.size = 1.12; applyAppearance(); 0")
        size(app, 1280)
        shutil.rmtree(folder, ignore_errors=True)


def test_list_view_thumbnails_show_the_document(app):
    app.fresh()
    folder = bench(app, "List thumbs")
    (folder / "Story.txt").write_text("A story\n\nThe first line of the story runs on.\n\nThe second line follows it.\n", encoding="utf-8")
    (folder / "Sums.csv").write_text("Item,Cost\nBread,2\nMilk,1\nEggs,3\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, folder)
        app.js("fvViewPick('list'); 0")
        app.wait("FV.cards.every((card) => card.querySelector('.fp-page.in, .fp-tablewrap.in'))", 15, "the list thumbnails to load")
        time.sleep(0.4)
        art = app.js(
            """FV.cards.map((card) => {
              const thumb = card.querySelector('.fp-thumb');
              const ink = [...thumb.querySelectorAll('.fp-page-line, .fp-page-title, .fp-mini td, .fp-mini th')].filter((el) => getComputedStyle(el).display !== 'none' && el.getBoundingClientRect().height > 0);
              const page = thumb.querySelector('.fp-page, .fp-mini').getBoundingClientRect();
              return [card.item.name, ink.length, Math.round(page.width), Math.round(page.height)];
            })"""
        )
        assert all(row[1] >= 3 and row[2] >= 16 and row[3] >= 14 for row in art), f"list thumbnails should draw the real page, not a blank: {art}"
        app.js("fvViewPick('grid'); 0")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_selection_glow_lands_on_the_card_and_fades_in(app):
    app.fresh()
    folder = bench(app, "Glow bench")
    for name in ("One", "Two", "Three", "Four", "Five"):
        (folder / name).mkdir()
    (folder / "Four" / "inside.txt").write_text("Inside\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, folder / "Four")
        files_go(app, folder)
        app.wait("FV.focus >= 0 && FV.ui.glow.classList.contains('shown')", 5, "the folder we came from to be selected")
        time.sleep(0.8)
        gap = app.js("(() => { const g = FV.ui.glow.getBoundingClientRect(); const c = FV.cards[FV.focus].getBoundingClientRect(); return [g.left - c.left, g.top - c.top, g.width - c.width, g.height - c.height].map((n) => Math.abs(Math.round(n))); })()")
        assert max(gap) <= 1, f"the selection should sit exactly on its card once the grid settles: {gap}"
        app.js("fvFocus(-1); 0")
        time.sleep(0.4)
        app.js("fvFocus(1, { select: true }); 0")
        fading = app.js("FV.ui.glow.getAnimations().some((a) => a.transitionProperty === 'opacity')")
        assert fading, "a fresh selection should fade in, not pop"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_filtered_out_cards_fade_instead_of_vanishing(app):
    app.fresh()
    folder = bench(app, "Leave bench")
    for name in ("a.txt", "b.txt", "c.txt"):
        (folder / name).write_text("Words\n", encoding="utf-8")
    (folder / "photo.png").write_bytes(b"x")
    try:
        files_open(app)
        files_go(app, folder)
        app.js("FV.ui.filter.seg.querySelectorAll('button')[1].click(); 0")
        leaving = app.js("[...FV.ui.grid.querySelectorAll('.fp-gone')].map((card) => [card.querySelector('.fp-name').textContent, card.getAnimations().length, card.getAttribute('aria-hidden')])")
        assert sorted(row[0] for row in leaving) == ["a", "b", "c"] and all(row[1] and row[2] == "true" for row in leaving), f"filtered cards should fade where they stood: {leaving}"
        app.wait("!FV.ui.grid.querySelector('.fp-gone')", 3, "the fading cards to leave")
        assert app.js("FV.cards.map((card) => card.item.name)") == ["photo.png"], app.js("FV.cards.map((card) => card.item.name)")
        app.js("FV.ui.filter.seg.querySelectorAll('button')[0].click(); 0")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_recent_has_no_name_sorting_and_no_zero_counts(app):
    app.fresh()
    folder = bench(app, "Counts bench")
    (folder / "only.txt").write_text("Only\n", encoding="utf-8")
    try:
        files_open(app)
        app.js("fvViewPick('list'); 0")
        files_go(app, "recent:")
        hidden = app.js("[getComputedStyle(FV.ui.head).display, getComputedStyle(FV.ui.sort).display]")
        assert hidden == ["none", "none"], f"Recent keeps its own order, so no name sorting shows: {hidden}"
        files_go(app, folder)
        app.js("fvFocus(-1); 0")
        app.wait("FV.ui.pmeta.textContent.length > 0", 5, "the folder facts")
        facts = app.js("FV.ui.pmeta.textContent")
        assert facts == "1 file", f"counts should skip what is not there: {facts!r}"
        shown = app.js("[getComputedStyle(FV.ui.head).display, getComputedStyle(FV.ui.sort).display]")
        assert shown[0] == "flex" and shown[1] != "none", f"real folders sort again: {shown}"
        app.js("fvViewPick('grid'); 0")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_tab_switches_and_folds_are_eased(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    app.js("tabsAdd()")
    app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the new tab name to be editable")
    app.browser.key("Enter")
    app.settled()
    app.wait("document.querySelectorAll('#outline .tab-row').length >= 2", 5, "two tabs")
    app.js("tabsOpen(0)")
    rows = app.js("[...document.querySelectorAll('#outline .tab-row')].map((r) => [r.classList.contains('now'), r.classList.contains('arrive'), r.classList.contains('leave'), r.getAnimations().map((a) => a.animationName).join(',')])")
    now = [row for row in rows if row[0]]
    gone = [row for row in rows if row[2]]
    assert now and now[0][1] and "tab-arrive" in now[0][3], f"the opened tab should ease into its highlight: {rows}"
    assert gone and "tab-leave" in gone[0][3], f"the tab we left should ease out: {rows}"
    app.js("tabsAdd(0)")
    app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the sub tab name to be editable")
    app.browser.key("Enter")
    app.settled()
    app.wait("!!document.querySelector('#outline .tab-twist:not(.none)')", 5, "a fold arrow")
    app.js("document.querySelector('#outline .tab-twist:not(.none)').click()")
    turned = app.js("(() => { const t = document.querySelector('#outline .tab-twist:not(.none)'); return [t.className, t.getAnimations().map((a) => a.animationName).join(',')]; })()")
    assert "closed" in turned[0] and "tab-shut" in turned[1], f"folding a tab should turn the arrow, not snap it: {turned}"
    assert app.errors() == "[]", app.errors()


def test_glow_keeps_sliding_while_the_grid_grows(app):
    app.fresh()
    folder = bench(app, "Glow slide bench")
    for index in range(8):
        (folder / f"note {index}.txt").write_text("Words\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, folder)
        app.js("fvFocus(0, { instant: true }); 0")
        time.sleep(0.4)
        sliding = app.js(
            """new Promise((done) => {
              fvFocus(5, { scroll: false });
              requestAnimationFrame(() => {
                const tall = FV.ui.grid.offsetHeight;
                FV.ui.grid.style.height = `${tall + 400}px`;
                requestAnimationFrame(() => requestAnimationFrame(() => {
                  const moving = FV.ui.glow.getAnimations().filter((anim) => anim.transitionProperty === 'transform').length;
                  const grew = FV.ui.grid.offsetHeight - tall;
                  FV.ui.grid.style.height = '';
                  done([moving, grew]);
                }));
              });
            })"""
        )
        assert sliding[1] > 300 and sliding[0], f"a grid that only grows taller must not snap the glow to its end: {sliding}"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_calm_filtering_fades_cards_out(app):
    app.fresh()
    folder = bench(app, "Calm leave bench")
    for name in ("a.txt", "b.txt"):
        (folder / name).write_text("Words\n", encoding="utf-8")
    (folder / "photo.png").write_bytes(b"x")
    app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    try:
        files_open(app)
        files_go(app, folder)
        app.js("FV.ui.filter.seg.querySelectorAll('button')[1].click(); 0")
        leaving = app.js("[...FV.ui.grid.querySelectorAll('.fp-gone')].map((card) => card.getAnimations().map((anim) => anim.effect.getKeyframes().map((frame) => Object.keys(frame).filter((key) => !['offset', 'easing', 'composite', 'computedOffset'].includes(key)).sort().join('+')).join(',')))")
        assert len(leaving) == 2 and all(row == ["opacity,opacity"] for row in leaving), f"under reduced motion filtered cards should fade with opacity only: {leaving}"
        app.wait("!FV.ui.grid.querySelector('.fp-gone')", 3, "the fading cards to leave")
        app.js("FV.ui.filter.seg.querySelectorAll('button')[0].click(); 0")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})
        shutil.rmtree(folder, ignore_errors=True)


def test_phone_tools_stay_on_one_row(app):
    app.fresh()
    folder = bench(app, "Phone tools bench")
    (folder / "photo.png").write_bytes(b"x")
    (folder / "notes.txt").write_text("Notes\n", encoding="utf-8")
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
        app.js("document.documentElement.classList.add('phone'); 0")
        time.sleep(0.6)
        app.js(f"localStorage.setItem('studio.pick.phone', {json.dumps(str(folder))}); chooseFiles({{ purpose: 'phone' }}); 0")
        app.wait("FP.node && FP.listing && FP.cards.length > 0", 10, "the picker")
        app.wait("FP.ui.filter.classList.contains('tight')", 5, "the filter to fold")
        time.sleep(0.5)
        rows = app.js("(() => { const boxes = [...FP.ui.tools.children].map((el) => el.getBoundingClientRect()).filter((box) => box.width && box.height); return [boxes.length, boxes.some((a) => boxes.some((b) => a.top >= b.bottom - 0.5))]; })()")
        assert rows[0] >= 2 and not rows[1], f"the folded filter, sort and view toggle should share one row: {rows}"
        app.browser.key("Escape")
        app.wait("!FP.node", 5, "the picker to close")
        assert app.errors() == "[]", app.errors()
    finally:
        app.js("document.documentElement.classList.remove('phone'); 0")
        size(app, 1280)
        shutil.rmtree(folder, ignore_errors=True)


def two_tabs(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    app.js("tabsAdd()")
    app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the new tab name to be editable")
    app.browser.key("Enter")
    app.settled()
    app.wait("document.querySelectorAll('#outline .tab-row').length >= 2", 5, "two tabs")


def test_a_fold_turn_plays_once(app):
    two_tabs(app)
    app.js("tabsAdd(0)")
    app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the sub tab name to be editable")
    app.browser.key("Enter")
    app.settled()
    app.wait("!!document.querySelector('#outline .tab-twist:not(.none)')", 5, "a fold arrow")
    angle = app.js(
        """new Promise((done) => {
          document.querySelector('#outline .tab-twist:not(.none)').click();
          setTimeout(() => {
            renderOutline();
            const twist = document.querySelector('#outline .tab-twist:not(.none)');
            const m = new DOMMatrix(getComputedStyle(twist).transform);
            done([twist.className, Math.round(Math.atan2(m.b, m.a) * 180 / Math.PI)]);
          }, 90);
        })"""
    )
    assert "closed" in angle[0] and angle[1] < -30, f"a render during the turn must not restart it: {angle}"
    assert app.errors() == "[]", app.errors()


def test_tab_fades_belong_to_their_document(app):
    two_tabs(app)
    app.js("tabsOpen(1)")
    app.wait("TABS.index === 1", 5, "the second tab")
    app.settled()
    app.js("window.__tabFades = []; window.__tabWatch = new MutationObserver((list) => list.forEach((m) => m.addedNodes.forEach((n) => n.nodeType === 1 && [...(n.matches('.tab-row') ? [n] : []), ...n.querySelectorAll('.tab-row')].forEach((row) => /arrive|leave/.test(row.className) && __tabFades.push(row.className))))); __tabWatch.observe(document.body, { childList: true, subtree: true }); 0")
    other = app.essays / "Second document.txt"
    other.write_text("Second\n\nA line of its own.\n", encoding="utf-8")
    try:
        app.js(f"openPath({json.dumps(str(other))}); 0")
        app.wait("(S.path || '').endsWith('Second document.txt') && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('of its own')", 15, "the second document")
        app.settled()
        moving = app.js("__tabWatch.disconnect(), __tabFades")
        assert not moving, f"a fresh document should not fade tabs in or out: {moving}"
        assert app.errors() == "[]", app.errors()
    finally:
        other.unlink(missing_ok=True)


TAB_SAMPLE = """(() => {
  window.__tabSeen = [];
  window.__tabClick = null;
  document.addEventListener('click', () => { window.__tabClick = performance.now(); }, { capture: true, once: true });
  const alpha = (fill) => {
    const m = fill.match(/\\/\\s*([\\d.]+)\\s*\\)$/) || fill.match(/^rgba\\([^,]+,[^,]+,[^,]+,\\s*([\\d.]+)\\)$/);
    return m ? Number(m[1]) : 1;
  };
  const start = performance.now();
  const step = () => {
    const now = performance.now();
    const pill = document.querySelector('#outline .tabs-box > .menu-hl.on');
    const lift = pill ? Number(getComputedStyle(pill).opacity) : 0;
    const look = (i) => {
      const row = document.querySelector(`#outline .tab-row[data-i="${i}"]`);
      if (!row) return null;
      const box = row.getBoundingClientRect();
      const fill = getComputedStyle(row).backgroundColor;
      const under = !!pill && lift > 0.9 && Math.abs(pill.getBoundingClientRect().top - box.top) < 2;
      return { now: row.classList.contains('now'), fill, alpha: alpha(fill), pill: under };
    };
    __tabSeen.push({ t: now, a: look(0), b: look(1) });
    if (now - start < 1400) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
  return 0;
})()"""


def tab_point(app, index):
    return app.js(f"(() => {{ const r = document.querySelector('#outline .tab-row[data-i=\"{index}\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")


def test_a_clicked_tab_lights_at_once(app):
    two_tabs(app)
    app.js("tabsOpen(1)")
    app.wait("TABS.index === 1", 5, "the second tab")
    app.settled()
    time.sleep(0.5)
    x, y = tab_point(app, 0)
    for step in range(6):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x - 30 + step * 6, "y": y})
        time.sleep(0.03)
    app.wait("!!document.querySelector('#outline .tabs-box > .menu-hl.on')", 5, "the hover pill on the first tab")
    time.sleep(0.3)
    app.js(TAB_SAMPLE)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})
    time.sleep(1.6)
    seen = app.js("(() => { const at = window.__tabClick; return { at, frames: __tabSeen.filter((f) => at != null && f.t >= at).map((f) => ({ t: Math.round(f.t - at), a: f.a, b: f.b })) }; })()")
    frames = seen["frames"]
    assert seen["at"] is not None and len(frames) > 20, f"the sampler should see the click: {seen['at']} {len(frames)}"
    assert app.js("TABS.index") == 0, "the clicked tab should open"
    final = frames[-1]["a"]
    assert final and final["now"] and final["alpha"] > 0.05, f"the opened tab should end lit: {final}"
    dark = [f for f in frames if not f["a"] or not f["a"]["now"] or not (f["a"]["fill"] == final["fill"] or (f["a"]["alpha"] < 0.01 and f["a"]["pill"]))]
    assert not dark, f"the clicked tab should show its highlight from the first frame, with no blank or fading frames: {dark[:4]}"
    left = [f for f in frames if f["b"] and (f["b"]["now"] or f["b"]["pill"] or 0.01 < f["b"]["alpha"] < 0.98)]
    assert not left, f"the tab we left should drop its highlight at once: {left[:4]}"
    assert app.errors() == "[]", app.errors()


def test_a_click_back_on_the_open_tab_cancels_the_switch(app):
    two_tabs(app)
    app.js("tabsOpen(1)")
    app.wait("TABS.index === 1", 5, "the second tab")
    app.settled()
    app.js("(() => { const box = document.querySelector('#outline .tabs-box'); box.querySelector('.tab-row[data-i=\"0\"]').click(); box.querySelector('.tab-row[data-i=\"1\"]').click(); return 0; })()")
    time.sleep(0.6)
    state = app.js("[TABS.index, TABS.going, [...document.querySelectorAll('#outline .tab-row.now')].map((row) => row.dataset.i)]")
    assert state[0] == 1 and state[1] is None and state[2] == ["1"], f"clicking the open tab again should keep it open and lit: {state}"
    assert app.errors() == "[]", app.errors()


SIBLINGS = ("Art", "Biology", "Chemistry lab reports", "Economics internal assessment", "Notes")

LAYOUT = """(() => {
  const ui = %s.ui;
  const cards = %s.cards.filter((card) => card.isConnected);
  const top = cards.length ? cards[0].offsetTop : 0;
  const cols = cards.findIndex((card) => card.offsetTop !== top);
  return { grid: ui.grid.clientWidth, preview: ui.preview.offsetWidth > 0, cols: cols < 0 ? cards.length : cols, tight: ui.filter ? ui.filter.classList.contains('tight') : null };
})()"""


def sibling_walk(app, who, go, folder):
    jumps = []
    for ui in (1.25, 1.4):
        app.js(f"UI.size = {ui}; applyAppearance(); 0")
        for width in (1180, 1280, 1366):
            app.browser.send("Emulation.setDeviceMetricsOverride", dict(WIDE, width=width, height=800))
            time.sleep(0.3)
            seen = {}
            for name in SIBLINGS:
                path = json.dumps(str(folder / name))
                app.js(f"{go}({path}); 0")
                app.wait(f"{who}.listing && fpSame({who}.listing.path, {path}) && {who}.cards.length === 8 && {who}.cards.every((card) => card.isConnected) && Math.abs({who}.ui.crumbs.clientWidth - ({who}.ui.crumbWidth || 0)) < 1", 10, f"{name} at {width}")
                time.sleep(0.15)
                seen[name] = app.js(LAYOUT % (who, who))
            if len({json.dumps(v, sort_keys=True) for v in seen.values()}) > 1:
                jumps.append((ui, width, seen))
    app.js("UI.size = 1.12; applyAppearance(); 0")
    return jumps


def test_sibling_folders_keep_one_layout(app):
    app.fresh()
    folder = bench(app, "Layout walk bench")
    for name in SIBLINGS:
        (folder / name).mkdir()
        for index in range(8):
            (folder / name / f"note {index}.txt").write_text("Words\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, folder / SIBLINGS[0])
        jumps = sibling_walk(app, "FV", "fvGo", folder)
        assert not jumps, f"moving between sibling folders must not change the Files layout: {jumps[:2]}"
        files_close(app)
        app.js(f"localStorage.setItem('studio.pick.image', {json.dumps(str(folder / SIBLINGS[0]))}); chooseFiles({{ purpose: 'image' }}); 0")
        app.wait("FP.node && FP.listing", 10, "the picker")
        jumps = sibling_walk(app, "FP", "fpGo", folder)
        assert not jumps, f"moving between sibling folders must not change the picker layout: {jumps[:2]}"
        app.browser.key("Escape")
        app.wait("!FP.node", 5, "the picker to close")
        assert app.errors() == "[]", app.errors()
    finally:
        app.js("UI.size = 1.12; applyAppearance(); 0")
        size(app, 1280)
        shutil.rmtree(folder, ignore_errors=True)


def test_resizing_the_picker_never_loops_the_crumbs(app):
    app.fresh()
    folder = bench(app, "mc crumb bench")
    deep = folder / "essays and drafts" / "Benchmarks"
    deep.mkdir(parents=True)
    (deep / "plan.txt").write_text("Plan\n\nA line.\n", encoding="utf-8")
    try:
        app.js(f"localStorage.setItem('studio.pick.image', {json.dumps(str(deep))}); chooseFiles({{ accept: 'image/*', purpose: 'image' }}); 0")
        app.wait("FP.node && FP.listing", 10, "the picker")
        app.js("window.__crumbSpy = new ResizeObserver(() => 0); __crumbSpy.observe(FP.ui.crumbs); 0")
        for ui in (1.12, 1.25):
            app.js(f"UI.size = {ui}; applyAppearance(); 0")
            for width in range(1000, 1501, 3):
                app.browser.send("Emulation.setDeviceMetricsOverride", dict(WIDE, width=width, height=820))
                app.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(0))))")
            errors = app.errors()
            assert errors == "[]", f"a resize sweep at UI {ui} must not raise errors: {errors}"
        app.js("__crumbSpy.disconnect(); 0")
        app.browser.key("Escape")
        app.wait("!FP.node", 5, "the picker to close")
    finally:
        app.js("UI.size = 1.12; applyAppearance(); 0")
        size(app, 1280)
        shutil.rmtree(folder, ignore_errors=True)


UNIT = []
LIVE = [
    test_filter_tabs_fit_or_fold_into_a_menu,
    test_narrow_files_keep_close_and_the_current_folder,
    test_the_open_folder_name_is_never_cut,
    test_list_view_thumbnails_show_the_document,
    test_selection_glow_lands_on_the_card_and_fades_in,
    test_filtered_out_cards_fade_instead_of_vanishing,
    test_recent_has_no_name_sorting_and_no_zero_counts,
    test_tab_switches_and_folds_are_eased,
    test_a_fold_turn_plays_once,
    test_tab_fades_belong_to_their_document,
    test_a_clicked_tab_lights_at_once,
    test_a_click_back_on_the_open_tab_cancels_the_switch,
    test_sibling_folders_keep_one_layout,
    test_resizing_the_picker_never_loops_the_crumbs,
    test_glow_keeps_sliding_while_the_grid_grows,
    test_calm_filtering_fades_cards_out,
    test_phone_tools_stay_on_one_row,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in UNIT + LIVE if not words or any(word in test.__name__ for word in words)]
    failed = 0
    app = None
    try:
        for test in chosen:
            started = time.time()
            try:
                if test in LIVE:
                    if app is None:
                        app = App()
                    test(app)
                else:
                    test()
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {type(error).__name__}: {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
