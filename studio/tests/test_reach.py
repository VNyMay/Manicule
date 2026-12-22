import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

BASELINE = Path(__file__).resolve().parent / "reach.json"

SEEN = """(el) => {
  const r = el.getBoundingClientRect();
  const s = getComputedStyle(el);
  return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && Number(s.opacity) > 0.05 && !el.closest('[hidden]');
}"""

IN_VIEW = """(el) => {
  const r = el.getBoundingClientRect();
  if (r.top < -1 || r.left < -1 || r.bottom > innerHeight + 1 || r.right > innerWidth + 1) return false;
  for (let box = el.parentElement; box && box !== document.body; box = box.parentElement) {
    const s = getComputedStyle(box);
    if (!/auto|scroll|hidden|clip/.test(s.overflowX + s.overflowY)) continue;
    const b = box.getBoundingClientRect();
    const zoom = box.offsetHeight ? b.height / box.offsetHeight : 1;
    const top = b.top + box.clientTop * zoom;
    const left = b.left + box.clientLeft * zoom;
    if (r.top < top - 1 || r.bottom > top + box.clientHeight * zoom + 1 || r.left < left - 1 || r.right > left + box.clientWidth * zoom + 1) return false;
  }
  return true;
}"""

NAME = """(el) => (el.getAttribute('aria-label') || (el.querySelector('.frow-main, .menu-label, .cmd-label, .iv-label, .theme-label, .fp-place-name') || el).textContent || el.title || '').replace(/\\s+/g, ' ').trim()"""

MENU = f"""((whole) => {{
  const seen = {SEEN};
  const inView = {IN_VIEW};
  const name = {NAME};
  const menu = [...document.querySelectorAll('.fmenu, .menu')].find((node) => !node.classList.contains('leaving') && !node.hidden && node.getClientRects().length);
  if (!menu) return null;
  return [...menu.querySelectorAll('.frow, .menu-list .list-row, .menu-tool, .xp-kind')].filter((row) => !row.hidden).map((row) => [name(row), seen(row) && (!whole || inView(row))]);
}})"""

SCOPE = f"""((css, rows) => {{
  const seen = {SEEN};
  const name = {NAME};
  const root = document.querySelector(css);
  if (!root) return null;
  return [...root.querySelectorAll(rows)].map((row) => [name(row), seen(row)]).filter(([label]) => label);
}})"""

SEARCHED = f"""(() => {{
  const seen = {SEEN};
  const out = [];
  CMD.items.filter((item) => item.group !== 'Go to').flatMap((item) => (item.values || [item]).map((value) => [value, item])).forEach(([item, family]) => {{
    CMD.input.value = item.label.replace(':', '');
    CMD.input.dispatchEvent(new Event('input'));
    const rows = [...CMD.list.querySelectorAll('.cmd-row')];
    out.push([item.label, CMD.shown.some((found, at) => [item.label, family.label].includes(found.label) && rows[at] && seen(rows[at]))]);
  }});
  return out;
}})()"""

TILES = f"""(() => {{
  const seen = {SEEN};
  const search = document.querySelector('#palette .palette-search');
  const type = (text) => {{
    search.value = text;
    search.dispatchEvent(new Event('input'));
  }};
  const out = insertItems().filter((item) => !insertPlain(item)).map((item) => {{
    type(item.label);
    const hit = [...document.querySelectorAll('#palette .iv-results :is(.iv-card, .iv-chip)')].find((b) => b.title === item.label);
    return [item.label, Boolean(hit) && seen(hit)];
  }});
  type('');
  return out;
}})()"""

SETTINGS = f"""(() => {{
  const seen = {SEEN};
  const nav = document.querySelector('#panel .set-nav');
  if (!nav) return null;
  const out = [];
  [...nav.querySelectorAll('.set-tab')].forEach((tab) => {{
    nav.show(tab.dataset.section);
    out.push(['tab: ' + tab.textContent.trim(), seen(tab)]);
    const page = document.querySelector(`#set-page-${{tab.dataset.section}}`);
    page.querySelectorAll('.more-body').forEach((body) => {{ body.hidden = false; }});
    page.querySelectorAll('.set-row').forEach((row) => {{
      if (row.hidden) return;
      const label = row.querySelector(':scope > label');
      const control = row.querySelector(':scope > :not(label)');
      if (label) out.push([tab.dataset.section + ': ' + label.textContent.trim(), seen(label) && Boolean(control) && seen(control)]);
    }});
  }});
  return out;
}})()"""


def gather(app):
    found = {}

    def menu(what, opener, whole=True):
        app.js("(() => { closeMenu(); flowPopClose(); if (typeof xpClose === 'function') xpClose(); })(); 0")
        time.sleep(0.3)
        app.js(opener)
        time.sleep(0.9)
        rows = app.js(f"{MENU}({json.dumps(whole)})")
        check(rows, f"{what} should open")
        found[what] = rows

    def scope(what, css, rows):
        items = app.js(f"{SCOPE}({json.dumps(css)}, {json.dumps(rows)})")
        check(items, f"{what} should be on screen")
        found[what] = items

    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    scope("top bar", "#bar", "button")
    scope("toolbar", "#fbar", "button")
    scope("dock", "#dock", "button")
    menu("export", "openExportMenu(); 0")
    app.js("xpPick('pdf'); document.querySelectorAll('.xp-sheet .more-head[aria-expanded=false]').forEach((head) => head.click()); 0")
    time.sleep(0.9)
    app.js("document.querySelectorAll('.xp-sheet .more-head[aria-expanded=false]').forEach((head) => head.click()); 0")
    time.sleep(0.6)
    scope("export pdf", ".xp-sheet .xp-opts", "label")
    menu("toolbar more", "floatbarMore(document.querySelector('#fbar .fbtn.more')); 0")
    menu("block", "(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'heading' && n.textContent.startsWith('Evaluation')) at = p; }); flowBlockMenu(at, FLOW.editor.view.nodeDOM(at)); })(); 0", whole=False)
    app.js("(() => { const row = [...document.querySelectorAll('.fmenu:not(.leaving) .frow')].find((r) => r.textContent.trim() === 'More'); row.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); })(); 0")
    time.sleep(0.9)
    found["block more"] = app.js(f"{MENU}(false)")
    app.caret_to_paragraph("Newcomen")
    menu("text block", "(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'paragraph' && n.textContent.startsWith('Newcomen')) at = p; }); flowBlockMenu(at, FLOW.editor.view.nodeDOM(at)); })(); 0")
    app.caret_to_paragraph("Newcomen")
    menu("right click", "(() => { const p = [...document.querySelectorAll('.flow-doc p')].find((x) => x.textContent.includes('Newcomen')); const r = p.getBoundingClientRect(); p.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.left + 40, clientY: r.top + 8 })); })(); 0")
    app.js("(() => { closeMenu(); flowPopClose(); if (typeof xpClose === 'function') xpClose(); })(); 0")
    time.sleep(0.3)
    app.js("cmdOpen(); 0")
    time.sleep(0.8)
    found["search"] = app.js(SEARCHED)
    check(found["search"], "search should list its actions")
    app.js("cmdClose(); 0")
    time.sleep(0.5)
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(1.2)
    scope("insert head", "#palette .palette-head", "button, input")
    found["insert"] = app.js(f"(() => {{ const seen = {SEEN}; return [...document.querySelectorAll('#palette .iv-sec:not(.iv-results) :is(.iv-card, .iv-chip)')].filter((b) => b.closest('.iv-sec').dataset.family !== 'For you').map((b) => [b.closest('.iv-sec').dataset.family + ': ' + b.title, b.getBoundingClientRect().width > 1 && getComputedStyle(b).visibility !== 'hidden']); }})()")
    check(found["insert"], "the Insert menu should list its items")
    found["insert search"] = app.js(TILES)
    app.js("conceal(document.getElementById('palette')); 0")
    time.sleep(0.6)
    for part, what in (("appearance", "settings"), ("page", "design sheet")):
        app.js(f"openSettings({json.dumps(part)}); 0")
        time.sleep(0.9)
        rows = app.js(SETTINGS)
        check(rows, f"{what} should open")
        found[what] = rows
        app.js("closeSettings(); 0")
        time.sleep(0.6)
    app.js("checkOpen(); 0")
    time.sleep(1.2)
    scope("check", "#checkSheet", "button, .drop")
    app.js("checkClose(); 0")
    time.sleep(0.6)
    app.js("openHistory(); 0")
    time.sleep(1.2)
    scope("history", "#history", ".hv-head button, .hv-actions button, .hv-bar button")
    app.js("closeHistory(); 0")
    time.sleep(0.6)
    return found


def flat(found):
    return {f"{group} | {label}": shown for group, rows in found.items() for label, shown in rows}


def test_every_command_stays_reachable(app):
    app.fresh()
    shown = {item for item, seen in flat(gather(app)).items() if seen}
    gone = sorted(set(json.loads(BASELINE.read_text(encoding="utf-8"))) - shown)
    check(not gone, f"these menu items or settings can no longer be reached: {gone}")


def main():
    app = App()
    started = time.time()
    try:
        test_every_command_stays_reachable(app)
        print(f"  pass  every_command_stays_reachable  ({time.time() - started:.1f}s)")
    except AssertionError as error:
        print(f"  FAIL  every_command_stays_reachable  {error}")
        sys.exit(1)
    finally:
        app.close()


if __name__ == "__main__":
    main()
