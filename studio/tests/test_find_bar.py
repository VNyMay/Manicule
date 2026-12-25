import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e import App, check  # noqa: E402
from hands import CTRL, click, key, write  # noqa: E402

FIRST = "A cat sat."
SECOND = "A cat saw a catapult and a Cat."
DOC = "title: {title}\n---\n\n%% tab: First\n\n# One\n\n{first}\n\n%% tab: Second\n\n# Two\n\n{second}\n"
BAR = "FLOW.find.box"
STATE = "FLOW_FIND_KEY.getState(FLOW.editor.state)"
AGREE = f"(() => {{ const f = FLOW.find; const s = {STATE}; const open = !f.box.hidden && !f.box.classList.contains('leaving'); return {{ bar: open ? [f.input.value, f.cs, f.word, f.rx] : [''], page: open ? [s.term, s.cs, s.word, s.rx] : [s.term], hits: s.matches.length }}; }})()"


def opened(app, title, first=FIRST, second=SECOND):
    path = app.essays / f"{title}.txt"
    path.write_text(DOC.format(title=title, first=first, second=second), encoding="utf-8")
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait(f"(S.path || '').endsWith({json.dumps(path.name)}) && FLOW.on && FLOW.editor.state.doc.textContent.includes('One') && !FLOW.placing", 20, f"{title} to open")
    app.settled(60)
    return path


def tab(app, index):
    app.js(f"tabsOpen({index}); 0")
    app.wait(f"TABS.index === {index}", 5, "the other tab")
    time.sleep(0.5)


def bar(app, term="", word="", on=()):
    if not app.js("Boolean(FLOW.find && !FLOW.find.box.hidden && !FLOW.find.box.classList.contains('leaving'))"):
        app.js("FLOW.editor.commands.setTextSelection(1); FLOW.editor.commands.focus(); 0")
        key(app, "h", CTRL)
        app.wait("FLOW.find && !FLOW.find.box.hidden && FLOW.find.box.classList.contains('with-swap')", 5, "Find and Replace")
        time.sleep(0.4)
    for name, button in (("cs", "FLOW.find.caseBtn"), ("word", f"{BAR}.querySelector('.ffind-word')"), ("rx", f"{BAR}.querySelector('.ffind-rx')")):
        if app.js(f"FLOW.find.{name}") != (name in on):
            click(app, button)
    for field, text in (("input", term), ("swap", word)):
        app.js(f"FLOW.find.{field}.focus(); FLOW.find.{field}.select(); 0")
        key(app, "Backspace")
        write(app, text, 0.02)
    time.sleep(0.3)


def replace_all(app):
    click(app, f"[...{BAR}.querySelectorAll('.swap .pill')].find((b) => b.textContent === 'All')")
    time.sleep(0.4)
    app.js("flowCommit(); 0")
    return app.js("FLOW.editor.state.doc.lastChild.textContent")


def agrees(app, when):
    seen = app.js(AGREE)
    check(seen["bar"] == seen["page"], f"{when}: the bar shows {seen['bar']}, the page searches for {seen['page']}")
    return seen


def test_replace_all_in_another_tab_changes_only_what_the_bar_asks_for(app):
    cases = [
        ("whole word", "cat", ("word",), "A dog saw a catapult and a Dog."),
        ("match case", "cat", ("cs",), "A dog saw a dogapult and a Cat."),
        ("pattern", "ca.\\b", ("rx",), "A dog saw a catapult and a dog."),
    ]
    app.fresh()
    for name, term, on, wanted in cases:
        opened(app, f"Tabs {name}")
        bar(app, term, "dog", on)
        tab(app, 1)
        got = replace_all(app)
        check(got == wanted, f"{name}: Replace all in the second tab made {got!r}, wanted {wanted!r}")
        key(app, "z", CTRL)
        time.sleep(0.3)
        agrees(app, f"{name}, after undo")


def test_the_page_never_searches_for_what_the_bar_does_not_show(app):
    app.fresh()
    opened(app, "Agree")
    bar(app, "cat", "dog", ("word",))
    check(agrees(app, "typing")["hits"] == 1, "whole word should find one cat in the first tab")
    tab(app, 1)
    check(agrees(app, "the second tab")["hits"] == 2, "whole word should find two cats in the second tab")
    app.js("FLOW.find.input.focus(); 0")
    key(app, "Escape")
    time.sleep(0.5)
    tab(app, 0)
    agrees(app, "back in the first tab with the bar closed")
    bar(app, "cat", "dog", ("word",))
    agrees(app, "opened again")
    tab(app, 1)
    bar(app, "", "dog", ("word",))
    tab(app, 0)
    agrees(app, "an empty bar in a tab left with a search")
    got = replace_all(app)
    check(got == FIRST, f"Replace all with nothing to find changed the words: {got!r}")
    bar(app, "cat", "dog", ("word",))
    app.js("flowShow(false); 0")
    time.sleep(0.6)
    app.js("flowShow(true); 0")
    time.sleep(0.6)
    agrees(app, "back from Print view")
    bar(app, "cat", "dog", ("word", "cs"))
    opened(app, "Another")
    agrees(app, "another document")
    bar(app, "cat", "dog", ("word", "cs"))
    agrees(app, "the bar in another document")


def test_the_hint_for_another_tab_follows_the_bar(app):
    app.fresh()
    opened(app, "Hint", "Nothing here.", "One catapult.")
    bar(app, "cat", "dog", ("word",))
    said = app.js("FLOW.find.count.textContent")
    check(said == "No results", f"no other tab has the whole word: {said!r}")
    bar(app, "c.tap", "dog", ("rx",))
    said = app.js("FLOW.find.count.textContent")
    check(said == "In Second", f"the pattern is in the second tab: {said!r}")
    click(app, "FLOW.find.count")
    time.sleep(0.6)
    seen = agrees(app, "opened from the hint")
    check(app.js("TABS.index") == 1 and seen["hits"] == 1, f"the hint should open the tab on its hit: {seen}")


TESTS = [
    test_replace_all_in_another_tab_changes_only_what_the_bar_asks_for,
    test_the_page_never_searches_for_what_the_bar_does_not_show,
    test_the_hint_for_another_tab_follows_the_bar,
]


def main():
    only = sys.argv[1:]
    app = App()
    failed = 0
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
