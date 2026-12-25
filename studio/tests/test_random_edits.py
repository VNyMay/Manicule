import json
import os
import random
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from same_reading import PAGE
from same_reading_cases import CASES

RUNS = int(os.environ.get("RANDOM_RUNS", "150"))
FIRST = int(os.environ.get("RANDOM_FIRST", "0"))
STEPS = 16
OWN = [
    "Words\n%% mine {n}\nand more",
    "Other\n// mine {n}\nwords",
    ":::code python\nprint({n})\n:::",
    ":::code python\nprint({n})\n:::\n\n:::code python\nprint({n})\n:::",
    "Title: words {n}",
    "#### Same\n\n##### Same",
    'See [paper](https://example.org "Draft {n}") now\n\nSee [paper](https://example.org) now!',
    "See @fig:pic[s]{{}} and @fig:pic here",
    ":::table\ncaption: Cap {n}\n---\n| a | b |\n|---|---|\n| 1 | 2 |\n:::",
    "* one\n* two\n1. three",
    "$$ x = {n} $$",
]
HEADS = ["title: Reading\ncover: no\n---\n\n", "title: Reading\n---\n", "", "", "author: Me\n\n"]
JOINS = ["\n\n", "\n\n", "\n\n\n", "\n \n"]
LAB = r"""
window.RandomEdits = {
  dice(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), a | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  },
  bare(doc) {
    const out = [];
    doc.forEach((node) => out.push(...flowNodeLinesFresh(node)));
    return out
      .filter((line) => !/^\s*(:::|`{3,})\s*$/.test(line))
      .map((line) => line.replace(/^(\s*)\p{Nd}+[.)]/u, '$1#.').replace(/\[([^[\]]*)\]\{\}/g, '$1').replace(/\\/g, '').replace(/^\$\$ (.*) \$\$$/, '$$$1$$').replace(/\s/g, ''))
      .filter(Boolean)
      .join('\n');
  },
  hidden: (text) => (text.match(/(?:%%|\/\/) mine \d+/g) || []).sort(),
  spots() {
    const out = [];
    FLOW.editor.state.doc.descendants((node, pos) => {
      if (node.isTextblock) out.push([pos + 1, pos + 1 + node.content.size]);
      return true;
    });
    return out;
  },
  blocks(kinds = null) {
    const out = [];
    FLOW.editor.state.doc.forEach((node, offset) => (!kinds || (node.type.name === 'figureBlock' && kinds.includes(node.attrs.kind))) && out.push({ node, offset }));
    return out;
  },
  press(key) {
    const { view } = FLOW.editor;
    view.someProp('handleKeyDown', (run) => run(view, new KeyboardEvent('keydown', { key })));
  },
  step(r) {
    const ed = FLOW.editor;
    const one = (list) => list[Math.floor(r() * list.length)];
    const spots = this.spots();
    const put = (pos) => ed.commands.setTextSelection(Math.min(pos, ed.state.doc.content.size));
    const some = () => {
      const [from, to] = one(spots);
      return from + Math.floor(r() * (to - from + 1));
    };
    const steps = {
      type: () => {
        put(some());
        ed.view.dispatch(ed.state.tr.insertText(one(['Z', 'new words', ' ', '- ', '# ', 'Title: x', '"', '$', 'a_b'])));
      },
      enter: () => {
        put(some());
        this.press('Enter');
      },
      backspace: () => {
        put(one(spots)[0]);
        this.press('Backspace');
      },
      forward: () => {
        put(one(spots)[1]);
        this.press('Delete');
      },
      undo: () => {
        for (let i = 1 + Math.floor(r() * 3); i > 0; i -= 1) ed.commands.undo();
      },
      redo: () => ed.commands.redo(),
      copy: () => flowDuplicate(one(this.blocks()).offset),
      copyCode: () => {
        const found = this.blocks(['code', 'table']);
        if (found.length) flowDuplicate(one(found).offset);
      },
      panel: () => {
        const found = this.blocks(['code', 'table']);
        if (!found.length) return;
        const { node, offset } = one(found);
        const entry = FLOW.map.find((item) => item && item.uid === node.attrs.uid && item.offset === offset);
        const range = flowRangeFor(entry);
        const model = parseBlock(node.attrs.kind, linesOf(range));
        if (node.attrs.kind === 'code') model.args = one(['java', 'css', 'sql', '']);
        else rowSet(model, 'caption', `Changed ${Math.floor(r() * 90)}`);
        S.panel = { range, model };
        setRangeLines(range, serializeBlock(model));
        flowPull();
        S.panel = null;
      },
      turn: () => {
        put(some());
        one([() => ed.commands.toggleBulletList(), () => ed.commands.toggleOrderedList(), () => ed.commands.toggleHeading({ level: 2 }), () => ed.commands.toggleBold()])();
      },
      move: () => {
        const { node, offset } = one(this.blocks());
        const tr = ed.state.tr.delete(offset, offset + node.nodeSize);
        const goal = Math.floor(r() * (tr.doc.childCount + 1));
        let at = 0;
        for (let i = 0; i < goal; i += 1) at += tr.doc.child(i).nodeSize;
        ed.view.dispatch(tr.insert(at, node));
      },
      cut: () => {
        const [from, to] = [some(), some()].sort((a, b) => a - b);
        if (from < to) ed.view.dispatch(ed.state.tr.delete(from, to));
      },
      drop: () => flowDelete(one(this.blocks()).offset),
      tab: () => {
        const { tabs } = tabsList();
        const pick = r();
        if (tabs.length && pick < 0.5) tabsDelete(Math.floor(r() * tabs.length));
        else if (tabs.length && pick < 0.8) tabsOpen(Math.floor(r() * tabs.length));
        else tabsAdd();
      },
      outside: () => {
        const all = S.source.split('\n');
        const at = FLOW.before.length + 1 + Math.floor(r() * Math.max(1, all.length - FLOW.before.length - FLOW.after.length));
        all.splice(at, 0, '', 'Outside words.', '');
        S.source = all.join('\n');
        flowPull(r() < 0.5);
      },
    };
    const name = spots.length ? one(Object.keys(steps)) : 'undo';
    steps[name]();
    return name;
  },
  run(source, seed, steps) {
    const r = this.dice(seed);
    SameReading.load(source, {});
    const headed = flowHeaderCut(source.split('\n')) >= 0;
    const log = [];
    const errors = REPORT.errors.length;
    REPORT.told = true;
    schedule = () => S.source !== FLOW.lastSource && flowPull();
    if (S.source.trimEnd() !== flowMade().source.trimEnd()) return { log, why: ['loading changed it', flowMade().source] };
    for (let i = 0; i < steps; i += 1) {
      const before = S.source;
      const hidden = this.hidden(before);
      try {
        log.push(this.step(r));
      } catch (error) {
        return { log, before, why: ['threw', String((error && error.stack) || error).slice(0, 500)] };
      }
      const name = log[log.length - 1];
      if (REPORT.errors.length !== errors) return { log, before, why: ['reported', JSON.stringify(REPORT.errors.slice(errors))] };
      gatherEdits();
      const made = flowMade().source;
      if (made.replace(/\s+/g, ' ').trim() !== S.source.replace(/\s+/g, ' ').trim()) return { log, before, why: ['words that never reach the file', S.source, made] };
      const shown = this.bare(FLOW.editor.state.doc);
      const again = this.bare(flowDocFrom(flowSplit(S.source).blocks));
      if (shown !== again) return { log, before, why: ['opened again it reads differently', shown, again] };
      if (!headed && flowHeaderCut(S.source.split('\n')) >= 0) return { log, before, why: ['prose became a setting', S.source] };
      if (!['undo', 'redo', 'cut', 'drop', 'tab'].includes(name)) {
        const now = this.hidden(S.source);
        const lost = hidden.filter((item) => now.filter((one) => one === item).length < hidden.filter((one) => one === item).length);
        if (lost.length) return { log, before, why: ['a hidden comment was lost', S.source] };
      }
    }
    return null;
  },
};
"""


def test_random_edits_always_reach_the_file(app):
    app.fresh()
    app.js(PAGE + LAB)
    pool = [text for group in CASES.values() for text in group if len(text) < 500 and "tab:" not in text]
    wrong = []
    for seed in range(FIRST, FIRST + RUNS):
        dice = random.Random(seed)
        parts = [dice.choice(OWN).format(n=number) if dice.random() < 0.6 else dice.choice(pool) for number in range(dice.randint(2, 6))]
        body = parts[0]
        for part in parts[1:]:
            body += dice.choice(JOINS) + part
        if dice.random() < 0.25:
            body = f"%% tab: First\n\n{body}\n\n%% tab: Second\n\nTitle: prose\n\nBody"
        source = dice.choice(HEADS) + body + "\n"
        found = app.js(f"RandomEdits.run({json.dumps(source)}, {seed}, {STEPS})")
        if found:
            wrong.append({"seed": seed, "source": source, **found})
    if os.environ.get("RANDOM_OUT"):
        Path(os.environ["RANDOM_OUT"]).write_text(json.dumps(wrong), encoding="utf-8")
    check(not wrong, f"{len(wrong)} of {RUNS} runs went wrong: " + "; ".join(ascii((one["seed"], one["log"][-3:], one["why"]))[:500] for one in wrong[:6]))


TESTS = [test_random_edits_always_reach_the_file]


def main():
    wanted = sys.argv[1:]
    app = App()
    failed = 0
    try:
        for test in TESTS:
            if wanted and not any(word in test.__name__ for word in wanted):
                continue
            began = time.time()
            try:
                test(app)
                print(f"pass {test.__name__} ({time.time() - began:.0f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"FAIL {test.__name__}: {error}", flush=True)
                if not isinstance(error, AssertionError):
                    traceback.print_exc()
    finally:
        app.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
