import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

HEAD = "title: Places\ncover: no\ncontents: no\n---\n\n"
BATCH = 24

STARTERS = """(() => {
  const seen = new Set();
  const out = [];
  TEMPLATES.forEach((t) => {
    if (t.action || t.upload || seen.has(t.kind) || ['heading', 'para', 'list', 'quote', 'pagebreak', 'blank', 'landscape', 'overlay', 'contents'].includes(t.kind)) return;
    seen.add(t.kind);
    const lines = templateStarter(t);
    if (/^:::/.test(lines[0] || '')) out.push([t.kind, lines.join('\\n')]);
  });
  return out;
})()"""

LOST = """(() => {
  const sheets = [...document.querySelectorAll('.pg-sheet')].map((s) => s.getBoundingClientRect());
  const out = [];
  let section = '';
  document.querySelectorAll('.flow-doc > *').forEach((el) => {
    if (el.classList.contains('pg-gap') || el.classList.contains('pg-lift')) return;
    if (/^H[1-6]$/.test(el.tagName)) section = el.textContent.trim();
    const pieces = el.classList.contains('fb') ? [...el.querySelectorAll('.fb-view > .fb-crop')] : [];
    (pieces.length ? pieces : [el]).forEach((piece) => {
      const r = piece.getBoundingClientRect();
      if (r.height < 4 || r.width < 4) return;
      const home = sheets.find((s) => r.top >= s.top - 3 && r.top < s.bottom);
      if (home && r.bottom <= home.bottom + 3) return;
      if (home && r.height > home.height * 0.8) return;
      out.push([section, el.className || el.tagName, Math.round(r.height), home ? Math.round(r.bottom - home.bottom) : 'between']);
    });
  });
  return out;
})()"""


def show(app, name, text):
    folder = app.essays / name
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.txt"
    path.write_text(HEAD + text, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait(f"FLOW.on && !!FLOW.editor && S.path === {json.dumps(str(path))}", 30, "the document to open")
    app.settled(120)
    time.sleep(0.5)


def end_of_page(kind, block):
    return f"# {kind} end\n\nText before.\n\n{block}\n\n"


def top_of_page(kind, block):
    return f"# {kind} top\n\nText.\n\n:::pagebreak\n\n{block}\n\nText after.\n\n"


def low_on_page(kind, block):
    return f"# {kind} low\n\n:::spacer 208mm\n\n{block}\n\nText after.\n\n"


def sweep(app, make):
    blocks = app.js(STARTERS)
    check(len(blocks) > 200, f"the sweep should cover every block: {len(blocks)}")
    lost = []
    for start in range(0, len(blocks), BATCH):
        part = blocks[start : start + BATCH]
        show(app, f"Places {make.__name__} {start}", "".join(make(kind, block) for kind, block in part))
        lost += app.js(LOST)
    check(not lost, f"{len(lost)} blocks hang between pages: {lost[:30]}")


def test_new_blocks_stay_on_the_page_before_a_forced_new_page(app):
    app.fresh()
    sweep(app, end_of_page)


def test_new_blocks_stay_on_the_page_after_a_page_break(app):
    app.fresh()
    sweep(app, top_of_page)


def test_new_blocks_move_whole_when_the_page_is_almost_full(app):
    app.fresh()
    sweep(app, low_on_page)


def test_an_inserted_table_never_leaves_its_page(app):
    app.fresh()
    show(app, "Inserted", "# First\n\nHello this is a very good day.\n\n# References {nonumber}\n\nLast words.\n")
    app.caret_to_paragraph("Hello this")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'table')); 0")
    seen = []
    for _ in range(14):
        seen.append(app.js("(() => { const t = document.querySelector('.flow-doc > .fb'); const s = document.querySelector('.pg-sheet'); if (!t || !s) return null; const a = t.getBoundingClientRect(); const b = s.getBoundingClientRect(); return a.top >= b.top && a.bottom <= b.bottom; })()"))
        time.sleep(0.15)
    app.settled()
    check(all(value is not False for value in seen), f"the new table should stay on page 1 from the first moment: {seen}")
    check(not app.js(LOST), f"nothing should hang between pages: {app.js(LOST)}")


CROWDED = """(() => {
  const zoom = flowZoom();
  const out = [];
  let last = null;
  const items = [...document.querySelectorAll('.flow-doc > *')].filter((el) => !el.classList.contains('pg-gap') && el.getBoundingClientRect().height > 2);
  items.map((el) => ({ el, r: el.getBoundingClientRect() })).sort((a, b) => a.r.top - b.r.top).forEach(({ el, r }) => {
    if (last) {
      const gap = (r.top - last.r.bottom) / zoom;
      const text = !el.classList.contains('fb') && !last.el.classList.contains('fb');
      if (gap < (text ? 2 : -8)) out.push([last.el.textContent.trim().slice(0, 24), el.textContent.trim().slice(0, 24), Math.round(gap)]);
    }
    last = { el, r };
  });
  return { out, sheets: document.querySelectorAll('.pg-sheet').length };
})()"""


def test_empty_blocks_push_text_down_without_overlap(app):
    app.fresh()
    start = app.js(CROWDED)
    check(not start["out"], f"the sample itself should be tidy: {start}")
    for count, words in enumerate(["Newcomen", "Newcomen", "Newcomen", "Historians agree", "Newcomen", "Newcomen", "Contemporaries"], 1):
        app.caret_to_paragraph(words)
        app.js("flowInsertBlocks([':::chart', '|  |  |', '|---|---|', '|  |  |', ':::'], 'chart'); 0")
        time.sleep(0.6)
        app.js("closePanel(); 0")
        app.settled(60)
        time.sleep(0.6)
        seen = app.js(CROWDED)
        check(not seen["out"], f"{count} empty blocks: text should never overlap or lose its spacing: {seen['out']}")
        check(seen["sheets"] <= start["sheets"] + 2, f"{count} empty blocks should not add pages of nothing: {start['sheets']} -> {seen['sheets']}")


TESTS = [
    test_empty_blocks_push_text_down_without_overlap,
    test_an_inserted_table_never_leaves_its_page,
    test_new_blocks_stay_on_the_page_before_a_forced_new_page,
    test_new_blocks_stay_on_the_page_after_a_page_break,
    test_new_blocks_move_whole_when_the_page_is_almost_full,
]


def main():
    wanted = sys.argv[1:]
    app = App()
    failed = 0
    try:
        for test in TESTS:
            if wanted and not any(word in test.__name__ for word in wanted):
                continue
            start = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__[5:]}  ({time.time() - start:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
    finally:
        app.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
