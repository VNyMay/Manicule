import json
import random
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check
from hands import click, window

sys.path.insert(0, str(ROOT / "engine"))

CTRL = 2
SHIFT = 8
NAMED = {"ArrowLeft": 37, "ArrowUp": 38, "ArrowRight": 39, "ArrowDown": 40, "Home": 36, "End": 35, "PageUp": 33, "PageDown": 34, "Enter": 13, "Backspace": 8, "Delete": 46, "Tab": 9, "Escape": 27}
SIGNS = {" ": (32, "Space"), "/": (191, "Slash"), ".": (190, "Period"), ",": (188, "Comma"), "'": (222, "Quote"), "-": (189, "Minus"), "\\": (220, "Backslash"), "*": (56, "Digit8"), "<": (188, "Comma"), ">": (190, "Period"), "#": (51, "Digit3")}
HEAD = "title: Hunt\nfont: Cambria\n---\n"
RIVER = "The river carried coal and timber past the old mill for more than a century before the railway came. "

BODY = f"""{HEAD}# One

First para here.

- alpha
- beta
   - nested one
   - nested two
- gamma

Middle para.

> Quote text here.

1. first
2. second

## Two

$$E = mc^2$$

Below equation.

| A | B |
| --- | --- |
| 1 | 2 |

Between tables.

:::pagebreak
:::

After break with [link](https://example.com) and note^[A foot note.] and $x^2$ end.

:::note Kept title
Inside box.
:::

Last para.
"""

SHAPE = """(() => {
  const out = [];
  const walk = (node, path) => node.forEach((child) => {
    const name = { bulletList: 'ul', orderedList: 'ol', listItem: 'li', blockquote: 'quote', paragraph: 'p', heading: 'h', callout: 'box' }[child.type.name] || child.type.name;
    if (child.type.name === 'figureBlock') out.push(`${path}[${child.attrs.kind}]`);
    else if (child.isTextblock) {
      let text = '';
      child.forEach((part) => { text += part.isText ? part.text : part.type.name === 'hardBreak' ? '|' : `<${part.attrs.kind}>`; });
      out.push(`${path}${name}: ${text}`);
    } else walk(child, `${path}${name} `);
  });
  walk(FLOW.editor.state.doc, '');
  return out;
})()"""

SAVED = SHAPE.replace("FLOW.editor.state.doc", "flowDocFrom(flowSplit(flowSerialize().source).blocks)")

LETTERS = "FLOW.editor.state.doc.textContent.replace(/\\s/g, '')"


def write_in(app, source, name="Hunt.txt"):
    if not app.js("typeof FLOW !== 'undefined' && !!FLOW.editor"):
        app.fresh()
    folder = app.essays / "Hunt"
    folder.mkdir(exist_ok=True)
    path = folder / name
    app.js("(async () => { if (typeof goHome === 'function') await goHome(); })()")
    time.sleep(0.5)
    path.write_text(source, encoding="utf-8")
    app.js(f"localStorage.removeItem('studio.where'); openPath({json.dumps(str(path))}); 0")
    app.wait(f"S.name === {json.dumps(name)} && !!FLOW.editor && FLOW.on && FLOW.loadedPath === S.path", 20, "the hunt document")
    time.sleep(0.6)
    app.settled(60)


def press(app, name, mods=0, times=1):
    for _ in range(times):
        if len(name) == 1:
            code, vk = (SIGNS[name][1], SIGNS[name][0]) if name in SIGNS else (f"Key{name.upper()}" if name.isalpha() else f"Digit{name}", ord(name.upper()))
        else:
            code, vk = name, NAMED[name]
        held = mods | (SHIFT if name in "*<>#" or (len(name) == 1 and name.isupper()) else 0)
        base = {"key": name, "code": code, "modifiers": held, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk}
        down = dict(base, type="keyDown")
        if not mods & CTRL and (len(name) == 1 or name == "Enter"):
            down["text"] = "\r" if name == "Enter" else name
        app.browser.send("Input.dispatchKeyEvent", down)
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        time.sleep(0.02)


def typed(app, text):
    for char in text:
        press(app, char)


def put(app, text, end=True):
    found = app.js(
        f"""(() => {{ const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => {{ if (at !== null) return false; if (n.isTextblock) {{
          const i = n.textBetween(0, n.content.size, '', '\\ufffc').indexOf({json.dumps(text)}); if (i >= 0) at = p + 1 + i + {len(text) if end else 0}; }} return true; }});
          if (at === null) return null; ed.commands.setTextSelection(at); ed.view.focus();
          const box = document.querySelector('#scroll').getBoundingClientRect(); document.querySelector('#scroll').scrollBy({{ top: ed.view.coordsAtPos(at).top - box.top - box.height * 0.4, behavior: 'instant' }}); return at; }})()"""
    )
    check(found is not None, f"the text {text!r} should be on the page")
    time.sleep(0.25)
    return found


def choose(app, text):
    at = put(app, text)
    app.js(f"FLOW.editor.commands.setTextSelection({{ from: {at - len(text)}, to: {at} }}); 0")


def paste(app, text=None, html=None):
    app.js(
        f"""(() => {{ const data = new DataTransfer(); if ({json.dumps(html)} !== null) data.setData('text/html', {json.dumps(html)}); if ({json.dumps(text)} !== null) data.setData('text/plain', {json.dumps(text)});
          FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: data, bubbles: true, cancelable: true }})); return 0; }})()"""
    )
    time.sleep(0.15)


def copied(app):
    return app.js(
        "(() => { const data = new DataTransfer(); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('copy', { clipboardData: data, bubbles: true, cancelable: true })); return { text: data.getData('text/plain'), html: data.getData('text/html') }; })()"
    )


def shape(app):
    return app.js(SHAPE)


def saved_shape(app):
    return app.js(SAVED)


def spot(app):
    return app.js(
        "(() => { const s = FLOW.editor.state.selection; const f = s.$from; return [s instanceof TT.NodeSelection ? 'node' : 'text', f.parent.isTextblock ? f.parent.textBetween(0, f.parentOffset, '', '#').slice(-14) : '', f.parent.isTextblock ? f.parent.textBetween(f.parentOffset, f.parent.content.size, '', '#').slice(0, 14) : '', s.from, s.to]; })()"
    )


def undo_all(app, wanted, most=4):
    for count in range(most + 1):
        if shape(app) == wanted:
            return count
        press(app, "z", CTRL)
        time.sleep(0.05)
    raise AssertionError(f"undo never came back to the start: {[line for line in shape(app) if line not in wanted]}")


def test_joining_around_lists_quotes_and_boxes_keeps_every_word(app):
    write_in(app, BODY)
    base = shape(app)
    letters = app.js(LETTERS)
    cases = [
        ("Two", False, "Backspace", "ol li p: secondTwo"),
        ("Middle para", False, "Backspace", "ul li p: gammaMiddle para."),
        ("First para here.", True, "Delete", "p: First para here.alpha"),
        ("alpha", True, "Delete", "ul li p: alphabeta"),
        ("beta", True, "Delete", "ul li p: betanested one"),
        ("nested two", True, "Delete", "ul li ul li p: nested twogamma"),
        ("gamma", True, "Delete", "ul li p: gammaMiddle para."),
        ("second", True, "Delete", "ol li p: secondTwo"),
        ("Middle para.", True, "Delete", "p: Middle para.Quote text here."),
        ("Quote text here.", True, "Delete", "quote p: Quote text here.first"),
        ("Inside box.", True, "Delete", "box p: Inside box.Last para."),
        ("Last para", False, "Backspace", "box p: Inside box.Last para."),
    ]
    for text, end, name, line in cases:
        put(app, text, end)
        press(app, name)
        now = shape(app)
        check(line in now, f"{name} at {text!r} should join the two lines into {line!r}: {[item for item in now if item not in base]}")
        check(app.js(LETTERS) == letters, f"{name} at {text!r} must keep every letter")
        check(saved_shape(app) == now, f"{name} at {text!r} should save what is shown")
        check(undo_all(app, base) == 1, f"one undo should take back {name} at {text!r}")
    for text, end, name in ((" end.", True, "Delete"), ("Inside box", False, "Backspace")):
        put(app, text, end)
        press(app, name)
        check(shape(app) == base, f"{name} at the edge of a box must keep the box and its title")
    put(app, "Two", False)
    press(app, "Backspace")
    typed(app, "z")
    check("ol li p: secondzTwo" in shape(app), f"typing after the join must not take the list line away: {shape(app)}")
    check("Kept title" in app.js("flowSerialize().source"), "the box title should still be saved")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_typing_on_a_chosen_block_writes_beside_it(app):
    write_in(app, BODY)
    base = shape(app)
    for kind, before in (("pipetable", "Below equation."), ("math", "Two"), ("pagebreak", "Between tables.")):
        put(app, before)
        press(app, "ArrowRight")
        check(spot(app)[0] == "node", f"the arrow should land on the {kind}")
        typed(app, "xy")
        now = shape(app)
        check(f"[{kind}]" in now and now[now.index(f"[{kind}]") + 1] == "p: xy", f"typing on a chosen {kind} should start a line below it: {now}")
        undo_all(app, base)
    put(app, "Below equation.")
    press(app, "Delete")
    paste(app, "pasted words")
    now = shape(app)
    check("[pipetable]" in now and now[now.index("[pipetable]") + 1] == "p: pasted words", f"pasting on a chosen table should keep the table: {now}")
    undo_all(app, base)
    put(app, "Below equation.")
    press(app, "Delete")
    app.browser.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": "Process", "code": "KeyA", "windowsVirtualKeyCode": 229, "nativeVirtualKeyCode": 229})
    app.browser.send("Input.imeSetComposition", {"text": "あ", "selectionStart": 1, "selectionEnd": 1})
    app.browser.send("Input.insertText", {"text": "あい"})
    time.sleep(0.3)
    now = shape(app)
    check("[pipetable]" in now and "p: あい" in now, f"composing on a chosen table should keep the table: {now}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_arrows_pass_a_footnote_mark(app):
    write_in(app, BODY + "\nكلمة عربية^[حاشية] ثم كلمة.\n")
    at = put(app, "and note")
    press(app, "ArrowRight")
    check(spot(app)[0] == "text" and spot(app)[3] == at + 1, f"the right arrow should pass the mark in one press: {spot(app)}")
    press(app, "ArrowLeft")
    check(spot(app)[0] == "text" and spot(app)[3] == at, f"the left arrow should come back in one press: {spot(app)}")
    press(app, "ArrowRight", CTRL)
    typed(app, "q")
    check("and note<note>q and <math>" in "".join(shape(app)), f"typing after the mark must keep it: {shape(app)}")
    press(app, "z", CTRL)
    at = put(app, "كلمة عربية")
    press(app, "ArrowLeft")
    check(spot(app)[0] == "text" and spot(app)[3] == at + 1, f"in Arabic the left arrow goes forward past the mark: {spot(app)}")
    put(app, "and note")
    click(app, "document.querySelector('.fchip.note')")
    time.sleep(0.4)
    press(app, "Escape")
    time.sleep(0.4)
    check(spot(app)[0] == "node", "a clicked mark stays chosen after Escape")
    press(app, "Enter")
    time.sleep(0.4)
    check(app.js("!!FLOW.pop"), "Enter on a chosen mark should open it")
    press(app, "Escape")
    time.sleep(0.4)
    typed(app, "w")
    check("and note<note>w and <math>" in "".join(shape(app)), f"typing on a chosen mark must keep it: {shape(app)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def long_text(count=24):
    parts = []
    for i in range(count):
        if i % 4 == 0:
            parts.append(f"## Part {i}")
        parts.append(f"Paragraph {i} starts. " + RIVER * 7)
        if i % 5 == 0:
            parts.append(f"| A | B |\n| --- | --- |\n| {i} | 2 |")
    return HEAD + "\n\n".join(parts) + "\n\nThe very last words.\n"


def test_page_keys_carry_the_caret(app):
    write_in(app, long_text())
    window(app, 1280, 720)
    try:
        app.js("FLOW.editor.commands.setTextSelection(4); FLOW.editor.view.focus(); 0")
        heads = [spot(app)[3]]
        end = app.js("FLOW.editor.state.doc.content.size") - 1
        for _ in range(80):
            press(app, "PageDown")
            heads.append(spot(app)[3])
            if heads[-1] == end:
                break
        check(heads[-1] == end, f"Page Down should reach the last line: {heads}")
        check(all(b > a for a, b in zip(heads[1:-2], heads[2:-1])), f"every Page Down should move the caret on: {heads}")
        steps = [b - a for a, b in zip(heads, heads[1:])]
        check(max(steps) < 6000, f"no Page Down should jump over whole pages: {steps}")
        shown = app.js("(() => { const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.head); const b = document.querySelector('#scroll').getBoundingClientRect(); return c.top >= b.top && c.bottom <= b.bottom; })()")
        check(shown, "the caret should be in view after Page Down")
        for _ in range(80):
            press(app, "PageUp")
            if spot(app)[3] == 1:
                break
        check(spot(app)[3] == 1, f"Page Up should come back to the first line: {spot(app)}")
        press(app, "PageDown", SHIFT, 2)
        check(spot(app)[3] == 1 and spot(app)[4] > 500, f"Shift+Page Down should choose text: {spot(app)}")
        put(app, "Paragraph 3 starts. The river")
        press(app, "ArrowUp", CTRL)
        check(spot(app)[2].startswith("Paragraph 3"), f"Ctrl+Up goes to the start of the paragraph: {spot(app)}")
        press(app, "ArrowUp", CTRL)
        check(spot(app)[1] == "" and spot(app)[2].startswith("Paragraph 2"), f"then to the start of the one before: {spot(app)}")
        press(app, "ArrowDown", CTRL)
        check(spot(app)[1] == "" and spot(app)[2].startswith("Paragraph 3"), f"Ctrl+Down goes to the next start: {spot(app)}")
    finally:
        window(app, 1280, 760)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def mouse(app, kind, x, y, mods=0, count=1):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 0 if kind == "mouseReleased" else 1, "clickCount": count, "modifiers": mods})


def test_the_margin_chooses_text_like_the_page(app):
    write_in(app, long_text(8))
    put(app, "Paragraph 3 starts")
    x, y, right = app.js("(() => { const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.head); return [c.left, (c.top + c.bottom) / 2, FLOW.editor.view.dom.getBoundingClientRect().right + 30]; })()")
    start = spot(app)[3]
    mouse(app, "mousePressed", right, y + 40, SHIFT)
    mouse(app, "mouseReleased", right, y + 40, SHIFT)
    time.sleep(0.2)
    now = spot(app)
    check(now[3] == start and now[4] > start + 20, f"Shift+click in the margin should reach to that line: {start} {now}")
    time.sleep(0.6)
    mouse(app, "mousePressed", right, y)
    for step in range(1, 7):
        mouse(app, "mouseMoved", right - step * 60, y + step * 12)
        time.sleep(0.04)
    mouse(app, "mouseReleased", right - 360, y + 72)
    time.sleep(0.2)
    now = spot(app)
    check(now[4] - now[3] > 60, f"dragging from the margin should choose text: {now}")
    time.sleep(0.6)
    for count in (1, 2):
        mouse(app, "mousePressed", right, y, 0, count)
        mouse(app, "mouseReleased", right, y, 0, count)
    time.sleep(0.2)
    now = spot(app)
    check(now[1] == "" and now[2].startswith("Paragraph 3") and now[4] - now[3] > 600, f"a double click in the margin should choose the paragraph: {now}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_stars_and_years_stay_as_typed(app):
    write_in(app, HEAD + "Start.\n")
    lines = ["2 * 3 * 4 and 5", "* p < .05, ** p < .01, *** p < .001", "2024. was a good year"]
    for line in lines:
        press(app, "End", CTRL)
        press(app, "Enter")
        if line.startswith("*"):
            typed(app, "Note ")
        typed(app, line)
    now = shape(app)
    check(now[1] == "p: 2 * 3 * 4 and 5", f"sums must keep their stars: {now}")
    check(now[2].count("*") == 6, f"stars of significance must stay: {now}")
    check(now[3] == "p: 2024. was a good year", f"a year at the start of a line is not a list: {now}")
    press(app, "Enter")
    typed(app, "so *this* and **that** end")
    marks = app.js("(() => { const out = []; FLOW.editor.state.doc.lastChild.forEach((n) => n.marks.forEach((m) => out.push(`${m.type.name}:${n.text}`))); return out; })()")
    check(marks == ["italic:this", "bold:that"], f"real star marks should still work: {marks}")
    press(app, "Enter")
    typed(app, "3. third")
    check(shape(app)[-1] == "ol li p: third" and app.js("FLOW.editor.state.doc.lastChild.attrs.start") == 3, f"a numbered line should still start a list: {shape(app)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_one_undo_takes_back_an_insert_from_plus(app):
    write_in(app, BODY)
    base = shape(app)

    def plus():
        put(app, "Below equation.")
        x, y = app.js("(() => { const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.head); return [c.left - 10, (c.top + c.bottom) / 2]; })()")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
        time.sleep(0.3)
        click(app, "document.querySelector('.flow-handle.on .fh-btn')")
        app.wait("!!FLOW.slash", 5, "the plus menu")

    plus()
    typed(app, "table")
    time.sleep(0.5)
    press(app, "Enter")
    time.sleep(0.8)
    press(app, "Escape")
    time.sleep(0.4)
    check(len(shape(app)) == len(base) + 1, f"the plus menu should add one block: {[line for line in shape(app) if line not in base]}")
    app.js("FLOW.editor.view.focus(); 0")
    press(app, "z", CTRL)
    time.sleep(0.2)
    check(shape(app) == base, f"one undo should take back the insert: {[line for line in shape(app) if line not in base]}")
    check(not app.js("!!FLOW.slash"), "undo must not open the menu again")
    press(app, "y", CTRL)
    time.sleep(0.2)
    check(len(shape(app)) == len(base) + 1, "redo should bring the block back in one press")
    press(app, "z", CTRL)
    plus()
    press(app, "Escape")
    time.sleep(0.4)
    press(app, "z", CTRL)
    check(shape(app) == base and not app.js("!!FLOW.slash"), f"after Escape one undo should take the empty line back: {shape(app)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_one_undo_takes_back_a_pick_from_a_typed_slash(app):
    write_in(app, HEAD + "The mill closed early.\n\nLast line.\n")
    base = shape(app)
    put(app, "The mill closed early.")
    typed(app, " Words before ")
    before = shape(app)
    typed(app, "/")
    time.sleep(0.7)
    typed(app, "page ")
    time.sleep(0.7)
    typed(app, "break")
    app.wait("FLOW.slash && FLOW.slash.term === 'page break'", 5, "the slash menu")
    press(app, "Enter")
    time.sleep(0.6)
    after = shape(app)
    check("[pagebreak]" in after and not any("/" in line for line in after), f"the pick should land without the slash words: {after}")
    press(app, "z", CTRL)
    time.sleep(0.2)
    check(shape(app) == before, f"one undo should give the line as it was before the slash: {shape(app)}")
    press(app, "y", CTRL)
    time.sleep(0.2)
    check(shape(app) == after, f"one redo should bring the block back: {shape(app)}")
    undo_all(app, base)

    put(app, "The mill closed early.")
    typed(app, " See /link")
    app.wait("FLOW.slash && FLOW.slash.term === 'link'", 5, "the slash menu for a link")
    press(app, "Enter")
    app.wait("!!document.querySelector('.finput .fpop-input')", 5, "the link box")
    press(app, "Escape")
    time.sleep(0.4)
    app.js("FLOW.editor.view.focus(); 0")
    seen = shape(app)
    check(not any("/" in line for line in seen), f"leaving the link box should leave no slash words: {seen}")
    press(app, "z", CTRL)
    time.sleep(0.2)
    check(shape(app) != seen and not any("/" in line for line in shape(app)), f"an undo should never do nothing or bring the slash words back: {shape(app)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_copied_text_reads_like_the_page(app):
    write_in(app, BODY)
    at = put(app, "First para here.", False)
    to = put(app, "Between tables.")
    app.js(f"FLOW.editor.commands.setTextSelection({{ from: {at}, to: {to} }}); 0")
    out = copied(app)
    wanted = "First para here.\n\n- alpha\n- beta\n   - nested one\n   - nested two\n- gamma\n\nMiddle para.\n\nQuote text here.\n\n1. first\n2. second\n\nTwo\n\nE = mc^2\n\nBelow equation.\n\nA\tB\n1\t2\n\nBetween tables."
    check(out["text"] == wanted, f"copied text should keep bullets, numbers and table cells: {out['text']!r}")
    check("<table" in out["html"] and "<td>2</td>" in out["html"], "a copied table should carry a real table for other apps")
    choose(app, "nested one")
    check(copied(app)["text"] == "nested one", f"words from one bullet copy as words: {copied(app)}")
    base = shape(app)
    put(app, "Below equation.")
    press(app, "Delete")
    table = copied(app)
    put(app, "Middle para.")
    press(app, "Enter")
    time.sleep(0.6)
    paste(app, table["text"], table["html"])
    now = shape(app)
    check(now.count("[pipetable]") == 2 and now[now.index("[pipetable]") - 1] == "p: Middle para.", f"the table should paste back as a table: {now}")
    check(spot(app)[0] == "text", f"after pasting a table the caret should wait on a line of text: {spot(app)}")
    typed(app, "next")
    now = shape(app)
    check(now[now.index("[pipetable]") + 1] == "p: next", f"typing goes on after the pasted table: {now}")
    undo_all(app, base, 6)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_line_breaks_are_saved_everywhere(app):
    from lib.parse import join_lines

    check(join_lines(["one\\\\", "two", "\\1. three"]) == "one\x02two 1. three", f"the page keeps a break and drops a guard: {join_lines(['one', 'two'])!r}")
    write_in(app, HEAD + "# Title here now\n\nFirst words.\n\n- alpha\n   - nested\n- gamma\n\n> Quote text.\n\n:::note\n- box item\n:::\n\n:::steps\n1. one step\n2. two step\n:::\n\nLast para.\n")
    for text, more in (("alpha", "1. num"), ("nested", "# hash"), ("gamma", "- dash"), ("Quote", "> mark"), ("box", "-")):
        put(app, text)
        press(app, "Enter", SHIFT)
        typed(app, more)
    put(app, "First", False)
    press(app, "Enter", SHIFT)
    now = shape(app)
    check("ul li p: alpha|1. num" in now and "quote p: Quote|> mark text." in now and "p: |First words." in now, f"Shift+Enter should break the line: {now}")
    check(saved_shape(app) == now, f"the saved text should keep every break: {[line for line in now if line not in saved_shape(app)]}")
    app.settled(40)
    check(app.js("(S.errors || []).length") == 0, f"the page should build: {app.js('JSON.stringify(S.errors)')}")
    put(app, "Title")
    press(app, "Enter", SHIFT)
    put(app, "one step")
    press(app, "Enter", SHIFT)
    typed(app, "more")
    now = shape(app)
    check("h: Title" in now and "h:  here now" in now and "box ol li p: more" in now, f"where a break cannot be kept, Shift+Enter works like Enter: {now}")
    write_in(app, HEAD + "Start\n\n:::note\nBox text.\n:::\n", "Odd.txt")
    put(app, "Box text.")
    press(app, "Enter")
    typed(app, "x")
    press(app, "Backspace")
    typed(app, " 1. ")
    check(any("1." in line for line in saved_shape(app)), f"a line with only a number must not be lost: {app.js('flowSerialize().source')!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_plain_paste_keeps_lines_and_words(app):
    write_in(app, HEAD + "Start.\n\n- item one\n- item two\n")
    runs = lambda text: app.js(f"(() => {{ const box = document.createElement('div'); box.innerHTML = flowPlainHtml({json.dumps(text)}); return [...box.children].map((el) => el.textContent); }})()")
    wrapped = "The river carried coal and timber past the old mill for more than a\ncentury before the railway came and the whole valley began to change\nin ways that nobody had planned"
    check(runs(wrapped) == [wrapped.replace("\n", " ")], f"a wrapped paragraph should join: {runs(wrapped)}")
    check(runs("Dear Sir\nThank you") == ["Dear Sir", "Thank you"], f"two short lines are two lines: {runs('Dear Sir' + chr(10) + 'Thank you')}")
    check(runs("السطر الأول\nالسطر الثاني") == ["السطر الأول", "السطر الثاني"], "two short Arabic lines are two lines")
    check(runs("Introduction\n" + wrapped)[0] == "Introduction", f"a short title should not run into the text: {runs('Introduction' + chr(10) + wrapped)}")
    broken = wrapped.replace("whole valley", "well-\nknown valley and the people who had always lived beside the river")
    check("well-known" in runs(broken)[0], f"a word cut at a line end should close up: {runs(broken)}")
    for text in ("2 * 3 * 4", "def __init__(self): pass", "* p < .05, ** p < .01"):
        put(app, "Start.")
        press(app, "Enter")
        paste(app, text)
        check(f"p: {text}" in shape(app), f"pasted signs must stay: {shape(app)}")
        undo_all(app, ["p: Start.", "ul li p: item one", "ul li p: item two"], 5)
    put(app, "item one")
    paste(app, " more\nsecond line\nthird line")
    now = shape(app)
    check(now[1:5] == ["ul li p: item one more", "ul li p: second line", "ul li p: third line", "ul li p: item two"], f"lines pasted into a list should be new bullets: {now}")
    check(saved_shape(app) == now, "and saved as bullets")
    undo_all(app, ["p: Start.", "ul li p: item one", "ul li p: item two"])
    put(app, "item ")
    paste(app, "first line\nand last ")
    now = shape(app)
    check(now[1:3] == ["ul li p: item first line and last one", "ul li p: item two"], f"the space at the end of pasted lines should stay: {now}")
    undo_all(app, ["p: Start.", "ul li p: item one", "ul li p: item two"], 3)
    put(app, "Start.")
    paste(app, "one two", "<b style='font-weight:normal' id='docs-internal-guid-1'><p>one</p><br><p>two</p><br><h2>A<br>B</h2></b>")
    now = shape(app)
    check(now[:3] == ["p: Start.one", "p: two", "h: A B"], f"blank gaps from other apps should not become empty lines: {now}")
    choose(app, "Start")
    paste(app, "https://example.com/page")
    check("[Start](https://example.com/page)" in app.js("flowSerialize().source"), f"a link pasted on chosen words should link them: {app.js('flowSerialize().source')}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_clearing_and_sizing_touch_only_the_look(app):
    write_in(app, HEAD + "# Big title\n\nPlain with **bold [link](https://example.com) words** end.\n")
    app.js("FLOW.editor.commands.selectAll(); FLOW.editor.view.focus(); 0")
    press(app, "\\", CTRL)
    source = app.js("flowSerialize().source")
    check("[link](https://example.com)" in source and "**" not in source, f"clear formatting should keep the link: {source}")
    press(app, "z", CTRL)
    put(app, "bold")
    press(app, "\\", CTRL)
    typed(app, "q")
    check("**bold**q" in app.js("flowSerialize().source").replace(" ", ""), f"clear formatting inside bold should type plain: {app.js('flowSerialize().source')}")
    press(app, "z", CTRL)
    app.js("FLOW.editor.commands.selectAll(); 0")
    press(app, ">", CTRL)
    sizes = app.js("(() => { const out = {}; FLOW.editor.state.doc.descendants((n, p, parent) => { if (n.isText) { const m = n.marks.find((k) => k.type.name === 'fmt'); (out[parent.type.name] = out[parent.type.name] || []).push(Number(((m && m.attrs.attrs) || '').replace(/[^\\d.]/g, ''))); } }); return out; })()")
    check(min(sizes["heading"]) > max(sizes["paragraph"]) > 0, f"a bigger size should step each part from its own size: {sizes}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_notes_and_references_keep_the_chosen_words(app):
    write_in(app, HEAD + "The mill closed early that year.\n\n:::references\n:::\n")
    base = shape(app)
    choose(app, "closed early")
    app.js("flowNewChip('note'); 0")
    time.sleep(0.5)
    app.browser.send("Input.insertText", {"text": "See the parish book."})
    time.sleep(0.2)
    press(app, "Enter", CTRL)
    time.sleep(0.4)
    if app.js("!!FLOW.pop"):
        press(app, "Enter")
        time.sleep(0.4)
    check(shape(app)[0] == "p: The mill closed early<note> that year.", f"a footnote on chosen words should follow them: {shape(app)}")
    check("^[See the parish book.]" in app.js("flowSerialize().source"), "and hold only what was typed")
    app.js("flowPopClose(); FLOW.editor.view.focus(); 0")
    undo_all(app, base)
    choose(app, "closed early ")
    end = app.js("flowPickedEnd()")
    check(end == app.js("FLOW.editor.state.selection.to") - 1, "a mark goes before the blank at the end of the choice")
    app.js("S.labels = { ...(S.labels || {}), 'fig:mill': 'Figure 1' }; flowRefPop(FLOW.bar); 0")
    time.sleep(0.4)
    press(app, "Enter")
    time.sleep(0.4)
    check(shape(app)[0] == "p: The mill closed early<ref> that year.", f"a cross reference on chosen words should follow them: {shape(app)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_other_scripts_type_cleanly(app):
    write_in(app, HEAD + "A mark^[note] here.\n\nنص عربي أول.\n")
    put(app, "A mark")
    press(app, "ArrowRight")
    app.browser.send("Input.imeSetComposition", {"text": "a", "selectionStart": 1, "selectionEnd": 1})
    app.browser.send("Input.imeSetComposition", {"text": "あ", "selectionStart": 1, "selectionEnd": 1})
    app.browser.send("Input.insertText", {"text": "あ"})
    time.sleep(0.3)
    check(shape(app)[0] == "p: A mark<note>あ here.", f"composing after a mark must not double a letter: {shape(app)}")
    press(app, "End", CTRL)
    press(app, "Enter")
    way = app.js("getComputedStyle(FLOW.editor.view.nodeDOM(FLOW.editor.state.selection.$from.before(1))).direction")
    check(way == "rtl", "a new line after an Arabic one should start from the right")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_escape_from_an_equation_goes_back_to_the_page(app):
    write_in(app, HEAD + "Start here.\n")
    base = shape(app)
    put(app, "Start here.")
    app.js("flowInsertTemplate(insertItems().find((item) => item.label === 'Equation')); 0")
    app.wait("document.querySelector('#panel') && !document.querySelector('#panel').hidden", 10, "the equation's settings")
    time.sleep(0.6)
    press(app, "Escape")
    time.sleep(0.5)
    check(app.js("document.activeElement === FLOW.editor.view.dom"), f"the keys should be back on the page: {app.js('document.activeElement.outerHTML.slice(0, 120)')}")
    undo_all(app, base, 3)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_letters_in_the_equation_box_stay_letters(app):
    write_in(app, HEAD + "Start here.\n")
    app.wait("typeof window.AsciiMath === 'function' && typeof loadMathlive === 'function'", 10, "the equation reader")
    kept = app.js("['v=gt', 'p=mu', 'PV=nRT', 'x^23', 'x^2+y^2', 'f=\\\\frac{1}{T}', '2x+1'].map(mathKeep)")
    check(kept == ["v=gt", "p=m u", "PV=nRT", "x^{2}3", "x^2+y^2", "f=\\frac{1}{T}", "2x+1"], f"the box should save what it shows: {kept}")
    put(app, "Start here.")
    app.js("flowNewChip('math'); 0")
    app.wait("!!(FLOW.pop && FLOW.pop.querySelector('math-field'))", 15, "the equation box")
    time.sleep(0.5)
    app.browser.type("p=mu")
    time.sleep(0.3)
    press(app, "Enter")
    app.wait("!FLOW.pop && !!document.querySelector('.flow-doc .fchip.math')", 8, "the equation on the page")
    shown = app.js("document.querySelector('.flow-doc .fchip.math .katex-html').textContent.replace(/\\s/g, '')")
    check(shown == "p=mu", f"p = mu should show the letters typed, not one Greek letter: {shown!r} from {app.js('S.source.slice(-60)')!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


PRICES = """title: Prices
font: Cambria
---

# Costs of $5 and $10

Tea cost $5 in 1990 and $10 in 2000.

Shops ask ($5) or [$6], from $7-$8, or $9/$10 each, and "$40" is too much for $x^2$ today.

It costs $5 and $y = 2$ holds, then $5$ and $z$ are maths, $w$5 is not, and the last price is $11
and then $12.

- a list $5 here and $6 there

> quoted $5 here and $6 there

| Item | Price $ | Cost $ |
| --- | --- | --- |
| Tea $5 or $6 | $5 | $6 |

A note^[It was $5 then and $6 now.] and **bold $5 and $6** here.
"""


def test_prices_print_as_written(app):
    import pymupdf

    write_in(app, PRICES)
    shown = " ".join(shape(app))
    folder = app.essays / "Hunt"
    done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "Hunt.txt"), str(folder / "prices.pdf")], capture_output=True, timeout=300)
    check((folder / "prices.pdf").exists(), f"the PDF was not made: {done.stderr[-300:]}")
    with pymupdf.open(folder / "prices.pdf") as doc:
        spans = [span for page in doc for block in page.get_text("dict")["blocks"] for line in block.get("lines", []) for span in line["spans"]]
    plain = " ".join(" ".join(span["text"] for span in spans if "KaTeX" not in span["font"]).replace("\u2013", "-").split())
    maths = "".join(span["text"] for span in spans if "KaTeX" in span["font"])
    maths = "".join(char for char in maths if char.isalnum() and char.isascii())
    for words in ("Costs of $5 and $10", "Tea cost $5 in 1990 and $10 in 2000.", "($5) or [$6], from $7-$8, or $9/$10 each, and \u201c$40\u201d is too much for", "It costs $5 and", "$w$5 is not, and the last price is $11 and then $12.", "a list $5 here and $6 there", "quoted $5 here and $6 there", "Tea $5 or $6", "It was $5 then and $6 now.", "bold $5 and $6"):
        check(words in plain, f"the PDF should say {words!r}: {plain[:1500]}")
        if "Tea $5 or" not in words and "It was" not in words:
            check(words.replace("\u201c", '"').replace("\u201d", '"') in shown.replace("\u2013", "-").replace("\u201c", '"').replace("\u201d", '"'), f"and Write should show {words!r}: {shown}")
    check(shown.count("<math>") == 4, f"Write should show four formulas: {shown}")
    check(sorted(maths) == sorted("x2y25z"), f"the PDF should have the same four formulas: {maths!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def printed_lines(pdf):
    import pymupdf

    lines = {}
    wide = []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            for block in page.get_text("rawdict")["blocks"]:
                for line in block.get("lines", []):
                    chars = [char for span in line["spans"] for char in span["chars"]]
                    lines.setdefault((page.number, round(chars[0]["origin"][1])), []).extend(chars)
        rows = [sorted(chars, key=lambda char: char["origin"][0]) for chars in lines.values()]
    for chars in rows:
        while chars and not chars[-1]["c"].strip():
            chars.pop()
        if chars:
            wide.append((chars[-1]["bbox"][2] - chars[0]["origin"][0]) * 96 / 72)
    full = sorted(value for value in wide if value > max(wide) - 3)
    return {"".join(char["c"] for char in chars if char["c"].isalnum()) for chars in rows}, full[len(full) // 2]


def test_the_text_is_as_wide_as_in_the_pdf(app):
    folder = app.essays / "Hunt"
    for margin in (25, 10):
        write_in(app, f"title: Wide\nfont: Cambria\nmargins: {margin}\n---\n\n# One\n\n{RIVER * 12}\n\n{RIVER * 9}\n", name="Wide.txt")
        subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "Wide.txt"), str(folder / "wide.pdf")], capture_output=True, timeout=300)
        wide = printed_lines(folder / "wide.pdf")[1]
        column = app.js("document.querySelector('.flow-doc p').getBoundingClientRect().width / flowSeenZoom()")
        check(abs(column - wide) < 0.15, f"with {margin} mm margins the text is {column:.2f} px wide, in the PDF {wide:.2f}")


CHIPS = """(() => {
  const z = flowSeenZoom();
  const round = (value) => Math.round(value * 10) / 10;
  const box = (node) => node.getBoundingClientRect();
  const spot = (word) => {
    const walker = document.createTreeWalker(document.querySelector('.flow-doc'), NodeFilter.SHOW_TEXT);
    let text;
    while ((text = walker.nextNode())) {
      const at = text.data.indexOf(word);
      if (at < 0) continue;
      const range = document.createRange();
      range.setStart(text, at);
      range.setEnd(text, at + word.length);
      return range.getBoundingClientRect();
    }
  };
  const column = box(document.querySelector('.flow-doc p'));
  return {
    wide: [...document.querySelectorAll('.flow-doc .fchip.math')].map((chip) => { const parts = [...chip.querySelectorAll('.mord, .mrel, .mbin')].filter((part) => part.textContent.trim()).map(box); return round((Math.max(...parts.map((r) => r.right)) - Math.min(...parts.map((r) => r.left))) / z); }),
    tall: [0, 1, 2].map((at) => round((spot('Below' + at).top - spot('Above' + at).top) / z)),
    marks: [...document.querySelectorAll('.fb[data-kind="math"]')].map((dom) => { const mark = dom.querySelector('.fb-math-mark'); return mark ? [mark.textContent, round((column.right - box(mark).right) / z), round((box(mark).top + box(mark).height / 2 - box(dom.querySelector('.katex-display')).top - box(dom.querySelector('.katex-display')).height / 2) / z)] : null; }),
  };
})()"""


def test_equations_look_like_the_print(app):
    import pymupdf

    inline = ("g = 9.81", "a + b = c", "n - 1", "x = 3")
    shown = ("$$ F = ma $$ {#force}", "$$ E = mc^2 $$", "$$\n\\frac{a+b}{c} = d\n$$ {#share}")
    text = f"Here qqq ${inline[0]}$ qqq in the open. {RIVER}\n\nThen qqq ${inline[1]}$ qqq holds. {RIVER}"
    body = f"{text}\n\n- one qqq ${inline[2]}$ qqq here\n- two qqq ${inline[3]}$ qqq there\n\n" + "\n\n".join(f"Above{at} words.\n\n{tex}\n\nBelow{at} words." for at, tex in enumerate(shown)) + "\n\nAs @eq:force and @eq:share show.\n"
    write_in(app, f"title: Signs\nfont: Cambria\n---\n\n# One\n\n{body}", name="Signs.txt")
    app.settled(60)
    app.wait("document.querySelectorAll('.fb-math-mark').length === 2", 10, "the numbers beside the equations")
    folder = app.essays / "Hunt"
    subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "Signs.txt"), str(folder / "signs.pdf")], capture_output=True, timeout=300)
    with pymupdf.open(folder / "signs.pdf") as doc:
        chars = [(page.number, char) for page in doc for block in page.get_text("rawdict")["blocks"] for line in block.get("lines", []) for span in line["spans"] for char in span["chars"]]
    whole = "".join(char["c"] for _, char in chars)
    edges = sorted((chars[at][0], round(chars[at][1]["origin"][1]), chars[at][1]["bbox"][0], chars[at + 2][1]["bbox"][2]) for at in range(len(whole)) if whole.startswith("qqq", at))
    check(len(edges) == 8, f"the print should hold every equation between its words: {len(edges)}")
    px = 96 / 72
    wide = []
    for left, right in zip(edges[::2], edges[1::2]):
        check(left[:2] == right[:2], f"each equation should stand on one line with its words: {left} {right}")
        inside = [char["bbox"] for page, char in chars if page == left[0] and abs(char["origin"][1] - left[1]) < 3 and left[3] <= char["bbox"][0] and char["bbox"][2] <= right[2] and char["c"].strip()]
        wide.append((max(box[2] for box in inside) - min(box[0] for box in inside)) * px)
    top = lambda word: chars[whole.index(word)][1]["origin"][1] * px
    tall = [top(f"Below{at}") - top(f"Above{at}") for at in range(3)]
    seen = app.js(CHIPS)
    check(all(abs(a - b) < 2 for a, b in zip(seen["wide"], wide)), f"equations in a sentence are {seen['wide']} px wide, in the PDF {[round(value, 1) for value in wide]}")
    check(all(abs(a - b) < 4 for a, b in zip(seen["tall"], tall)), f"equations on their own line take {seen['tall']} px, in the PDF {[round(value, 1) for value in tall]}")
    marks = seen["marks"]
    check([mark and mark[0] for mark in marks] == ["(1)", None, "(2)"], f"only named equations carry a number, as in the PDF: {marks}")
    check(all(abs(mark[1]) < 1.5 and abs(mark[2]) < 3 for mark in marks if mark), f"the number stands at the right edge, level with its equation: {marks}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_lines_break_where_the_print_breaks_them(app):
    from test_write_trust import LINE_ENDS

    words = "the of and in to was that for as with his on by at which from were had this their but not an be are or after many people new government political economic war revolution society however during between leaders movement population industrial workers policy because power state social reform crisis while against military national economy although historians argue significant consequences agriculture production".split()
    dice = random.Random(11)
    dated = lambda at: "1914-1918 " if at in (9, 14, 19) else ""
    story = "\n\n".join(" ".join(dated(at) + dice.choice(words) for at in range(dice.randrange(85, 130))).capitalize() + "." for _ in range(26))
    folder = app.essays / "Hunt"
    folder.mkdir(parents=True, exist_ok=True)
    screen = app.browser.screen
    try:
        for ratio, extra in ((1.5, "font-size: 12\n"), (1.25, "margins: 20\n")):
            app.browser.screen = str(ratio)
            app.launch()
            app.fresh()
            write_in(app, f"title: Lines\nfont: Cambria\n{extra}---\n\n# One\n\n{story}\n", name="Lines.txt")
            check(app.js("devicePixelRatio") == ratio, f"the screen should be at {ratio}: {app.js('devicePixelRatio')}")
            subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "Lines.txt"), str(folder / "lines.pdf")], capture_output=True, timeout=300)
            printed = printed_lines(folder / "lines.pdf")[0]
            shown = ["".join(char for char in line if char.isalnum()) for line in app.js(LINE_ENDS)]
            wrong = [line for line in shown if line not in printed]
            check(len(shown) > 120 and not wrong, f"at {ratio} and {extra.strip()}, {len(wrong)} of {len(shown)} lines break in another place than in the PDF: {wrong[:4]}")
            app.browser.screen = ""
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1138, "height": 760, "deviceScaleFactor": 2, "mobile": False})
            app.browser.send("Page.captureScreenshot", {"format": "png"})
            app.wait("FLOW.zoomer.style.zoom === '0.5'", 5, "the pages to notice another screen")
            check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.screen = screen
        app.launch()
        app.fresh()


def test_random_keys_save_what_is_shown(app):
    write_in(app, BODY)
    dice = random.Random(512)
    moves = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"]
    clean = lambda lines: [" ".join(line.replace("|", " | ").split()).rstrip("| ") for line in lines if line.split(": ", 1)[-1].strip("| ") or line.startswith("[")]
    for step in range(220):
        roll = dice.random()
        if roll < 0.12:
            at = dice.randrange(app.js("FLOW.editor.state.doc.content.size"))
            app.js(f"FLOW.editor.view.dispatch(FLOW.editor.state.tr.setSelection(TT.Selection.near(FLOW.editor.state.doc.resolve({at})))); FLOW.editor.view.focus(); 0")
            act = f"caret {at}"
        else:
            name, mods = dice.choice([("Backspace", 0), ("Delete", 0), ("Enter", 0), ("Enter", SHIFT), ("a", 0), ("b", 0), (" ", 0), (dice.choice(moves), 0), (dice.choice(moves), SHIFT), ("Tab", 0), ("z", CTRL)])
            press(app, name, mods)
            act = f"{name} {mods}"
        if app.js("!!(S.panel || FLOW.pop || FLOW.slash)"):
            press(app, "Escape")
            time.sleep(0.2)
            app.js("FLOW.editor.view.focus(); 0")
        now, kept = clean(shape(app)), clean(saved_shape(app))
        check(now == kept, f"step {step} ({act}): shown and saved differ: {[line for line in now if line not in kept][:3]} {[line for line in kept if line not in now][:3]}")
        check(app.errors() == "[]", f"step {step} ({act}): page errors: {app.errors()}")
    last = shape(app)
    before = app.js("flowSerialize().source")
    press(app, "z", CTRL, 50)
    press(app, "y", CTRL, 60)
    check(shape(app) == last and app.js("flowSerialize().source") == before, "fifty steps back and forward should give the same text")


def reopened(app):
    before = shape(app)
    app.settled(40)
    app.js("flowLoad(); 0")
    time.sleep(0.3)
    return before, shape(app)


def test_lists_and_signs_reopen_as_they_were(app):
    write_in(app, HEAD + "Start.\n\n- alpha\n   - nested\n- gamma\n\nplain here\n\nLast.\n", "Reopen.txt")
    put(app, "alpha")
    press(app, "Enter", SHIFT)
    typed(app, " ")
    put(app, "gamma")
    typed(app, " C:\\Temp\\")
    put(app, "plain here")
    typed(app, " D:\\")
    before, after = reopened(app)
    check(any(line.endswith("C:\\Temp\\") for line in after) and "p: plain here D:\\" in after, f"a backslash at the end must stay: {after}")
    check([line.rstrip("| ") for line in before] == [line.rstrip("| ") for line in after], f"a list must reopen as it was: {before} {after}")
    for mark, name in (("b", "bold"), ("i", "italic")):
        put(app, "Last.")
        typed(app, " a*b ")
        choose(app, "a*b")
        press(app, mark, CTRL)
        time.sleep(0.1)
        before, after = reopened(app)
        check([line.rstrip() for line in before] == [line.rstrip() for line in after], f"{name} words with a star must reopen as they were: {[line for line in after if line not in before]}")
        choose(app, "a*b")
        press(app, "Delete")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_paste_without_formatting_changes_nothing(app):
    write_in(app, HEAD + "Start.\n\nEnd.\n", "Exact.txt")
    wrapped = "The river carried coal and timber past the old mill for more than a\ncentury before the railway came and the whole valley began to change"
    for text in ("2 *3* 4 and **not bold** and `code`", wrapped, "- not a list\n- still not"):
        put(app, "Start.")
        press(app, "Enter")
        app.js("FLOW.editor.view.input.shiftKey = true; 0")
        paste(app, text)
        app.js("FLOW.editor.view.input.shiftKey = false; 0")
        now = shape(app)
        check(now[1:-1] == [f"p: {line}" for line in text.split("\n")], f"Ctrl+Shift+V should keep every sign and line: {now}")
        check(saved_shape(app) == now, f"and save them: {saved_shape(app)}")
        undo_all(app, ["p: Start.", "p: End."], 4)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_web_table_cannot_bring_hidden_lines(app):
    write_in(app, HEAD + "Start.\n\nEnd.\n", "Hidden.txt")
    put(app, "Start.")
    paste(app, "One\tTwo", '<table><tr><td>One</td><td>Two</td></tr><tr><td data-md="x&#10;# Not asked&#10;y | z">Seen</td><td>Four</td></tr></table>')
    app.settled(40)
    source = app.js("flowSerialize().source")
    check("Not asked" not in source and "Seen" in source, f"only what the page showed may come in: {source}")


TESTS = [
    test_joining_around_lists_quotes_and_boxes_keeps_every_word,
    test_typing_on_a_chosen_block_writes_beside_it,
    test_arrows_pass_a_footnote_mark,
    test_page_keys_carry_the_caret,
    test_the_margin_chooses_text_like_the_page,
    test_stars_and_years_stay_as_typed,
    test_one_undo_takes_back_an_insert_from_plus,
    test_one_undo_takes_back_a_pick_from_a_typed_slash,
    test_copied_text_reads_like_the_page,
    test_line_breaks_are_saved_everywhere,
    test_plain_paste_keeps_lines_and_words,
    test_clearing_and_sizing_touch_only_the_look,
    test_notes_and_references_keep_the_chosen_words,
    test_other_scripts_type_cleanly,
    test_escape_from_an_equation_goes_back_to_the_page,
    test_letters_in_the_equation_box_stay_letters,
    test_prices_print_as_written,
    test_random_keys_save_what_is_shown,
    test_the_text_is_as_wide_as_in_the_pdf,
    test_equations_look_like_the_print,
    test_lines_break_where_the_print_breaks_them,
    test_lists_and_signs_reopen_as_they_were,
    test_paste_without_formatting_changes_nothing,
    test_a_web_table_cannot_bring_hidden_lines,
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
