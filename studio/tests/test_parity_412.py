import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, home_open

KEPT = json.loads((Path(__file__).resolve().parent / "parity_412.json").read_text(encoding="utf-8"))

SWEEP = r"""(() => {
  const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  const pick = 'button, input, select, textarea, [contenteditable="true"], math-field, [role="button"], .chip, .card, .swatch-dot';
  const read = (body) => {
    const out = [];
    body.querySelectorAll(pick).forEach((el) => {
      const tag = el.tagName.toLowerCase();
      out.push({
        label: clean(el.getAttribute('aria-label') || el.getAttribute('title') || el.dataset.tip || (tag === 'select' ? '' : el.textContent) || el.getAttribute('placeholder') || el.value),
        text: clean(tag === 'select' ? '' : el.textContent),
        ph: clean(el.getAttribute('placeholder')),
        options: tag === 'select' ? [...el.options].map((o) => clean(o.textContent)) : [],
      });
    });
    body.querySelectorAll('.line > label, .group-title, .rw-head .group-title').forEach((el) => out.push({ label: clean(el.textContent), text: '', ph: '', options: [] }));
    return out;
  };
  const out = {};
  const keep = S.panel;
  const done = new Set();
  TEMPLATES.filter((t) => t.kind && PANELS[t.kind] && t.lines).forEach((t) => {
    if (done.has(t.kind)) return;
    done.add(t.kind);
    const range = { kind: t.kind, id: -1, uid: null };
    let model;
    try {
      model = parseBlock(t.kind, t.lines);
    } catch (error) {
      return;
    }
    if (!model || model.kind === 'raw') return;
    const body = h('div', { class: 'panel-body' });
    S.panel = { range, model };
    try {
      PANELS[t.kind](model, body, range);
    } catch (error) {
      out[t.kind] = null;
      return;
    }
    out[t.kind] = read(body);
  });
  S.panel = keep;
  return out;
})()"""

SEEN = r"""((root) => [...document.querySelectorAll(root)].filter((n) => n.getClientRects().length).flatMap((n) => [...n.querySelectorAll('button, input, label, .group-title, .swatch-dot')].map((el) => (el.getAttribute('aria-label') || el.getAttribute('title') || el.textContent || el.getAttribute('placeholder') || '').replace(/\s+/g, ' ').trim())))"""


def norm(text):
    text = (text or "").lower()
    text = re.sub(r"\d+([.,:]\d+)*", "#", text)
    text = re.sub(r"[^\w#%+&/ -]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def tokens(controls):
    out = set()
    for one in controls:
        for key in ("label", "text", "ph"):
            if one.get(key):
                out.add(norm(one[key]))
        for option in one.get("options", []):
            out.add(norm(option))
    out.discard("")
    return out


def test_every_412_block_can_still_be_inserted(app):
    app.fresh()
    now = set(app.js("TEMPLATES.map((t) => t.id)"))
    gone = [name for name in KEPT["templates"] if name not in now]
    check(not gone, f"blocks from 4.1.2 that can no longer be inserted: {gone}")


def test_every_412_block_option_still_exists(app):
    app.fresh()
    built = app.js(SWEEP)
    flip = app.js("typeof blockCode === 'function' && typeof blockRowsPanel === 'function'")
    lost = []
    for kind, want in KEPT["panels"].items():
        controls = built.get(kind)
        if controls is None:
            lost.append(f"{kind}: the panel does not build")
            continue
        have = tokens(controls)
        moved = KEPT["moved"].get(kind, {})
        for name in want["names"] + want["options"]:
            if name in have:
                continue
            if name in moved and (norm(moved[name]) in have or (moved[name] == "block text" and flip and kind not in app.js("[...BLOCK_OWN]"))):
                continue
            lost.append(f"{kind}: {name}")
    check(not lost, "block options from 4.1.2 that are gone:\n    " + "\n    ".join(lost))


def test_cover_keeps_every_412_option(app):
    app.fresh()
    try:
        app.js("openCover(); 0")
        app.wait("!!document.querySelector('#panel .cover-view, #panel .panel-body .cards')", 10, "the cover panel")
        time.sleep(0.8)
        app.js("[...document.querySelectorAll('#panel .more-head:not(.open)')].forEach((b) => b.click()); 0")
        time.sleep(0.8)
        seen = {norm(text) for text in app.js(f"{SEEN}('#panel')")}
        want = ["IB standard", "Formal", "Modern", "Minimal", "Banner", "Split", "Photo", "Custom", "Customise", "Title", "Research question", "Subject", "Category", "Session", "Colour", "Text", "Custom colour", "Reset colours", "Align", "Align left", "Centre", "Align right", "Picture strip", "Logo", "Choose picture", "Word count", "Auto", "Off"]
        gone = [name for name in want if norm(name) not in seen]
        check(not gone, f"cover options from 4.1.2 that are gone: {gone}")
    finally:
        app.js("try { closeSettings(); } catch (e) {} 0")


def menu_rows(app):
    return [norm(text) for text in app.js("[...document.querySelectorAll('.menu:not(.leaving) button, .fmenu:not(.leaving) button')].filter((b) => b.getClientRects().length).map((b) => b.textContent.replace(/\\s+/g, ' ').trim())")]


def test_menus_keep_every_412_action(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    gone = []
    menus = [
        ("Design", "document.querySelector('#designBtn').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))", ["Cover page", "Fonts, margins and page", "App colours", "Settings"]),
        ("More", "document.querySelector('#fbar .fbtn.more').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))", ["Undo", "Redo", "Align", "Text effects", "Find in document"]),
        ("Export", "document.querySelector('#exportMore').click()", ["PDF (.pdf)", "Word (.docx)", "Sealed copy (.manicule)"]),
    ]
    for name, opener, want in menus:
        app.js("try { flowPopClose(); } catch (e) {} try { closeMenu(); } catch (e) {} 0")
        time.sleep(0.3)
        app.js(f"(() => {{ {opener}; }})(); 0")
        time.sleep(0.7)
        rows = menu_rows(app)
        gone += [f"{name}: {label}" for label in want if not any(row.startswith(norm(label)) for row in rows)]
    app.js("try { flowPopClose(); } catch (e) {} try { closeMenu(); } catch (e) {} 0")
    title = app.js("(() => { const b = document.querySelector('#statusPill button'); return b ? (b.title || b.getAttribute('aria-label') || '') : ''; })()")
    if norm(title) != "version history":
        gone.append(f"status pill: the version history button is {title!r}")
    home_open(app)
    app.js("document.getElementById('homeAll') && document.getElementById('homeAll').click(); 0")
    time.sleep(1.2)
    app.js("(() => { const el = [...document.querySelectorAll('#recent button.sheet')].find((n) => n.getClientRects().length); if (!el) return; const r = el.getBoundingClientRect(); el.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.left + 40, clientY: r.top + 20 })); })(); 0")
    time.sleep(0.8)
    rows = menu_rows(app)
    gone += [f"document card: {label}" for label in ["Open", "Rename", "Duplicate", "Show in folder", "Remove from list"] if norm(label) not in rows]
    check(not gone, f"menu actions from 4.1.2 that are gone: {gone}")


TESTS = [
    test_every_412_block_can_still_be_inserted,
    test_every_412_block_option_still_exists,
    test_cover_keeps_every_412_option,
    test_menus_keep_every_412_action,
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
