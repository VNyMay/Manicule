import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, home_open

STUDIO = Path(__file__).resolve().parent.parent

HANDLES = {
    ".fh-btn.fh-grip": "flow.css",
    ".fb-grip": "flow.css",
    ".fb-size": "flow.css",
    ".cvb": "coverfree.css",
    ".cvh": "coverfree.css",
    ".cvrot": "coverfree.css",
    ".page-move": "press.css",
    ".grip": "place.css",
    ".rw-grip": "rows.css",
    ".cpop-area": "press.css",
    ".cpop-hue": "press.css",
    ".pb-track": "playback.css",
    ".tk-canvas": "think.css",
    ".an-svg": "annotate.css",
    ".ms-grab": "rows.css",
    ".tk-past-view": "think.css",
}

STARTS = [
    ("flow-blocks.js", "grip.addEventListener('pointerdown', flowGripDown)", ".fh-btn.fh-grip"),
    ("callouts.js", "bar.querySelector('.fb-grip').addEventListener('pointerdown'", ".fb-grip"),
    ("flow-nodes.js", "bar.querySelector('.fb-grip').addEventListener('pointerdown'", ".fb-grip"),
    ("flow-nodes.js", "grip.addEventListener('pointerdown', (event) => flowResizeStart", ".fb-size"),
    ("coverfree.js", "el.addEventListener('pointerdown', (event) => cvDown", ".cvb"),
    ("coverfree.js", "dot.addEventListener('pointerdown', (event) => cvResize", ".cvh"),
    ("coverfree.js", "turn.addEventListener('pointerdown', (event) => cvRotate", ".cvrot"),
    ("pagemove.js", "grip.addEventListener('pointerdown', (event) => startPageDrag", ".page-move"),
    ("place.js", "grip.addEventListener('pointerdown', (event) => startDrag", ".grip"),
    ("rows.js", "grip.addEventListener('pointerdown', (event) => drag", ".rw-grip"),
    ("pickers.js", "surface.addEventListener('pointerdown'", ".cpop-area"),
    ("playback.js", "track.addEventListener('pointerdown'", ".pb-track"),
    ("think.js", "canvas.addEventListener('pointerdown', thinkDown)", ".tk-canvas"),
    ("annotate.js", "svg.addEventListener('pointerdown'", ".an-svg"),
    ("dataviews.js", "onpointerdown: (event) => drag(event, r)", ".ms-grab"),
    ("think.js", "view.addEventListener('pointerdown', (event) => {", ".tk-past-view"),
]

PRESSES = {
    "ai.js": 1,
    "annotate.js": 1,
    "coverpage.js": 3,
    "evidence.js": 2,
    "feel.js": 1,
    "fields.js": 3,
    "filepicker.js": 3,
    "files.js": 4,
    "flow-blocks.js": 1,
    "flow-view.js": 2,
    "furniture.js": 1,
    "hold.js": 1,
    "insert-items.js": 1,
    "learn.js": 2,
    "lift.js": 1,
    "mani.js": 2,
    "mathkeys.js": 4,
    "modes.js": 1,
    "optionfields.js": 1,
    "pager.js": 2,
    "panels.js": 2,
    "pickers.js": 4,
    "presshit.js": 1,
    "proof-record.js": 1,
    "proof.js": 1,
    "sectionpill.js": 2,
    "sheet.js": 3,
    "shell.js": 1,
    "sources.js": 5,
    "studio.js": 3,
    "think.js": 5,
    "tier.js": 1,
    "touch.js": 1,
    "tour.js": 1,
    "ui.js": 4,
    "xp.js": 1,
}

HOLDS = {
    "flow-writing.js": ".outline-list .ol",
    "tabs.js": ".tab-row",
    "files.js": ".fv-sheet .fp-card",
    "insert-items.js": "#palette.ins-vis .iv-card",
    "think.js": ".tk-item",
}

GRIP = """(() => {
  const r = document.querySelector('.flow-handle .fh-grip').getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2];
})()"""

BLOCK = """((index) => {
  let at = 0;
  let k = 0;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (k++ === index) at = offset;
  });
  const dom = FLOW.editor.view.nodeDOM(at);
  const scroll = document.querySelector('#scroll');
  scroll.scrollTop += dom.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 160;
  const r = dom.getBoundingClientRect();
  const next = FLOW.editor.view.nodeDOM(at + FLOW.editor.state.doc.nodeAt(at).nodeSize).getBoundingClientRect();
  return [r.left + 40, r.top + 8, next.top + next.height / 2 + 24];
})"""

CARD = """(() => {
  const view = document.querySelector('#palette .iv-scroll').getBoundingClientRect();
  const spot = (c) => {
    const r = c.getBoundingClientRect();
    if (r.height <= 40) return null;
    const x = r.left + r.width / 2;
    const top = Math.max(r.top, view.top) + 12;
    const bottom = Math.min(r.bottom, view.bottom) - 12;
    for (let y = (top + bottom) / 2; y >= top; y -= 8) {
      const hit = document.elementFromPoint(x, y);
      if (hit && hit.closest('.iv-card') === c) return [x, y];
    }
    return null;
  };
  const spots = [...document.querySelectorAll('#palette .iv-card')].map(spot).filter(Boolean);
  return spots.find((at) => at[1] > 200) || spots[0];
})()"""

PALETTE_TOP = "(() => { let el = document.querySelector('#palette .iv-card'); while (el && el.scrollHeight <= el.clientHeight + 2) el = el.parentElement; return el ? el.scrollTop : null; })()"


def css_rules():
    rules = []
    for sheet in STUDIO.glob("*.css"):
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
            for selector in selectors.split(","):
                rules.append((sheet.name, " ".join(selector.split()), body))
    return rules


def declared(rules, selector, pattern):
    return [name for name, sel, body in rules if sel == selector and re.search(pattern, body)]


def pointerdowns():
    found = []
    for script in sorted(STUDIO.glob("*.js")):
        for number, line in enumerate(script.read_text(encoding="utf-8").splitlines(), 1):
            if ("'pointerdown'" in line or "onpointerdown" in line) and "removeEventListener" not in line and "new PointerEvent(" not in line:
                found.append((script.name, number, line.strip()))
    return found


def test_every_drag_handle_takes_touch_action_none(app):
    rules = css_rules()
    loose = []
    counts = {}
    for name, number, line in pointerdowns():
        start = next((item for item in STARTS if item[0] == name and item[1] in line), None)
        if start:
            continue
        counts[name] = counts.get(name, 0) + 1
    for name in sorted(set(counts) | set(PRESSES)):
        if counts.get(name, 0) != PRESSES.get(name, 0):
            loose.append(f"{name}: {counts.get(name, 0)} pointerdown listeners that are not drag handles, expected {PRESSES.get(name, 0)}")
    check(not loose, f"a new pointerdown listener needs a touch decision (a handle with touch-action: none, a hold through liftPress, or a plain press): {loose}")
    missing = [f"{selector} ({sheet})" for selector, sheet in HANDLES.items() if sheet not in declared(rules, selector, r"touch-action:\s*none")]
    check(not missing, f"drag handles without touch-action: none: {missing}")
    unknown = sorted({selector for _, _, selector in STARTS} - set(HANDLES))
    check(not unknown, f"drag starts whose handle is not checked: {unknown}")
    for name, selector in HOLDS.items():
        source = (STUDIO / name).read_text(encoding="utf-8")
        check("liftPress(" in source, f"{name} should start its list drags through liftPress so a touch can still scroll the list")
        check(not declared(rules, selector, r"touch-action:\s*none"), f"{selector} fills a scrolling list, so it must not take touch-action: none")
        check(declared(rules, selector, r"-webkit-touch-callout:\s*none"), f"{selector} needs -webkit-touch-callout: none so a long press lifts it instead of opening the callout")
    wide = [f"{name}: {sel}" for name, sel, body in rules if re.search(r"touch-action:\s*none", body) and re.search(r"(^|\s)(#scroll|#palette|\.fp-grid|\.tk-inbox|\.flow-outline|#outline|html|body)$", sel)]
    check(not wide, f"scrolling areas must keep touch scrolling: {wide}")


def touch(app, kind, points):
    app.browser.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y} for x, y in points]})


def swipe(app, start, end, hold=0.0, steps=14):
    touch(app, "touchStart", [start])
    time.sleep(hold or 0.03)
    for step in range(1, steps + 1):
        k = step / steps
        touch(app, "touchMove", [(start[0] + (end[0] - start[0]) * k, start[1] + (end[1] - start[1]) * k)])
        time.sleep(0.03)
    time.sleep(0.1)
    touch(app, "touchEnd", [])
    time.sleep(0.2)


def tap(app, x, y):
    touch(app, "touchStart", [(x, y)])
    time.sleep(0.05)
    touch(app, "touchEnd", [])
    time.sleep(0.35)


def blocks(app):
    return app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((n) => out.push(n.textContent.slice(0, 24))); return out; })()")


def test_touch_drags_a_block_and_lists_still_scroll(app):
    app.fresh()
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    try:
        before = blocks(app)
        index = next(i for i, text in enumerate(before) if text.startswith("Newcomen"))
        box = app.js(f"{BLOCK}({index})")
        time.sleep(0.6)
        box = app.js(f"{BLOCK}({index})")
        tap(app, box[0], box[1])
        check(app.js("!!document.querySelector('.flow-handle.on')"), "a tap on a paragraph should show its block handle")
        grip = app.js(GRIP)
        check(app.js("getComputedStyle(document.querySelector('.flow-handle .fh-grip')).touchAction") == "none", "the block grip should not let the page scroll")
        top = app.js("document.querySelector('#scroll').scrollTop")
        check(box[2] < 560, f"the drop point should stay clear of the auto scroll edge: {box}")
        swipe(app, (grip[0], grip[1]), (grip[0], box[2]), steps=18)
        time.sleep(1.2)
        after = blocks(app)
        moved = app.js("document.querySelector('#scroll').scrollTop")
        check(after != before and after.index(before[index]) > index, f"a touch drag on the grip should move the block down: {before[index]!r} stayed at {after.index(before[index])}")
        check(abs(moved - top) < 30, f"dragging the grip should not scroll the page ({top} -> {moved})")
        check(app.js("!FLOW.blockDrag && !document.querySelector('.flow-ghost')"), "the drag should finish cleanly")
        app.js("FLOW.editor.commands.undo(); 0")
        time.sleep(0.4)
        app.js("document.querySelector('#fbar .fpick.addmenu').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))")
        app.wait("document.querySelector('#palette.ins-vis .iv-card') && !document.querySelector('#palette').hidden", 10, "the insert palette")
        time.sleep(0.8)
        area = app.js(CARD)
        start = app.js(PALETTE_TOP)
        swipe(app, (area[0], area[1]), (area[0], area[1] - 160), steps=10)
        time.sleep(0.6)
        check(app.js(PALETTE_TOP) > start + 40, f"a quick swipe on the block cards should scroll the palette ({start} -> {app.js(PALETTE_TOP)})")
        check(app.js("!document.querySelector('.iv-ghost') && !document.body.classList.contains('iv-dragging')"), "a swipe should not pick a card up")
        area = app.js(CARD)
        held = app.js(PALETTE_TOP)
        touch(app, "touchStart", [area])
        time.sleep(0.6)
        for step in range(1, 8):
            touch(app, "touchMove", [(area[0] + step * 12, area[1] - step * 6)])
            time.sleep(0.04)
        lifted = app.js("document.body.classList.contains('iv-dragging') && !!document.querySelector('.iv-ghost')")
        still = app.js(PALETTE_TOP)
        touch(app, "touchCancel", [])
        time.sleep(0.4)
        check(lifted, "a long press on a block card should pick it up")
        check(abs(still - held) < 4, f"a held card should not scroll the palette ({held} -> {still})")
        check(app.js("!document.querySelector('.iv-ghost') && !INSERT_PAL.drag"), "a cancelled touch should drop the card")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
        app.js("document.querySelector('#palette') && conceal(document.querySelector('#palette')); 0")


def test_mouse_drag_on_the_grip_is_unchanged(app):
    app.fresh()
    before = blocks(app)
    index = next(i for i, text in enumerate(before) if text.startswith("Newcomen"))
    app.js(f"{BLOCK}({index})")
    time.sleep(0.5)
    box = app.js(f"{BLOCK}({index})")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": box[0], "y": box[1]})
    time.sleep(0.3)
    grip = app.js(GRIP)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": grip[0], "y": grip[1]})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": grip[0], "y": grip[1], "button": "left", "buttons": 1, "clickCount": 1})
    for step in range(1, 19):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": grip[0], "y": grip[1] + (box[2] - grip[1]) * step / 18, "button": "left", "buttons": 1})
        time.sleep(0.03)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": grip[0], "y": box[2], "button": "left", "buttons": 0, "clickCount": 1})
    time.sleep(1.2)
    after = blocks(app)
    check(after.index(before[index]) > index, f"a mouse drag on the grip should still move the block: {after.index(before[index])}")
    check(app.js("!document.querySelector('.menu:not([hidden]), .fmenu:not(.leaving)')"), "a mouse drag should not open the block menu")
    check(app.js("document.documentElement.style.getPropertyValue('--kb') === '' && UI.kb === 0"), "a desktop window has no on-screen keyboard")


def mac(app, on):
    agent = app.js("navigator.userAgent")
    if on:
        meta = {"brands": [{"brand": "Chromium", "version": "140"}], "fullVersion": "140.0.0.0", "platform": "macOS", "platformVersion": "15.0.0", "architecture": "arm", "model": "", "mobile": False}
        app.browser.send("Emulation.setUserAgentOverride", {"userAgent": agent, "platform": "MacIntel", "userAgentMetadata": meta})
    else:
        app.browser.send("Emulation.setUserAgentOverride", {"userAgent": agent})


VISIBLE_CTRL = """(() => {
  const seen = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walk.nextNode())) {
    const el = node.parentElement;
    if (!el || el.closest('.ProseMirror, #pages, script, style') || !/Ctrl\\+/.test(node.textContent)) continue;
    if (!el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
    seen.push(node.textContent.trim().slice(0, 60));
  }
  return seen;
})()"""

TIPS = """(async () => {
  const out = [];
  const nodes = [...document.querySelectorAll('[title], [data-tip]')].filter((el) => /Ctrl\\+/.test(el.getAttribute('title') || el.dataset.tip || '') && el.getClientRects().length);
  for (const el of nodes.slice(0, 12)) {
    el.dispatchEvent(new MouseEvent('mouseover', { bubbles: true }));
    await new Promise((done) => setTimeout(done, 450));
    out.push(document.querySelector('#tip').textContent);
    el.dispatchEvent(new MouseEvent('mouseout', { bubbles: true, relatedTarget: document.body }));
  }
  return [nodes.length, out];
})()"""


def test_shortcut_labels_follow_the_platform(app):
    app.fresh()
    plain = app.js("[KEYS_APPLE, keyLabel('Ctrl+Shift+K'), keyLabel('Alt+Up or Alt+Down'), pasteHint()]")
    check(plain == [False, "Ctrl+Shift+K", "Alt+Up or Alt+Down", "Press Ctrl+V to paste"], f"Windows and Linux keep Ctrl labels: {plain}")
    mac(app, True)
    try:
        app.fresh()
        cases = {
            "Ctrl+Shift+K": "⇧⌘K",
            "Ctrl+Alt+M": "⌥⌘M",
            "Alt+Up or Alt+Down": "⌥↑ or ⌥↓",
            "Ctrl+Enter": "⌘↩",
            "Ctrl+Shift+> / <": "⇧⌘> / <",
            "Ctrl+/": "⌘/",
            "Shift+F10": "⇧F10",
            "Moved. Ctrl+Z brings it back.": "Moved. ⌘Z brings it back.",
            "Ctrl+= / Ctrl+−": "⌘= / ⌘−",
        }
        got = app.js(f"Object.fromEntries(Object.keys({json.dumps(cases)}).map((k) => [k, keyLabel(k)]))")
        wrong = {key: value for key, value in got.items() if value != cases[key]}
        check(app.js("KEYS_APPLE"), "a Mac platform should be detected from navigator.userAgentData or navigator.platform")
        check(not wrong, f"Apple labels: {wrong}")
        check(app.js("pasteHint()") == "Press ⌘V to paste", f"paste hint on a Mac: {app.js('pasteHint()')}")
        count, tips = app.js(TIPS)
        check(count > 3 and tips and all("Ctrl" not in tip and "⌘" in tip for tip in tips), f"tooltips should show Cmd keys: {tips}")
        app.js("toast('Version restored. Press Ctrl+Z to undo.'); 0")
        time.sleep(0.3)
        check(app.js("document.querySelector('#toast').textContent") == "Version restored. Press ⌘Z to undo.", "toasts should name Cmd keys")
        app.js("flowShortcuts(); 0")
        time.sleep(0.6)
        keys = app.js("[...document.querySelectorAll('#keysSheet kbd')].map((k) => k.textContent)")
        check("⌘B" in keys and "⇧⌘K" in keys and not [k for k in keys if "Ctrl" in k], f"the shortcuts sheet should list Cmd keys: {keys[:12]}")
        check(not app.js(VISIBLE_CTRL), f"visible Ctrl labels with the shortcuts sheet open: {app.js(VISIBLE_CTRL)}")
        app.browser.key("Escape")
        time.sleep(0.5)
        app.js("document.querySelector('#fbar .fbtn.more').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))")
        time.sleep(0.6)
        hints = app.js("[...document.querySelectorAll('.fmenu .frow-hint')].map((k) => k.textContent).filter(Boolean)")
        check(hints and not [h for h in hints if "Ctrl" in h], f"menu hints should show Cmd keys: {hints}")
        check(not app.js(VISIBLE_CTRL), f"visible Ctrl labels with a menu open: {app.js(VISIBLE_CTRL)}")
        app.browser.key("Escape")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        mac(app, False)


def test_home_start_links_fit_a_portrait_tablet(app):
    app.fresh()
    home_open(app)
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 744, "height": 1133, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.8)
    look = app.js("(() => { const box = document.querySelector('#startTiles'); return [box.scrollWidth, box.clientWidth, Math.round(document.querySelector('#newEssay').getBoundingClientRect().right), innerWidth]; })()")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.4)
    check(look[0] <= look[1] + 1 and look[2] <= look[3], f"All templates should stay on screen in portrait: {look}")


BAR_GLIDE = """(async () => {
  const seen = [];
  const base = Element.prototype.animate;
  Element.prototype.animate = function (frames, options) {
    const from = Array.isArray(frames) && frames[0] ? String(frames[0].transform || '') : '';
    if (this.matches('#homeBtn, #searchBtn') && options && options.composite === 'add' && from.startsWith('translateX(')) seen.push([this.id, parseFloat(from.slice(11))]);
    return base.apply(this, arguments);
  };
  try {
    await goHome();
  } finally {
    Element.prototype.animate = base;
  }
  return seen;
})()"""

HIDE_MARKS = "html:not(.home) #homeBtn .logo, html.home #searchBtn { display: none !important; }"


def test_going_home_never_glides_a_hidden_bar_mark(app):
    app.fresh()
    time.sleep(0.6)
    shown = app.js(BAR_GLIDE)
    app.fresh()
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 744, "height": 1133, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.9)
        app.js(f"document.head.append(h('style', {{ id: 'hideMarks', text: {json.dumps(HIDE_MARKS)} }})); 0")
        time.sleep(0.3)
        hidden = app.js(BAR_GLIDE)
    finally:
        app.js("document.getElementById('hideMarks')?.remove(); 0")
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.6)
    check(any(name == "homeBtn" and dx > 0 for name, dx in shown), f"going Home should glide the brand left from its document place: {shown}")
    check(not hidden, f"a bar mark hidden on either side should not glide from a made-up place: {hidden}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


MENU_CAPS = """((kinds) => {
  const caps = {};
  kinds.forEach((kind) => {
    const el = h('div', { class: kind, style: 'position:fixed;left:-9999px;top:0' });
    document.body.append(el);
    caps[kind] = getComputedStyle(el).maxHeight;
    el.remove();
  });
  return caps;
})"""


def menu_kinds():
    kinds = {"menu", "fmenu", "menu ctx-menu"}
    for path in STUDIO.glob("*.js"):
        for base, extra in re.findall(r"class: ['`](f?menu) ([\w -]+)", path.read_text(encoding="utf-8")):
            kinds.add(f"{base} {extra.strip()}")
    return sorted(kinds)


def test_touch_menu_caps_keep_each_menus_own_cap(app):
    app.fresh()
    kinds = menu_kinds()
    desk = app.js(f"{MENU_CAPS}({json.dumps(kinds)})")
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    try:
        time.sleep(0.4)
        touch = app.js(f"{MENU_CAPS}({json.dumps(kinds)})")
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
    time.sleep(0.3)
    check(touch["menu"] != desk["menu"] and touch["fmenu"] != desk["fmenu"], f"touch menus should get room for their taller rows: {desk['menu']} {touch['menu']} {desk['fmenu']} {touch['fmenu']}")
    own = [kind for kind in kinds if " " in kind and desk[kind] != desk[kind.split()[0]]]
    check("fmenu note-list" in own and "menu ctx-menu" in own, f"the menus with their own cap: {own}")
    lost = {kind: (desk[kind], touch[kind]) for kind in own if touch[kind] != desk[kind]}
    check(not lost, f"the touch cap should not replace a menu's own cap: {lost}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


MENU_ROOM = """(() => {
  const anchor = h('button', { type: 'button', class: 'pill', text: 'Pick', style: 'position:fixed;left:200px;top:' + Math.round((innerHeight * 0.4) / UI.size) + 'px' });
  document.body.append(anchor);
  showMenu(anchor, Array.from({ length: 16 }, (_, i) => ({ value: String(i), label: 'Choice ' + (i + 1) })), '0', () => {});
  const spot = anchor.getBoundingClientRect();
  anchor.remove();
  const node = openMenu.node;
  const list = node.querySelector('.menu-list');
  list.scrollTop = list.scrollHeight;
  const last = list.lastElementChild.getBoundingClientRect();
  const r = node.getBoundingClientRect();
  const out = { top: Math.round(r.top), bottom: Math.round(r.bottom), last: Math.round(last.bottom), height: innerHeight, clear: r.top >= spot.bottom || r.bottom <= spot.top };
  closeMenu();
  return out;
})()"""


def test_tall_touch_menus_stay_on_screen(app):
    app.fresh()
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1133, "height": 600, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.6)
        look = app.js(MENU_ROOM)
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.4)
    check(look["top"] >= 0 and look["bottom"] <= look["height"], f"a tall menu should stay on screen: {look}")
    check(look["last"] <= look["height"], f"the last row should be reachable by scrolling the menu: {look}")
    check(look["clear"], f"a tall menu should not cover the button that opened it: {look}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_toolbar_more_menu_fits_its_touch_rows(app):
    app.fresh()
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 744, "height": 1133, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.8)
        app.js("document.querySelector('#fbar .fbtn.more').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); 0")
        time.sleep(0.8)
        look = app.js("(() => { const m = FLOW.pop; const rows = [...m.querySelectorAll('.frow')]; return { scroll: m.scrollHeight, shown: m.clientHeight, rows: rows.length, tall: Math.round(rows[0].getBoundingClientRect().height), staggered: rows.filter((row) => row.classList.contains('mrow')).length }; })()")
        app.browser.key("Escape")
        time.sleep(0.4)
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.4)
    check(look["tall"] >= 43, f"the menu rows should be touch sized: {look}")
    check(look["scroll"] <= look["shown"] + 1, f"the More menu should fit its touch rows when the screen has room: {look}")
    check(look["staggered"] == look["rows"], f"every visible row should stagger in: {look}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def tablet(app, width, height):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(1.2)


def desk(app):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.4)


def fingers(app, kind, points):
    app.browser.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": n + 1} for n, (x, y) in enumerate(points)]})


def pinch(app, x, y, start, end, steps=12):
    fingers(app, "touchStart", [(x - start / 2, y)])
    fingers(app, "touchStart", [(x - start / 2, y), (x + start / 2, y)])
    for step in range(1, steps + 1):
        gap = start + (end - start) * step / steps
        fingers(app, "touchMove", [(x - gap / 2, y), (x + gap / 2, y)])
        time.sleep(0.03)
    fingers(app, "touchEnd", [])
    time.sleep(1.2)


def test_two_fingers_zoom_the_page_on_a_tablet(app):
    app.fresh()
    tablet(app, 712, 1138)
    try:
        check(app.js("!document.documentElement.classList.contains('phone') && matchMedia('(pointer: coarse)').matches && !('ongesturestart' in window)"), "a Chromium tablet without gesture events")
        start = app.js("flowZoom()")
        pinch(app, 356, 620, 160, 240)
        wide = app.js("flowZoom()")
        pinch(app, 356, 620, 240, 160)
        back = app.js("flowZoom()")
        scale = app.js("visualViewport.scale")
    finally:
        desk(app)
    check(wide > start * 1.25, f"spreading two fingers should zoom the page in ({start} -> {wide})")
    check(abs(back - start) < 0.08, f"pinching back should return to the old zoom ({start} -> {wide} -> {back})")
    check(abs(scale - 1) < 0.01, f"the app itself should never zoom: {scale}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


DOCK_LOOK = """(() => {
  const pill = document.querySelector('#statusPill');
  const dock = document.querySelector('#dock');
  const a = pill.getBoundingClientRect();
  const b = dock.getBoundingClientRect();
  const state = pill.querySelector('.state');
  const s = state.getBoundingClientRect();
  const button = state.parentElement.getBoundingClientRect();
  return {
    clear: a.right <= b.left - 4 || a.bottom <= b.top - 4,
    pill: [Math.round(a.left), Math.round(a.right), Math.round(a.top), Math.round(a.bottom)],
    dock: [Math.round(b.left), Math.round(b.right), Math.round(b.top), Math.round(b.bottom)],
    raised: pill.classList.contains('raised'),
    words: parseFloat(getComputedStyle(state).fontSize),
    dot: Math.abs((s.top + s.bottom) / 2 - (button.top + button.bottom) / 2),
    wide: Math.round(button.width),
  };
})()"""


def test_status_pill_clears_the_dock_on_a_tablet(app):
    app.fresh()
    seen = {}
    try:
        for size in ((712, 1138), (768, 1024), (834, 1194), (1194, 834)):
            tablet(app, *size)
            app.wait("(() => { const p = document.querySelector('#statusPill'); return p && !p.hidden && p.childElementCount > 1; })()", 10, "the status pill")
            time.sleep(0.6)
            seen[size] = app.js(DOCK_LOOK)
    finally:
        desk(app)
    for size, look in seen.items():
        check(look["clear"], f"the status pill should never sit on the dock at {size}: {look}")
        check(look["dot"] < 1.5, f"the save dot should sit in the middle of its button at {size}: {look}")
        check(look["wide"] >= 44, f"the save button should stay a finger wide at {size}: {look}")
    for size in ((712, 1138), (768, 1024), (834, 1194)):
        check(seen[size]["words"] == 0 and not seen[size]["raised"], f"a portrait tablet should show the save dot alone and keep one row at {size}: {seen[size]}")
    check(seen[(1194, 834)]["words"] > 0 and not seen[(1194, 834)]["raised"], f"a landscape tablet should keep the save time: {seen[(1194, 834)]}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


KB_FRAMES = """((up) => new Promise((done) => {
  const root = document.documentElement;
  if (up) root.style.setProperty('--kb', '380px');
  else root.style.removeProperty('--kb');
  root.classList.toggle('kb-up', up);
  UI.kb = up ? 380 : 0;
  touchKeys();
  const seen = [];
  const read = () => [...document.querySelectorAll('#dock, #statusPill')].map((el) => [Number(getComputedStyle(el).opacity), getComputedStyle(el).pointerEvents]);
  const start = performance.now();
  const step = () => {
    seen.push(read());
    if (performance.now() - start < 600) requestAnimationFrame(step);
    else done({ between: seen.some((frame) => frame.every(([o]) => o > 0.05 && o < 0.95)), last: seen[seen.length - 1] });
  };
  requestAnimationFrame(step);
}))"""


def test_on_screen_keyboard_tucks_the_dock_away_on_a_tablet(app):
    app.fresh()
    tablet(app, 834, 1194)
    try:
        gone = app.js(f"{KB_FRAMES}(true)")
        back = app.js(f"{KB_FRAMES}(false)")
    finally:
        desk(app)
    check(gone["between"], f"the dock should fade out, not vanish: {gone}")
    check(all(o == 0 and events == "none" for o, events in gone["last"]), f"the dock and status pill should step aside while the keyboard is up: {gone}")
    check(back["between"], f"the dock should fade back, not pop: {back}")
    check(all(o == 1 and events != "none" for o, events in back["last"]), f"the dock should come back with the keyboard down: {back}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


KB_BAR = """(() => {
  const root = document.documentElement;
  root.style.setProperty('--kb', '64px');
  root.classList.add('kb-up');
  UI.kb = 64;
  touchKeys();
  return new Promise((done) => setTimeout(() => {
    const seen = [...document.querySelectorAll('#dock, #statusPill')].map((el) => ({ opacity: Number(getComputedStyle(el).opacity), events: getComputedStyle(el).pointerEvents, bottom: Math.round(el.getBoundingClientRect().bottom) }));
    const tall = root.classList.contains('kb-tall');
    root.style.removeProperty('--kb');
    root.classList.remove('kb-up');
    UI.kb = 0;
    touchKeys();
    done({ seen, tall, floor: innerHeight - 64 });
  }, 700));
})()"""


def test_keyboard_shortcut_bar_keeps_the_dock_on_a_tablet(app):
    app.fresh()
    tablet(app, 834, 1194)
    try:
        look = app.js(KB_BAR)
    finally:
        desk(app)
    check(not look["tall"], f"a hardware keyboard's shortcut bar is not an on-screen keyboard: {look}")
    check(all(part["opacity"] == 1 and part["events"] != "none" for part in look["seen"]), f"word count, save state and Write/Preview should stay while a hardware keyboard bar shows: {look}")
    check(all(part["bottom"] <= look["floor"] for part in look["seen"]), f"the dock and status pill should sit above the shortcut bar: {look}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


PILL_DOCK = """(() => {
  const a = document.querySelector('#statusPill').getBoundingClientRect();
  const b = document.querySelector('#dock').getBoundingClientRect();
  return { clear: a.right <= b.left - 4 || a.bottom <= b.top - 4, pill: [Math.round(a.left), Math.round(a.right), Math.round(a.top), Math.round(a.bottom)], dock: [Math.round(b.left), Math.round(b.right), Math.round(b.top), Math.round(b.bottom)] };
})()"""


def test_status_pill_never_sits_on_the_dock_in_narrow_windows(app):
    app.fresh()
    seen = {}
    try:
        for width in (640, 700, 720, 760, 790, 800, 830, 900):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 760, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(0.8)
            seen[width] = app.js(PILL_DOCK)
    finally:
        desk(app)
    bad = {width: look for width, look in seen.items() if not look["clear"]}
    check(not bad, f"the status pill should never cover the dock: {bad}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TAPPING = """(() => {
  const root = document.documentElement;
  const fire = (type, pointerType) => document.body.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerType, clientX: 5, clientY: 5 }));
  fire('pointerdown', 'touch');
  const tap = root.classList.contains('tapping');
  fire('pointermove', 'touch');
  const still = root.classList.contains('tapping');
  fire('pointermove', 'mouse');
  const mouse = root.classList.contains('tapping');
  return { tap, still, mouse, touch: UI.touch };
})()"""


LIFT_MAKE = """(() => {
  document.querySelectorAll('.lift-probe').forEach((el) => el.remove());
  ['solid', 'cta', 'danger'].forEach((kind, n) => document.body.append(h('button', { type: 'button', class: `pill ${kind} lift-probe`, text: 'Continue', style: `position: fixed; left: ${40 + n * 160}px; top: 300px; z-index: 99999; transition: none` })));
})()"""

LIFT_READ = """((pointerType) => {
  document.body.dispatchEvent(new PointerEvent(pointerType === 'touch' ? 'pointerdown' : 'pointermove', { bubbles: true, pointerType, clientX: 5, clientY: 5 }));
  return { tapping: document.documentElement.classList.contains('tapping'), seen: [...document.querySelectorAll('.lift-probe')].map((el) => ({ hover: el.matches(':hover'), translate: getComputedStyle(el).translate, lip: getComputedStyle(el).getPropertyValue('--b-lip').trim() })) };
})"""


def lifts(app, pointer):
    app.js(LIFT_MAKE)
    app.browser.send("DOM.enable")
    app.browser.send("CSS.enable")
    root = app.browser.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    nodes = app.browser.send("DOM.querySelectorAll", {"nodeId": root, "selector": ".lift-probe"})["nodeIds"]
    try:
        for node in nodes:
            app.browser.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": ["hover"]})
        return app.js(f"{LIFT_READ}('{pointer}')")
    finally:
        for node in nodes:
            app.browser.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": []})
        app.js("document.querySelectorAll('.lift-probe').forEach((el) => el.remove())")


def test_a_tap_never_leaves_a_hover_wash(app):
    app.fresh()
    mouse = lifts(app, "mouse")
    tap = lifts(app, "touch")
    raised = lambda look: look["translate"] not in ("none", "0px") or look["lip"] != "2px"
    check(len(mouse["seen"]) == 3 and all(look["hover"] and raised(look) for look in mouse["seen"]), f"a mouse over a solid button should still lift it: {mouse}")
    check(tap["tapping"] and len(tap["seen"]) == 3 and all(look["hover"] and not raised(look) for look in tap["seen"]), f"a tapped solid button should settle back down, never stay lifted: {tap}")
    look = app.js(TAPPING)
    css = (STUDIO / "touch.css").read_text(encoding="utf-8")
    check(look["tap"] and look["still"] and not look["mouse"] and not look["touch"], f"a tap should mark the page as tapped until a mouse or trackpad moves: {look}")
    check(":where(html.tapping) :is(.pill, .round):not(:disabled, .busy):hover {\n  color: var(--b-ink);\n  background-color: var(--b-bg);" in css, "a tapped button should drop its hover wash")
    check(":where(html.tapping) :is(.pill, .round):not(:disabled, .busy):active {" in css, "a tapped button should keep its press wash")
    check("html:not(.home):not(:where(.tapping)) body #statusPill:hover" in (STUDIO / "surfaces.css").read_text(encoding="utf-8"), "a tap should never lift the status pill")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


SWITCH = """((mode) => new Promise((done) => {
  const m = document.querySelector('#modeSwitch');
  const seen = [];
  const start = performance.now();
  const step = () => {
    seen.push(m.getBoundingClientRect().left);
    if (performance.now() - start < 900) requestAnimationFrame(step);
    else done(seen);
  };
  document.querySelector(`#modeSwitch .tk-mode[data-mode="${mode}"]`).click();
  requestAnimationFrame(step);
}))"""


def test_mode_switch_holds_still_in_every_mode(app):
    app.fresh()
    seen = {}
    try:
        app.js("(() => { const t = document.querySelector('#title'); t.value = 'Steam'; t.dispatchEvent(new Event('input', { bubbles: true })); })()")
        for width in (1280, 1000):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 720, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(1.2)
            frames = []
            for mode in ("proof", "write", "think", "write"):
                frames += app.js(f"{SWITCH}('{mode}')")
                time.sleep(0.4)
            seen[width] = round(max(frames) - min(frames), 2)
    finally:
        desk(app)
    check(all(spread <= 1 for spread in seen.values()), f"the mode switch should hold still across Think, Write, Shape and Proof: {seen}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_narrow_title_never_breaks_inside_a_word(app):
    app.fresh()
    seen = {}
    try:
        app.js("(() => { const t = document.querySelector('#title'); t.value = 'Untitled'; t.dispatchEvent(new Event('input', { bubbles: true })); })()")
        for width in (640, 700, 760, 900):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 720, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(0.8)
            seen[width] = app.js(TITLE_WORDS)
    finally:
        desk(app)
    for width, look in seen.items():
        check(look and not look["split"], f"a narrow bar should ellipsize, never split a word, at {width}: {look}")
        check(look and (not look["two"] or look["width"] >= 140), f"two title rows need room for both at {width}: {look}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


CALM_FILES = ["surfaces.css", "phone.css", "touch.css", "statusbar.css"]


def calm_split(text):
    loud, calm, at = [], [], 0
    for match in re.finditer(r"@media \(prefers-reduced-motion: reduce\) \{", text):
        if match.start() < at:
            continue
        depth, end = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        loud.append(text[at:match.start()])
        calm.append(text[match.end():end - 1])
        at = end
    loud.append(text[at:])
    return "".join(loud), "".join(calm)


def calm_moves():
    frames = "".join(path.read_text(encoding="utf-8") for path in STUDIO.glob("*.css"))
    moving = {name for name, body in re.findall(r"@keyframes ([\w-]+) \{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}", frames) if re.search(r"\b(translate|scale|rotate|transform)\s*:", body)}
    loose = []
    for name in CALM_FILES:
        loud, calm = calm_split((STUDIO / name).read_text(encoding="utf-8"))
        still = set()
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", calm):
            found = re.search(r"animation:\s*([\w-]+)[^;]*!important", body)
            if found and found.group(1) not in moving:
                still |= {" ".join(s.split()) for s in re.split(r",(?![^()]*\))", selectors)}
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", loud):
            found = re.search(r"animation:\s*([\w-]+)[^;]*!important", body)
            if found and found.group(1) in moving:
                loose += [f"{name}: {s}" for s in (" ".join(s.split()) for s in re.split(r",(?![^()]*\))", selectors)) if s not in still]
    return moving, loose


PICKER_LEAVE = """(() => new Promise((done) => {
  const keep = ['studio.themed', 'studio.welcomed'].map((key) => [key, localStorage.getItem(key)]);
  localStorage.removeItem('studio.themed');
  localStorage.setItem('studio.welcomed', '1');
  pickTheme();
  setTimeout(() => {
    const pick = document.querySelector('.theme-pick');
    const card = pick && pick.querySelector('.theme-card');
    const enter = card ? card.getAnimations().map((a) => a.animationName) : null;
    if (pick) pick.classList.add('leaving');
    const leave = card ? card.getAnimations().map((a) => a.animationName) : null;
    if (pick) pick.remove();
    TOUR.picker = null;
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    keep.forEach(([key, value]) => (value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value)));
    done(card ? { enter, leave } : null);
  }, 60);
}))()"""


def test_colour_picker_card_moves_in_and_out(app):
    css = (STUDIO / "surfaces.css").read_text(encoding="utf-8")
    check(re.search(r"\.theme-pick:not\(\.leaving\) \.theme-card \{\s*animation: card-in 320ms var\(--ease-out\)", css), "the colour picker card should glide in")
    check(re.search(r"\.theme-pick\.leaving \.theme-card \{\s*animation: card-out 170ms var\(--ease-in\) forwards", css), "the colour picker card should glide out")
    check("#statusPill.raised {\n  bottom: 84px" not in (STUDIO / "studio.css").read_text(encoding="utf-8"), "the dead raised rule should be gone")
    moving, loose = calm_moves()
    check({"card-out", "phone-rise", "phone-sink"} <= moving, f"the motion scan should know the sliding keyframes: {sorted(moving)}")
    check(not loose, f"every sliding leave or rise that wins with !important needs a still twin under reduced motion: {loose}")
    app.fresh()
    shown = app.js(PICKER_LEAVE)
    app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    try:
        calm = app.js(PICKER_LEAVE)
    finally:
        app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": os.environ.get("E2E_MOTION", "no-preference")}]})
    check(shown and "card-in" in shown["enter"] and "card-out" in shown["leave"], f"the colour picker card should glide in and out: {shown}")
    check(calm and not calm["enter"] and not calm["leave"], f"with reduced motion the colour picker card should never slide or scale: {calm}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


PHONE_BLOCK = "(() => { if (typeof phoneBlockButton === 'function') phoneBlockButton(); return { phone: document.documentElement.classList.contains('phone'), block: Boolean(document.querySelector('#fbar .phone-block')) }; })()"


def test_phone_only_bits_stay_on_phones(app):
    app.fresh()
    tablet(app, 1194, 834)
    try:
        block = app.js("Boolean(document.querySelector('#fbar .phone-block'))")
        tablet(app, 390, 844)
        small = app.js(PHONE_BLOCK)
        tablet(app, 1194, 834)
        back = app.js(PHONE_BLOCK)
    finally:
        desk(app)
    plain = app.js("Boolean(document.querySelector('#fbar .phone-block'))")
    phone = (STUDIO / "phone.js").read_text(encoding="utf-8")
    check(not block and not plain, f"the phone block button belongs on phones only: tablet {block}, desktop {plain}")
    check(small["phone"] and small["block"], f"a phone should get its block button: {small}")
    check(not back["phone"] and not back["block"], f"turning a phone into a tablet should take the block button away: {back}")
    check("'Appearance'" not in phone and "'App colours'" not in phone and "'App settings'" in phone, "the phone menu should say App settings like the rest of the app")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


BETWEEN = "(() => { const el = h('button', { type: 'button', class: 'flow-between on' }); document.body.append(el); const shown = getComputedStyle(el).display !== 'none'; el.remove(); return shown; })"

NATIVE_LOOK = """(() => {
  const BETWEEN_SHOWN = """ + BETWEEN + """;
  const style = (css, prop) => { const el = document.querySelector(css); return el ? getComputedStyle(el)[prop] : null; };
  return {
    flash: [...document.querySelectorAll('#fbar .fbtn, #bar .round, #dock .view-opt, #statusPill > .pill, .flow-handle .fh-btn')].map((el) => getComputedStyle(el).webkitTapHighlightColor).filter((c) => c !== 'rgba(0, 0, 0, 0)'),
    chrome: ['#bar', '#fbar', '#dock', '#statusPill', '#modeSwitch .tk-mode', '#fbar .fbtn'].map((css) => [css, style(css, 'userSelect')]).filter(([, value]) => value !== 'none'),
    fields: ['#title', '#fbar input'].map((css) => [css, style(css, 'userSelect')]).filter(([, value]) => value && value === 'none'),
    bounce: getComputedStyle(document.documentElement).overscrollBehaviorY,
    page: getComputedStyle(document.querySelector('#scroll')).overscrollBehaviorY,
    between: BETWEEN_SHOWN(),
  };
})()"""


def test_tablet_chrome_feels_native(app):
    app.fresh()
    tablet(app, 1194, 834)
    try:
        look = app.js(NATIVE_LOOK)
    finally:
        desk(app)
    plain = app.js("getComputedStyle(document.documentElement).overscrollBehaviorY")
    pointer = app.js(f"{BETWEEN}()")
    check(not look["flash"], f"taps should never flash the grey browser highlight: {look['flash']}")
    check(not look["chrome"], f"a long press on the toolbars should not select their labels: {look['chrome']}")
    check(not look["fields"], f"text fields in the toolbars must stay editable: {look['fields']}")
    check(look["bounce"] == "none", f"the app frame should not rubber band or pull to refresh: {look}")
    check(look["page"] != "none", f"the page itself should keep its native bounce: {look}")
    check(plain == "auto", f"desktop windows keep their own overscroll: {plain}")
    check(look["between"] and pointer, f"the between-blocks plus should stay available to a trackpad on a tablet: touch {look['between']}, mouse {pointer}")
    shell = (STUDIO / "shell.js").read_text(encoding="utf-8")
    check("if (event.buttons || UI.touch) return hide();" in shell, "a tap should never leave the between-blocks plus behind")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TITLE_WORDS = """(() => {
  const view = document.querySelector('#bar .title-wrap .title-view');
  const text = view && view.firstChild;
  if (!text || text.nodeType !== 3) return null;
  const box = view.getBoundingClientRect();
  const split = [];
  for (const match of text.textContent.matchAll(/\\S+/g)) {
    const range = document.createRange();
    range.setStart(text, match.index);
    range.setEnd(text, match.index + match[0].length);
    const rows = new Set([...range.getClientRects()].filter((r) => r.width && r.top < box.bottom && r.bottom > box.top).map((r) => Math.round(r.top)));
    if (rows.size > 1) split.push(match[0]);
  }
  return { two: view.parentElement.classList.contains('two'), split, width: Math.round(box.width) };
})()"""


def test_tablet_title_never_splits_a_word(app):
    app.fresh()
    seen = {}
    try:
        for size in ((712, 1138), (1024, 768)):
            tablet(app, *size)
            time.sleep(0.6)
            seen[size] = app.js(TITLE_WORDS)
    finally:
        desk(app)
    for size, look in seen.items():
        check(look, f"the bar title should be on screen at {size}")
        check(not look["split"], f"the bar title should wrap between words, never inside one, at {size}: {look}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_every_drag_handle_takes_touch_action_none,
    test_touch_drags_a_block_and_lists_still_scroll,
    test_mouse_drag_on_the_grip_is_unchanged,
    test_shortcut_labels_follow_the_platform,
    test_home_start_links_fit_a_portrait_tablet,
    test_going_home_never_glides_a_hidden_bar_mark,
    test_touch_menu_caps_keep_each_menus_own_cap,
    test_tall_touch_menus_stay_on_screen,
    test_toolbar_more_menu_fits_its_touch_rows,
    test_two_fingers_zoom_the_page_on_a_tablet,
    test_status_pill_clears_the_dock_on_a_tablet,
    test_on_screen_keyboard_tucks_the_dock_away_on_a_tablet,
    test_tablet_chrome_feels_native,
    test_tablet_title_never_splits_a_word,
    test_keyboard_shortcut_bar_keeps_the_dock_on_a_tablet,
    test_status_pill_never_sits_on_the_dock_in_narrow_windows,
    test_a_tap_never_leaves_a_hover_wash,
    test_mode_switch_holds_still_in_every_mode,
    test_narrow_title_never_breaks_inside_a_word,
    test_colour_picker_card_moves_in_and_out,
    test_phone_only_bits_stay_on_phones,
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
                test(app) if test.__code__.co_argcount else test()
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
