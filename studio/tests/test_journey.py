import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, home_open, record_lines
from hands import click, key, write

NOTE = "[...document.querySelectorAll('.tour .tour-note')].filter((note) => !note.classList.contains('tour-old'))"


def tour_done(app):
    app.js("if (TOUR.root) endTour(); localStorage.setItem('studio.toured', '1'); 0")
    time.sleep(0.4)


def tour_at(app, title):
    app.js("startTour(true); 0")
    app.wait("!!TOUR.root", 5, "the tour")
    index = app.js(f"TOUR_STEPS.findIndex((step) => step.title === {title!r})")
    check(index >= 0, f"the tour should have a step called {title}")
    app.js(f"leaveStep(); TOUR.index = {index}; paintTour(); 0")
    app.wait(f"{NOTE}.length === 1 && {NOTE}[0].querySelector('.tour-title').textContent === {title!r} && !!TOUR.root.querySelector('.tour-arrow:not(.tour-old) .tour-ring')", 8, f"the {title} step")
    time.sleep(0.7)


def test_a_new_document_from_home_gets_the_tour(app):
    app.fresh()
    home_open(app)
    app.js("localStorage.removeItem('studio.toured'); localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); 0")
    app.js("startTour(); 0")
    time.sleep(0.4)
    check(app.js("!TOUR.root"), "the tour must not cover the home screen")
    app.js("homeBlank(); 0")
    app.wait("!document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && !!FLOW.editor", 15, "the new document")
    app.wait("!!TOUR.root", 6, "the tour on a first document")
    title = app.js(f"{NOTE}.map((note) => note.querySelector('.tour-title').textContent)[0] || ''")
    check(title == "This is Manicule", f"the tour should open on its first step: {title}")
    app.js("document.querySelector('.tour-note:not(.tour-old) .tour-skip').click(); 0")
    time.sleep(0.5)
    check(app.js("!!FLOW.root && FLOW.root.contains(document.activeElement)"), "after the tour you should be able to type straight away")
    tour_done(app)


def test_the_tour_waits_for_open_sheets(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.toured'); localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); openGallery(); 0")
    time.sleep(0.8)
    app.js("startTour(); 0")
    time.sleep(0.4)
    check(app.js("!TOUR.root"), "the tour must not start over the template gallery")
    app.js("closeGallery(); 0")
    app.wait("!!TOUR.root", 6, "the tour once the gallery closed")
    tour_done(app)


def test_tour_notes_never_cover_what_they_point_at(app):
    app.fresh()
    app.js("startTour(true); 0")
    app.wait("!!TOUR.root", 5, "the tour")
    for title in app.js("TOUR_STEPS.filter((step) => !step.centre).map((step) => step.title)"):
        tour_at(app, title)
        seen = app.js(
            f"""(() => {{
          const note = {NOTE}[0].getBoundingClientRect();
          const rings = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-ring')].map((ring) => ['x', 'y', 'width', 'height'].map((key) => Number(ring.getAttribute(key))));
          const small = rings.filter(([x, y, w, h]) => w * h <= innerWidth * innerHeight * 0.18);
          const overlap = small.some(([x, y, w, h]) => note.left < x + w - 2 && note.right > x + 2 && note.top < y + h - 2 && note.bottom > y + 2);
          const inside = note.left >= 0 && note.top >= 0 && note.right <= innerWidth && note.bottom <= innerHeight;
          const clipped = rings.some(([x, y, w, h]) => x < 0 || y < 0 || x + w > innerWidth || y + h > innerHeight);
          return {{ overlap, inside, clipped, rings: rings.length }};
        }})()"""
        )
        check(seen["rings"] > 0 and not seen["overlap"], f"the {title} note should not sit on its target: {seen}")
        check(seen["inside"] and not seen["clipped"], f"the {title} note and spotlight should stay on screen: {seen}")
    tour_done(app)


def test_big_panels_are_lit_whole(app):
    app.fresh()
    tour_at(app, "Insert anything")
    seen = app.js(
        """(() => {
      const palette = document.getElementById('palette').getBoundingClientRect();
      const rings = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-ring')].map((ring) => ({ top: Number(ring.getAttribute('y')), bottom: Number(ring.getAttribute('y')) + Number(ring.getAttribute('height')) }));
      const tall = rings.reduce((best, ring) => (ring.bottom - ring.top > best.bottom - best.top ? ring : best), rings[0]);
      return { want: Math.min(palette.bottom, innerHeight - 6), got: tall.bottom, lines: TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-line').length };
    })()"""
    )
    check(seen["got"] >= seen["want"] - 1, f"the spotlight should light the whole panel, not cut through it: {seen}")
    check(seen["lines"] == 1, f"only the small target needs an arrow; the panel is already lit: {seen}")
    tour_done(app)


def test_a_chart_below_the_fold_still_gets_its_step(app):
    app.fresh()
    app.js("document.getElementById('scroll').scrollTop = 0; 0")
    time.sleep(0.4)
    tour_at(app, "Change a chart, table or picture")
    seen = app.js("(() => { const r = TOUR.flowFig.querySelector('.fb-bar').getBoundingClientRect(); return { top: r.top, bottom: r.bottom, h: innerHeight }; })()")
    check(seen["top"] >= 40 and seen["bottom"] <= seen["h"], f"the tour should bring the chart into view instead of skipping it: {seen}")
    tour_done(app)


def test_the_tour_hands_back_your_caret(app):
    app.fresh()
    spot = app.js("(() => { let at = 0; FLOW.editor.state.doc.descendants((node, pos) => { if (!at && node.type.name === 'paragraph' && node.textContent.length > 40) at = pos + 12; return !at; }); FLOW.editor.chain().setTextSelection(at).focus(null, { scrollIntoView: false }).run(); return at; })()")
    time.sleep(0.3)
    tour_at(app, "Just type")
    app.js("document.querySelector('.tour-note:not(.tour-old) .tour-skip').click(); 0")
    time.sleep(0.6)
    seen = app.js("({ from: FLOW.editor.state.selection.from, inside: FLOW.root.contains(document.activeElement) })")
    check(seen == {"from": spot, "inside": True}, f"after the tour the caret should be back where you left it, ready to type: {seen} vs {spot}")
    tour_done(app)


def test_keys_follow_the_focused_tour_button(app):
    app.fresh()
    tour_at(app, "Just type")
    app.js("document.querySelector('.tour-note:not(.tour-old) .tour-skip').focus(); 0")
    app.browser.key("Enter")
    app.wait("!TOUR.root", 5, "Enter on Skip to end the tour")
    tour_done(app)


def test_the_old_note_leaves_as_soon_as_you_press_next(app):
    app.fresh()
    tour_at(app, "Just type")
    app.js("nextTour(); 0")
    time.sleep(0.05)
    seen = app.js(f"({{ live: {NOTE}.length, lines: [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-line')].map((line) => line.getAnimations().length).every(Boolean) }})")
    check(seen["live"] == 0, f"the old note must start leaving at once, not wait for the next step: {seen}")
    check(seen["lines"], f"the old arrows should fade with it: {seen}")
    app.wait(f"{NOTE}.length === 1", 8, "the next note")
    check(app.js("TOUR.root.querySelectorAll('mask').length === new Set([...TOUR.root.querySelectorAll('mask')].map((mask) => mask.id)).size"), "each spotlight needs its own mask")
    tour_done(app)


def test_tour_motion_uses_the_tokens(app):
    source = (Path(__file__).resolve().parent.parent / "tour.js").read_text(encoding="utf-8")
    check("cubic-bezier(0.16, 1, 0.3, 1)" not in source and "--ease" in source, "the tour should glide on the calibrated motion tokens")
    check("duration: 460" not in source, "the spotlight glide should scale with distance, not a fixed slow time")


def test_a_welcome_choice_shows_before_the_sheet_closes(app):
    app.fresh()
    home_open(app)
    app.js("localStorage.setItem('studio.welcomed', '1'); localStorage.removeItem('studio.who'); localStorage.removeItem('studio.who-skipped'); welcomeAsk(); 0")
    app.wait("!!document.getElementById('welcomeSheet')", 5, "the welcome")
    time.sleep(0.6)
    app.js("document.querySelector('.welcome-choice[data-who=university]').click(); document.querySelector('.welcome-choice[data-who=school]').click(); 0")
    seen = app.js(
        "(() => { const card = document.querySelector('.welcome-choice[data-who=university]'); return { on: card.classList.contains('on'), checked: card.getAttribute('aria-checked'), tick: !!card.querySelector('.welcome-choice-go'), others: document.querySelectorAll('.welcome-choice .welcome-choice-go').length, open: !document.getElementById('welcomeSheet').classList.contains('leaving') }; })()"
    )
    check(seen == {"on": True, "checked": "true", "tick": True, "others": 1, "open": True}, f"the picked row should show its tick before the sheet leaves: {seen}")
    app.wait("!document.querySelector('#welcomeSheet:not(.leaving)') && localStorage.getItem('studio.who') === 'university'", 5, "the first choice to be kept")
    app.js("localStorage.setItem('studio.who', 'ib'); whoRefresh(); 0")
    time.sleep(0.4)


def test_the_welcome_picks_colours_in_place(app):
    app.fresh()
    home_open(app)
    was = app.js("UI.theme")
    app.js("localStorage.removeItem('studio.themed'); localStorage.removeItem('studio.welcomed'); localStorage.removeItem('studio.who'); pickTheme(); 0")
    app.wait("!!document.getElementById('welcomeSheet')", 5, "the welcome")
    time.sleep(0.6)
    looks = app.js("[...document.querySelectorAll('#welcomeSheet .welcome-look')].map((b) => b.dataset.pick)")
    check(len(looks) == app.js("THEMES.length"), f"the welcome should offer every look: {looks}")
    pick = next(look for look in looks if look != was)
    app.js(f"document.querySelector('#welcomeSheet .welcome-look[data-pick={pick}]').click(); 0")
    time.sleep(0.4)
    check(app.js("UI.theme") == pick and app.js("!!document.querySelector('#welcomeSheet:not(.leaving)')"), "picking a look should change the colours and keep the question open")
    check(not app.js("!!document.querySelector('.theme-pick')"), "there should be no second colour sheet")
    app.js("document.querySelector('.welcome-choice[data-who=ib]').click(); 0")
    app.wait("!document.querySelector('#welcomeSheet:not(.leaving)') && localStorage.getItem('studio.who') === 'ib'", 5, "the answer to be kept")
    app.js(f"UI.theme = {json.dumps(was)}; applyAppearance(); 0")


def test_first_run_with_a_document_asks_once_then_tours(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.themed'); localStorage.removeItem('studio.welcomed'); localStorage.removeItem('studio.who'); localStorage.removeItem('studio.toured'); localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); pickTheme(); 0")
    app.wait("!!document.getElementById('welcomeSheet')", 5, "the welcome over the document")
    check(not app.js("!!document.querySelector('.theme-pick')"), "a document opened on first run should get one card, not a colour sheet")
    time.sleep(0.5)
    app.js("document.querySelector('.welcome-choice[data-who=work]').click(); 0")
    app.wait("!document.querySelector('#welcomeSheet:not(.leaving)') && !!TOUR.root", 6, "the tour after the one card")
    app.js("endTour(); localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.toured', '1'); whoRefresh(); 0")
    time.sleep(0.4)


def test_escape_leaves_the_colour_picker(app):
    app.fresh()
    home_open(app)
    app.js("localStorage.removeItem('studio.themed'); localStorage.setItem('studio.welcomed', '1'); pickTheme(); 0")
    app.wait("!!document.querySelector('.theme-pick:not(.leaving)')", 5, "the colour picker")
    time.sleep(0.4)
    app.browser.key("Escape")
    app.wait("!document.querySelector('.theme-pick:not(.leaving)') && localStorage.getItem('studio.themed') === '1'", 5, "Escape to close the colour picker")
    check(app.js("document.documentElement.classList.contains('home')"), "Escape should keep you on home")


def size(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.8)


def test_the_insert_step_is_not_held_by_thumbnails(app):
    app.fresh()
    tour_at(app, "Just type")
    app.js(
        f"""(() => {{
      window.__live = 0;
      const began = performance.now();
      nextTour();
      const grid = document.querySelector('#palette button');
      if (grid) grid.animate([{{ transform: 'translateY(12px)', opacity: 0 }}, {{ transform: 'none', opacity: 1 }}], {{ duration: 1600 }});
      const look = () => {{
        const live = {NOTE};
        if (live.length === 1 && live[0].querySelector('.tour-title').textContent === 'Insert anything') window.__live = performance.now() - began;
        else if (performance.now() - began < 4000) requestAnimationFrame(look);
      }};
      look();
      return 0;
    }})()"""
    )
    app.wait("window.__live > 0", 6, "the Insert note")
    took = app.js("window.__live")
    check(took < 600, f"the next note should be live within 600ms even while thumbnails deal in: {took:.0f}ms")
    tour_done(app)


def test_leaving_mid_tour_does_not_grab_the_page(app):
    app.fresh()
    tour_at(app, "Just type")
    app.js("document.activeElement && document.activeElement.blur(); window.__grab = 0; FLOW.root.addEventListener('focusin', () => (window.__grab += 1)); 0")
    app.js("flowShow(false); 0")
    time.sleep(0.4)
    check(app.js("!TOUR.root && window.__grab === 0"), "switching view mid-tour should not focus the editor on the way out")
    app.js("flowShow(true); 0")
    time.sleep(0.6)
    tour_at(app, "Just type")
    app.js("document.activeElement && document.activeElement.blur(); window.__grab = 0; 0")
    home_open(app)
    check(app.js("!TOUR.root && window.__grab === 0"), "going home mid-tour should not focus the editor on the way out")
    tour_done(app)


def test_narrow_tour_rings_merge_and_notes_spare_the_line(app):
    app.fresh()
    try:
        size(app, 420, 820)
        tour_at(app, "Just type")
        seen = app.js(
            f"""(() => {{
          const rings = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-ring')].map((ring) => ['x', 'y', 'width', 'height'].map((key) => Number(ring.getAttribute(key))));
          const stacked = rings.some((a, i) => rings.some((b, j) => j > i && Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0]) > 4 && Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]) > 4));
          const note = {NOTE}[0].getBoundingClientRect();
          const line = flowTourLine().getBoundingClientRect();
          const covers = note.left < line.right && note.right > line.left && note.top < line.bottom && note.bottom > line.top;
          return {{ rings: rings.length, stacked, covers }};
        }})()"""
        )
        check(seen["rings"] >= 1 and not seen["stacked"], f"rings on the same spot should merge into one: {seen}")
        check(not seen["covers"], f"the note should not cover the line you are told to write on: {seen}")
    finally:
        size(app, 1280, 760)
        tour_done(app)


ARROW_HITS = """(() => {
  const holes = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-ring')].map((ring) => { const [x, y, w, h] = ['x', 'y', 'width', 'height'].map((key) => Number(ring.getAttribute(key))); return { left: x, top: y, right: x + w, bottom: y + h }; });
  const note = [...document.querySelectorAll('.tour .tour-note')].find((item) => !item.classList.contains('tour-old')).getBoundingClientRect();
  const inside = (r, box) => r.left >= box.left - 2 && r.top >= box.top - 2 && r.right <= box.right + 2 && r.bottom <= box.bottom + 2;
  const controls = [...document.querySelectorAll('button, a[href], input, select, textarea, [role="button"]')].filter((item) => !item.closest('.tour, [hidden], [inert]')).map((item) => item.getBoundingClientRect()).filter((r) => r.width > 2 && r.height > 2 && r.width * r.height < 60000 && !holes.some((hole) => inside(r, hole)) && !inside(r, note));
  const lines = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-line .ink path:first-child')].map((path) => path.getAttribute('d').replace(/^M /, '').split(' L ').map((pair) => pair.split(' ').map(Number)));
  const hits = [];
  lines.forEach((points) => controls.forEach((r) => { if (points.some(([x, y]) => x > r.left && x < r.right && y > r.top && y < r.bottom)) hits.push([Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]); }));
  return { lines: lines.length, hits };
})()"""


def test_tour_arrows_never_cross_controls(app):
    app.fresh()
    try:
        size(app, 1920, 1080)
        tour_at(app, "Insert anything")
        seen = app.js(ARROW_HITS)
        check(seen["lines"] >= 1 and not seen["hits"], f"the Insert arrows should not run over other controls: {seen}")
    finally:
        size(app, 1280, 760)
        tour_done(app)


INSERT_AIM = """(() => {
  const rings = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-ring')].map((ring) => { const [x, y, w, h] = ['x', 'y', 'width', 'height'].map((key) => Number(ring.getAttribute(key))); return { left: x, top: y, right: x + w, bottom: y + h, area: w * h }; });
  const button = document.querySelector('#fbar .fpick.addmenu').getBoundingClientRect();
  const ring = rings.find((r) => r.area <= innerWidth * innerHeight * 0.18 && r.left <= button.left + 1 && r.top <= button.top + 1 && r.right >= button.right - 1 && r.bottom >= button.bottom - 1);
  const ends = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-line .ink path:first-child')].map((path) => path.getAttribute('d').replace(/^M /, '').split(' L ').pop().split(' ').map(Number));
  const near = !!ring && ends.some(([x, y]) => Math.max(ring.left - x, 0, x - ring.right) + Math.max(ring.top - y, 0, y - ring.bottom) < 24);
  const note = [...document.querySelectorAll('.tour .tour-note')].find((item) => !item.classList.contains('tour-old')).getBoundingClientRect();
  const covers = ['#fbar', '#statusbar'].map((sel) => document.querySelector(sel)).filter((item) => item && item.getClientRects().length && getComputedStyle(item).visibility !== 'hidden').map((item) => item.getBoundingClientRect()).filter((r) => r.width > 2 && r.height > 2 && note.left < r.right - 2 && note.right > r.left + 2 && note.top < r.bottom - 2 && note.bottom > r.top + 2).map((r) => [r.left, r.top, r.width, r.height].map(Math.round));
  const inside = (r, box) => r.left >= box.left - 2 && r.top >= box.top - 2 && r.right <= box.right + 2 && r.bottom <= box.bottom + 2;
  const controls = [...document.querySelectorAll('button, a[href], input, select, textarea, [role="button"]')].filter((item) => !item.closest('.tour, [hidden], [inert]')).map((item) => item.getBoundingClientRect()).filter((r) => r.width > 2 && r.height > 2 && r.width * r.height < 60000 && !(ring && inside(r, ring)) && !inside(r, note));
  const lines = [...TOUR.root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-line .ink path:first-child')].map((path) => path.getAttribute('d').replace(/^M /, '').split(' L ').map((pair) => pair.split(' ').map(Number)));
  const away = ([x, y]) => !ring || Math.max(ring.left - x, 0, x - ring.right) + Math.max(ring.top - y, 0, y - ring.bottom) > 16;
  const hits = controls.filter((r) => lines.some((points) => points.some(([x, y]) => away([x, y]) && x > r.left && x < r.right && y > r.top && y < r.bottom))).map((r) => [r.left, r.top, r.width, r.height].map(Math.round));
  return { rings: rings.map((r) => [r.left, r.top, r.right - r.left, r.bottom - r.top].map(Math.round)), ringed: !!ring, near, covers, hits, note: [note.left, note.top, note.width, note.height].map(Math.round) };
})()"""


def test_next_into_insert_keeps_the_button_ringed(app):
    app.fresh()
    try:
        for width, height in ((1280, 720), (1280, 800)):
            size(app, width, height)
            tour_at(app, "Just type")
            spot = app.js(f"(() => {{ const r = {NOTE}[0].querySelector('.tour-next').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
            app.browser.click(*spot)
            app.wait(f"{NOTE}.length === 1 && {NOTE}[0].querySelector('.tour-title').textContent === 'Insert anything' && !!TOUR.root.querySelector('.tour-arrow:not(.tour-old) .tour-line')", 8, "the Insert step")
            time.sleep(0.9)
            seen = app.js(INSERT_AIM)
            check(seen["ringed"] and seen["near"], f"at {width}x{height} Insert should keep its own ring and arrow: {seen}")
            check(not seen["covers"], f"at {width}x{height} the Insert note should stay off the bars: {seen}")
            check(not seen["hits"], f"at {width}x{height} the Insert arrow should not run over other controls: {seen}")
            tour_done(app)
    finally:
        size(app, 1280, 760)
        tour_done(app)

def test_the_flow_tour_names_what_you_see(app):
    app.fresh()
    seen = app.js(
        """(() => {
      const insert = FLOW_TOUR.find((step) => step.title === 'Insert anything');
      const cite = FLOW_TOUR.find((step) => step.title === 'Cite and refer');
      const label = document.querySelector('#fbar .fpick.addmenu').textContent.trim();
      const visual = FLOW_TOUR.find((step) => step.title === 'Change a chart, table or picture');
      return { label, says: insert.text.includes(label), cite: cite.points.map((get) => get()).every((item) => item && item.matches('p, h1, h2, h3, li')), glide: /glideScroll/.test(String(visual.show)) };
    })()"""
    )
    check(seen["says"], f"the Insert step should name the button as it reads: {seen}")
    check(seen["cite"], f"the cite step should point at the line you are writing: {seen}")
    check(not seen["glide"], f"the tour brings far targets into view itself: {seen}")


def test_the_tour_waits_for_the_file_picker(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.toured'); localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); window.__pick = chooseFiles({ title: 'Open' }); 0")
    app.wait("!!document.querySelector('.fp-back:not(.leaving)')", 5, "the file picker")
    app.js("startTour(); 0")
    time.sleep(0.4)
    check(app.js("!TOUR.root"), "the tour must not start over the file picker")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.fp-back')", 5, "the file picker to close")
    app.wait("!!TOUR.root", 6, "the tour once the picker closed")
    tour_done(app)


def test_escape_in_the_colour_picker_puts_the_look_back(app):
    app.fresh()
    home_open(app)
    was = app.js("UI.theme")
    app.js("localStorage.removeItem('studio.themed'); localStorage.setItem('studio.welcomed', '1'); pickTheme(); 0")
    app.wait("!!document.querySelector('.theme-pick:not(.leaving)')", 5, "the colour picker")
    time.sleep(0.4)
    app.js("[...document.querySelectorAll('.theme-pick .theme-tile')].find((tile) => !tile.classList.contains('on')).click(); 0")
    time.sleep(0.2)
    changed = app.js("UI.theme")
    check(changed != was, f"a tile should change the look: {was} {changed}")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.theme-pick:not(.leaving)')", 5, "Escape to close the colour picker")
    check(app.js("UI.theme") == was, f"Escape should cancel and put the old look back: {app.js('UI.theme')} vs {was}")


def test_the_welcome_card_fits_a_narrow_window_at_a_large_size(app):
    app.fresh()
    home_open(app)
    was = app.js("UI.size")
    try:
        size(app, 520, 760)
        app.js("UI.size = 1.4; applyAppearance(); localStorage.setItem('studio.welcomed', '1'); localStorage.removeItem('studio.who'); localStorage.removeItem('studio.who-skipped'); welcomeAsk(); 0")
        app.wait("!!document.querySelector('#welcomeSheet .welcome-card')", 5, "the welcome")
        time.sleep(0.8)
        seen = app.js("(() => { const r = document.querySelector('#welcomeSheet .welcome-card').getBoundingClientRect(); return { left: r.left, right: r.right, w: innerWidth }; })()")
        check(seen["left"] >= 0 and seen["right"] <= seen["w"], f"the welcome card should fit the window at a large size: {seen}")
        app.browser.key("Escape")
        time.sleep(0.5)
    finally:
        app.js(f"UI.size = {was}; applyAppearance(); localStorage.removeItem('studio.who-skipped'); localStorage.setItem('studio.who', 'ib'); whoRefresh(); 0")
        size(app, 1280, 760)


def test_home_open_waits_for_the_real_end(app):
    app.fresh()
    app.js(
        """(() => {
      const start = document.getElementById('start');
      window.__after = 0;
      window.__startWas = start.hidden;
      start.hidden = false;
      start.classList.add('feel-keep');
      homeAfter(() => (window.__after = performance.now()));
      setTimeout(() => {
        start.classList.remove('feel-keep');
        start.hidden = true;
      }, 3200);
      return 0;
    })()"""
    )
    time.sleep(2.9)
    check(app.js("window.__after === 0"), "the open should not be called done while it is still running")
    app.wait("window.__after > 0", 3, "done once the open really ends")
    app.js("document.getElementById('start').hidden = window.__startWas; 0")


def test_a_gliding_highlight_answers_a_press(app):
    app.fresh()
    app.js("(() => { const menu = h('div', { class: 'fmenu', id: 'pressMenu', style: 'position:fixed;left:200px;top:200px;z-index:900' }, ...['One', 'Two', 'Three'].map((text) => h('button', { type: 'button', class: 'frow', text }))); document.body.append(menu); return 0; })()")
    app.wait("!!document.querySelector('#pressMenu.has-hl')", 5, "the menu")
    time.sleep(0.5)
    spot = app.js("(() => { const r = document.querySelectorAll('#pressMenu .frow')[1].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.4)
    paint = "(() => { const hl = document.querySelector('#pressMenu > .menu-hl.on'); return hl ? getComputedStyle(hl).backgroundColor : 'off'; })()"
    rest = app.js(paint)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": spot[0], "y": spot[1], "button": "left", "clickCount": 1})
    time.sleep(0.3)
    held = app.js(paint)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 4, "y": 400})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": 4, "y": 400, "button": "left", "clickCount": 1})
    app.js("document.getElementById('pressMenu').remove(); 0")
    check(rest.startswith(("rgb", "color(")) and held.startswith(("rgb", "color(")) and rest != held, f"the highlight should deepen while a row is pressed: {rest} then {held}")


def test_typing_right_after_start_is_never_eaten_by_the_tour(app):
    app.fresh()
    home_open(app)
    app.js("localStorage.removeItem('studio.toured'); localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); 0")
    click(app, "document.querySelector('#recent > .home-new')")
    app.wait("!document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && FLOW.on && !!FLOW.editor && FLOW.editor.view.hasFocus() && /^Untitled document/.test(S.name || '')", 15, "the new document with the caret")
    words = "alpha bravo charlie delta echo foxtrot golf hotel india juliet"
    try:
        app.js("FLOW.editor.commands.focus('end'); 0")
        covered = False
        for char in words:
            key(app, char)
            time.sleep(0.09)
            covered = covered or bool(app.js("!!TOUR.root"))
        time.sleep(0.4)
        text = app.js("FLOW.editor.state.doc.textContent")
        check(not covered, "the tour must not open while you type")
        check(words in text, f"every key should reach the page: {text!r}")
        app.wait("!!TOUR.root", 10, "the tour once you stop typing")
        key(app, "k")
        time.sleep(0.4)
        seen = app.js("({ tour: !!TOUR.root, text: FLOW.editor.state.doc.textContent, focus: FLOW.editor.view.hasFocus() })")
        check(not seen["tour"] and seen["text"].endswith(words + "k") and seen["focus"], f"a letter typed over the tour should put the tour away and land on the page: {seen}")
    finally:
        tour_done(app)
        for path in app.essays.glob("Untitled document*.txt"):
            try:
                path.unlink()
            except OSError:
                pass


NATIVE = """(() => {
  window.__closedAt = 0;
  window.pywebview = { api: {
    minimize() {}, maximize_toggle: async () => 'normal', fullscreen_toggle: async () => 'normal', state: async () => 'normal', start_drag() {}, start_resize() {},
    close() {
      window.__closedAt = Date.now();
      api = () => new Promise(() => {});
      navigator.sendBeacon = () => true;
      window.fetch = () => new Promise(() => {});
    },
  } };
  S.nativeBound = false;
  bindNative();
  return 0;
})()"""


def test_closing_the_window_keeps_the_last_words_in_the_record(app):
    app.fresh()
    app.wait("PR.started && !PR.queue.length", 15, "the record to start")
    app.js(NATIVE)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    write(app, " Rail came later", 0.05)
    time.sleep(0.2)
    click(app, "document.getElementById('wClose')")
    app.wait("window.__closedAt > 0", 10, "the window to close")
    time.sleep(1.5)
    lines = record_lines(app)
    typed = [line for line in lines if line.get("kind") == "type" and "Rail came later" in json.dumps(line)]
    check(typed, f"the last words typed before closing must reach the record: {[line.get('kind') for line in lines[-4:]]}")
    check(lines and lines[-1].get("kind") == "close", f"closing the window should write close last: {[line.get('kind') for line in lines[-4:]]}")
    check("Rail came later" in app.essay.read_text(encoding="utf-8"), "the words should be saved too")


def test_skipping_the_tour_on_the_sample_brings_back_keep_a_copy(app):
    app.fresh()
    home_open(app)
    app.js("localStorage.removeItem('studio.toured'); localStorage.setItem('studio.learn', JSON.stringify({ offered: true })); openSample(); 0")
    try:
        app.wait("S.sample && !!TOUR.root && document.getElementById('toast').textContent.includes('Keep a copy')", 20, "the sample with the tour and its toast")
        time.sleep(7)
        click(app, "document.querySelector('.tour-note:not(.tour-old) .tour-skip')")
        app.wait("!TOUR.root", 5, "the tour to end")
        time.sleep(1.5)
        seen = app.js("(() => { const t = document.getElementById('toast'); return { shown: !t.hidden && !t.classList.contains('leaving') && t.getBoundingClientRect().width > 50, text: t.textContent }; })()")
        check(seen["shown"] and "Keep a copy" in seen["text"], f"after the tour the sample should still offer Keep a copy: {seen}")
    finally:
        tour_done(app)


TESTS = [
    test_tour_motion_uses_the_tokens,
    test_a_new_document_from_home_gets_the_tour,
    test_the_tour_waits_for_open_sheets,
    test_tour_notes_never_cover_what_they_point_at,
    test_big_panels_are_lit_whole,
    test_a_chart_below_the_fold_still_gets_its_step,
    test_the_tour_hands_back_your_caret,
    test_keys_follow_the_focused_tour_button,
    test_the_old_note_leaves_as_soon_as_you_press_next,
    test_a_welcome_choice_shows_before_the_sheet_closes,
    test_the_welcome_picks_colours_in_place,
    test_first_run_with_a_document_asks_once_then_tours,
    test_escape_leaves_the_colour_picker,
    test_the_insert_step_is_not_held_by_thumbnails,
    test_leaving_mid_tour_does_not_grab_the_page,
    test_narrow_tour_rings_merge_and_notes_spare_the_line,
    test_tour_arrows_never_cross_controls,
    test_next_into_insert_keeps_the_button_ringed,
    test_the_flow_tour_names_what_you_see,
    test_the_tour_waits_for_the_file_picker,
    test_escape_in_the_colour_picker_puts_the_look_back,
    test_the_welcome_card_fits_a_narrow_window_at_a_large_size,
    test_home_open_waits_for_the_real_end,
    test_a_gliding_highlight_answers_a_press,
    test_typing_right_after_start_is_never_eaten_by_the_tour,
    test_closing_the_window_keeps_the_last_words_in_the_record,
    test_skipping_the_tour_on_the_sample_brings_back_keep_a_copy,
]


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            if words and not any(word in test.__name__ for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
