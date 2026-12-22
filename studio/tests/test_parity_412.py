import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, home_open, open_sources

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
        value: clean(tag === 'input' || tag === 'textarea' ? el.value : ''),
        options: tag === 'select' ? [...el.options].map((o) => clean(o.textContent)) : [],
      });
    });
    body.querySelectorAll('.line > label, .group-title, .rw-name').forEach((el) => out.push({ label: clean(el.textContent), text: '', ph: '', options: [] }));
    body.querySelectorAll('.data-sec').forEach((el) => out.push({ label: clean(el.getAttribute('aria-label')), text: '', ph: '', options: [] }));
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
        for key in ("label", "text", "ph", "value"):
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
    lost = []
    for kind, want in KEPT["panels"].items():
        controls = built.get(kind)
        if controls is None:
            lost.append(f"{kind}: the panel does not build")
            continue
        have = tokens(controls)
        moved = {**KEPT["moved"]["*"], **KEPT["moved"].get(kind, {})}
        for name in want["names"] + want["options"]:
            if name in have or name in KEPT["dropped"] or name in KEPT["reworded"].get(kind, []):
                continue
            if name in moved and norm(moved[name]) in have:
                continue
            lost.append(f"{kind}: {name}")
    check(not lost, "block options from 4.1.2 that are gone:\n    " + "\n    ".join(lost))


def test_sources_home_keeps_every_412_option(app):
    app.fresh()
    open_sources(app)
    text = "(root) => [...document.querySelectorAll(root)].filter((n) => n.getClientRects().length).map((n) => (n.getAttribute('aria-label') || n.placeholder || n.innerText || '').trim())"
    head = app.js(f"({text})('#panel .srcs-head button, #panel .srcs-query, #panel .srcs-card .srcs-face')")
    for want in ("Add source", "Paste a link, DOI, ISBN or title", "Open Hobsbawm 1968"):
        check(want in head, f"the Sources panel should keep {want}: {head}")
    app.js("document.querySelector('#panel .srcs-page .drop').click(); 0")
    app.wait("document.querySelectorAll('.menu:not(.leaving) .list-row').length > 4", 5, "the citation styles")
    styles = app.js(f"({text})('.menu:not(.leaving) .list-row')")
    check(styles == ["APA 7", "MLA 9", "Harvard", "Chicago notes", "Chicago author-date", "IEEE"], f"every citation style with one name each: {styles}")
    app.js("closeMenu(); (() => { const r = document.querySelector('#panel .srcs-card').getBoundingClientRect(); document.querySelector('#panel .srcs-card').dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.left + 40, clientY: r.top + 10 })); })(); 0")
    app.wait("document.querySelectorAll('.menu:not(.leaving) .list-row').length > 1", 5, "the menu of a row")
    menu = app.js(f"({text})('.menu:not(.leaving) .list-row')")
    check("Remove" in menu and "Copy reference" in menu, f"a row keeps Remove and Copy reference in its menu: {menu}")
    app.js("closeMenu(); (() => { const block = srcBlocks()[0]; const all = lines(); all.splice(block.close, 0, '', '@loose2001', 'type: book', 'author: Loose, Ann', 'title: Never Cited', 'year: 2001', 'publisher: Late Press'); S.source = all.join('\\n'); srcListSync(); })(); 0")
    app.wait("(document.querySelector('#panel .srcs-foot') || {}).innerText === 'List uncited sources too'", 5, "the switch for uncited sources")
    app.js("closePanel(); 0")


def test_cover_keeps_every_412_option(app):
    app.fresh()
    try:
        app.js("openCover(); 0")
        app.wait("!!document.querySelector('#panel .set-page[data-section=cover]:not([hidden]) .set-pic')", 10, "the cover panel")
        time.sleep(0.8)
        app.js("document.querySelectorAll('#panel .set-page:not([hidden]) .more-head[aria-expanded=false]').forEach((b) => b.click()); 0")
        time.sleep(0.8)
        seen = {norm(text) for text in app.js(f"{SEEN}('#panel')")}
        want = ["None", "IB standard", "Formal", "Modern", "Minimal", "Banner", "Split", "Image", "Your own", "Edit on the page", "Title", "Question", "Subject", "Category", "Session", "Colour", "Text colour", "Align", "Left", "Centre", "Right", "Logo", "Word count"]
        gone = [name for name in want if norm(name) not in seen]
        check(not gone, f"cover options from 4.1.2 that are gone: {gone}")
    finally:
        app.js("try { closeSettings(); } catch (e) {} 0")


def menu_rows(app):
    return [norm(text) for text in app.js("[...document.querySelectorAll('.menu:not(.leaving) button, .fmenu:not(.leaving) button')].filter((b) => b.getClientRects().length).map((b) => { const c = b.cloneNode(true); c.querySelectorAll('[aria-hidden=true]').forEach((n) => n.remove()); return c.textContent.replace(/\\s+/g, ' ').trim(); })")]


def test_menus_keep_every_412_action(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    gone = []
    menus = [
        ("More", "document.querySelector('#fbar .fbtn.more').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))", ["Undo", "Redo", "Align", "Text effects", "Find in document"]),
        ("Export", "document.querySelector('#export').click()", ["PDF", "Word", "Review copy", "Idea board"]),
    ]
    for name, opener, want in menus:
        app.js("try { flowPopClose(); } catch (e) {} try { closeMenu(); xpClose(); } catch (e) {} 0")
        time.sleep(0.3)
        app.js(f"(() => {{ {opener}; }})(); 0")
        time.sleep(0.7)
        rows = menu_rows(app)
        gone += [f"{name}: {label}" for label in want if not any(row.startswith(norm(label)) for row in rows)]
    app.js("try { flowPopClose(); } catch (e) {} try { closeMenu(); xpClose(); } catch (e) {} 0")
    title = app.js("(() => { const b = document.querySelector('#statusPill button'); return b ? (b.title || b.getAttribute('aria-label') || '') : ''; })()")
    if norm(title) != "version history":
        gone.append(f"status pill: the version history button is {title!r}")
    home_open(app)
    app.js("document.getElementById('homeAll') && document.getElementById('homeAll').click(); 0")
    time.sleep(1.2)
    app.js("(() => { const el = [...document.querySelectorAll('#recent button.sheet')].find((n) => n.getClientRects().length); if (!el) return; const r = el.getBoundingClientRect(); el.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.left + 40, clientY: r.top + 20 })); })(); 0")
    time.sleep(0.8)
    rows = menu_rows(app)
    gone += [f"document card: {label}" for label in ["Open", "Rename", "Make a copy", "Show in folder", "Remove from list"] if norm(label) not in rows]
    check(not gone, f"menu actions from 4.1.2 that are gone: {gone}")


TESTS = [
    test_every_412_block_can_still_be_inserted,
    test_every_412_block_option_still_exists,
    test_sources_home_keeps_every_412_option,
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
