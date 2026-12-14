import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))

from e2e import App, check

DUMP = """
const fs = require('fs');
const out = [];
new Function('registerKit', fs.readFileSync('kit-diagrams2.js', 'utf8'))((spec) => spec.kinds.forEach((k) => out.push({ kind: k.kind, label: k.label, group: spec.group, lines: k.template })));
process.stdout.write(JSON.stringify(out));
"""

PRINTED = {
    "orgchart": ["Maria Lopez", "Chief Executive", "Payroll"],
    "familytree": ["Arthur", "Victoire", "2006"],
    "argument": ["Objection", "Rebuttal", "Evidence"],
    "cycle": ["Evaporation", "Water cycle", "Collection"],
    "process": ["Empathise", "Prototype", "interview users"],
    "chain": ["Interest rates rise", "Fewer jobs are created"],
    "levels": ["Self-actualisation", "Physiological", "food, water, sleep"],
    "concentric": ["Child", "Macrosystem", "culture and laws"],
    "hub": ["Business", "Government", "laws and taxes"],
    "quadrants": ["Do first", "Importance", "Busywork"],
    "continuum": ["Socialism", "Nationalism", "Centre"],
    "ladder": ["Apprentice", "Director", "leads a team"],
    "storyarc": ["Exposition", "Climax", "Scout meets Boo"],
    "swimlane": ["Customer", "Warehouse", "Receive parcel"],
    "tchart": ["Pros", "Cons", "Needs training"],
    "kanban": ["To do", "Password reset", "Doing"],
    "flowchart": ["Is it raining?", "Take an umbrella", "Leave the house"],
    "conceptmap": ["Photosynthesis", "Glucose", "gives energy to"],
    "blockdiagram": ["Frontend", "Database", "HTTPS"],
    "mermaid": ["First draft", "Outline"],
}

MARKS = {
    "orgchart": (r"<rect ", 7),
    "process": (r"<polygon ", 5),
    "hub": (r"<rect ", 6),
    "levels": (r"<polygon ", 5),
    "concentric": (r"<circle ", 5),
    "ladder": (r"<rect ", 5),
    "kanban": (r'class="d2-card"', 5),
    "tchart": (r"<li>", 4),
}

BAD = [
    ("orgchart", ["direction: sideways", "---", "Ana"], "direction must be down or right"),
    ("familytree", ["Ann + Bob + Cy"], "a couple is two people"),
    ("argument", ["direction: up", "---", "Claim: x"], "direction must be down or right"),
    ("cycle", ["Only one"], "needs at least 2 lines"),
    ("process", [f"Step {n}" for n in range(9)], "use 8 or fewer"),
    ("chain", ["Alone"], "at least two steps"),
    ("levels", ["shape: round", "---", "A", "B"], "shape must be pyramid, inverted or stack"),
    ("concentric", [f"Ring {n}" for n in range(8)], "use 7 or fewer"),
    ("hub", ["centre: X", "arrows: sideways", "---", "A", "B"], "arrows must be none, in, out or both"),
    ("quadrants", ["A: 1", "B: 2", "C: 3", "D: 4", "E: 5"], "use 4 or fewer"),
    ("continuum", ["A: 10", "B"], "give every line a position"),
    ("continuum", ["range: soon", "---", "A: 1"], "range needs two numbers"),
    ("ladder", ["Only"], "needs at least 2 lines"),
    ("storyarc", ["peak: Middle", "---", "A: a", "B: b", "C: c"], "is not one of the stages"),
    ("swimlane", ["just words", "A: one", "B: two"], "cannot read"),
    ("swimlane", ["A: one", "B: two", "one -> three"], "is not a step in this swimlane"),
    ("tchart", ["Pros:", "- a"], "needs 2 to 4 columns"),
    ("tchart", ["arrow: yes", "---", "A:", "- a", "B:", "- b", "C:", "- c"], "arrow works with two columns"),
    ("kanban", ["- floating card"], "start with a column title"),
    ("flowchart", ["Start", "Ready?", "  no: -> Nowhere"], "is not a step in this flowchart"),
    ("flowchart", ["look: wobbly", "---", "Start"], "look must be clean or sketch"),
    ("conceptmap", ["Plants ->"], "cannot read"),
    ("blockdiagram", ["direction: diagonal", "---", "A -> B"], "direction must be down or right"),
]


def templates():
    done = subprocess.run(["node", "-e", DUMP], cwd=ROOT / "studio", capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


def compile_block(lines):
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "a.txt"
        src = "title: T\ncover: no\ncontents: no\n---\n\nBefore.\n\n" + "\n".join(lines) + "\n\nAfter.\n"
        path.write_text(src, encoding="utf-8")
        _, _, body, _, report = compile_text(path, src)
    return body, report


def test_names_do_not_clash_with_other_kits():
    from lib import parse
    from lib.kits import KITS, diagrams2

    mine = set(diagrams2.Kit.DIRS)
    for kit in KITS:
        if kit is diagrams2.Kit:
            continue
        both = mine & set(getattr(kit, "DIRS", ()))
        check(not both, f"{kit.__module__} also defines {sorted(both)}; one of the two kits would be silently shadowed")
    core = {"diagram", "flow", "mindmap", "tree", "timeline", "grid", "swot"} | set(parse.MERMAID_BLOCKS)
    check(not mine & core, f"diagrams2 must not take over a core block: {sorted(mine & core)}")
    for name in mine:
        check(hasattr(diagrams2.Kit, f"dir_{name.replace('-', '_')}"), f"{name} has no handler")


def test_every_block_builds_and_prints_its_text():
    import pymupdf

    blocks = templates()
    check(sorted(b["kind"] for b in blocks) == sorted(PRINTED), f"every block needs printed-text checks: {[b['kind'] for b in blocks]}")
    for block in blocks:
        body, report = compile_block(block["lines"])
        check(not report.errors, f"{block['kind']} template should build cleanly: {report.errors}")
        check(not report.warnings, f"{block['kind']} template should build with no warnings: {report.warnings}")
        if block["kind"] in MARKS:
            pattern, least = MARKS[block["kind"]]
            found = len(re.findall(pattern, body))
            check(found >= least, f"{block['kind']} should draw at least {least} marks matching {pattern}, found {found}")
        empty, empty_report = compile_block([f":::{block['kind']}", ":::"])
        check(not empty_report.errors, f"an empty {block['kind']} should not be an error: {empty_report.errors}")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for paper in ("a4", "letter"):
            lines = ["title: Kit", "cover: no", "contents: no", f"paper: {paper}", "---", ""]
            for block in blocks:
                lines += [f"Text before the {block['kind']} block.", "", *block["lines"], ""]
            src = folder / f"all-{paper}.txt"
            src.write_text("\n".join(lines) + "\n", encoding="utf-8")
            pdf = folder / f"all-{paper}.pdf"
            done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(src), str(pdf)], capture_output=True, text=True, encoding="utf-8", timeout=600)
            check(done.returncode == 0 and pdf.is_file(), f"the {paper} document should build: {done.stdout[-600:]}{done.stderr[-600:]}")
            check("ERROR" not in done.stdout, f"the {paper} build should report no problems: {done.stdout[-800:]}")
            words = " ".join(page.get_text() for page in pymupdf.open(pdf))
            flat = re.sub(r"\s+", " ", words)
            for kind, texts in PRINTED.items():
                for text in texts:
                    check(text in flat, f"{kind}: '{text}' should be printed on {paper} paper")


def test_bad_options_are_plain_problems():
    for kind, body, phrase in BAD:
        try:
            _, report = compile_block([f":::{kind}", *body, ":::"])
        except Exception as error:
            raise AssertionError(f"{kind} crashed on bad input {body}: {type(error).__name__}: {error}")
        joined = " | ".join(report.errors)
        check(phrase in joined, f"{kind} with {body} should say '{phrase}', said: {joined or 'nothing'}")
        check(not re.search(r"Traceback|Error\(|None|KeyError|object", joined), f"{kind} problem should be plain words: {joined}")


def test_offered_in_insert_and_found_by_words(app):
    app.fresh()
    app.settled(60)
    kinds = list(PRINTED)
    info = app.js(
        "(%s).map((kind) => { const t = TEMPLATES.find((x) => x.id === kind); return [kind, t ? t.group : null, !!(HELP[kind] && HELP[kind][0]), !!GUIDE[kind], !!ICONS[kind] || (t && t.icon === 'code')]; })" % json.dumps(kinds)
    )
    for kind, group, helped, guided, drawn in info:
        check(group == "Diagrams", f"{kind} should be offered in Insert under Diagrams, found {group}")
        check(helped and guided, f"{kind} needs a help text and a guide")
        check(drawn, f"{kind} needs its own icon")
    missing = app.js(
        "(async () => { const out = []; for (const kind of %s) { const r = await fetch(`previews/${kind}.webp`); if (!r.ok) out.push(kind); } return out; })()" % json.dumps(kinds)
    )
    check(not missing, f"every block needs a preview image: {missing}")
    words = {
        "org chart": "Organisation chart", "family": "Family tree", "genealogy": "Family tree", "argument": "Argument map",
        "rebuttal": "Argument map", "cycle": "Cycle", "chevron": "Process", "cause effect": "Chain of effects",
        "maslow": "Pyramid diagram", "onion": "Concentric circles", "spoke": "Hub and spoke", "eisenhower": "2 by 2 matrix",
        "2x2": "2 by 2 matrix", "spectrum": "Spectrum line", "stairs": "Step ladder", "story": "Story arc", "freytag": "Story arc",
        "swim": "Swimlane", "pros cons": "T-chart", "kanban": "Kanban board",
        "yes no": "Flowchart with choices", "concept": "Concept map", "architecture": "Block diagram", "mermaid": "Mermaid code",
    }
    for term, label in words.items():
        found = app.js(f"insertFind(insertItems(), {json.dumps(term)}, 6).map((item) => item.label)")
        check(label in found, f"typing '{term}' should offer {label} near the top: {found}")


def test_panels_round_trip_the_source(app):
    app.fresh()
    app.settled(60)
    blocks = templates()
    result = app.js(
        """((blocks) => {
      const bad = [];
      blocks.forEach(({ kind, lines }) => {
        const model = parseBlock(kind, lines);
        S.panel = { range: { id: `t-${kind}`, start: 1, end: lines.length, kind, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${kind}: panel failed: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        if (kind === 'mermaid') {
          if (!panel.querySelector('textarea')) bad.push(`${kind}: no code box`);
        } else {
          if (!panel.querySelector('.rw-sec')) bad.push(`${kind}: no row editor`);
          const items = rowItems(kind, model.body);
          if (!items) { bad.push(`${kind}: rows not understood`); return; }
          const raw = items.filter((item) => item.type === 'raw' && !rowComment(item.text));
          if (raw.length) bad.push(`${kind}: raw rows ${JSON.stringify(raw)}`);
          const again = rowLines(kind, items);
          if (JSON.stringify(again.map((l) => l.trim())) !== JSON.stringify(model.body.filter((l) => l.trim()).map((l) => l.trim()))) bad.push(`${kind}: rows changed the text ${JSON.stringify(again)}`);
        }
        const out = serializeBlock(model);
        const text = Array.isArray(out) ? out.join('\\n') : out;
        if (text.trim() !== lines.join('\\n').trim()) bad.push(`${kind}: panel changed the block: ${text}`);
      });
      S.panel = null;
      closePanel();
      return bad;
    })(%s)"""
        % json.dumps(blocks)
    )
    check(not result, "panels should show real controls and keep the source unchanged:\n        " + "\n        ".join(result))


def test_new_blocks_start_empty_in_the_editor(app):
    app.fresh()
    app.settled(60)
    before = app.js("S.source")
    for kind in PRINTED:
        app.caret_to_paragraph("Newcomen")
        app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === '{kind}')); closePanel(); closeSheet && closeSheet(); 0")
        time.sleep(0.25)
    app.settled(90)
    added = [line for line in app.js("S.source").split("\n") if line not in before.split("\n")]
    for kind in PRINTED:
        check(f":::{kind}" in added, f"inserting {kind} should add a :::{kind} block: {added[:40]}")
    leaked = [line for line in added if re.search(r"caption\s*:|Maria Lopez|Evaporation|Cities should|Scout|Pros:", line)]
    check(not leaked, f"inserted blocks must not save example text: {leaked}")
    check(not app.js("(S.errors || []).length"), f"empty new blocks are not errors: {app.js('S.errors')}")


PURE = [test_names_do_not_clash_with_other_kits, test_every_block_builds_and_prints_its_text, test_bad_options_are_plain_problems]
LIVE = [test_offered_in_insert_and_found_by_words, test_panels_round_trip_the_source, test_new_blocks_start_empty_in_the_editor]


def main():
    wanted = sys.argv[1:]
    failed = 0

    def run(test, *args):
        nonlocal failed
        name = test.__name__[5:]
        if wanted and not any(word in name for word in wanted):
            return
        started = time.time()
        try:
            test(*args)
            print(f"  pass  {name}  ({time.time() - started:.1f}s)", flush=True)
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {name}  {error}", flush=True)

    for test in PURE:
        run(test)
    if not wanted or any(word in test.__name__ for test in LIVE for word in wanted):
        app = App()
        try:
            for test in LIVE:
                run(test, app)
        finally:
            app.close()
    print(f"{'FAILED' if failed else 'OK'}: {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
