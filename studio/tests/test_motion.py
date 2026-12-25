import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import NOTE_STATE, App, add_comment, check, files_close, files_go, files_open, home_open

STUDIO = Path(__file__).resolve().parent.parent

PROPS = ["background-color", "color", "border-top-color", "box-shadow", "opacity", "transform", "translate", "scale", "rotate", "filter"]

SUBJECTS = r"""(() => {
  document.querySelectorAll('[data-motion-probe]').forEach((el) => el.removeAttribute('data-motion-probe'));
  const subjects = new Set();
  const walk = (rules) => [...rules].forEach((rule) => {
    if (rule.cssRules && rule.cssRules.length && !rule.selectorText) walk(rule.cssRules);
    const text = rule.selectorText;
    if (!text || !text.includes(':hover')) return;
    text.split(/,(?![^(]*\))/).forEach((part) => {
      const clean = part.replace(/:where\(:not\(\[data-hover-still-here\] (?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)\)/g, '').trim();
      if (!/:hover(?:[:.\[][^\s>+~]*)?$/.test(clean) || clean.includes('::')) return;
      subjects.add(clean.replace(/:hover/g, ''));
    });
  });
  [...document.styleSheets].forEach((sheet) => {
    try {
      walk(sheet.cssRules);
    } catch (error) {
      return;
    }
  });
  const seen = new Set();
  let count = 0;
  subjects.forEach((selector) => {
    let found = [];
    try {
      found = [...document.querySelectorAll(selector)];
    } catch (error) {
      return;
    }
    found.forEach((el) => {
      if (seen.has(el) || !el.getClientRects().length || el.closest('[hidden], [inert], .leaving, .mode-ghost')) return;
      const box = el.getBoundingClientRect();
      if (box.width < 4 || box.bottom < 0 || box.top > innerHeight || box.right < 0 || box.left > innerWidth) return;
      seen.add(el);
      el.setAttribute('data-motion-probe', count);
      count += 1;
    });
  });
  return count;
})()"""

READ_ONE = """((k, props) => {
  const el = document.querySelector(`[data-motion-probe="${k}"]`);
  if (!el) return null;
  const style = getComputedStyle(el);
  return props.map((name) => style.getPropertyValue(name).replace(/^0px$|^0px 0px$|^none$/, 'none'));
})"""

EASED = """((k) => {
  const el = document.querySelector(`[data-motion-probe="${k}"]`);
  if (!el) return null;
  const style = getComputedStyle(el);
  const props = style.transitionProperty.split(',').map((part) => part.trim());
  const spans = style.transitionDuration.split(',').map((part) => parseFloat(part) * (part.trim().endsWith('ms') ? 1 : 1000));
  return props.map((prop, i) => [prop, spans[i % spans.length] || 0]);
})"""

NAME = """((k) => {
  const path = [];
  for (let el = document.querySelector(`[data-motion-probe="${k}"]`); el && el !== document.body && path.length < 3; el = el.parentElement) path.unshift(el.id ? `#${el.id}` : el.tagName.toLowerCase() + (el.classList.length ? `.${[...el.classList].slice(0, 2).join('.')}` : ''));
  return path.join(' > ');
})"""


def awake(app):
    for x, y in ((6, 420), (9, 424), (12, 428)):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.4)


def snaps(app, where):
    awake(app)
    count = app.js(SUBJECTS)
    check(count > 5, f"{where}: too few hover targets found to check ({count})")
    app.browser.send("DOM.enable")
    app.browser.send("CSS.enable")
    root = app.browser.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    nodes = app.browser.send("DOM.querySelectorAll", {"nodeId": root, "selector": "[data-motion-probe]"})["nodeIds"]
    keys = [app.js(f"document.querySelectorAll('[data-motion-probe]')[{i}].getAttribute('data-motion-probe')") for i in range(len(nodes))]
    read = lambda key: app.js(f"{READ_ONE}({key}, {json.dumps(PROPS)})")
    found = []
    for state in (["hover"], ["hover", "active"]):
        before = {key: read(key) for key in keys}
        leave = {key: app.js(f"{EASED}({key})") for key in keys}
        for node in nodes:
            app.browser.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": state})
        time.sleep(0.8)
        after = {key: read(key) for key in keys}
        enter = {key: app.js(f"{EASED}({key})") for key in keys}
        for node in nodes:
            app.browser.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": []})
        for key in keys:
            if not before[key] or not after[key] or enter[key] is None or leave[key] is None:
                continue
            was = dict(zip(PROPS, before[key]))
            now = dict(zip(PROPS, after[key]))
            changed = [name for name in PROPS if was[name] != now[name]]
            follows = lambda name: name == "border-top-color" and "color" in changed and was[name] == was["color"] and now[name] == now["color"]
            bare = [name for name in changed if not (covered(name, enter[key]) and covered(name, leave[key])) and not (follows(name) and covered("color", enter[key]) and covered("color", leave[key]))]
            if bare:
                found.append(f"{app.js(f'{NAME}({key})')} :{state[-1]} {bare}")
        time.sleep(0.4)
    return found


COVERS = {
    "background-color": {"all", "background", "background-color"},
    "color": {"all", "color"},
    "border-top-color": {"all", "border", "border-color", "border-top", "border-top-color"},
    "box-shadow": {"all", "box-shadow"},
    "opacity": {"all", "opacity"},
    "transform": {"all", "transform"},
    "translate": {"all", "translate"},
    "scale": {"all", "scale"},
    "rotate": {"all", "rotate"},
    "filter": {"all", "filter"},
}


def covered(name, eased):
    return any(prop in COVERS[name] and span > 0 for prop, span in eased)


THEMES = ["periwinkle", "light", "paper", "docs", "dark", "ink"]


def test_hover_and_press_never_snap(app):
    app.fresh()
    bad = []
    try:
        for theme in THEMES:
            app.js(f"UI.theme = '{theme}'; applyAppearance()")
            time.sleep(0.5)
            bad += [f"[{theme}] {item}" for item in snaps(app, f"write in {theme}")]
        home_open(app)
        bad += [f"[home] {item}" for item in snaps(app, "home")]
    finally:
        app.js("UI.theme = 'periwinkle'; applyAppearance()")
    check(not bad, "these change state with no motion on hover or press:\n    " + "\n    ".join(sorted(set(bad))))


SAMPLE_VIEW = r"""(async () => {
  const out = [];
  document.querySelector('#dock .view-opt:not(.on)').click();
  for (let i = 0; i < 6; i += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    const ghosts = [...document.querySelectorAll('.view-ghost')];
    const live = [...document.querySelectorAll('#scroll:not(.mode-ghost) > :not([hidden])')].filter((el) => el.getAnimations().some((anim) => anim.animationName === 'view-in'));
    out.push({ ghosts: ghosts.length, fading: ghosts.filter((el) => el.getAnimations().length).length, coming: live.length });
  }
  return out;
})()"""


def test_write_and_preview_cross_fade(app):
    app.fresh()
    awake(app)
    for leg in ("preview", "write"):
        frames = app.js(SAMPLE_VIEW)
        if leg == "preview":
            check(any(frame["ghosts"] and frame["fading"] for frame in frames), f"going to {leg}, the toolbar should lift away, not vanish: {frames}")
        check(any(frame["coming"] for frame in frames), f"going to {leg}, the new view should fade in: {frames}")
        time.sleep(0.8)
        left = app.js("document.querySelectorAll('.view-ghost').length")
        check(left == 0, f"going to {leg}, the fading copy should be gone afterwards: {left}")
        check(app.js("!document.documentElement.classList.contains('view-in')"), f"going to {leg}, the fade class should clear")
    check(app.js("FLOW.on && document.querySelectorAll('#fbar').length === 1"), "back in Write there should be one toolbar")
    app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    try:
        frames = app.js(SAMPLE_VIEW)
        check(not any(frame["ghosts"] or frame["coming"] for frame in frames), f"with reduced motion the switch should not fade: {frames}")
        time.sleep(0.3)
        app.js("document.querySelector('#dock .view-opt:not(.on)').click()")
    finally:
        app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})
    errors = [error for error in json.loads(app.errors()) if "ResizeObserver loop" not in error]
    check(not errors, f"page errors: {errors}")


def test_toast_eases_new_words_in_place(app):
    app.fresh()
    app.js("(() => { const node = document.getElementById('toast'); if (node && !node.hidden) conceal(node); })()")
    app.wait("(() => { const node = document.getElementById('toast'); return !node || node.hidden; })()", 5, "an earlier toast to leave")
    first = app.js("(() => { toast('One thing'); const node = document.getElementById('toast'); return { swap: node.classList.contains('swap'), text: node.textContent }; })()")
    check(first == {"swap": False, "text": "One thing"}, f"a fresh toast should arrive on its own motion: {first}")
    time.sleep(0.5)
    second = app.js("(() => { toast('Another thing', 'ok'); const node = document.getElementById('toast'); const text = node.querySelector('.toast-text'); return { swap: node.classList.contains('swap'), ok: node.classList.contains('ok'), moving: text.getAnimations().some((anim) => anim.animationName === 'toast-swap') }; })()")
    check(second == {"swap": True, "ok": True, "moving": True}, f"words replacing a showing toast should ease in, not snap: {second}")
    app.js("conceal(document.getElementById('toast'))")
    time.sleep(0.6)
    third = app.js("(() => { toast('Fresh again'); return document.getElementById('toast').classList.contains('swap'); })()")
    check(third is False, "a toast shown after the last one left should not be marked as a swap")
    app.js("conceal(document.getElementById('toast'))")


PILL_WIDTHS = r"""(async () => {
  const pill = document.getElementById('statusPill');
  setStatus('ok');
  await new Promise((done) => setTimeout(done, 400));
  const start = Math.round(pill.getBoundingClientRect().width);
  setStatus('busy');
  const widths = [];
  for (let i = 0; i < 30; i += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    widths.push(Math.round(pill.getBoundingClientRect().width));
  }
  await new Promise((done) => setTimeout(done, 400));
  return { start, widths, settled: Math.round(pill.getBoundingClientRect().width), natural: Math.round(pill.getBoundingClientRect().width / pill.offsetWidth * pill.scrollWidth) };
})()"""


def test_status_pill_eases_its_width(app):
    app.fresh()
    got = app.js(PILL_WIDTHS)
    moved = sorted(set(got["widths"] + [got["start"]]))
    check(len(moved) >= 4, f"the status pill should ease between widths, not snap: {got}")
    check(abs(got["settled"] - got["natural"]) <= 1, f"the status pill should land on its natural width: {got}")


TITLE_BREAKS = r"""(() => {
  const view = document.querySelector('#bar .title-wrap .title-view');
  const wrap = view && view.parentElement;
  if (!view || !view.getClientRects().length) return null;
  const text = view.firstChild;
  if (!text || text.nodeType !== 3) return null;
  const lines = [];
  const range = document.createRange();
  let top = null;
  const box = view.getBoundingClientRect();
  for (let i = 0; i < text.length; i += 1) {
    range.setStart(text, i);
    range.setEnd(text, i + 1);
    const rect = range.getClientRects()[0];
    if (!rect || rect.top > box.bottom - 2) continue;
    if (top === null || rect.top > top + 4) {
      lines.push(i);
      top = rect.top;
    }
  }
  const bad = lines.slice(1).filter((at) => !/\s/.test(text.data[at - 1]) && !/\s/.test(text.data[at]));
  return { width: Math.round(wrap.getBoundingClientRect().width), two: wrap.classList.contains('two'), lines: lines.length, bad: bad.map((at) => text.data.slice(Math.max(0, at - 4), at) + '|' + text.data.slice(at, at + 4)) };
})()"""


def test_header_title_never_breaks_inside_a_word(app):
    app.fresh()
    seen = []
    try:
        for width in (520, 600, 680, 760, 880, 1000):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 800, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(0.9)
            got = app.js(TITLE_BREAKS)
            if not got:
                continue
            seen.append((width, got))
            check(not got["bad"], f"at {width}px wide the header title breaks inside a word: {got}")
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    check(seen, "the header title should be visible at some width")


COUNT_EARLY = r"""(async () => {
  const node = document.createElement('span');
  node.textContent = '8 pages';
  document.body.append(node);
  const real = performance.now.bind(performance);
  performance.now = () => real() + 40;
  try {
    countText(node, 0, 8, (value) => String(Math.round(value)));
  } finally {
    performance.now = real;
  }
  const seen = [];
  for (let i = 0; i < 4; i += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    seen.push(node.textContent);
  }
  node.remove();
  return seen;
})()"""


def test_tweens_never_run_backwards_before_they_start(app):
    if not app.js("typeof countText === 'function'"):
        app.fresh()
    seen = app.js(COUNT_EARLY)
    check(not any(text.startswith("-") for text in seen), f"a count that starts between frames should never show a number below where it began: {seen}")
    pattern = re.compile(r"Math\.min\(1, \((now|time|stamp)\s*-\s*(began|begin)\)\s*/")
    loose = []
    for path in sorted(STUDIO.glob("*.js")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line) and "Math.max(0, Math.min(1, (" not in line:
                loose.append(f"{path.name}:{number}")
    check(not loose, f"frame-timed tweens must clamp below 0 too, or the first frame can run backwards: {loose}")


STACKED_ENTRANCES = r"""(async (order) => {
  const frame = () => new Promise((done) => requestAnimationFrame(done));
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));
  const root = document.documentElement;
  if (order === 'mode-then-view') {
    if (FLOW.on) flowShow(false);
    await modeSet('think');
    await wait(900);
  } else {
    if (!FLOW.on) flowShow(true);
    await wait(900);
  }
  const out = [];
  const began = performance.now();
  const run = order === 'mode-then-view'
    ? (async () => { await modeSet('write'); if (!FLOW.on) flowShow(true); })()
    : (async () => { flowShow(false); await wait(60); await modeSet('think'); await wait(120); await modeSet('write'); })();
  while (performance.now() - began < 1000) {
    await frame();
    const live = [...document.querySelectorAll('#scroll:not(.mode-ghost) > :not([hidden])')];
    const seen = root.classList.contains('think-mode') || !live.length ? null : Math.min(...live.map((el) => parseFloat(getComputedStyle(el).opacity)));
    out.push([Math.round(performance.now() - began), seen, root.classList.contains('mode-in'), root.classList.contains('view-in')]);
  }
  await run;
  return out;
})"""


def test_view_and_mode_entrances_never_stack(app):
    for order in ("mode-then-view", "view-then-mode"):
        app.fresh()
        awake(app)
        frames = app.js(f"{STACKED_ENTRANCES}({json.dumps(order)})")
        shown = [frame for frame in frames if frame[1] is not None]
        top = next((i for i, frame in enumerate(shown) if frame[1] >= 0.95), None)
        check(top is not None, f"{order}: the page should finish fading in: {frames}")
        blinks = [frame for frame in shown[top:] if frame[1] < 0.5]
        check(not blinks, f"{order}: once the page has faded in it must not blink out again: {blinks} in {frames}")
        check(not any(frame[2] and frame[3] for frame in frames), f"{order}: a view fade and a mode slide must never run together: {frames}")
        if not app.js("FLOW.on"):
            app.js("flowShow(true)")
    errors = [error for error in json.loads(app.errors()) if "ResizeObserver loop" not in error]
    check(not errors, f"page errors: {errors}")


def test_view_ghosts_carry_no_duplicate_ids(app):
    app.fresh()
    awake(app)
    got = app.js(r"""(async () => {
  document.querySelector('#dock .view-opt:not(.on)').click();
  for (let i = 0; i < 12 && !document.querySelector('.view-ghost'); i += 1) await new Promise((done) => requestAnimationFrame(done));
  const ghosts = [...document.querySelectorAll('.view-ghost')];
  const inner = ghosts.reduce((sum, el) => sum + el.querySelectorAll('[id]').length, 0);
  const ids = [...document.querySelectorAll('[id]')].map((el) => el.id).filter((id) => id !== 'fbar');
  const twice = ids.filter((id, i) => ids.indexOf(id) !== i);
  await new Promise((done) => setTimeout(done, 700));
  document.querySelector('#dock .view-opt:not(.on)').click();
  return { ghosts: ghosts.length, inner, twice };
})()""")
    check(got["ghosts"] >= 1, f"the toolbar should leave as a ghost: {got}")
    check(got["inner"] == 0 and not got["twice"], f"ghost copies must not duplicate ids inside them: {got}")


GLIDE_STOP = r"""(async (size) => {
  UI.size = size;
  applyAppearance();
  await new Promise((done) => setTimeout(done, 500));
  const scroll = document.getElementById('scroll');
  const blocks = [...FLOW.editor.view.dom.children];
  const target = blocks[Math.floor(blocks.length * 0.7)];
  scroll.scrollTop = 0;
  await new Promise((done) => requestAnimationFrame(done));
  glideScroll(scroll, scrollAt(scroll, target.getBoundingClientRect().top) - 140);
  await new Promise((done) => setTimeout(done, 1100));
  const zoom = scroll.getBoundingClientRect().height / scroll.offsetHeight;
  const off = (target.getBoundingClientRect().top - scroll.getBoundingClientRect().top) / zoom;
  return { zoom: Math.round(zoom * 100) / 100, off: Math.round(off), max: scroll.scrollTop >= scroll.scrollHeight - scroll.clientHeight - 1 };
})"""


def test_glides_land_under_ui_zoom(app):
    app.fresh()
    awake(app)
    for size in (1.12, 1.25):
        got = app.js(f"{GLIDE_STOP}({size})")
        check(got["max"] or abs(got["off"] - 140) <= 3, f"at UI size {size} a glide should stop exactly where asked: {got}")
    source = "\n".join((STUDIO / name).read_text(encoding="utf-8") for name in ("flow-view.js", "check.js", "comments.js", "ui.js"))
    mixed = re.findall(r"glideScroll\([^\n]*scrollTop \+[^\n]*getBoundingClientRect\(\)\.top", source)
    check(not mixed, f"glide targets must convert viewport pixels with scrollAt: {mixed}")
    app.js("UI.size = 1.12; applyAppearance()")


def test_menus_light_a_row_only_when_it_means_something(app):
    app.fresh()
    awake(app)
    got = app.js(r"""(() => {
  const root = document.documentElement;
  root.classList.remove('kbd');
  const button = document.createElement('button');
  document.body.append(button);
  const lit = () => openMenu.node.querySelectorAll('.list-row.active').length;
  showMenu(button, [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }], null, () => {});
  const plain = lit();
  closeMenu();
  showMenu(button, [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }], 'b', () => {});
  const radio = lit();
  closeMenu();
  showMenu(button, [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }], null, () => {});
  const row = () => (openMenu ? [...openMenu.node.querySelectorAll('.list-row')].findIndex((entry) => entry.classList.contains('active')) : null);
  const key = (name) => button.dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));
  key('ArrowDown');
  const arrow = row();
  key('ArrowDown');
  const next = row();
  closeMenu();
  let picked = null;
  showMenu(button, [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }], null, (value) => { picked = value; });
  key('Enter');
  const enter = { open: Boolean(openMenu), lit: row(), picked };
  key('Enter');
  const second = picked;
  if (openMenu) closeMenu();
  button.remove();
  return { plain, radio, arrow, next, enter, second };
})()""")
    check(got == {"plain": 0, "radio": 1, "arrow": 0, "next": 1, "enter": {"open": True, "lit": 0, "picked": None}, "second": "a"}, f"pointer menus should not light a row until it means something, and the first key should light the first row, not skip or pick it unseen: {got}")


def test_home_quote_keeps_line_breaks_as_spaces(app):
    app.fresh()
    got = app.js(r"""(() => {
  const ed = FLOW.editor;
  const end = ed.state.doc.content.size;
  ed.chain().insertContentAt(end, [{ type: 'paragraph', content: [{ type: 'text', text: 'Your name' }, { type: 'hardBreak' }, { type: 'text', text: 'Street address' }] }, { type: 'paragraph', content: [{ type: 'text', text: 'Output rose by ' }, { type: 'chip', attrs: { kind: 'math', src: '$x^2$' } }, { type: 'text', text: ' each year' }, { type: 'hardBreak' }, { type: 'text', text: 'Town' }, { type: 'hardBreak' }, { type: 'text', text: 'Country' }] }, { type: 'paragraph', content: [{ type: 'text', text: 'Rates fell by ' }, { type: 'chip', attrs: { kind: 'math', src: '$y_1$' } }, { type: 'text', text: ' last year.' }] }]).run();
  const size = ed.state.doc.content.size;
  const own = flowPeekAt(size - 1);
  const earlier = flowPeekAt(size - 1 - ed.state.doc.lastChild.nodeSize);
  ed.commands.undo();
  return { own: own && own.paras.join(' | '), earlier: earlier && earlier.paras.join(' | ') };
})()""")
    text = f"{got['earlier']} || {got['own']}"
    check(got["earlier"] and "nameStreet" not in text and "TownCountry" not in text and "Your name Street" in got["earlier"], f"hard line breaks must read as spaces in the resume quote: {got}")
    check("Output rose by x^2 each year Town" in text and "Rates fell by y_1 last year." in got["own"], f"chips must keep their own words in the resume quote: {got}")


TOAST_WIDTHS = r"""(async (first, second) => {
  const node = document.getElementById('toast');
  const act = (labels) => labels.map((label) => ({ label, run: () => {} }));
  toast(first.text, first.acts.length ? true : false, act(first.acts));
  await new Promise((done) => setTimeout(done, 600));
  const start = node.offsetWidth;
  toast(second.text, second.acts.length ? true : false, act(second.acts));
  const frames = [];
  for (let i = 0; i < 24; i += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    const box = node.getBoundingClientRect();
    const out = [...node.querySelectorAll('.toast-act')].filter((el) => {
      const r = el.getBoundingClientRect();
      return r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1;
    }).length;
    frames.push({ width: Math.round(node.offsetWidth), height: Math.round(node.offsetHeight), out, spill: node.scrollWidth > node.clientWidth + 1 });
  }
  const end = { width: node.offsetWidth, height: node.offsetHeight };
  conceal(node);
  await new Promise((done) => setTimeout(done, 500));
  return { start, frames, end };
})"""

TOAST_PAIRS = [
    ({"text": "Saved", "acts": []}, {"text": "Copied the whole section to the clipboard", "acts": []}),
    ({"text": "Saved", "acts": []}, {"text": "Not saved. The file may be read-only or in use.", "acts": ["Try again"]}),
    ({"text": "Pages are not updating. Your writing is saved.", "acts": ["Try again"]}, {"text": "Not saved. The file may be read-only or in use.", "acts": ["Try again"]}),
    ({"text": "Saved", "acts": []}, {"text": "This chart could not be drawn because one of its rows has a value that is not a number, so check the numbers in that row and try again", "acts": ["Report it"]}),
    ({"text": "Copied the whole section to the clipboard", "acts": []}, {"text": "Saved", "acts": []}),
]


def test_toast_eases_its_width_when_words_change(app):
    app.fresh()
    for first, second in TOAST_PAIRS:
        got = app.js(f"{TOAST_WIDTHS}({json.dumps(first)}, {json.dumps(second)})")
        where = f"{first['text'][:20]!r} then {second['text'][:20]!r}"
        frames = got["frames"]
        check(abs(frames[-1]["width"] - got["end"]["width"]) <= 1, f"{where}: the toast should land on its natural width: {got}")
        tall = [frame for frame in frames if frame["height"] > got["end"]["height"] + 1]
        check(not tall, f"{where}: words must never wrap into a taller toast while the width eases: {tall} in {got}")
        out = [frame for frame in frames if frame["out"] or frame["spill"]]
        check(not out, f"{where}: buttons and words must stay inside the toast while it eases: {out} in {got}")
        if first["text"] == "Saved" and not second["acts"]:
            steps = sorted({frame["width"] for frame in frames} | {got["start"]})
            check(len(steps) >= 4, f"{where}: a toast that swaps words should ease its width, not snap: {got}")


PILL_COUNT = r"""(async () => {
  const pill = document.getElementById('statusPill');
  S.words = 999;
  updatePill('ok');
  await new Promise((done) => setTimeout(done, 900));
  S.words = 1481;
  updatePill('ok');
  const out = [];
  for (let i = 0; i < 60; i += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    const words = pill.querySelector('span.words') || pill.children[1];
    out.push([Math.round(pill.getBoundingClientRect().width * 10) / 10, Boolean(pill.widthTween && pill.widthTween.playState === 'running'), words ? words.textContent : '']);
  }
  return out;
})()"""


def test_status_pill_hands_its_width_back_without_a_jump(app):
    app.fresh()
    frames = app.js(PILL_COUNT)
    settled = frames[-1][0]
    loose = [frame for frame in frames if not frame[1] and abs(frame[0] - settled) > 0.6]
    check(not loose, f"once the width tween ends, the counting pill must already sit at its final width: {loose} in {frames}")


SWITCH_SETTLE = r"""(async () => {
  const out = [];
  for (let leg = 0; leg < 2; leg += 1) {
    document.querySelector('#dock .view-opt:not(.on)').click();
    const moving = [];
    for (let i = 0; i < 12; i += 1) {
      await new Promise((done) => requestAnimationFrame(done));
      const scroll = document.getElementById('scroll');
      scroll.getAnimations().filter((anim) => anim.transitionProperty && /^(padding-top|top)$/.test(anim.transitionProperty)).forEach((anim) => moving.push(anim.transitionProperty));
    }
    out.push({ write: FLOW.on, moving: [...new Set(moving)] });
    await new Promise((done) => setTimeout(done, 700));
  }
  return out;
})()"""


def test_view_switch_does_not_settle_the_page(app):
    app.fresh()
    awake(app)
    got = app.js(SWITCH_SETTLE)
    check(all(not leg["moving"] for leg in got), f"switching Write and Preview should not slide the page into place afterwards: {got}")


def test_held_bar_shows_no_document_controls(app):
    app.fresh()
    got = app.js(r"""(() => {
  document.documentElement.classList.add('bar-hold');
  const out = [];
  document.querySelectorAll('#bar *').forEach((el) => {
    if (!el.getClientRects().length || el.closest('#winctl, #searchBtn, #homeBtn') || el.children.length) return;
    let seen = 1;
    for (let at = el; at && at !== document.body; at = at.parentElement) seen *= Number(getComputedStyle(at).opacity);
    if (seen > 0.05 && getComputedStyle(el).visibility !== 'hidden') out.push(el.id || el.className.baseVal || el.className || el.tagName);
  });
  document.documentElement.classList.remove('bar-hold');
  return out;
})()""")
    check(not got, f"while Home is held on screen the bar must not show document controls: {got}")


def test_comments_on_the_same_words_all_show_and_taps_focus_them(app):
    app.fresh()
    ids = [add_comment(app, "Newcomen", 6, 18, f"Point {i + 1}") for i in range(3)]
    time.sleep(0.6)
    state = app.js(NOTE_STATE)
    shown = sorted(rect["id"] for rect in state["rects"])
    check(shown == sorted(ids), f"three comments on the same words should all show a card: {shown} vs {ids}")
    app.js("notesFocus(null)")
    got = app.js(r"""(() => {
  const mark = [...document.querySelectorAll('.flow-doc .note-mark')].pop();
  const box = mark.getBoundingClientRect();
  const at = { clientX: box.left + Math.min(4, box.width / 2), clientY: box.top + box.height / 2, bubbles: true, cancelable: true };
  const view = FLOW.editor.view;
  const from = view.posAtDOM(mark, 0);
  FLOW.editor.chain().setTextSelection({ from, to: from + 3 }).run();
  mark.dispatchEvent(new MouseEvent('click', at));
  const dragged = FLOW.noteOn;
  FLOW.editor.chain().setTextSelection(from + 1).run();
  mark.dispatchEvent(new MouseEvent('click', at));
  const inner = document.elementsFromPoint(at.clientX, at.clientY).find((el) => el.classList && el.classList.contains('note-mark'));
  return { dragged, on: FLOW.noteOn, inner: inner && inner.dataset.note };
})()""")
    check(not got["dragged"], f"a drag that selects commented words should not focus a comment: {got}")
    check(got["on"] and got["on"] == got["inner"], f"a tap on commented words should focus the innermost comment: {got}")


def test_design_button_drops_its_label_when_narrow(app):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 420, "height": 820, "deviceScaleFactor": 1, "mobile": False})
    try:
        time.sleep(0.8)
        got = app.js(r"""(() => {
  const design = document.getElementById('designBtn');
  const modes = document.getElementById('modeSwitch');
  if (!design || !modes || !design.getClientRects().length || !modes.getClientRects().length) return { skipped: true };
  const a = design.getBoundingClientRect();
  const b = modes.getBoundingClientRect();
  const label = design.querySelector('span');
  return { overlap: Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * (Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top) ? 1 : 0), label: Boolean(label && label.getClientRects().length) };
})()""")
    finally:
        app.browser.send("Emulation.clearDeviceMetricsOverride", {})
        time.sleep(0.5)
    check(got.get("skipped") or not got["label"], f"at 420px the Design button should drop to its icon: {got}")


LAYERS = r"""(async (roots, ghosts, run, span) => {
  const frame = () => new Promise((done) => requestAnimationFrame(done));
  const texts = (scope) => {
    const out = new Set();
    scope.forEach((root) => {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      let node;
      while ((node = walker.nextNode()) && out.size < 500) {
        const el = node.parentElement;
        if (el && node.textContent.trim() && !el.closest('[hidden], script, style, title')) out.add(el);
      }
    });
    return out;
  };
  const live = () => [...document.querySelectorAll(roots)].filter((el) => !el.closest(ghosts));
  const alpha = (el, memo) => {
    if (!el || el.nodeType !== 1) return 1;
    if (memo.has(el)) return memo.get(el);
    const value = parseFloat(getComputedStyle(el).opacity) * alpha(el.parentElement, memo);
    memo.set(el, value);
    return value;
  };
  const sample = (els, memo) => [...els].map((el) => {
    if (!el.isConnected) return null;
    const box = el.getBoundingClientRect();
    if (box.width < 2 || box.height < 2 || box.bottom < 0 || box.top > innerHeight || box.right < 0 || box.left > innerWidth) return null;
    if (getComputedStyle(el).visibility !== 'visible') return null;
    const a = alpha(el, memo);
    return a > 0.02 ? { el, box, a, text: el.textContent.trim().slice(0, 24) } : null;
  }).filter(Boolean);
  const before = new Set(sample(texts(live()), new Map()).map((one) => one.el));
  const words = new Map([...before].map((el) => [el, el.textContent]));
  const bare = (el) => {
    const box = el.getBoundingClientRect();
    const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    return Boolean(top) && (top === el || el.contains(top) || top.contains(el));
  };
  const began = performance.now();
  const going = Promise.resolve().then(run);
  const out = [];
  while (performance.now() - began < span) {
    await frame();
    const memo = new Map();
    const kept = [...before].filter((el) => el.isConnected && words.get(el) === el.textContent && !el.closest(ghosts) && bare(el));
    const old = sample(new Set([...kept, ...texts([...document.querySelectorAll(ghosts)])]), memo);
    const fresh = sample([...texts(live())].filter((el) => !before.has(el) || words.get(el) !== el.textContent), memo);
    let worst = 0;
    let pair = null;
    old.forEach((a) => fresh.forEach((b) => {
      const wide = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left);
      const tall = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top);
      if (wide < 4 || tall < 4 || Math.min(a.a, b.a) <= worst) return;
      worst = Math.min(a.a, b.a);
      pair = [a.text, b.text];
    }));
    const top = (list) => Math.round(Math.max(0, ...list.map((one) => one.a)) * 100) / 100;
    out.push({ t: Math.round(performance.now() - began), old: top(old), fresh: top(fresh), worst: Math.round(worst * 100) / 100, pair });
  }
  await going;
  return out;
})"""

FOLDERS = {
    "Apps": ["Folder", "Budget plan.txt", "Calendar.txt", "Letters.txt", "Minutes.txt", "Notes on travel.txt", "Recipes.txt", "Reading list.txt", "Shopping.txt", "Timetable.txt"],
    "AI Art": ["Folder", "Brushes.txt", "Captions.txt", "Gallery notes.txt", "Ideas.txt", "Ink studies.txt", "Moodboard.txt", "Palette.txt", "Prompts.txt", "Sketches.txt"],
}


def folders(app):
    made = {}
    for name, items in FOLDERS.items():
        base = app.temp / "switch" / name
        for item in items:
            if "." in item:
                base.mkdir(parents=True, exist_ok=True)
                (base / item).write_text(f"{item}\n", encoding="utf-8")
            else:
                (base / item).mkdir(parents=True, exist_ok=True)
        made[name] = str(base)
    return made


def picker_open(app, where):
    app.js(f"chooseFiles({{ accept: '.txt,.manicule,.eb,.docx,.pdf', title: 'Open a document', purpose: 'essay', start: {json.dumps(where)} }}); 0")
    app.wait(f"FP.node && FP.listing && fpSame(FP.here, {json.dumps(where)}) && FP.cards.length > 5", 15, "the picker to list the folder")
    time.sleep(0.7)


def picker_close(app):
    if app.js("!!FP.node"):
        app.js("fpDone(null)")
    app.wait("!FP.node", 10, "the picker to close")
    time.sleep(0.4)


def tabs_two(app):
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    app.js("tabsAdd()")
    app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the new tab name to be editable")
    app.js("document.activeElement.blur()")
    app.js("FLOW.editor.commands.insertContent('<h1>Planning notes</h1><p>Visit the mill museum on Tuesday and copy the engine diagrams into the appendix before the draft is due.</p>')")
    time.sleep(0.8)
    app.js("tabsOpen(0)")
    time.sleep(0.9)


SWITCHES = {
    "picker-folder": ".fp-grid",
    "files-folder": ".fv-sheet .fp-grid",
    "mode-think": "#scroll, #think, #fbar",
    "mode-write": "#scroll, #think, #fbar",
    "tab-switch": "#scroll",
    "write-preview": "#scroll, #fbar",
}

GHOSTS = ".fp-ghost, .mode-ghost, .view-ghost"


def layers(app, name, run, span=700):
    return app.js(f"{LAYERS}({json.dumps(SWITCHES[name])}, {json.dumps(GHOSTS)}, async () => {{ {run} }}, {span})")


def stacked(frames, limit=0.3):
    return [frame for frame in frames if frame["worst"] > limit]


def test_switches_never_show_two_layers_at_once(app):
    app.fresh()
    awake(app)
    where = folders(app)
    a, b = json.dumps(where["Apps"]), json.dumps(where["AI Art"])
    found = {}
    picker_open(app, where["Apps"])
    try:
        for there, back in ((b, a), (a, b)):
            frames = layers(app, "picker-folder", f"await fpGo({there});")
            check(any(frame["fresh"] > 0.95 for frame in frames), f"picker: the new folder should finish showing: {frames}")
            found[f"picker to {there}"] = stacked(frames)
            time.sleep(0.4)
    finally:
        picker_close(app)
    files_open(app)
    try:
        files_go(app, where["Apps"])
        for there in (b, a):
            frames = layers(app, "files-folder", f"await fvGo({there});")
            check(any(frame["fresh"] > 0.95 for frame in frames), f"Files: the new folder should finish showing: {frames}")
            found[f"Files to {there}"] = stacked(frames)
            time.sleep(0.4)
    finally:
        files_close(app)
    for mode in ("think", "write"):
        frames = layers(app, f"mode-{mode}", f"await modeSet('{mode}');", 800)
        check(any(frame["fresh"] > 0.95 for frame in frames), f"{mode}: the new view should finish showing: {frames}")
        found[f"mode {mode}"] = stacked(frames)
        time.sleep(0.6)
    tabs_two(app)
    for index in (1, 0):
        frames = layers(app, "tab-switch", f"tabsOpen({index});")
        check(any(frame["fresh"] > 0.95 for frame in frames), f"tab {index}: the tab should finish showing: {frames}")
        found[f"tab {index}"] = stacked(frames)
        time.sleep(0.5)
    for leg in ("preview", "write"):
        frames = layers(app, "write-preview", "document.querySelector('#dock .view-opt:not(.on)').click();")
        found[leg] = stacked(frames)
        time.sleep(0.6)
    bad = {name: frames[:3] for name, frames in found.items() if frames}
    check(not bad, f"old and new content must never both be readable in the same place: {bad}")
    errors = [error for error in json.loads(app.errors()) if "ResizeObserver loop" not in error]
    check(not errors, f"page errors: {errors}")


def test_a_switch_highlight_glides_and_rests_unstretched(app):
    app.fresh()
    seen = app.js("""(async () => {
      const box = segmented([{ value: 'a', label: 'All' }, { value: 'b', label: 'A much longer choice' }, { value: 'c', label: 'Range' }], 'a', () => {});
      box.style.cssText = 'position: fixed; left: 40px; top: 200px; z-index: 999';
      document.body.append(box);
      const wait = (ms) => new Promise((done) => setTimeout(done, ms));
      const thumb = box.querySelector('.seg-thumb');
      const buttons = [...box.querySelectorAll('button')];
      const rest = (button) => {
        const shape = new DOMMatrix(getComputedStyle(thumb).transform);
        const a = thumb.getBoundingClientRect();
        const b = button.getBoundingClientRect();
        return { stretch: Math.abs(shape.a - 1), off: Math.max(Math.abs(a.left - b.left), Math.abs(a.right - b.right)) };
      };
      await wait(400);
      const first = rest(buttons[0]);
      buttons[1].click();
      const steps = [];
      const began = performance.now();
      let turned = false;
      while (performance.now() - began < 900) {
        await new Promise(requestAnimationFrame);
        steps.push(thumb.getBoundingClientRect().left);
        if (!turned && performance.now() - began > 130) {
          turned = true;
          buttons[2].click();
        }
      }
      const last = rest(buttons[2]);
      box.remove();
      const span = Math.max(...steps) - Math.min(...steps);
      return { first, last, places: new Set(steps.map(Math.round)).size, jump: Math.max(...steps.slice(1).map((x, i) => Math.abs(x - steps[i]))) / span };
    })()""")
    check(seen["first"]["stretch"] < 0.001 and seen["first"]["off"] < 1.5, f"the highlight starts out of shape: {seen}")
    check(seen["last"]["stretch"] < 0.001 and seen["last"]["off"] < 1.5, f"the highlight rests out of shape: {seen}")
    check(seen["places"] > 5 and seen["jump"] < 0.7, f"the highlight jumps instead of gliding: {seen}")


def test_the_mode_highlight_stays_in_its_track(app):
    app.fresh()
    glide = """(async () => {
  const box = document.querySelector('#modeSwitch');
  const thumb = box.querySelector('.mode-thumb');
  const out = { left: 99, right: 99, widths: [] };
  const began = performance.now();
  document.querySelector('#modeSwitch [data-mode=TO]').click();
  while (performance.now() - began < 1000) {
    await new Promise(requestAnimationFrame);
    const a = thumb.getBoundingClientRect(), b = box.getBoundingClientRect();
    out.left = Math.min(out.left, a.left - b.left);
    out.right = Math.min(out.right, b.right - a.right);
    out.widths.push(b.width);
  }
  return { left: +out.left.toFixed(1), right: +out.right.toFixed(1), shrink: +(Math.max(...out.widths) - Math.min(...out.widths)).toFixed(1) };
})()"""
    for start, end in (("think", "proof"), ("proof", "think"), ("write", "proof"), ("proof", "write"), ("think", "write")):
        app.js(f"document.querySelector('#modeSwitch [data-mode={start}]').click(); 0")
        time.sleep(1.6)
        seen = app.js(glide.replace("TO", end))
        check(seen["left"] >= 0 and seen["right"] >= 0, f"the highlight leaves its track from {start} to {end}: {seen}")
        check(seen["shrink"] < 1, f"the track changes its width from {start} to {end}: {seen}")


def test_pages_keep_their_shape_when_the_layout_switches(app):
    app.fresh()
    home_open(app)
    seen = app.js("""(async () => {
      const wait = (ms) => new Promise((done) => setTimeout(done, ms));
      const more = document.querySelector('#homeAll');
      if (more) more.click();
      await wait(900);
      const page = () => document.querySelector('#recent > .sheet-slot .home-stack');
      if (!page()) return null;
      const button = document.querySelector('#recentView');
      if (!button) return null;
      const shape = () => { const r = page() ? page().getBoundingClientRect() : { width: 0, height: 0 }; return r.height ? r.width / r.height : null; };
      const rest = shape();
      const shapes = [];
      for (let turn = 0; turn < 2; turn += 1) {
        button.click();
        const began = performance.now();
        while (performance.now() - began < 700) {
          await new Promise(requestAnimationFrame);
          if (shape() !== null) shapes.push(shape());
        }
      }
      return { rest, least: Math.min(...shapes), most: Math.max(...shapes), frames: shapes.length };
    })()""")
    check(seen, "Home shows no stacks or no layout button")
    check(seen["least"] > seen["rest"] * 0.85 and seen["most"] < seen["rest"] * 1.18, f"a page is squashed while the layout switches: {seen}")


TESTS = [
    test_a_switch_highlight_glides_and_rests_unstretched,
    test_the_mode_highlight_stays_in_its_track,
    test_pages_keep_their_shape_when_the_layout_switches,
    test_switches_never_show_two_layers_at_once,
    test_design_button_drops_its_label_when_narrow,
    test_comments_on_the_same_words_all_show_and_taps_focus_them,
    test_held_bar_shows_no_document_controls,
    test_view_switch_does_not_settle_the_page,
    test_toast_eases_its_width_when_words_change,
    test_status_pill_hands_its_width_back_without_a_jump,
    test_view_and_mode_entrances_never_stack,
    test_view_ghosts_carry_no_duplicate_ids,
    test_glides_land_under_ui_zoom,
    test_menus_light_a_row_only_when_it_means_something,
    test_home_quote_keeps_line_breaks_as_spaces,
    test_hover_and_press_never_snap,
    test_tweens_never_run_backwards_before_they_start,
    test_write_and_preview_cross_fade,
    test_toast_eases_new_words_in_place,
    test_status_pill_eases_its_width,
    test_header_title_never_breaks_inside_a_word,
]


def main():
    words = sys.argv[1:]
    app = App()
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
