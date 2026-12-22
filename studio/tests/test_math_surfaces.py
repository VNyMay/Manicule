import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from e2e import App, check

QUESTION = r"To what extent does the exponent $k \in \{1, 2, 3, 4\}$ affect the rate at which finite-order period-doubling estimates converge to the classical Feigenbaum constant $\delta \approx 4.6692016$ for the family of maps $x_{n+1} = r x_n\left(1 - x_n^{k}\right)$?"
ESSAY = f"""title: Convergence to $\\delta \\approx 4.669$ for $x_{{n+1}} = r x_n(1 - x_n^k)$
subject: Mathematics
question: {QUESTION}
---
# Estimating $\\delta$ when $k = 2$

The ratio of successive bifurcation gaps tends to $\\delta \\approx 4.669$ as $n \\to \\infty$.

# Why $\\alpha$ and $\\delta$ are universal

Every unimodal map with a quadratic maximum shares the same $\\delta$.

:::sources
@feig
title: The universal metric properties of $\\alpha$ and $\\delta$
author: Feigenbaum, Mitchell
year: 1979
:::
"""
TEX = re.compile(r"\\(?:in|delta|approx|left|right|alpha|to|infty)\b|[_^]\{")
SHOWN = "(el) => el ? (el.innerText || el.textContent || '') : ''"


def visible_tex(text):
    return TEX.findall(text or "")


def svg_text(svg):
    return " ".join(re.findall(r"<text[^>]*>([^<]*)</text>", svg or ""))


def open_math(app, name, board=None):
    app.fresh()
    essay = app.folder / name
    essay.write_text(ESSAY, encoding="utf-8")
    if board is not None:
        essay.with_name(f"{essay.stem}.board.json").write_text(json.dumps(board), encoding="utf-8")
    app.js(f"openPath({json.dumps(str(essay))})")
    app.wait(f"(S.path || '').endsWith({json.dumps(name)}) && typeof FLOW !== 'undefined' && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('bifurcation')", 20, "the maths essay")
    app.settled(60)
    return essay


def think_open(app):
    app.js("thinkSetMode('think')")
    app.wait("thinkOn() && THINK.board && document.querySelectorAll('#think .tk-card').length > 0", 15, "the maths board")
    time.sleep(0.5)


def test_math_reads_as_maths_everywhere_outside_the_editor(app):
    essay = open_math(app, "Feigenbaum Essay.txt")
    try:
        think_open(app)
        thesis = app.js("THINK.board.nodes.find((n) => n.kind === 'thesis').text")
        check("$\\delta \\approx 4.6692016$" in thesis, f"the thesis keeps its maths source: {thesis}")
        shown = {
            "thesis card": app.js(f"({SHOWN})(document.querySelector('#think .tk-card.tk-thesis .tk-text'))"),
            "claim cards": app.js(f"[...document.querySelectorAll('#think .tk-card.tk-claim .tk-text')].map({SHOWN}).join(' | ')"),
            "inbox": app.js(f"({SHOWN})(document.querySelector('#think .tk-inbox'))"),
            "toolbar title": app.js(f"({SHOWN})(document.querySelector('#bar .title-view'))"),
        }
        check(app.js("!!document.querySelector('#think .tk-card.tk-thesis .tk-text .katex')"), "the thesis maths is typeset with KaTeX")
        check(app.js("!!document.querySelector('#bar .title-view .katex')"), "the toolbar title typesets its maths")
        app.js("(() => { const id = THINK.board.nodes.find((n) => n.kind === 'thesis').id; thinkEdit(id); })()")
        time.sleep(0.2)
        editing = app.js("document.querySelector('#think .tk-card.tk-thesis .tk-text').textContent")
        check("$\\delta \\approx 4.6692016$" in editing, f"editing a card shows its source: {editing[:80]}")
        app.js("thinkEndEdit()")
        time.sleep(0.2)
        svg = app.js("(async () => thinkPage(await thinkScene(THINK.board, { print: true }), { size: 'a4', bg: 'white' }).svg)()")
        shown["map export"] = svg_text(svg)
        check("KaTeX_" in svg and "data:font" in svg, "exports embed the maths fonts so formulas stay vector")
        app.js("thinkFlush({ type: 'test' })")
        time.sleep(0.4)
        app.js("(() => { thinkPush(); const c = thinkClaims()[0]; c.text = c.text + ' with $r \\\\to 3.57$'; thinkChanged(); })()")
        time.sleep(0.6)
        app.js("thinkFlush({ type: 'test' })")
        time.sleep(0.5)
        app.js("thinkHistoryOpen()")
        app.wait("!!document.querySelector('#history.tk-past .tk-past-art svg')", 15, "the map history")
        time.sleep(0.4)
        shown["history compare"] = svg_text(app.js("document.querySelector('.tk-past-art svg').outerHTML"))
        app.js("thinkHistoryClose(); thinkSetMode('write')")
        time.sleep(0.4)
        app.js("localStorage.setItem('studio.outline', '1'); flowOutline()")
        time.sleep(0.4)
        shown["outline"] = app.js(f"[...document.querySelectorAll('#outline .ol-text')].map({SHOWN}).join(' | ')")
        check(app.js("!!document.querySelector('#outline .ol-text .katex')"), "outline headings typeset their maths")
        app.js("localStorage.setItem('studio.outline', '0'); flowOutline()")
        chips = app.js(f"proofChips({{ milestones: [{{ t: 10, detail: 'Finished $\\\\delta$ section' }}], marks: [] }}, {{ start: 0, minutes: 1, known: true }}).map({SHOWN}).join(' ')")
        shown["proof"] = chips
        app.js("goHome()")
        app.wait("document.documentElement.classList.contains('home') && !!document.querySelector('#start')", 15, "Home")
        time.sleep(1.2)
        shown["home"] = app.js(f"({SHOWN})(document.querySelector('#start'))")
        check("δ" in shown["home"] or app.js("!!document.querySelector('#start .katex')"), "Home shows the title's maths")
        bad = {where: visible_tex(text) for where, text in shown.items() if visible_tex(text)}
        check(not bad, f"no TeX commands visible as text: {bad}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("typeof thinkHistoryClose === 'function' && thinkHistoryClose()")
        essay.unlink(missing_ok=True)


def test_boards_that_lost_their_dollars_get_their_maths_back(app):
    stripped = re.sub(r"\$", "", QUESTION).replace(r"\{", "{").replace(r"\}", "}")
    board = {"version": 1, "layout": 0, "nodes": [{"id": "thesis", "kind": "thesis", "text": stripped, "ref": "", "x": 0, "y": 0, "parent": None}], "inbox": []}
    essay = open_math(app, "Old Board Essay.txt", board)
    try:
        think_open(app)
        text = app.js("THINK.board.nodes.find((n) => n.kind === 'thesis').text")
        check(text == QUESTION.replace(r"\{", "{").replace(r"\}", "}") or "$\\delta" in text, f"a seeded thesis that lost its $ signs is restored: {text}")
        shown = app.js(f"({SHOWN})(document.querySelector('#think .tk-card.tk-thesis .tk-text'))")
        check(not visible_tex(shown), f"no TeX commands visible on the old card: {visible_tex(shown)}")
        app.js("(() => { const t = THINK.board.nodes.find((n) => n.kind === 'thesis'); t.text = 'Edited: k \\\\in {1, 2} and \\\\delta \\\\approx 4.67'; thinkRender(); })()")
        time.sleep(0.2)
        edited = app.js(f"({SHOWN})(document.querySelector('#think .tk-card.tk-thesis .tk-text'))")
        check(not visible_tex(edited) and "δ" in edited, f"bare TeX without $ still reads as maths: {edited}")
    finally:
        app.js("thinkSetMode('write')")
        essay.unlink(missing_ok=True)


def test_plain_text_outside_the_app_never_shows_tex(app):
    import process
    from lib.inline import plain

    check(plain(QUESTION, math="keep").count("$") == 6, "server display text keeps maths for the app to typeset")
    flat = plain(QUESTION, math="text")
    check(not visible_tex(flat) and "δ ≈ 4.6692016" in flat and "xₙ₊₁" in flat, f"file names and window titles get readable symbols: {flat}")
    made = process.plain(QUESTION.replace(r"\{", "{").replace(r"\}", "}"))
    check("$\\delta \\approx 4.6692016$" in made, f"the process document keeps maths for the engine to typeset: {made}")
    bare = process.plain("k \\in {1, 2} and \\delta \\approx 4.67")
    check(not visible_tex(bare), f"bare TeX in the process document becomes symbols: {bare}")


TESTS = [
    test_plain_text_outside_the_app_never_shows_tex,
    test_math_reads_as_maths_everywhere_outside_the_editor,
    test_boards_that_lost_their_dollars_get_their_maths_back,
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
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
