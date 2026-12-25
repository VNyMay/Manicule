import json
import os
import random
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from test_write_trust import lengthen

SEED = int(os.environ.get("TYPING_SEED", "7"))
STEPS = int(os.environ.get("TYPING_STEPS", "180"))
MIX = "\n\n".join(
    [
        "# Mixed work",
        "- a first point about steam\n- a second point that says how the canals carried the coal to the towns, so it runs over more than one line of the page\n   - a point inside\n- a third point",
        "كانت الثورة الصناعية تحولا كبيرا في طريقة العمل والحياة، وبدأت في بريطانيا ثم انتقلت إلى بلاد أخرى بعد سنوات.",
        "1. the first step\n2. the next step\n3. the last step",
        "## Quotes and numbers",
        "She said \"it's 5 km\" in 1840-1850, and the mill's owner didn't agree. The wall was 12 m high, x^2 wide, and cost 300 GBP.",
        "> A long quotation, set apart from the text, that shows how 'plain' quotes look.",
        ":::note\nA note with a line of its own.\n:::",
        "The last mixed line.",
    ]
)

WHOLE = r"""(() => {
  const r = (n) => Math.round(n * 10) / 10;
  const far = (x, y) => Math.abs(x - y) > 1;
  const list = (set) => (set ? set.find() : []).map((deco) => `${deco.from}-${deco.to}:${JSON.stringify(deco.type.attrs || deco.spec.key || '')}`).sort().join('\n');
  const first = (a, b) => {
    const one = a.split('\n');
    const two = b.split('\n');
    const at = one.findIndex((line, i) => line !== two[i]);
    return `${one.length}/${two.length} at ${at}: ${one[at]} | ${two[at]}`.slice(0, 220);
  };
  window.__pages = () => {
    const { view } = FLOW.editor;
    const zoom = flowSeenZoom();
    const top = FLOW.sheet.getBoundingClientRect().top;
    const blocks = [];
    view.state.doc.forEach((node, offset) => {
      const box = view.nodeDOM(offset).getBoundingClientRect();
      blocks.push([r((box.top - top) / zoom), r((box.bottom - top) / zoom)]);
    });
    const pager = flowSpillPager();
    const edges = [];
    view.state.doc.forEach((node, offset) => {
      const units = flowSpillUnits(view.nodeDOM(offset), offset, (value) => (value - top) / zoom);
      edges.push(units.some((unit) => Math.abs(unit.bottom - pager.box(pager.at(unit.top)).bottom - FLOW_SPILL_TOL) < 1.1));
    });
    return { blocks, edges, gaps: FLOW.gaps.map((gap) => [gap.kind, gap.page, r(parseFloat(gap.el.style.height) || 0)]) };
  };
  window.__text = () => {
    const { state, view } = FLOW.editor;
    const { doc } = state;
    const bad = [];
    const map = JSON.stringify(FLOW.map);
    doc.forEach((node) => FLOW_LINES.delete(node));
    const full = flowSerialize();
    if (full.source !== S.source) bad.push(`source ${first(S.source, full.source)}`);
    if (JSON.stringify(full.map) !== map) bad.push('map');
    const words = (window.__words = (from) => {
      let out = '';
      from.descendants((node) => {
        if (node.isTextblock || node.type.name === 'hardBreak') out += '\n';
        if (node.isText) out += node.text;
        return true;
      });
      return out.replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"').replace(/\u2013/g, '-').replace(/\s+/g, ' ').trim();
    });
    const read = flowPrintDoc(flowDocFrom(flowSplit(S.source).blocks));
    if (words(read) !== words(doc)) bad.push(`words ${first(words(doc).replace(/ /g, '\n'), words(read).replace(/ /g, '\n'))}`);
    const dir = state.plugins.find((plugin) => String(plugin.key).startsWith('flowDir$'));
    [
      ['numbers', FLOW_NUM_KEY.getState(state), flowNumberDeco(doc)],
      ['direction', dir.getState(state), flowDirDeco(doc)],
      ['units', FLOW_UNITS_KEY.getState(state), flowUnitsAll(doc)],
      ['breaks', FLOW_HYPH_KEY.getState(state), flowHyphAll(doc)],
    ].forEach(([name, now, whole]) => {
      if (list(now) !== list(whole)) bad.push(`${name} ${first(list(now), list(whole))}`);
    });
    const placed = FLOW.gaps ? FLOW_PAGES_KEY.getState(state).find(undefined, undefined, (spec) => spec.key) : [];
    placed.forEach((deco) => {
      const el = deco.spec.el || (FLOW.gaps.find((gap) => gap.gapId === deco.spec.gapId) || {}).el;
      if (!el || !el.isConnected) bad.push(`gap ${deco.spec.key} is not on the page`);
      else if (view.posAtDOM(el, 0) !== deco.from) bad.push(`gap ${deco.spec.key} sits at ${view.posAtDOM(el, 0)}, not ${deco.from}`);
    });
    doc.descendants((node, pos) => {
      if (!node.isTextblock) return true;
      const copy = view.nodeDOM(pos).cloneNode(true);
      copy.querySelectorAll('.ProseMirror-widget, .fchip, .ProseMirror-trailingBreak, .ProseMirror-separator').forEach((el) => el.remove());
      const text = node.textBetween(0, node.content.size, '', '');
      if (copy.textContent !== text && !node.content.content.some((child) => child.type.name === 'chip')) bad.push(`shown ${JSON.stringify(copy.textContent.slice(0, 60))} for ${JSON.stringify(text.slice(0, 60))}`);
      return false;
    });
    return bad;
  };
  window.__signs = () => {
    const signs = (doc) => (doc.textContent.match(/['"\u2018\u2019\u201c\u201d\u2032\u2033\u2013-]/g) || []).join('');
    const read = signs(flowPrintDoc(flowDocFrom(flowSplit(S.source).blocks)));
    const now = signs(FLOW.editor.state.doc);
    return now === read ? '' : first(now.replace(/./g, '$&\n'), read.replace(/./g, '$&\n'));
  };
  const fit = flowFitPagesNow;
  flowFitPagesNow = function (typing) {
    window.__complete = !typing;
    return fit.apply(this, arguments);
  };
  window.__fit = () => {
    if (window.__complete) return [];
    const now = __pages();
    flowFitPages();
    const whole = __pages();
    const bad = [];
    now.blocks.forEach((item, i) => (far(item[0], whole.blocks[i][0]) || far(item[1], whole.blocks[i][1])) && bad.push(['block', i, item, whole.blocks[i]]));
    now.gaps.forEach((item, i) => far(item[2], whole.gaps[i][2]) && bad.push(['gap', i, item, whole.gaps[i]]));
    const first = bad.length ? now.blocks.findIndex((item, i) => far(item[0], whole.blocks[i][0]) || far(item[1], whole.blocks[i][1])) : -1;
    const close = [first - 1, first].some((i) => now.edges[i] || whole.edges[i]);
    return close ? [] : bad.slice(0, 6);
  };
  return 1;
})()"""
FRAMES = "new Promise((done) => { const look = () => requestAnimationFrame(() => setTimeout(() => (FLOW.fitQueued ? look() : done(1)), 0)); requestAnimationFrame(look); })"
STILL = "clearTimeout(S.timer); run = async function () { S.timer = null; }; 0"


def open_mixed(app, words=2500, tabs=False):
    app.fresh()
    lengthen(app.essay, words)
    text = app.essay.read_text(encoding="utf-8").replace("\n# Added section 2\n", f"\n{MIX}\n\n# Added section 2\n")
    if tabs:
        text = text.replace("\n---\n", "\n---\n\n%% tab: Main\n", 1) + "\n%% tab: Notes {page=new}\n\nA second tab, with its own words.\n"
    app.essay.write_text(text, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("FLOW.on && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('The last mixed line.')", 60, "the mixed essay to open")
    app.settled(120)
    app.js(WHOLE)


def place(app, chance):
    return app.js(f"""(() => {{
      const {{ state, view }} = FLOW.editor;
      const spots = [];
      state.doc.descendants((node, pos) => {{ if (node.isTextblock) spots.push([pos, node.content.size]); return !node.isTextblock; }});
      const [pos, size] = spots[Math.floor({chance} * spots.length)];
      FLOW.editor.commands.setTextSelection(pos + 1 + Math.floor(size * {chance} * 7 % (size + 1)));
      FLOW.editor.commands.focus(null, {{ scrollIntoView: false }});
      const scroll = document.querySelector('#scroll');
      scroll.scrollTop += view.coordsAtPos(state.selection.from).top - scroll.getBoundingClientRect().top - 300;
      return pos;
    }})()""")


def paste(app, text):
    app.js(f"(() => {{ const dt = new DataTransfer(); dt.setData('text/plain', {json.dumps(text)}); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: dt, bubbles: true, cancelable: true }})); return 1; }})()")


def paste_exact(app, text):
    app.js("FLOW.editor.view.input.shiftKey = true; 0")
    paste(app, text)
    app.js("FLOW.editor.view.input.shiftKey = false; 0")


def pick(app, chance, most):
    app.js(f"(() => {{ const {{ state }} = FLOW.editor; const at = state.selection.from; const to = Math.min(state.doc.content.size - 1, at + 1 + Math.floor({chance} * {most})); FLOW.editor.commands.setTextSelection({{ from: at, to }}); return 1; }})()")


def steps(app, dice, tabs):
    words = ["steam", "mill", "it's", "\"so\"", "5 km", "coal,", "1840-1850", "the", "town.", "a", "x^2", "\u0645\u0631\u062d\u0628\u0627"]

    def type_words():
        for char in " ".join(dice.choice(words) for _ in range(dice.randint(1, 3))) + dice.choice(["", " "]):
            app.browser.press_text(char) if char.isascii() and char.isalpha() else app.browser.type(char)

    def many(key, most):
        for _ in range(dice.randint(1, most)):
            app.browser.key(key)

    def cut():
        pick(app, dice.random(), dice.choice([30, 30, 400]))
        app.browser.key("Backspace")

    def over():
        pick(app, dice.random(), 40)
        app.browser.press_text("n")

    def back():
        for _ in range(dice.randint(1, 3)):
            app.js("flowUndo('undo'); 0")
        if dice.random() < 0.4:
            app.js("flowUndo('redo'); 0")

    def move():
        app.js(f"flowMoveSectionAtCaret({dice.choice([-1, 1])}); 0")

    def away():
        app.js("tabsOpen(1); 0")
        app.js(FRAMES)
        app.js("tabsOpen(0); 0")
        app.js(FRAMES)
        wrong = app.js("__signs()")
        check(not wrong, f"a tab opened again should show the same signs as the saved text: {wrong}")

    more = [("tab", 3, away), ("exact", 3, lambda: paste_exact(app, dice.choice(["X\n12'", 'X\n5"', "X\nthe '", "it's\n1840-1850 '"])))] if tabs else []
    return more + [
        ("type", 9, type_words),
        ("back", 4, lambda: many("Backspace", 5)),
        ("delete", 2, lambda: many("Delete", 4)),
        ("enter", 4, lambda: many("Enter", 2)),
        ("cut", 2, cut),
        ("over", 1, over),
        ("paste", 1, lambda: paste(app, dice.choice(["one line of text", "First part here.\n\nSecond part, with 7 kg.\n\nThird part.", "- one\n- two\n- three"]))),
        ("undo", 3, back),
        ("move", 2, move),
        ("spot", 4, lambda: place(app, dice.random())),
    ]


def ramble(app, seed, count, fit, tabs=False):
    dice = random.Random(seed)
    choices = steps(app, dice, tabs)
    place(app, 0.4)
    done = []
    for number in range(count):
        name, _, act = dice.choices(choices, [weight for _, weight, _ in choices])[0]
        app.js("window.__complete = false; 0")
        act()
        done.append(name)
        app.js(FRAMES)
        wrong = app.js("__text()")
        check(not wrong, f"seed {seed}, step {number} ({', '.join(done[-4:])}): {wrong[:3]}")
        if fit and number % fit == 0:
            off = app.js("__fit()")
            check(not off, f"seed {seed}, step {number} ({', '.join(done[-4:])}): the pages differ from a full fitting: {off}")


WATCH = """(() => {
  window.__n = { nodes: 0, reads: 0, updates: 0, fits: 0, whole: 0 };
  if (window.__watching) return 0;
  window.__watching = true;
  const count = (owner, key, name) => { const base = owner[key]; owner[key] = function () { __n[name] += 1; return base.apply(this, arguments); }; };
  count(Element.prototype, 'getBoundingClientRect', 'reads');
  count(FLOW.editor.view, 'updateState', 'updates');
  const fit = flowFitPagesNow;
  flowFitPagesNow = function (typing) { __n[typing ? 'fits' : 'whole'] += 1; return fit.apply(this, arguments); };
  new MutationObserver((list) => { __n.nodes += list.length; }).observe(FLOW.editor.view.dom, { subtree: true, childList: true, attributes: true, characterData: true });
  return 0;
})()"""


def spent(app, keys):
    app.js(WATCH)
    for key in keys:
        app.browser.press_text(key) if len(key) == 1 else app.browser.key(key)
        app.js(FRAMES)
        time.sleep(0.1)
    return app.js("__n")


def test_a_letter_and_a_new_line_touch_only_what_changed(app):
    open_mixed(app, 9000)
    app.js(STILL)
    gaps = app.js("FLOW.gaps.length")
    check(gaps > 150, f"the essay should be long: {gaps} gaps")
    for start in ("Newcomen", "Early mechanised"):
        app.caret_to_paragraph(start)
        spent(app, "warm")
        seen = spent(app, "x")
        check(seen["nodes"] <= 12, f"a letter should leave every page gap in place: {seen}")
        check(seen["updates"] == 1 and seen["reads"] <= 40, f"a letter should measure only its own paragraph: {seen}")
        check(not seen["fits"] and not seen["whole"], f"a letter that moves no line should not fit the pages: {seen}")
    spent(app, ["Enter"])
    seen = spent(app, ["Enter"])
    check(not seen["whole"], f"a new line should not fit the whole essay again: {seen}")
    check(seen["reads"] < gaps * 3, f"a new line should measure what is near it: {seen} for {gaps} gaps")


PRINTED = """(() => {
  const plain = flowDocFrom(flowSplit(S.source).blocks);
  const state = FLOW.editor.state.constructor.create({ doc: plain, plugins: [] });
  const blocks = [];
  plain.descendants((node, pos) => { if (node.isTextblock) blocks.push([node, pos]); return !node.isTextblock; });
  const tr = flowPrintTr(state, blocks);
  const shown = flowPrintDoc(plain);
  const lines = (doc) => { const out = []; doc.forEach((node) => out.push(flowNodeLines(node).join('\\n'))); return out.join('\\n\\n'); };
  return { edits: tr ? tr.steps.length : 0, same: shown.eq(tr ? tr.doc : plain), lines: lines(shown) === lines(plain), open: shown.childCount === FLOW.editor.state.doc.childCount };
})()"""


def test_quotes_are_printed_the_same_while_reading(app):
    open_mixed(app)
    for choice in ("yes", "no"):
        app.js(f"setHeader('smart-quotes', '{choice}'); 0")
        time.sleep(0.4)
        app.js("FLOW.header = flowSplit(S.source).header; 0")
        seen = app.js(PRINTED)
        check(seen["same"] and seen["lines"], f"printed quotes should be the same when set while the text is read (smart-quotes: {choice}): {seen}")
        check(seen["edits"] > (20 if choice == "yes" else 0), f"the essay should have quotes or ranges to print: {seen}")
    app.js("setHeader('smart-quotes', 'yes'); flowLoad(); 0")
    wrong = app.js("__text()")
    check(not wrong, f"after reading the essay again: {wrong[:3]}")
    app.js("window.__steps = 0; const base = FLOW.editor.view.dispatch; FLOW.editor.view.dispatch = function (tr) { __steps += tr.steps.length; return base.apply(this, arguments); }; flowLoad(); 0")
    check(app.js("__steps") == 0, "opening should not change the text step by step")


def test_a_long_essay_without_pages_shows_its_text_at_once(app):
    app.fresh()
    lengthen(app.essay, 9000)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    time.sleep(1)
    shutil.rmtree(app.data / "drawn", ignore_errors=True)
    app.js("Object.keys(localStorage).filter((key) => key.includes('peek')).forEach((key) => localStorage.removeItem(key)); 0")
    app.browser.send("Network.enable")
    app.browser.send("Network.setBlockedURLs", {"urls": ["*/api/render*"]})
    try:
        app.js("""(() => {
          feelCard = () => ({ left: 300, top: 200, width: 160, height: 220 });
          const settled = feelSettled;
          feelSettled = (done) => { const began = performance.now(); settled(() => { window.__shown = [Math.round(performance.now() - began), S.pages.length]; done(); }); };
          const base = window.fetch;
          window.fetch = async (...args) => { if (String(args[0]).includes('/api/drawn')) await new Promise((done) => setTimeout(done, 3000)); return base(...args); };
          return 0;
        })()""")
        app.js(f"openPath({json.dumps(str(app.essay))}); 0")
        app.wait("Boolean(window.__shown)", 20, "the page to open")
        took, pages = app.js("__shown")
    finally:
        app.browser.send("Network.setBlockedURLs", {"urls": []})
    check(pages == 0 and took < 950, f"the text of a long essay should not wait for pages that are not coming: {took} ms, {pages} pages")


TALL = "title: Notes\ncover: no\ncontents: no\n---\n\n%% tab: One\n\nThe wall is tall and old.\n\nThe owner said so.\n\n%% tab: Two\n\nOther words.\n"
BEFORE_TALL = """(() => {
  let at = null;
  FLOW.editor.state.doc.descendants((node, pos) => { if (at === null && node.isText && node.text.includes('tall')) at = pos + node.text.indexOf('tall'); });
  FLOW.editor.commands.setTextSelection(at);
  FLOW.editor.commands.focus(null, { scrollIntoView: false });
  return at;
})()"""


def open_tall(app, name):
    file = app.folder / f"{name}.txt"
    if not file.exists():
        file.write_text(TALL, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(file))}); 0")
    app.wait(f"S.path && S.path.endsWith({json.dumps(file.name)}) && FLOW.editor.state.doc.textContent.includes('tall') && !FLOW.placing", 20, "the note to open")
    time.sleep(0.6)


def test_a_tab_opened_again_writes_like_the_saved_file(app):
    app.fresh()
    for number, text in enumerate(["X\n12'", 'X\n12"', "X\nthe '", 'X\nso "', "X\n1840-1850 5'"]):
        said = []
        for way in ("tab", "file"):
            open_tall(app, f"{way} {number}")
            check(app.js(BEFORE_TALL), "the word should be there")
            paste_exact(app, text)
            app.js(FRAMES)
            if way == "tab":
                app.js("tabsOpen(1); 0")
                time.sleep(0.3)
                app.js("tabsOpen(0); 0")
            else:
                app.wait("S.source === savedSource", 20, "the paste to be saved")
                app.js("goHome(); 0")
                app.wait("document.documentElement.classList.contains('home')", 20, "Home")
                time.sleep(0.6)
                open_tall(app, f"{way} {number}")
            time.sleep(0.4)
            shown = app.js("FLOW.editor.state.doc.textContent")
            app.js(BEFORE_TALL)
            app.browser.press_text(" ")
            app.js(FRAMES)
            said.append((shown, app.js("S.source.split('\\n').find((line) => line.includes('tall'))")))
        check(said[0] == said[1], f"after pasting {text!r} a tab opened again should write like the saved file: {said}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_kept_tab_follows_the_settings(app):
    app.fresh()
    open_tall(app, "settings")
    app.js(BEFORE_TALL)
    paste_exact(app, "X\nit's an extraordinary \"industrialisation\" ")
    app.js(FRAMES)
    seen = "(() => { const doc = FLOW.editor.state.doc; return [doc.textContent.replace(/[^'\"\\u2018\\u2019\\u201c\\u201d]/g, ''), document.querySelectorAll('.flow-doc .shy').length > 0]; })()"
    check(app.js(seen) == ["\u2019\u201c\u201d", False], f"the quotes should be printed: {app.js(seen)}")
    app.js("tabsOpen(1); 0")
    time.sleep(0.3)
    app.js("setHeader('smart-quotes', 'no'); setHeader('hyphenation', 'yes'); 0")
    app.settled(60)
    app.js("tabsOpen(0); 0")
    time.sleep(0.5)
    check(app.js(seen) == ["'\"\"", True], f"a tab opened again should follow settings changed meanwhile: {app.js(seen)}")


def test_a_long_random_edit_matches_the_complete_work(app):
    open_mixed(app)
    app.js(STILL)
    ramble(app, SEED, STEPS, 1)
    ramble(app, SEED + 1, STEPS // 2, 4)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_random_edits_are_saved_as_they_are_shown(app):
    open_mixed(app, tabs=True)
    ramble(app, SEED + 2, STEPS // 2, 0, tabs=True)
    app.settled(120)
    app.wait("S.source === savedSource", 20, "the last words to be saved")
    kept = app.essay.read_text(encoding="utf-8")
    check(kept.replace("\r\n", "\n") == app.js("S.source"), "the file should hold exactly what is shown")
    wrong = app.js("__text()")
    check(not wrong, f"after the pages followed: {wrong[:3]}")
    app.js("window.__was = __words(FLOW.editor.state.doc); goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    time.sleep(0.8)
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.settled(120)
    now, was = app.js("[__words(FLOW.editor.state.doc), __was]")
    at = next((spot for spot in range(min(len(now), len(was))) if now[spot] != was[spot]), min(len(now), len(was)))
    check(now == was, f"the essay should open again with the same words: {was[at - 20 : at + 30]!r} became {now[at - 20 : at + 30]!r}")


TESTS = [
    test_a_letter_and_a_new_line_touch_only_what_changed,
    test_quotes_are_printed_the_same_while_reading,
    test_a_long_essay_without_pages_shows_its_text_at_once,
    test_a_tab_opened_again_writes_like_the_saved_file,
    test_a_kept_tab_follows_the_settings,
    test_a_long_random_edit_matches_the_complete_work,
    test_random_edits_are_saved_as_they_are_shown,
]


def main():
    app = App()
    only = sys.argv[1:]
    failed = 0
    try:
        for test in TESTS:
            if only and not any(name in test.__name__ for name in only):
                continue
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}: {error}", flush=True)
    finally:
        app.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
