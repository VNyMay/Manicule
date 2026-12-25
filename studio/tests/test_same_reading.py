import json
import random
import re
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402
from same_reading import HEAD, PAGE, PICTURE, SETTINGS, TAIL, Reader, compiled, difference, edited, printed  # noqa: E402
from same_reading_cases import CASES, TOPS, TYPED  # noqa: E402

KNOWN = {
    "[^word]{underline} here.": "a note without its text prints nothing and keeps its mark in Write",
    "Words.[^missing]": "a note without its text prints nothing and keeps its mark in Write",
    'All in US$ and "more" words.': "quotes stay straight in Write after a lone $, as while typing maths",
}
OPTION = re.compile(r"^([A-Za-z][\w-]*)\s*:\s*(.*)$")
CHANGES = {
    "indented": lambda head: ["  " + line for line in head],
    "space before the colon": lambda head: [OPTION.sub(r"\1 : \2", line) for line in head],
    "capitals and lines under the word": lambda head: [OPTION.sub(lambda found: f"{found[1].upper().replace('-', '_')}:{found[2]}  ", line) for line in head],
    "empty lines and a comment": lambda head: ["%% mine", *[part for line in head for part in (line, "")]],
    "a value on two lines": lambda head: [part for line in head for part in (["caption: My own", "    long caption"] if line.startswith("caption:") else [line])],
}
BUILD = r"""
SameReading.build = function (blocks) {
  const { schema } = FLOW.editor;
  this.load('title: Reading\ncover: no\ncontents: no\n---\n\nStart here.\n', {});
  const inline = (runs) => runs.map(({ text, marks }) => schema.text(text, marks.map((name) => schema.marks[name].create())));
  const nodes = blocks.map(({ kind, runs }) => {
    if (kind === 'heading') return schema.nodes.heading.create({ level: 2 }, inline(runs));
    const para = schema.nodes.paragraph.create(null, inline(runs));
    if (kind === 'list') return schema.nodes.bulletList.create(null, [schema.nodes.listItem.create(null, [para])]);
    return kind === 'quote' ? schema.nodes.blockquote.create(null, [para]) : para;
  });
  const { state } = FLOW.editor;
  FLOW.editor.view.dispatch(state.tr.insert(state.doc.content.size, nodes));
  return { shown: this.shown(), source: S.source };
};
"""
SHARED = {}


def lab(app):
    if "path" not in SHARED:
        folder = Path(tempfile.mkdtemp(prefix="manicule-reading-"))
        (folder / "images").mkdir()
        for name in ("p.png", "my picture.png", "images/a.png"):
            (folder / name).write_bytes(PICTURE)
        SHARED["path"] = folder / "Reading.txt"
        SHARED["path"].write_text("x", encoding="utf-8")
    if not app.js("typeof SameReading === 'object'"):
        app.fresh()
        app.js(PAGE + BUILD)
    return SHARED["path"]


def ask(app, name, cases, size=60):
    return [one for at in range(0, len(cases), size) for one in app.js(f"SameReading.all('{name}', {json.dumps(cases[at : at + size])})")]


def cleaner(app):
    return lambda pieces: [html for at in range(0, len(pieces), 400) for html in app.js(f"SameReading.clean({json.dumps(pieces[at : at + 400])})")]


def read_all(app):
    path = lab(app)
    if "reads" not in SHARED:
        texts = [text for group in CASES.values() for text in group]
        sources = [HEAD + text + TAIL for text in texts]
        prints = printed(path, sources, cleaner(app))
        cases = [[source, one["cites"]] for source, one in zip(sources, prints)]
        SHARED["reads"] = list(zip(texts, sources, prints, ask(app, "read", cases)))
        SHARED["cases"] = cases
    return SHARED["reads"]


def tell(wrong):
    return f"{len(wrong)} texts: " + "; ".join(ascii(item)[:400] for item in wrong[:6])


def test_write_shows_the_words_that_print(app):
    wrong = []
    for text, _, one, read in read_all(app):
        gap = ("failed", read["failed"]) if read.get("failed") else difference(one["blocks"], edited(read["shown"]))
        if bool(gap) != (text in KNOWN):
            wrong.append((text, gap))
    check(len(read_all(app)) >= 250, "the list of small documents should be long")
    check(not wrong, f"Write and the print read these differently, {tell(wrong)}")


def test_an_edit_leaves_every_other_block_as_written(app):
    path = lab(app)
    wrong = []
    for text, source, one, read in read_all(app):
        back = read["typed"].replace("Start hereZ.", "Start here.")
        if read["typed"] == source or back != source:
            wrong.append(("typing", text, back[len(HEAD) : -len(TAIL)]))
        elif read["undone"] != source:
            wrong.append(("undo", text, read["undone"][len(HEAD) : -len(TAIL)]))
        elif compiled(path, back)[1] != one["html"]:
            wrong.append(("print", text))
    check(not wrong, f"one letter in another block changed these, {tell(wrong)}")


def test_a_rewritten_block_prints_the_same(app):
    reads = read_all(app)
    touches = ask(app, "touch", SHARED["cases"])
    thirds = printed(lab(app), [touch.get("text") or HEAD for touch in touches], cleaner(app))
    wrong = []
    for (text, _, one, _), touch, third in zip(reads, touches, thirds):
        gap = touch.get("failed") or difference(one["blocks"], third["blocks"], ("quote", "para", "text"))
        if gap:
            wrong.append((text, touch.get("text", "")[len(HEAD) :][:120], gap))
    check(not wrong, f"written again by the editor these print differently, {tell(wrong)}")
    early = ask(app, "touch", [[HEAD + "@smith2020 [12] says so." + TAIL, {}]])[0]["text"]
    check("@smith2020 [12] says so." in early, f"a page number typed after a source should stay before the first drawing too: {early!r}")


def test_the_settings_at_the_top_are_found_alike(app):
    path = lab(app)
    check(sorted(app.js("[...FLOW_SETTINGS]")) == sorted(SETTINGS), "the editor should know every setting of the engine")
    prints = printed(path, TOPS, cleaner(app))
    wrong = []
    for text, one, read in zip(TOPS, prints, ask(app, "whole", [[text, one["cites"]] for text, one in zip(TOPS, prints)])):
        gap = read.get("failed") or (None if read["tabs"] else difference(one["blocks"], edited(read["shown"])))
        if gap or read["same"].rstrip("\n") != text.rstrip("\n"):
            wrong.append((text, gap, read.get("same")))
    check(not wrong, f"these openings differ, {tell(wrong)}")


def test_typed_signs_print_as_typed(app):
    path = lab(app)
    dice = random.Random(7)
    plans = []
    for _ in range(400):
        runs = [{"text": "".join(dice.choice(TYPED) for _ in range(dice.randint(1, 4))), "marks": dice.sample(["bold", "italic", "underline", "code"], dice.choice((0, 0, 1, 1, 2)))} for _ in range(dice.randint(1, 4))]
        plans.append({"kind": dice.choice(["para", "para", "heading", "list", "quote"]), "runs": [{"text": "So ", "marks": []}, *runs]})
    made = ask(app, "build", [[[plan], 0] for plan in plans])
    prints = printed(path, [one.get("source") or HEAD for one in made], cleaner(app))
    straight = lambda shown: re.sub(r"\s+", "", str(shown)).translate({0x2018: "'", 0x2019: "'", 0x201C: "'", 0x201D: "'", 0x22: "'"})
    wrong = []
    for one, two in zip(made, prints):
        gap = ("failed", one["failed"], "") if one.get("failed") else difference(two["blocks"], edited(one["shown"]))
        if gap and straight(gap[1]) != straight(gap[2]):
            wrong.append((one.get("source", "")[len(HEAD) - 1 :], gap[1], gap[2]))
    check(not wrong, f"typed text prints differently, {tell(wrong)}")


def test_a_first_line_that_looks_like_a_setting_still_prints(app):
    path = lab(app)
    saved = app.js("""(() => {
      SameReading.load('Words.\\n\\nMore words.', {});
      FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText('Date: 5 May, ', 1));
      return S.source;
    })()""")
    kinds = [block["leaves"] for block in printed(path, [saved], cleaner(app))[0]["blocks"]]
    check(kinds[0] == [["p", [["Date: 5 May, Words.", []]]]], f"the first line should print: {saved!r} {kinds}")
    app.js(f"SameReading.load({json.dumps(saved)}, {{}})")
    check(app.js("FLOW.editor.state.doc.firstChild.textContent") == "Date: 5 May, Words.", "the first line should come back as typed")


def test_a_hidden_comment_is_never_lost_with_its_paragraph(app):
    lab(app)
    start = "First words.\n\nSecond words\n%% mine\n// and this\nand more.\n\nThird."
    turns = {
        "joined to the text above": "spot('Second', 0); press('Backspace');",
        "joined by Delete at the end of the text above": "ed.commands.setTextSelection(spot('First', 'First words.'.length)); press('Delete');",
        "joined by Delete to a heading": "spot('First', 0); ed.commands.toggleHeading({ level: 2 }); ed.commands.setTextSelection(spot('First', 'First words.'.length)); press('Delete');",
        "joined by Delete to a list": "spot('First', 0); ed.commands.toggleBulletList(); ed.commands.setTextSelection(spot('First', 'First words.'.length)); press('Delete');",
        "made a heading": "spot('Second', 0); ed.commands.toggleHeading({ level: 2 });",
        "made a heading with others": "ed.commands.setTextSelection({ from: spot('First', 0), to: spot('Third', 3) }); ed.commands.setNode('heading', { level: 2 });",
        "made a list": "spot('Second', 0); ed.commands.toggleBulletList();",
        "made a list and text again": "spot('Second', 0); ed.commands.toggleBulletList(); ed.commands.toggleBulletList();",
        "made a quote": "spot('Second', 0); ed.commands.toggleBlockquote();",
        "centred": "spot('Second', 0); ed.commands.updateAttributes('paragraph', { opts: ['align: center'] });",
        "cut from the text above": "ed.view.dispatch(ed.state.tr.delete(spot('First', 3), spot('Second', 3)));",
        "split in two": "spot('Second', 6); press('Enter');",
        "typed in": "spot('Second', 3); ed.view.dispatch(ed.state.tr.insertText('new'));",
    }
    wrong = []
    for name, turn in turns.items():
        made, back, again = app.js(f"""(() => {{
          SameReading.load({json.dumps(HEAD + start + TAIL)}, {{}});
          const ed = FLOW.editor;
          const before = S.source;
          const spot = (words, more) => {{
            let at = null;
            ed.state.doc.descendants((node, pos) => {{ if (at === null && node.isTextblock && node.textContent.startsWith(words)) at = pos + 1 + more; }});
            ed.commands.setTextSelection(at);
            return at;
          }};
          const press = (key) => ed.view.someProp('handleKeyDown', (run) => run(ed.view, new KeyboardEvent('keydown', {{ key }})));
          {turn}
          const made = S.source;
          for (let turn = 0; turn < 3 && S.source !== before; turn += 1) ed.commands.undo();
          const back = S.source === before;
          while (ed.commands.redo());
          return [made, back, S.source === made];
        }})()""")
        if made.count("%% mine\n// and this") != 1 or "more." not in made or not back or not again:
            wrong.append((name, made[len(HEAD) : -len(TAIL)], back, again))
    check(not wrong, f"the comment should stay once, and undo should bring all back, {tell(wrong)}")
    alone, many = app.js(f"""(() => {{
      const ed = FLOW.editor;
      return [1, 2].map((count) => {{
        SameReading.load({json.dumps(HEAD + start + TAIL)}, {{}});
        const {{ doc }} = ed.state;
        const from = doc.child(0).nodeSize + doc.child(1).nodeSize;
        ed.view.dispatch(ed.state.tr.delete(from, from + doc.child(2).nodeSize + (count > 1 ? doc.child(3).nodeSize : 0)));
        return S.source;
      }});
    }})()""")
    check("%% mine\n// and this" in alone and "Second words" not in alone, f"a comment nobody saw should stay when only its paragraph is deleted: {alone!r}")
    check("mine" not in many and "Third." not in many, f"deleting several paragraphs takes the comment between them too: {many!r}")


def test_letters_after_a_reference_stay_apart_from_it(app):
    lab(app)
    source = HEAD + "See @fig:pic[s]{} and @fig:pic[-b]{} here.\n\n![A caption](p.png){#pic}" + TAIL
    typed = app.js(f"""(() => {{
      SameReading.load({json.dumps(source)}, {{}});
      FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText('Z', SameReading.spot('See')));
      return S.source;
    }})()""")
    check(typed == source.replace("See", "SeeZ"), f"typing in the line must not glue the letters to the reference: {typed[len(HEAD) : -len(TAIL)]!r}")


def test_a_pasted_list_is_saved_in_the_order_it_shows(app):
    lab(app)
    cases = {
        "words after a nested list": "<p>Before</p><ul><li><p>A</p><ul><li><p>B</p></li></ul><p>C</p></li></ul><p>After</p>",
        "numbers and two nested lists": "<p>Before</p><ol><li><p>A</p><ul><li>B</li></ul><p>C</p><ul><li>D</li></ul><p>E</p></li><li>F</li></ol><p>After</p>",
        "deeper": "<p>Before</p><ul><li>A<ul><li><p>B</p><ol><li>C</li></ol><p>D</p></li></ul></li><li>E</li></ul><p>After</p>",
        "two paragraphs and no nested list": "<p>Before</p><ul><li><p>A</p><p>B</p></li><li>C</li></ul><p>After</p>",
    }
    wrong = []
    for name, markup in cases.items():
        shown, saved, again = app.js(f"""(() => {{
          SameReading.load({json.dumps(HEAD)}, {{}});
          const ed = FLOW.editor;
          ed.view.dispatch(ed.state.tr.insert(ed.state.doc.content.size, ed.schema.nodes.paragraph.create()));
          ed.commands.setTextSelection(ed.state.doc.content.size - 1);
          ed.view.pasteHTML({json.dumps(markup)});
          const leaves = () => {{
            const out = [];
            ed.state.doc.descendants((node) => {{ if (node.isTextblock && node.textContent) out.push(node.textContent); return true; }});
            return out.join('').slice('Start here.'.length);
          }};
          const shown = leaves();
          const saved = S.source;
          flowLoad();
          return [shown, saved, leaves()];
        }})()""")
        wanted = re.sub(r"<[^>]+>", "", markup)
        if shown != wanted or again != wanted or re.sub(r"[^A-Za-z]", "", saved[len(HEAD) :]) != wanted:
            wrong.append((name, shown, saved[len(HEAD) :], again))
    check(not wrong, f"the words should keep their order, {tell(wrong)}")
    lines = app.js("""(() => {
      const { nodes } = FLOW.editor.schema;
      const para = (text) => nodes.paragraph.create(null, FLOW.editor.schema.text(text));
      const list = (...items) => nodes.bulletList.create(null, items);
      return flowNodeLinesFresh(list(nodes.listItem.create(null, [para('A'), list(nodes.listItem.create(null, [para('B')])), para('C')])));
    })()""")
    check([line.strip() for line in lines] == ["- A", "- B", "- C"], f"however such a list came to be, it is written in order: {lines}")


def test_opening_never_repairs_literal_text(app):
    lab(app)
    nest, mended = "[[x]{bold}]{bold}", "[x]{bold}"
    literal = {
        "a fence": f"# Example\n\n```text\n{nest}\n```\n",
        "a long fence": f"````\n```\n{nest}\n```\n{nest}\n````\n",
        "a code block": f":::code python\ncaption: {nest}\n---\n{nest}\n:::\n",
        "a diagram": f":::flowchart\nA[{nest}] --> B\n:::\n",
        "a comment": f"Words.\n\n%% {nest}\n\n// {nest}\n",
        "settings": f"title: {nest}\n---\n\nWords.\n",
        "code in a line": f"See `{nest}` and ``a ` {nest}`` here.\n",
        "maths": f"$ {nest}$ and $a{nest}b$\n\n$$ {nest} $$\n",
        "a data table": f":::table\n---\na,b\n{nest},2\n:::\n",
    }
    prose = [
        "Words {} here.\n",
        "# Head {}\n\n- one {}\n  - two {}\n\n> said {}\n",
        ":::note\nWords {} here.\n:::\n\n:::text\nalign: center\n---\nWords {}\n:::\n",
        "| a | b |\n|---|---|\n| {} | 2 |\n",
        "title: One\n---\n\n%% tab: First\n\nWords {}\n\n%% tab: Second\n\nWords {} and `code`\n",
    ]
    fixed = lambda texts: app.js(f"{json.dumps(texts)}.map((text) => flowFixNested(text))")
    wrong = [(name, text, now) for (name, text), now in zip(literal.items(), fixed(list(literal.values()))) if now != text and name != "maths"]
    check(not wrong, f"opening must leave these as they are, {tell(wrong)}")
    check(f"$a{nest}b$" in fixed([literal["maths"]])[0] and f"$$ {nest} $$" in fixed([literal["maths"]])[0], "maths should stay as written")
    left = [(text, now) for text, now in zip(prose, fixed([text.replace("{}", nest) for text in prose])) if now != text.replace("{}", mended)]
    check(not left, f"styles an old version wrote twice should still be mended in the text, {tell(left)}")
    both = fixed([f"Words {nest}\n\n```\n{nest}\n```\n"])[0]
    check(both == f"Words {mended}\n\n```\n{nest}\n```\n", f"mending the text must not reach the code beside it: {both!r}")


def test_stray_zero_bytes_never_stop_a_file_from_opening(app):
    lab(app)
    shown = app.js(f"""(() => {{
      SameReading.load({json.dumps(HEAD + "In " + chr(0) + "5" + chr(0) + " and " + chr(0) + "12" + chr(0) + " places *here*.")}, {{}});
      return FLOW.editor.state.doc.lastChild.textContent;
    }})()""")
    check(shown == "In 5 and 12 places here.", f"the words around damaged bytes should show: {shown!r}")


def test_a_paragraph_only_gets_its_own_first_text_back(app):
    lab(app)
    one, two = 'See [paper](https://example.org "Private draft") now', "See [paper](https://example.org) now!"
    source = HEAD + one + "\n\n" + two + TAIL
    typed, cut, gone, back, joined, parted = app.js(f"""(() => {{
      const ed = FLOW.editor;
      const spots = () => {{
        const found = [];
        ed.state.doc.forEach((node, at) => node.textContent.startsWith('See') && found.push([at, at + node.nodeSize]));
        return found;
      }};
      const run = (make) => ed.view.dispatch(make(ed.state.tr));
      const load = () => SameReading.load({json.dumps(source)}, {{}});
      load();
      run((tr) => tr.insertText('X', spots()[0][0] + 5));
      const typed = S.source;
      run((tr) => tr.delete(spots()[1][1] - 2, spots()[1][1] - 1));
      const cut = S.source;
      load();
      run((tr) => tr.delete(...spots()[0]));
      run((tr) => tr.delete(spots()[0][1] - 2, spots()[0][1] - 1));
      const gone = S.source;
      while (ed.commands.undo());
      const back = S.source;
      run((tr) => tr.join(spots()[1][0]));
      const joined = S.source;
      ed.commands.undo();
      return [typed, cut, gone, back, joined, S.source];
    }})()""")
    check('now\n\n' + two[:-1] + "\n" in cut, f"the second paragraph must not get the text of the first: {cut!r}")
    check(typed == source.replace(one, one.replace("See ", "See X")) and cut == typed.replace(two, two[:-1]), f"the title of a link should stay with it: {typed!r}")
    check("Private" not in gone and two[:-1] in gone, f"nor after the first is deleted: {gone!r}")
    check(back == source and parted == source and joined != source, f"undo should bring every paragraph back as written: {back!r} {parted!r}")


def test_undo_never_gives_a_block_the_first_text_of_another(app):
    lab(app)
    first, second, guessed, whole = app.js(f"""(() => {{
      const ed = FLOW.editor;
      const at = (index) => {{
        let found = 0;
        for (let i = 0; i < index; i += 1) found += ed.state.doc.child(i).nodeSize;
        return found;
      }};
      const split = (index, letters) => {{
        ed.commands.setTextSelection(at(index) + 1 + letters);
        ed.commands.splitBlock();
        const parted = S.source;
        ed.commands.undo();
        return parted;
      }};
      SameReading.load('#### Alpha\\n\\n##### Alpha\\n', {{}});
      flowDelete(0);
      split(0, 2);
      const first = S.source;
      SameReading.load('#### Alpha\\n\\n##### Alpha\\n\\nLast\\n', {{}});
      flowDelete(at(1));
      split(0, 2);
      const second = S.source;
      SameReading.load('#### Alpha\\n\\nLast\\n', {{}});
      flowDelete(0);
      ed.view.dispatch(ed.state.tr.insert(ed.state.doc.content.size, ed.schema.nodes.heading.create({{ level: 3 }}, ed.schema.text('Alpha'))));
      ed.view.dispatch(ed.state.tr.setMeta(FLOW_CLOSE_HISTORY, true));
      split(1, 2);
      const guessed = S.source;
      const text = '#### Alpha\\n\\nTwo\\nlines _here_\\n\\n\\n* one\\n* two\\n\\n##### Alpha\\n';
      SameReading.load(text, {{}});
      split(1, 5);
      split(3, 2);
      split(0, 2);
      while (ed.commands.redo());
      while (ed.commands.undo());
      return [first, second, guessed, S.source === text];
    }})()""")
    check(first == "##### Alpha\n", f"the heading that stayed should come back as written: {first!r}")
    check(second == "#### Alpha\n\nLast\n", f"also when the other one was deleted: {second!r}")
    check(guessed == "Last\n\n### Alpha\n", f"a new heading must not get the text of a deleted one: {guessed!r}")
    check(whole, "undo should bring a whole document back as it was written")


def test_a_body_line_never_becomes_a_setting(app):
    path = lab(app)
    said = "Title: Why cities grow"
    cases = {
        "after a comment": ("%% mine\n\nWords.\n\nMore words.\n", "Words.", None),
        "with a comment in it": ("Words\n%% mine\nof one.\n\nMore words.\n", "Words of one.", None),
        "after two comments and empty lines": ("\n// mine\n\n%% and mine\n\n\nWords.\n", "Words.", None),
        "in the first tab": ("%% tab: One\nWords.\n\n%% tab: Two\nMore words.\n", "Words.", None),
        "in the first tab that prints": ("%% tab: One {print=no}\nHidden.\n\n%% tab: Two\nWords.\n", "Words.", 1),
        "in the next tab when the first gets empty": (f"%% tab: One\nWords.\n\n%% tab: Two\n{said}\n", "Words.", 0),
        "right under settings without a line": ("author: Me\nWords.\n\nMore words.\n", "Words.", None),
    }
    wrong = []
    for name, (text, words, tab) in cases.items():
        made = app.js(f"""(() => {{
          SameReading.load({json.dumps(text)}, {{}});
          TABS.index = {tab or 0};
          flowLoad();
          const ed = FLOW.editor;
          let at = null;
          ed.state.doc.forEach((node, offset) => {{ if (at === null && node.textContent === {json.dumps(words)}) at = offset + 1; }});
          ed.view.dispatch(ed.state.tr.insertText({json.dumps("" if tab == 0 else said)}, at, at + {len(words)}));
          const kept = S.source;
          TABS.index = {1 if tab == 0 else tab or 0};
          flowLoad();
          TABS.index = 0;
          return [kept, ed.state.doc.textContent];
        }})()""")
        reader = compiled(path, made[0])[0]
        if said not in made[1] or reader.cfg.get("title") == "Why cities grow" or "mine" in text and made[0].count("mine") != text.count("mine"):
            wrong.append((name, made, reader.cfg.get("title")))
    check(not wrong, f"these lines became settings, {tell(wrong)}")
    made = app.js(f"""(() => {{
      SameReading.load({json.dumps("author: Me" + chr(10) * 2 + "# Heading" + chr(10) * 2 + "Words." + chr(10) * 2 + "---" + chr(10) * 2 + "More words." + chr(10))}, {{}});
      const ed = FLOW.editor;
      ed.view.dispatch(ed.state.tr.delete(0, ed.state.doc.firstChild.nodeSize));
      const map = FLOW.map.filter(Boolean).map((item) => S.source.split('\\n')[item.start - 1]);
      const kept = S.source;
      flowLoad();
      return [kept, ed.state.doc.textContent, map];
    }})()""")
    check("Words.More words." in made[1].replace("---", "") and made[2][0] == "Words." and made[2][-1] == "More words.", f"without the heading the words should stay in the text: {made}")


def test_moving_and_deleting_tabs_and_blocks_never_makes_settings(app):
    path = lab(app)
    said = "title: this is prose"
    tabs = f"%% tab: First\\n\\nIntro\\n\\n%% tab: Second\\n\\n{said}\\n\\nBody\\n"
    blocks = f"Intro\\n\\n{said}\\n\\nBody\\n"
    made = app.js(f"""(() => {{
      const out = {{}};
      const tab = (name, text, work) => {{
        SameReading.load(text, {{}});
        work();
        out[name] = S.source;
      }};
      tab('tab deleted', '{tabs}', () => tabsDelete(0));
      tab('tab moved', '{tabs}', () => {{
        const model = tabsModel();
        model.chunks.reverse();
        tabsWrite(model, model.open);
      }});
      tab('first tab no longer printed', '{tabs}', () => tabsSetPrint(0, false));
      const page = (name, work) => {{
        SameReading.load('{blocks}', {{}});
        S.front = null;
        S.ranges = [1, 3, 5].map((line) => ({{ id: `n${{line}}`, start: line, end: line, kind: 'para' }}));
        work(S.ranges);
        out[name] = S.source;
      }};
      page('block deleted in Print view', (ranges) => remove(ranges[0]));
      page('block moved in Print view', (ranges) => {{
        S.sel = ranges[1];
        move(-1);
      }});
      page('block dragged in Print view', (ranges) => moveBlockTo(ranges[1], {{ range: ranges[0], where: 'before' }}));
      SameReading.load({json.dumps("author: Me" + chr(10) + "---" + chr(10) + chr(10))} + '{tabs}', {{}});
      tabsDelete(0);
      out.settings = S.source;
      return out;
    }})()""")
    wrong = [(name, text) for name, text in made.items() if said not in text or compiled(path, text)[0].cfg.get("title") == "this is prose"]
    check(len(made) == 7 and not wrong, f"prose became a setting, {tell(wrong)}")
    check(made["settings"].startswith("author: Me\n---\n") and "[]{}" not in made["settings"], f"with settings at the top nothing needs a guard: {made['settings']!r}")
    kept = app.js(f"""(() => {{ SameReading.load({json.dumps(made["tab deleted"])}, {{}}); return [tabsList().tabs.map((tab) => tab.name), FLOW.editor.state.doc.textContent]; }})()""")
    check(kept in ([["Second"], f"{said}Body"], [[], f"{said}Body"]), f"the second tab should keep both paragraphs: {kept}")


def test_a_panel_keeps_the_title_of_a_picture(app):
    lab(app)
    line = '![A caption](p.png "My title"){#pic width=40%}'
    check(app.js(f"serializeBlock(parseBlock('image', [{json.dumps(line)}]))") == [line], "the whole line should stay")


def test_a_new_line_never_copies_an_empty_box(app):
    lab(app)
    made = app.js(f"""(() => {{
      SameReading.load({json.dumps(HEAD + ":::text" + chr(10) + "align: center" + chr(10) + "---" + chr(10) + ":::" + TAIL)}, {{}});
      const ed = FLOW.editor;
      let at = null;
      ed.state.doc.forEach((node, offset) => {{ if (at === null && node.attrs.opts && node.attrs.opts.length) at = offset + 1; }});
      ed.view.dispatch(ed.state.tr.insertText('Hello', at));
      ed.commands.setTextSelection(SameReading.spot('Start here.'));
      ed.commands.splitBlock();
      return S.source;
    }})()""")
    check(made.count(":::text") == 1 and "Hello" in made, f"one box should stay one box: {made!r}")


def block_html(path, lines):
    reader = Reader(path, HEAD + "\n".join(lines) + "\n")
    reader.build()
    return re.sub(r"Reading\.txt:\d+|(?<=id=\")[a-z-]+\d+|(?<=#)[a-z-]+\d+", "", "".join(html for _, html in reader.seen) + repr(reader.jobs))


def test_block_options_are_read_alike(app):
    path = lab(app)
    found = app.js("TEMPLATES.filter((item) => item.lines && item.lines[0].startsWith(':::')).map((item) => [item.kind || item.id, item.lines])")
    cases = []
    for at, (kind, lines) in enumerate(found):
        cut = next((i for i, line in enumerate(lines) if line.strip() == "---"), 0)
        if cut > 1:
            names = list(CHANGES)
            for name in (names[at % 5], names[(at + 2) % 5]):
                cases.append((kind, name, [lines[0], *CHANGES[name](lines[1:cut]), *lines[cut:]]))
    back = app.js(f"{json.dumps([[kind, lines] for kind, _, lines in cases])}.map(([kind, lines]) => serializeBlock(parseBlock(kind, lines)))")
    wrong = [(kind, name, lines[:4], made[:4]) for (kind, name, lines), made in zip(cases, back) if block_html(path, lines) != block_html(path, made)]
    check(len(cases) > 200, f"many blocks have options: {len(cases)}")
    check(not wrong, f"saved from their panel these print differently, {tell(wrong)}")


def test_a_file_from_another_program_keeps_its_lines(app):
    app.fresh()
    body = "* one\r\n* two\r\n\r\n\r\nSome _italic_ and __bold__ words  \r\nin two lines.\r\n%% mine\r\nAnd a path C:\\Users\\name.\r\n\r\n---\r\n\r\n#### Small heading ####\r\nWords^[See [@smith2020, 5] for more.] here.\r\n"
    app.essay.write_bytes(("\ufefftitle: Reading\r\ncover: no\r\n---\r\n\r\nNewcomen here.\r\n\r\n" + body).encode("utf-8"))
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.state.doc.textContent.includes('Small heading')", 20, "the file to open")
    app.settled(60)
    shown = app.js("FLOW.editor.state.doc.textContent")
    check("Some italic and bold words in two lines. And a path C:\\Users\\name." in shown, f"the words should look like the print: {shown!r}")
    check("Small headingWords here." in shown.replace("\u2060", ""), f"the heading and the note should be read: {shown!r}")
    app.caret_to_paragraph("Newcomen")
    app.browser.type("Z")
    app.wait("S.source.includes('hereZ') || S.source.includes('here.Z')", 10, "the letter")
    app.settled(60)
    deadline = time.time() + 15
    text = ""
    while time.time() < deadline and "here.Z" not in text:
        time.sleep(0.3)
        text = app.essay.read_bytes().decode("utf-8-sig")
    check(text.replace("\r\n", "\n").endswith(body.replace("\r\n", "\n")), f"every other line should stay as it was: {text!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def preview(source):
    import build
    import pymupdf

    folder = Path(tempfile.mkdtemp(prefix="manicule-reading-"))
    essay = folder / "Reading.txt"
    essay.write_text(source, encoding="utf-8")
    result = build.studio_build(essay, source, folder / "out.pdf")
    with pymupdf.open(folder / "out.pdf") as doc:
        return result, doc[0].get_text("words")


def test_a_footnote_on_the_page_never_cuts_a_code_block(app):
    result, words = preview(HEAD + "Words^[A note.] here.\n\n```python\nprint(1)\n```\n\nAfter the code.\n")
    line = (HEAD + "Words\n\n").count("\n") + 1
    last = next(word for word in words if word[4].startswith("print"))
    spans = result["regions"][line]
    check(spans[0]["y0"] < last[1] and spans[-1]["y1"] > last[3], f"the picture of the block should reach its last line at {last[3]:.0f}: {spans}")


def test_arabic_lists_run_the_same_way_in_the_preview_and_the_export(app):
    _, words = preview(HEAD + "\u0661. \u0628\u0646\u062f\n\u0662. \u0628\u0646\u062f \u0622\u062e\u0631\n")
    numbers = [word for word in words if re.fullmatch(r"\W*[12]\W*", word[4]) and word[1] < 700]
    check(len(numbers) >= 2 and all(word[0] > 300 for word in numbers[:2]), f"the numbers should stand on the right as in the exported file: {numbers}")


TESTS = [
    test_write_shows_the_words_that_print,
    test_an_edit_leaves_every_other_block_as_written,
    test_a_rewritten_block_prints_the_same,
    test_the_settings_at_the_top_are_found_alike,
    test_typed_signs_print_as_typed,
    test_a_first_line_that_looks_like_a_setting_still_prints,
    test_a_hidden_comment_is_never_lost_with_its_paragraph,
    test_letters_after_a_reference_stay_apart_from_it,
    test_a_paragraph_only_gets_its_own_first_text_back,
    test_undo_never_gives_a_block_the_first_text_of_another,
    test_a_body_line_never_becomes_a_setting,
    test_moving_and_deleting_tabs_and_blocks_never_makes_settings,
    test_a_panel_keeps_the_title_of_a_picture,
    test_a_new_line_never_copies_an_empty_box,
    test_a_pasted_list_is_saved_in_the_order_it_shows,
    test_opening_never_repairs_literal_text,
    test_stray_zero_bytes_never_stop_a_file_from_opening,
    test_block_options_are_read_alike,
    test_a_file_from_another_program_keeps_its_lines,
    test_a_footnote_on_the_page_never_cuts_a_code_block,
    test_arabic_lists_run_the_same_way_in_the_preview_and_the_export,
]


def main():
    wanted = [name for name in sys.argv[1:] if not name.startswith("-")]
    tests = [test for test in TESTS if not wanted or any(name in test.__name__ for name in wanted)]
    app = App()
    failed = 0
    try:
        for test in tests:
            began = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {ascii(str(error))[:3000]}", flush=True)
                if not isinstance(error, AssertionError):
                    traceback.print_exc()
    finally:
        app.close()
    print(f"{len(tests) - failed} of {len(tests)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
