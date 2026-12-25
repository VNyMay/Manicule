import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

STUDIO = Path(__file__).resolve().parents[1]
LAYOUT = {"name": "gallery"}

FLIGHT = """(title) => new Promise((done) => {
  const card = [...document.querySelectorAll('#palette .iv-card')].find((c) => c.title === title);
  card.scrollIntoView({ block: 'nearest' });
  card.click();
  let uid = null;
  const out = [];
  const t0 = performance.now();
  const tick = (now) => {
    const ghost = document.querySelector('.iv-flight .iv-ghost');
    const run = ghost && ghost.getAnimations()[0];
    uid = uid || (FLOW.reveal && FLOW.reveal.uid);
    const block = flowDomFor(uid);
    if (ghost && run && block && run.currentTime > 330 && run.currentTime < 420) {
      const g = ghost.getBoundingClientRect();
      const b = block.getBoundingClientRect();
      out.push([Math.round(run.currentTime), g.left + g.width / 2 - (b.left + b.width / 2), g.top + g.height / 2 - (b.top + b.height / 2), g.width <= b.width + 2 && g.height <= b.height + 2]);
    }
    if (now - t0 < 3000) requestAnimationFrame(tick);
    else done({ uid, out, left: document.querySelectorAll('.iv-flight, .iv-ghost').length });
  };
  requestAnimationFrame(tick);
})"""


class FeelApp(App):
    def fresh(self, *args, **kwargs):
        super().fresh(*args, **kwargs)
        self.js(f"localStorage.setItem('studio.insertLayout', '{LAYOUT['name']}'); 0")


def size(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.4)


def open_insert(app):
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.9)


def close_insert(app):
    app.js("conceal(document.getElementById('palette')); 0")
    time.sleep(0.3)


def test_owned_files_keep_the_house_style():
    names = ["insert-items.js", "insert.css", "flow-insert.js", "kits.js"] + sorted(path.name for path in STUDIO.glob("kit-*.js"))
    for name in names:
        data = (STUDIO / name).read_bytes()
        check("\u2014".encode("utf-8") not in data, f"{name} should not contain an em dash")
        check(data.count(b"\n") == data.count(b"\r\n"), f"{name} should keep CRLF line endings")
    for path in (STUDIO / "tests").glob("test_insert*.py"):
        check("\u2014".encode("utf-8") not in path.read_bytes(), f"{path.name} should not contain an em dash")
    css = (STUDIO / "insert.css").read_text(encoding="utf-8")
    check(re.search(r"\.help-view \.iv-step\[disabled\] \{[^}]*opacity: 0;", css), "a disabled step arrow should disappear, not sit half-seen on the card")
    check(".help-view.iv-swap > .iv-step" in css, "the step arrows should hold still while stepping through samples")


def test_gallery_tightens_in_a_narrow_window(app):
    app.fresh()
    app.settled(60)
    try:
        for width, tight in [(1280, False), (760, True)]:
            size(app, width, 900)
            open_insert(app)
            state = app.js("""(() => {
              const p = document.getElementById('palette');
              const peek = p.querySelector('.iv-peek').getBoundingClientRect();
              const scroll = p.querySelector('.iv-scroll').getBoundingClientRect();
              const grid = [...p.querySelectorAll('.iv-sec:not(.iv-results) .iv-grid')].find((g) => g.getClientRects().length);
              return { tight: p.classList.contains('iv-tight'), cols: getComputedStyle(grid).gridTemplateColumns.split(' ').length, below: peek.top >= scroll.bottom - 1, beside: peek.left >= scroll.right - 1 };
            })()""")
            check(state["tight"] == tight, f"the gallery at {width}px should {'' if tight else 'not '}be tight: {state}")
            check(state["cols"] >= 3, f"the gallery at {width}px should keep at least three columns of samples: {state}")
            check(state["below"] if tight else state["beside"], f"the detail should sit {'under' if tight else 'beside'} the samples at {width}px: {state}")
            close_insert(app)
    finally:
        size(app, 1280, 760)


def test_a_landing_sample_meets_its_block(app):
    app.fresh()
    app.settled(60)
    open_insert(app)
    app.browser.send("Animation.enable")
    app.browser.send("Animation.setPlaybackRate", {"playbackRate": 0.25})
    try:
        seen = app.js(f"({FLIGHT})('Table')")
    finally:
        app.browser.send("Animation.setPlaybackRate", {"playbackRate": 1})
    check(seen["uid"], f"inserting a table should mark it for reveal: {seen}")
    check(seen["out"], f"the sample should still be travelling after a third of a second: {seen}")
    end = seen["out"][-1]
    check(abs(end[1]) < 60 and abs(end[2]) < 40, f"the sample should finish over the block it became, even when the page moves: {seen['out'][-4:]}")
    check(all(row[3] for row in seen["out"]), f"the sample should shrink into the block, never spill past it: {seen['out'][-4:]}")
    check(seen["left"] == 0, "the travelling sample should be gone afterwards")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_bigger_view_arrows_clear_the_card(app):
    app.fresh()
    app.settled(60)
    open_insert(app)
    app.js("(() => { const card = document.querySelector('#palette .iv-scroll .iv-card'); insertPaletteActive(card, false); insertBig(card.template); })(); 0")
    time.sleep(0.7)
    state = app.js("""(() => {
      const view = document.querySelector('.help-view:not(.leaving)');
      const card = view.querySelector('.help-view-card').getBoundingClientRect();
      return [...view.querySelectorAll('.iv-step')].map((b) => { const r = b.getBoundingClientRect(); return { off: b.disabled, opacity: +getComputedStyle(b).opacity, clear: r.right <= card.left + 1 || r.left >= card.right - 1 }; });
    })()""")
    check(len(state) == 2, f"the bigger view should offer previous and next: {state}")
    check(all(s["clear"] for s in state), f"the step arrows should sit beside the card, not on its edge: {state}")
    check(all(s["opacity"] == 0 for s in state if s["off"]), f"an arrow with nowhere to go should be hidden: {state}")
    app.js("document.querySelector('.help-view:not(.leaving) .iv-step-r').click(); 0")
    time.sleep(0.05)
    moving = app.js("[...document.querySelectorAll('.help-view:not(.leaving) > .iv-step')].some((b) => b.getAnimations().length)")
    check(not moving, "stepping to the next sample should not replay the arrows' entrance")
    app.js("document.querySelectorAll('.help-view').forEach((v) => v.remove()); 0")


def test_no_match_reads_cleanly(app):
    app.fresh()
    app.settled(60)
    open_insert(app)
    app.js("(() => { const s = document.querySelector('#palette .palette-search'); s.value = 'zzqx'; s.dispatchEvent(new Event('input')); })(); 0")
    time.sleep(0.3)
    texts = app.js("[document.querySelector('#palette .iv-results .iv-head').textContent, (document.querySelector('#palette .iv-results .iv-sub') || {}).textContent]")
    check(texts == ["No matches", "Closest"], f"a search with no hits should say so plainly, then offer the closest: {texts}")
    clear = app.js("(() => { const c = document.querySelector('#palette .iv-clear'); return [c.hidden, getComputedStyle(c).transitionProperty]; })()")
    check(not clear[0] and "opacity" in clear[1], f"the clear button should fade in with the text: {clear}")
    close_insert(app)


def test_detail_swaps_without_a_flash(app):
    app.fresh()
    app.settled(60)
    open_insert(app)
    time.sleep(0.6)
    shown = app.js("""(() => {
      const cards = [...document.querySelectorAll('#palette .iv-scroll .iv-card')].filter((c) => c.getClientRects().length).slice(0, 2);
      insertPaletteDetailNow(cards[1].template);
      insertPaletteDetailNow(cards[0].template);
      const look = document.querySelector('#palette .iv-peek .iv-look');
      return [look.classList.contains('in'), getComputedStyle(look.querySelector('img')).opacity];
    })()""")
    check(shown == [True, "1"], f"a sample already seen should show at once in the detail, not fade up again: {shown}")
    close_insert(app)


def test_an_upload_never_flies_into_the_users_text(app):
    app.fresh()
    app.settled(60)
    open_insert(app)
    seen = app.js("""(() => new Promise((done) => {
      const real = window.chooseFiles;
      window.chooseFiles = async () => null;
      const p = [...document.querySelectorAll('.flow-doc > p')].find((n) => n.textContent.startsWith('Newcomen'));
      const card = [...document.querySelectorAll('#palette .iv-card')].find((c) => c.template && c.template.upload);
      const before = FLOW.editor.state.doc;
      insertPalettePick(card);
      requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(() => {
        window.chooseFiles = real;
        done({ ghost: document.querySelectorAll('.iv-flight, .iv-ghost').length, fading: p.getAnimations().length, same: FLOW.editor.state.doc === before, opacity: getComputedStyle(p).opacity });
      }, 60)));
    }))()""")
    check(seen["same"], f"cancelling the picker should leave the page alone: {seen}")
    check(seen["ghost"] == 0, f"an upload should not send a sample flying before anything lands: {seen}")
    check(seen["fading"] == 0 and seen["opacity"] == "1", f"the paragraph under the caret should never blink: {seen}")


def test_only_new_blocks_fade_and_all_of_them_together(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    seen = app.js("""(() => {
      const item = insertItems().find((t) => t.label === 'Landscape pages');
      const sheet = document.createElement('div');
      const img = document.createElement('img');
      img.src = 'data:image/gif;base64,R0lGODlhAQABAAAAACw=';
      sheet.append(img);
      const before = FLOW.editor.state.doc;
      const old = [];
      before.forEach((node, offset) => old.push(FLOW.editor.view.nodeDOM(offset)));
      insertDrop(item, sheet, { left: 40, top: 200, width: 120, height: 90 }, -1.5);
      return new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => {
        const added = insertAdded(before);
        const doms = insertDomsFor(added);
        const ghost = document.querySelector('.iv-flight .iv-ghost');
        const run = ghost && ghost.getAnimations()[0];
        const first = run ? run.effect.getKeyframes()[0].transform : '';
        done({ added: added.length, faded: doms.filter((d) => d.getAnimations().length).length, starts: [...new Set(doms.map((d) => d.getAnimations()[0] && d.getAnimations()[0].startTime))].length, old: old.filter((d) => d && d.isConnected && d.getAnimations().some((a) => a.effect && a.effect.getKeyframes().some((k) => k.opacity === 0))).length, first });
      })));
    })()""")
    check(seen["added"] == 2, f"Landscape pages should add two blocks: {seen}")
    check(seen["faded"] == 2 and seen["starts"] == 1, f"every inserted block should fade in together: {seen}")
    check(seen["old"] == 0, f"no block that was already there should fade: {seen}")
    check("rotate(-1.5deg)" in seen["first"], f"a dropped sample should start from the tilt it was dragged with: {seen}")
    time.sleep(0.8)


def test_insert_ends_above_the_dock(app):
    try:
        for layout in ("side", "drop", "gallery"):
            LAYOUT["name"] = layout
            for width, height in ((1280, 760), (420, 760)):
                size(app, width, height)
                app.fresh()
                app.settled(60)
                open_insert(app)
                geo = app.js("""(() => {
                  const p = document.getElementById('palette').getBoundingClientRect();
                  const floor = ['statusbar', 'statusPill', 'dock'].map((id) => document.getElementById(id)).filter((el) => el && !el.hidden && el.getClientRects().length).map((el) => el.getBoundingClientRect()).filter((r) => r.height && r.top > innerHeight / 2).reduce((low, r) => Math.min(low, r.top), innerHeight);
                  const pal = document.getElementById('palette');
                  const scroll = pal.querySelector('.iv-scroll');
                  const clipped = [...pal.querySelectorAll('.iv-peek .iv-title, .iv-peek .iv-acts > *, .iv-peek .iv-look, .iv-chip')].filter((n) => n.getClientRects().length).filter((n) => { const r = n.getBoundingClientRect(); const box = n.closest('.iv-scroll') ? scroll.getBoundingClientRect() : p; return r.left < box.left - 1 || r.right > box.right + 1; }).map((n) => n.className);
                  return { bottom: p.bottom, floor, wide: scroll.scrollWidth - scroll.clientWidth, clipped, right: p.right, vw: innerWidth };
                })()""")
                tag = f"{layout} at {width}x{height}"
                check(geo["bottom"] <= geo["floor"] + 0.5, f"{tag}: Insert should end above the dock and status pill: {geo}")
                check(geo["wide"] <= 1 and not geo["clipped"] and geo["right"] <= geo["vw"], f"{tag}: the samples should reflow to fit the panel: {geo}")
                close_insert(app)
    finally:
        LAYOUT["name"] = "gallery"
        size(app, 1280, 760)


def test_plus_leaves_no_stray_slash(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    app.js("""(() => {
      const ed = FLOW.editor;
      const { $from } = ed.state.selection;
      const end = $from.after(1);
      let tr = ed.state.tr.insert(end, ed.schema.nodes.paragraph.create());
      tr = tr.insertText('/', end + 1);
      ed.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, end + 2)));
      ed.commands.focus();
      flowSlashCheck();
      if (FLOW.slash) FLOW.slash.plus = true;
    })()""")
    app.wait("!!FLOW.slash", 5, "the slash menu from +")
    time.sleep(0.3)
    x, y = app.js("(() => { const p = [...document.querySelectorAll('.flow-doc > p')].find((n) => n.textContent.length > 60 && !n.textContent.startsWith('Newcomen')); p.scrollIntoView({ block: 'center' }); const r = p.getBoundingClientRect(); return [r.left + 40, r.top + 8]; })()")
    time.sleep(0.3)
    app.browser.click(x, y)
    time.sleep(0.5)
    left = app.js("(() => { let n = 0; FLOW.editor.state.doc.forEach((node) => { if (node.isTextblock && node.textContent === '/') n += 1; }); return [n, !!FLOW.slash]; })()")
    check(left == [0, False], f"clicking away from + should close the menu and leave no line holding just '/': {left}")


def test_slash_menu_flips_and_closes_with_its_line(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    app.js("""(() => {
      const ed = FLOW.editor;
      const end = ed.state.selection.$from.after(1);
      let tr = ed.state.tr.insert(end, ed.schema.nodes.paragraph.create());
      ed.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, end + 1)));
      ed.commands.focus();
    })()""")
    line = "(() => { const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); return at.top; })()"
    scroll_to = "((y) => { const s = document.getElementById('scroll'); s.scrollTop += FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from).top - y; })(%s)"
    app.js(scroll_to % "innerHeight - 140")
    time.sleep(0.4)
    app.browser.type("/")
    app.wait("!!FLOW.slash", 5, "the slash menu")
    time.sleep(0.4)
    first = app.js("[FLOW.slash.box.classList.contains('up'), FLOW.slash.up]")
    check(first[0], f"a menu opened near the bottom should open upward: {first}")
    app.js(scroll_to % "(document.getElementById('fbar').getBoundingClientRect().bottom + 30)")
    time.sleep(0.6)
    after = app.js("""(() => {
      const box = FLOW.slash && FLOW.slash.box.getBoundingClientRect();
      const bar = document.getElementById('fbar').getBoundingClientRect();
      return FLOW.slash ? { up: FLOW.slash.box.classList.contains('up'), top: box.top, bar: bar.bottom, height: box.height } : null;
    })()""")
    check(after and not after["up"] and after["top"] >= after["bar"] - 1, f"near the top the menu should flip below its line, clear of the toolbar: {after} line at {app.js(line)}")
    app.js("document.getElementById('scroll').scrollTop += innerHeight * 1.5; 0")
    time.sleep(0.5)
    check(not app.js("!!FLOW.slash"), "the menu should close once its line scrolls out of view")
    app.js("(() => { const ed = FLOW.editor; const { $from } = ed.state.selection; const t = $from.parent.textBetween(0, $from.parentOffset); const m = t.match(/\\/[\\w-]*$/); if (m) ed.view.dispatch(ed.state.tr.delete($from.pos - m[0].length, $from.pos)); })(); 0")


PHONE_FIT = """() => {
  const p = document.getElementById('palette');
  if (!p || p.hidden) return null;
  const W = innerWidth;
  const out = [];
  const visible = (n) => { const r = n.getBoundingClientRect(); return r.width && r.height; };
  p.querySelectorAll('.iv-peek .iv-acts > *, .iv-peek .iv-title, .iv-peek .iv-line, .iv-peek .iv-look, .palette-head > :not(.iv-snap)').forEach((n) => {
    if (!visible(n)) return;
    const r = n.getBoundingClientRect();
    if (r.left < -0.5 || r.right > W + 0.5) out.push(`${n.className} ${Math.round(r.left)}..${Math.round(r.right)}`);
  });
  const scroll = p.querySelector('.iv-scroll').getBoundingClientRect();
  p.querySelectorAll('.iv-scroll .iv-card, .iv-scroll .iv-chip').forEach((n) => {
    const r = n.getBoundingClientRect();
    if (!r.width || r.bottom < scroll.top || r.top > scroll.bottom) return;
    if (r.left < Math.max(0, scroll.left) - 0.5 || r.right > Math.min(W, scroll.right) + 0.5) out.push(`${n.title} ${Math.round(r.left)}..${Math.round(r.right)}`);
  });
  const line = p.querySelector('.iv-peek .iv-line');
  const style = line ? getComputedStyle(line) : null;
  const ellipsis = !line || (style.overflow === 'hidden' && (style.webkitLineClamp === '1' || style.textOverflow === 'ellipsis'));
  const page = document.scrollingElement.scrollWidth;
  return { out: out.slice(0, 8), ellipsis, page, W };
}"""


def test_phone_insert_sheet_fits_every_width():
    from playwright.sync_api import sync_playwright
    from test_touch_targets import Desk, Pad

    desk = Desk()
    bad = []
    try:
        with sync_playwright() as play:
            browser = play.chromium.launch(channel="msedge")
            try:
                for width in (320, 360, 375, 390, 430):
                    pad = Pad(desk, play, browser, "Pixel 7")
                    try:
                        pad.page.set_viewport_size({"width": width, "height": 780})
                        pad.start()
                        check(pad.js("() => document.documentElement.classList.contains('phone')"), f"{width}: the phone layout did not switch on")
                        pad.js("() => { FLOW.editor.commands.focus(); flowAddMenu(document.querySelector('#fbar .fpick.addmenu') || document.body); }")
                        time.sleep(1.4)
                        seen = pad.js(PHONE_FIT)
                        check(seen is not None, f"{width}: Insert did not open")
                        if seen["out"] or not seen["ellipsis"] or seen["page"] > width + 1:
                            bad.append(f"{width}: {seen}")
                    finally:
                        pad.context.close()
            finally:
                browser.close()
    finally:
        desk.close()
    check(not bad, "the Insert sheet should fit every phone width:\n        " + "\n        ".join(bad))


STATIC = [test_owned_files_keep_the_house_style, test_phone_insert_sheet_fits_every_width]
TESTS = [test_detail_swaps_without_a_flash, test_gallery_tightens_in_a_narrow_window, test_a_landing_sample_meets_its_block, test_bigger_view_arrows_clear_the_card, test_no_match_reads_cleanly, test_an_upload_never_flies_into_the_users_text, test_only_new_blocks_fade_and_all_of_them_together, test_insert_ends_above_the_dock, test_plus_leaves_no_stray_slash, test_slash_menu_flips_and_closes_with_its_line]


def main():
    args = sys.argv[1:]
    chosen = [test for test in STATIC + TESTS if not args or any(word in test.__name__ for word in args)]
    failed = []
    app = None
    started = time.time()
    try:
        for test in chosen:
            began = time.time()
            try:
                if test in STATIC:
                    test()
                else:
                    app = app or FeelApp()
                    test(app)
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
