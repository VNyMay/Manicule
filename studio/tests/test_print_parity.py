import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))

from e2e import App, check, right_click  # noqa: E402

LINES = [
    "He said \"hello\" and 'goodbye' to the crowd.",
    "Rock 'n' roll arrived in the '90s, and 'tis the season.",
    "See pages 25-52 and the years 1990-2000 in the record.",
    "Keep `code \"as is\"` and https://example.com/a'b-1-2 untouched.",
    "A quote after a dash \u2014\"like this\" and (\"inside brackets\").",
]
SAMPLE = "\n\n".join(LINES)


def shown(app):
    return app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((node) => out.push(node.textContent)); return out; })()")


def open_with(app, text):
    body = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    cut = body.index("Newcomen")
    start = body.rfind("\n\n", 0, cut) + 2
    app.essay.write_text(body[:start] + text + "\n\n" + body[start:], encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait(f"typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.state.doc.textContent.includes('See pages')", 20, "the sample to open")
    app.settled(60)


def engine_quotes(line):
    from lib.inline import render_inline

    html = render_inline(line)
    html = re.sub(r"<code[^>]*>.*?</code>", lambda m: m.group(0), html)
    return re.sub(r"<[^>]+>", "", html).replace("&amp;", "&")


def test_write_shows_what_prints_and_keeps_the_source(app):
    app.fresh()
    open_with(app, SAMPLE)
    blocks = shown(app)
    first = next(text for text in blocks if text.startswith("He said"))
    check(first == "He said \u201chello\u201d and \u2018goodbye\u2019 to the crowd.", f"quotes should show curled: {first}")
    second = next(text for text in blocks if text.startswith("Rock"))
    check(second == "Rock \u2019n\u2019 roll arrived in the \u201990s, and \u2019tis the season.", f"elisions should show as the PDF prints them: {second}")
    third = next(text for text in blocks if text.startswith("See pages"))
    check(third == "See pages 25\u201352 and the years 1990\u20132000 in the record.", f"number ranges should show an en dash: {third}")
    fourth = next(text for text in blocks if text.startswith("Keep"))
    check("\"as is\"" in fourth and "https://example.com/a'b-1-2" in fourth, f"code and links keep their characters: {fourth}")
    for line in (LINES[0], LINES[1], LINES[4]):
        mine = next(text for text in blocks if text.startswith(line[:4]))
        check(mine == engine_quotes(line), f"Write and the PDF should agree: {mine!r} vs {engine_quotes(line)!r}")
    source = app.js("S.source")
    for line in LINES:
        check(line in source, f"the saved text should keep what was written: {line}")
    app.js("flowCommit()")
    time.sleep(0.6)
    check(all(line in app.js("S.source") for line in LINES), "committing should not change the saved quotes or dashes")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_typed_straight_quotes_show_curled_and_save_straight(app):
    app.fresh()
    open_with(app, SAMPLE)
    app.js("localStorage.setItem('studio.smart', '0')")
    pos = app.js("(() => { let at = null; FLOW.editor.state.doc.descendants((node, pos) => { if (at === null && node.isTextblock && node.textContent.startsWith('See pages')) at = pos + node.nodeSize - 1; }); return at; })()")
    app.js(f"FLOW.editor.chain().focus().setTextSelection({pos}).run()")
    app.browser.type(' "Fine," she said.')
    time.sleep(0.8)
    line = next(text for text in shown(app) if text.startswith("See pages"))
    check(line.endswith("\u201cFine,\u201d she said."), f"typed quotes should show curled: {line}")
    app.wait("S.source.includes('in the record. \"Fine,\" she said.')", 10, "the typed straight quotes in the saved text")
    for _ in range(12):
        if next(text for text in shown(app) if text.startswith("See pages")).endswith("in the record."):
            break
        app.js("FLOW.editor.commands.undo()")
        time.sleep(0.2)
    line = next(text for text in shown(app) if text.startswith("See pages"))
    check(line == "See pages 25\u201352 and the years 1990\u20132000 in the record.", f"undo should take the typing back and keep the display: {line}")
    app.wait("!S.source.includes('Fine,')", 10, "the undone text to leave the saved text")
    app.js("localStorage.removeItem('studio.smart')")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_smart_quotes_off_shows_straight(app):
    app.fresh()
    body = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    app.essay.write_text(re.sub(r"^", "smart-quotes: no\n", body, count=1) if not re.match(r"^[A-Za-z][\w-]*\s*:", body) else body.replace("\n---", "\nsmart-quotes: no\n---", 1), encoding="utf-8")
    open_with(app, SAMPLE)
    first = next(text for text in shown(app) if text.startswith("He said"))
    check(first == LINES[0], f"with smart-quotes: no the quotes stay straight: {first}")
    third = next(text for text in shown(app) if text.startswith("See pages"))
    check("25\u201352" in third, f"ranges still print with an en dash: {third}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


HELD = r"""((cases) => {
  const ed = FLOW.editor;
  const out = [];
  for (const [text, code] of cases) {
    const end = ed.state.doc.content.size;
    const content = code ? [{ type: 'text', text: 'it ' }, { type: 'text', text, marks: [{ type: 'code' }] }] : [{ type: 'text', text }];
    ed.chain().insertContentAt(end, { type: 'paragraph', content }).run();
    const last = ed.state.doc.lastChild;
    out.push([last.textContent, flowPrintSource(last)]);
  }
  return out;
})"""


def test_maths_code_and_links_never_change_in_write(app):
    app.fresh()
    app.settled(60)
    cases = [
        ["let $f' be the slope", False],
        ["paid $5 for $g'' and $h-1-2", False],
        ["so \\(g'(x) - 1-2\\) and 'yes' too", False],
        ["the \\[h'' = 1-2\\] line", False],
        ["it's \"quoted\" 1-2", True],
        ["see https://a.b/c'd-1-2 now", False],
    ]
    got = app.js(f"({HELD})({json.dumps(cases)})")
    want = [
        "let $f' be the slope",
        "paid $5 for $g'' and $h-1-2",
        "so \\(g'(x) - 1-2\\) and \u2018yes\u2019 too",
        "the \\[h'' = 1-2\\] line",
        "it it's \"quoted\" 1-2",
        "see https://a.b/c'd-1-2 now",
    ]
    for (shown_text, source), (text, _), expected in zip(got, cases, want):
        check(shown_text == expected, f"Write should leave maths, code and links alone: {shown_text!r}, wanted {expected!r}")
        check(source.endswith(text), f"the saved text should be exactly what was written: {source!r}")
    app.caret_to_paragraph("Newcomen")
    app.js("FLOW.editor.commands.splitBlock(); 0")
    time.sleep(0.15)
    app.browser.type("then $f'(x)$ ok")
    time.sleep(0.3)
    chips = app.js("(() => { const out = []; FLOW.editor.state.selection.$from.parent.forEach((n) => { if (n.type.name === 'chip') out.push(n.attrs.src); }); return out; })()")
    check(chips == ["$f'(x)$"], f"maths typed with a prime should keep a straight prime: {chips}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


PARA = r"""((needle) => {
  let found = null;
  FLOW.editor.state.doc.descendants((node, pos) => {
    if (found === null && node.isTextblock && flowPrintSource(node).includes(needle)) found = { pos, text: node.textContent, source: flowPrintSource(node) };
    return found === null;
  });
  return found;
})"""


def para(app, needle):
    return app.js(f"({PARA})({json.dumps(needle)})")


def test_editing_across_printed_quotes_never_garbles_the_text(app):
    app.fresh()
    open_with(app, "See pages 2-3. Newcomen's engine and Savery's pump were 'early' ones.")
    first = para(app, "Newcomen's engine")
    check(first and "Newcomen\u2019s" in first["text"], f"the apostrophe should show as printed: {first}")
    app.caret_to_paragraph("See pages 2")
    time.sleep(0.4)
    spot = app.js(f"(() => {{ const p = ({PARA})('Newcomen\\'s engine'); const at = p.pos + 1 + p.text.indexOf('Newcomen') + 3; const c = FLOW.editor.view.coordsAtPos(at); return [c.left + 1, (c.top + c.bottom) / 2]; }})()")
    right_click(app, *spot)
    picked = app.js("flowPrintSourceBetween(FLOW.editor.state.doc, FLOW.editor.state.selection.from, FLOW.editor.state.selection.to)")
    check(picked == "Newcomen's", f"right-click should pick the whole word: {picked!r}")
    app.browser.key("Escape")
    time.sleep(0.3)
    app.js("(() => { const p = (" + PARA + ")(\"Newcomen's engine\"); const from = p.pos + 1 + p.text.indexOf('Newcomen'); flowSpellSwap({ from, to: from + 'Newcomen\\u2019s'.length }, 'Watts'); })()")
    swapped = para(app, "Watts engine")
    check(swapped and "Watts engine and Savery's pump were 'early' ones." in swapped["source"], f"a spelling swap over a printed apostrophe should save plain text: {swapped}")
    app.js("(() => { const p = (" + PARA + ")(\"Savery's\"); const from = p.pos + 1 + p.text.indexOf('Savery') + 6; FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText('an', from, from + 2)); })()")
    edited = para(app, "Saveryan pump")
    check(edited and "Saveryan pump were 'early' ones." in edited["source"] and "Saveryan" in edited["text"], f"replacing from a printed quote should never copy the quote into new letters: {edited}")
    app.js("flowFindOpen(true); 0")
    app.js("FLOW.find.input.value = \"'early'\"; FLOW.find.input.dispatchEvent(new Event('input', { bubbles: true })); FLOW.find.swap.value = \"'first'\"; 0")
    time.sleep(0.3)
    app.js("[...FLOW.find.swapRow.querySelectorAll('button')].find((b) => b.textContent === 'All').click(); 0")
    time.sleep(0.4)
    app.js("flowFindClose(); 0")
    replaced = para(app, "Saveryan pump")
    check(replaced and "were 'first' ones." in replaced["source"] and "\u2018first\u2019" in replaced["text"], f"replace all across printed quotes should save what was typed: {replaced}")
    app.js("(() => { const p = (" + PARA + ")('Saveryan pump'); const at = p.pos + 1 + p.text.indexOf('\u2018first'); FLOW.editor.chain().focus().setTextSelection({ from: at, to: at + 1 }).run(); })()")
    time.sleep(0.2)
    app.browser.type("(")
    time.sleep(0.3)
    over = para(app, "Saveryan pump")
    check(over and "were (first' ones." in over["source"], f"typing over a printed quote should save the typed letter, not the old quote: {over}")
    app.js("(() => { const p = (" + PARA + ")('Saveryan pump'); const at = p.pos + 1 + p.text.indexOf('(first'); FLOW.editor.chain().focus().setTextSelection({ from: at, to: at + 1 }).run(); })()")
    app.browser.type("'")
    time.sleep(0.3)
    app.js("(() => { const p = (" + PARA + ")('Saveryan pump'); const end = p.pos + 1 + FLOW.editor.state.doc.nodeAt(p.pos).content.size; FLOW.editor.chain().focus().setTextSelection(end).splitBlock().run(); })()")
    time.sleep(0.15)
    app.browser.type("it dont work ")
    time.sleep(0.3)
    typed = app.js("FLOW.editor.state.selection.$from.parent.textContent")
    check("don\u2019t work" in typed, f"autocorrect should still work next to printed text: {typed!r}")
    app.settled(60)
    source = app.essay.read_text(encoding="utf-8")
    check(re.search(r"Watts engine and Saveryan pump were ['\u2018]first' ones\.", source), f"the saved essay should hold exactly the edited text: {[line for line in source.splitlines() if 'Watts' in line]}")
    check(not re.search(r"'{2,}|\u2019{2,}", source), "no run of quote marks should appear in the saved essay")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [test_write_shows_what_prints_and_keeps_the_source, test_typed_straight_quotes_show_curled_and_save_straight, test_smart_quotes_off_shows_straight, test_maths_code_and_links_never_change_in_write, test_editing_across_printed_quotes_never_garbles_the_text]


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
