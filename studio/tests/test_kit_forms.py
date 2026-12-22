import json
import random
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

KIT_FILES = ["kit-forms.js"]
HEAD = "title: Forms test\ncover: no\ncontents: no\npage-numbers: no\n---\n\n"
DUMP = """
const fs = require('fs');
const out = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ id: k.kind, group: spec.group, label: k.label, lines: k.template, words: k.words || '', body: k.hasBody !== false, keys: (k.options || []).map((o) => o.key) }));
new Function('registerKit', fs.readFileSync('kit-forms.js', 'utf8'))(registerKit);
process.stdout.write(JSON.stringify(out));
"""
ROWS = """
const fs = require('fs');
const vm = require('vm');
const context = vm.createContext({ console, PANELS: {}, ICON_SET: undefined });
['blocks.js', 'kits.js', 'rowkinds.js', 'kit-forms.js'].forEach((name) => vm.runInContext(fs.readFileSync(name, 'utf8'), context, { filename: name }));
vm.runInContext('function rowGet(model, key, fallback = "") { const row = model.rows.find((item) => item.key === key); return row ? row.value : fallback; }', context);
const kinds = JSON.parse(process.argv[1]);
const out = kinds.map(([kind, lines]) => vm.runInContext(`(() => {
  const kind = ${JSON.stringify(kind)};
  const spec = rowSpec(kind);
  if (!spec) return { kind, missing: true };
  const model = parseBlock(kind, ${JSON.stringify(lines)});
  const before = model.body.slice();
  const items = rowItems(kind, model.body);
  if (!items) return { kind, fallback: true };
  const raw = items.filter((item) => item.type === 'raw').map((item) => item.text);
  const first = rowLines(kind, items);
  model.body = first;
  const once = serializeBlock(model);
  const again = rowItems(kind, first);
  [].concat(spec.sample || []).forEach((item) => again.push(JSON.parse(JSON.stringify(item))));
  model.body = rowLines(kind, again);
  return { kind, before, first, once, raw, edited: serializeBlock(model) };
})()`, context));
process.stdout.write(JSON.stringify(out));
"""
EXPECT = {
    "boxfields": ["Surname", "Your details"],
    "officeuse": ["Received by"],
    "charboxes": ["Postcode", "Member number"],
    "tickboxes": ["Mrs", "How did you hear about us?"],
    "surveyscale": ["Strongly", "well organised"],
    "replyslip": ["Reply slip", "Phone"],
    "signin": ["Signature", "Event"],
    "filltable": ["Meaning", "photosynthesis"],
    "lines": ["Answer:"],
    "answerbox": ["Show your working", "[4]"],
    "cloze": ["Fill in the gaps", "carbon dioxide", "through their"],
    "matching": ["Portugal", "Lisbon"],
    "truefalse": ["True", "False", "Bats are birds."],
    "ordering": ["kettle", "three minutes"],
    "selfcheck": ["Got it", "food chain"],
    "markgrid": ["Out of", "Total", "30"],
    "rubric": ["Developing", "Score", "Research"],
    "cards": ["Exit ticket"],
    "flashcards": ["Photosynthesis"],
    "bingo": ["Fruit bingo"],
    "seating": ["Front", "Hana"],
    "arithmetic": ["="],
    "crossword": ["Across", "Down", "orbits a star"],
    "wordsearch": ["galaxy", "meteor"],
    "scramble": ["ball of ice"],
    "maze": ["Start", "Finish"],
    "polar": ["90\u00b0", "270\u00b0"],
    "cornell": ["Cues", "Summary", "Topic"],
}
SEARCH = {
    "crossword": "Crossword",
    "word search": "Word search",
    "sudoku": "Sudoku",
    "maze": "Maze",
    "graph paper": "Graph paper",
    "squared paper": "Squared paper",
    "lined paper": "Lined paper",
    "music staves": "Music staves",
    "sign in": "Sign-in sheet",
    "attendance": "Sign-in sheet",
    "permission slip": "Reply slip",
    "tear off": "Reply slip",
    "exit ticket": "Cut-out cards",
    "flashcards": "Flashcards",
    "bingo": "Bingo cards",
    "rubric": "Marking rubric",
    "fill in the blanks": "Fill in the blanks",
    "cloze": "Fill in the blanks",
    "matching": "Matching",
    "true false": "True or false",
    "questionnaire": "Survey scale",
    "office use": "Office use box",
    "date of birth": "Letter boxes",
    "checkboxes": "Tick boxes",
    "seating plan": "Seating plan",
    "times tables": "Arithmetic practice",
    "cornell": "Cornell notes",
    "storyboard": "Storyboard",
    "handwriting": "Handwriting lines",
    "isometric": "Isometric paper",
    "success criteria": "Self-assessment",
    "anagram": "Word scramble",
    "cipher": "Cryptogram",
}
BAD = {
    "tickboxes": ["layout: sideways", "layout must be row or column"],
    "surveyscale": ["scale: nope", "scale must be"],
    "lines": ["count: lots", "count must be a whole number"],
    "answerbox": ["height: tall", "height must be a number of lines"],
    "cloze": ["gaps: wide", "gaps must be equal or fit"],
    "matching": ["write: paint", "write must be lines or letters"],
    "markgrid": ["layout: round", "layout must be auto, across or down"],
    "cards": ["columns: 9", "columns must be from 1 to 5"],
    "flashcards": ["rows: 0", "rows must be from 1 to 8"],
    "bingo": ["size: 7", "size must be from 3 to 6"],
    "seating": ["group: many", "group must be a whole number"],
    "arithmetic": ["ops: ^", "ops must be"],
    "wordsearch": ["level: insane", "level must be easy, medium or hard"],
    "sudoku": ["size: 8", "size must be 4, 6 or 9"],
    "maze": ["size: 2", "size must be from 4 to 60"],
    "cryptogram": ["hints: some", "hints must be a whole number"],
    "squared": ["size: big", "size must be a length"],
    "lined": ["height: tall", "height must be page or a length"],
    "isometric": ["style: waves", "style must be dots or lines"],
    "storyboard": ["ratio: wide", "ratio must look like 16:9"],
    "polar": ["rings: 1", "rings must be from 2 to 30"],
}
BAD_BODY = {
    "charboxes": ["Postcode", "write 'Label: 8'"],
    "matching": ["Paris and France", "write each pair as 'left = right'"],
    "markgrid": ["1: six", "write each question as 'number: marks'"],
    "rubric": ["Research is good", "write each criterion"],
    "flashcards": ["Osmosis", "write each card as 'front: back'"],
    "crossword": ["planet", "write each entry as 'answer: clue'"],
    "bingo": ["one, two, three", "needs at least"],
}


def blocks():
    return json.loads(subprocess.run(["node", "-e", DUMP], cwd=HERE.parent, capture_output=True, text=True, check=True).stdout)


def compile_src(src):
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "a.txt"
        path.write_text(src, encoding="utf-8")
        _, _, body, _, report = compile_text(path, src)
    return body, report


def build_pdf(src, folder):
    path = Path(folder) / "forms.txt"
    path.write_text(src, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(path), str(Path(folder) / "forms.pdf")], capture_output=True, text=True, encoding="utf-8")
    check(done.returncode == 0, f"the document should build: {done.stdout[-800:]}{done.stderr[-800:]}")
    check("ERROR" not in done.stdout + done.stderr and "warning:" not in done.stdout + done.stderr, f"no problems expected: {done.stdout[-800:]}")
    import pymupdf

    return pymupdf.open(str(Path(folder) / "forms.pdf"))


def test_every_block_builds_and_prints_its_text():
    found = blocks()
    check(len(found) >= 35, f"the kit should offer its blocks: {len(found)}")
    src = HEAD + "\n\n".join(f"Before {item['id']}.\n\n" + "\n".join(item["lines"]) for item in found) + "\n"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        doc = build_pdf(src, folder)
        text = " ".join(page.get_text() for page in doc).replace("\n", " ")
        marks = sum(len(page.get_drawings()) for page in doc)
        doc.close()
    missing = {kind: [word for word in words if word not in text] for kind, words in EXPECT.items()}
    missing = {kind: words for kind, words in missing.items() if words}
    check(not missing, f"printed text missing: {missing}")
    check(marks > 1000, f"paper and puzzles should draw their lines: {marks} drawings")


def test_every_block_starts_empty_without_problems():
    for item in blocks():
        body, report = compile_src(HEAD + "Before.\n\n" + f":::{item['id']}\n:::\n\nAfter.\n")
        check(not report.errors and not report.warnings, f"a new {item['id']} should build cleanly: {report.errors} {report.warnings}")
        check('class="ph"' not in body, f"a new {item['id']} prints a placeholder")


def test_bad_options_are_plain_problems():
    for kind, (option, words) in BAD.items():
        body, report = compile_src(HEAD + f":::{kind}\n{option}\n---\nx\n:::\n")
        said = " ".join(str(error) for error in report.errors)
        check(words in said, f"{kind} with '{option}' should say '{words}', got {report.errors}")
    for kind, (row, words) in BAD_BODY.items():
        body, report = compile_src(HEAD + f":::{kind}\n---\n{row}\n:::\n")
        said = " ".join(str(error) for error in report.errors)
        check(words in said, f"{kind} with '{row}' should say '{words}', got {report.errors}")


def test_generated_puzzles_are_valid():
    from lib.kits.forms import make_sums, shuffled
    from lib.kits.forms_puzzles import LEVELS, SUDOKU, crossword, crossword_valid, derange, maze, maze_path, sudoku, sudoku_solve, word_search

    pools = [
        ["PLANET", "COMET", "ORBIT", "GALAXY", "METEOR", "MOON", "STAR", "NEBULA"],
        ["APPLE", "BANANA", "CHERRY", "GRAPE", "KIWI", "LEMON", "MANGO", "PEACH", "PLUM", "PEAR"],
        ["CAT", "DOG", "OWL"],
        ["PHOTOSYNTHESIS", "CHLOROPHYLL", "STOMATA", "XYLEM", "PHLOEM", "ROOT"],
    ]
    for seed in range(12):
        rng = random.Random(seed)
        for words in pools:
            letters, where = crossword(words, rng)
            check(crossword_valid(letters, where, words), f"crossword {seed} {words[0]}: every run of letters must be a placed word")
            check(len(where) >= len(words) - 1, f"crossword {seed} {words[0]} placed only {len(where)} of {len(words)}")
            made = word_search(words, max(10, max(map(len, words)) + 2), LEVELS["hard" if seed % 2 else "medium"], rng)
            check(made is not None, f"word search {seed} {words[0]} should fit")
            side, grid, spots = made
            for k, word in enumerate(words):
                r, c, dr, dc = spots[k]
                check("".join(grid[(r + dr * i, c + dc * i)] for i in range(len(word))) == word, f"word search {seed} is missing {word}")
            check(len(grid) == side * side and all(ch.isalpha() for ch in grid.values()), "every word search square holds a letter")
        for n in (4, 6, 9):
            for level in ("easy", "hard"):
                puzzle, full = sudoku(n, level, random.Random(seed * 7 + n))
                br, bc = SUDOKU[n]
                found = sudoku_solve([row[:] for row in puzzle], n, br, bc, None, 2)
                check(len(found) == 1 and found[0] == full, f"sudoku {n} {level} {seed} must have exactly one solution")
                check(all(puzzle[r][c] in (0, full[r][c]) for r in range(n) for c in range(n)), "sudoku clues must match the solution")
        cols, rows = 6 + seed, 5 + seed
        ways = maze(cols, rows, random.Random(seed))
        check(len(ways) == cols * rows - 1, f"maze {seed} should be a perfect maze")
        path = maze_path(cols, rows, ways)
        check(path[0] == (0, 0) and path[-1] == (rows - 1, cols - 1), f"maze {seed} should have a way through")
        code = derange(random.Random(seed))
        check(sorted(code.values()) == sorted(code) and all(a != b for a, b in code.items()), "cryptogram letters must all change")
        order = shuffled(random.Random(seed), list(range(5)))
        check(order != sorted(order) and sorted(order) == list(range(5)), "shuffles must change the order")
        for a, op, b, result in make_sums(random.Random(seed), ["+", "-", "x", "/"], 1, 12, 40, False):
            check(result >= 0, "subtraction should not go below zero")
            check({"+": a + b, "-": a - b, "x": a * b, "/": a // b}[op] == result and (op != "/" or a % b == 0), f"{a} {op} {b} = {result} is wrong")


def test_word_search_takes_many_words_a_file_and_chosen_directions():
    import time as clock

    from lib.kits.forms_puzzles import WAYS, word_parts, word_search

    check(word_parts("planet, comet;orbit") == ["planet", "comet", "orbit"], "commas and semicolons should split words")
    check(word_parts("planet comet orbit galaxy") == ["planet", "comet", "orbit", "galaxy"], "a line of several words should split on spaces")
    check(word_parts("ice cream") == ["ice cream"] and word_parts("hot dog, apple pie") == ["hot dog", "apple pie"], "a phrase on its own line or between commas should stay together")
    hundred = [a + b + c for a in "BCDFG" for b in ("AR", "EN", "IL", "OT") for c in ("TER", "DOM", "LING", "MAST", "PIK")]
    check(len(set(hundred)) == 100, "the test needs 100 different words")
    began = clock.time()
    made = word_search(hundred, 38, list(WAYS.values()), random.Random(4))
    check(made is not None and made[0] <= 40, "100 words should fit a grid of 40 or less")
    check(clock.time() - began < 20, f"100 words should be placed quickly, took {clock.time() - began:.1f}s")
    side, grid, spots = made
    for k, word in enumerate(hundred):
        r, c, dr, dc = spots[k]
        check("".join(grid[(r + dr * i, c + dc * i)] for i in range(len(word))) == word, f"the 100-word search is missing {word}")
    for name, way in WAYS.items():
        made = word_search(["PLANET", "COMET", "ORBIT", "MOON"], 10, [way], random.Random(2))
        check(made is not None and all(spot[2:] == way for spot in made[2].values()), f"with only {name} switched on every word should run {name}")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        (Path(folder) / "words.txt").write_text("nebula quasar pulsar zenith\naurora, corona", encoding="utf-8")
        src = "title: T\ncover: no\ncontents: no\n---\n\n:::wordsearch\nfile: words.txt\nleft: yes\nright: no\ndown: no\ndown-right: no\nup-right: no\n---\nice cream\n:::\n"
        path = Path(folder) / "a.txt"
        path.write_text(src, encoding="utf-8")
        from lib.parse import compile_text

        _, _, body, _, report = compile_text(path, src)
        check(not report.errors, f"a word file beside the document should be read: {[e for e in report.errors][:3]}")
        for word in ("nebula", "quasar", "pulsar", "zenith", "aurora", "corona", "ice cream"):
            check(f"</i>{word}</span>" in body, f"{word} should be in the printed word list")
        rows = re.findall(r'<text x="([\d.]+)" y="([\d.]+)">(\w)</text>', body)
        lines = {}
        for x, y, ch in rows:
            lines.setdefault(y, []).append((float(x), ch))
        strings = ["".join(ch for _, ch in sorted(cells)) for cells in lines.values()]
        check(any("MAERCECI" in row for row in strings), "with only Backwards on, ice cream should read right to left in a row")
    from lib.kits.forms_puzzles import SHAPES, shape_cells

    for shape in SHAPES:
        made = word_search(["PLANET", "COMET", "ORBIT", "GALAXY", "METEOR", "MOON", "STAR"], 14, list(WAYS.values()), random.Random(3), shape)
        check(made is not None, f"a {shape} word search should fit seven words")
        side, grid, spots = made
        check(set(grid) == shape_cells(shape, side), f"every letter of a {shape} search should sit inside the shape")
        check(shape == "square" or len(grid) < side * side * 0.9, f"a {shape} should leave the corners empty")
    body, report = compile_src("title: T\ncover: no\n---\n\n:::wordsearch\nshape: heart\nmessage: well done\nanswers: yes\n---\nplanet, comet, orbit\n:::\n")
    check(not report.errors and "fm-ws-msg" in body and '<path d="M' in body, f"a heart with a hidden message should print: {report.errors[:2]}")
    check("".join(re.findall(r"<i>(\w)</i>", body)) == "WELLDONE", "with answers on, the hidden message should be filled in")
    body, report = compile_src("title: T\ncover: no\n---\n\n:::wordsearch\nsize: 6\nmessage: " + "long " * 30 + "\n---\nplanet, comet\n:::\n")
    check(any("squares are free" in str(error) for error in report.errors), "a message that cannot fit should be explained")
    body, report = compile_src("title: T\ncover: no\n---\n\n:::wordsearch\ndirections: sideways\n---\nplanet, comet\n:::\n")
    check(any("directions must be" in str(error) for error in report.errors), "an unknown direction should be explained")
    body, report = compile_src("title: T\ncover: no\n---\n\n:::wordsearch\nfile: nowhere.txt\n---\nplanet, comet\n:::\n")
    check(any("word file not found" in str(error) for error in report.errors), "a missing word file should be explained")


def test_same_seed_prints_the_same_puzzle():
    for kind, body in (("crossword", "planet: a\ncomet: b\norbit: c\nmoon: d"), ("wordsearch", "planet, comet, orbit"), ("sudoku", ""), ("maze", ""), ("bingo", "a, b, c, d, e, f, g, h, i, j"), ("cloze", "The [sun], the [moon], the [stars] and the [sky]."), ("matching", "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6")):
        size = "size: 3\n" if kind == "bingo" else ""
        first, report = compile_src(HEAD + f":::{kind}\n{size}---\n{body}\n:::\n")
        again, _ = compile_src(HEAD + f":::{kind}\n{size}---\n{body}\n:::\n")
        other, _ = compile_src(HEAD + f":::{kind}\n{size}seed: 99\n---\n{body}\n:::\n")
        check(not report.errors and "fm-" in first, f"{kind} should print: {report.errors}")
        check(first == again, f"{kind} should print the same every time")
        check(first != other, f"{kind} should change with another seed")


def test_paper_is_exact_to_the_millimetre():
    for size in ("11", "12"):
        src = f"title: P\ncover: no\ncontents: no\npage-numbers: no\nfont-size: {size}\n---\n\n:::squared\nheight: 60mm\n:::\n\n:::lined\nheight: 40mm\nmargin: no\n:::\n"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            doc = build_pdf(src, folder)
            xs, ys = set(), set()
            for item in doc[0].get_drawings():
                for part in item["items"]:
                    if part[0] == "l":
                        a, b = part[1], part[2]
                        if abs(a.x - b.x) < 0.01 and abs(a.y - b.y) > 50:
                            xs.add(round(a.x, 2))
                        if abs(a.y - b.y) < 0.01 and abs(a.x - b.x) > 300:
                            ys.add(round(a.y, 2))
            doc.close()
        steps = sorted(round(b - a, 2) for a, b in zip(sorted(xs), sorted(xs)[1:]))
        check(steps and abs(steps[len(steps) // 2] - 5 * 72 / 25.4) < 0.15, f"squared paper at font size {size} should be 5 mm: {steps[:5]}")
        gaps = sorted(round(b - a, 2) for a, b in zip(sorted(ys), sorted(ys)[1:]))
        check(any(abs(gap - 8 * 72 / 25.4) < 0.15 for gap in gaps), f"lined paper at font size {size} should be 8 mm apart: {gaps[:8]}")


def test_names_are_unique():
    from lib.kits import KITS

    mine, others = set(), set()
    for kit in KITS:
        names = set(getattr(kit, "DIRS", ()))
        (mine if kit.__module__.split(".")[-1].startswith("forms") else others).update(names)
    check(not mine & others, f"block names used by another kit: {sorted(mine & others)}")
    ids = [item["id"] for item in blocks()]
    check(set(ids) == mine, f"every engine block needs an Insert entry and the reverse: {sorted(set(ids) ^ mine)}")
    shared = set()
    for file in sorted((ROOT / "studio").glob("kit-*.js")):
        if file.name in KIT_FILES or file.name == "kit-bundle.js":
            continue
        shared |= {kind for kind in ids if re.search(rf"kind:\s*'{kind}'", file.read_text(encoding="utf-8"))}
    check(not shared, f"Insert entries clash with another kit: {sorted(shared)}")


def test_text_follows_house_rules():
    files = [ROOT / "studio" / "kit-forms.js", ROOT / "engine" / "css" / "forms.css", ROOT / "ai" / "parts" / "kits" / "forms.md", *sorted((ROOT / "engine" / "lib" / "kits").glob("forms*.py"))]
    for file in files:
        raw = file.read_bytes()
        check("\u2014" not in raw.decode("utf-8"), f"{file.name} uses an em dash")
        if file.suffix in {".js", ".py", ".css"}:
            check(all(byte < 128 for byte in raw), f"{file.name} should write special characters as escapes")
            check(raw.count(b"\n") == raw.count(b"\r\n"), f"{file.name} should use CRLF line endings")
            check(not re.search(rb"^\s*(#|//|/\*)", raw, re.M), f"{file.name} should have no comments")


def test_row_editors_round_trip():
    found = blocks()
    kinds = [[item["id"], item["lines"]] for item in found if item["body"]]
    out = json.loads(subprocess.run(["node", "-e", ROWS, json.dumps(kinds)], cwd=HERE.parent, capture_output=True, text=True, check=True).stdout)
    normal = lambda lines: [line.replace("\u2019", "'").strip() for line in lines if line.strip()]
    problems = []
    for entry in out:
        if entry["kind"] == "cryptogram":
            continue
        if entry.get("missing") or entry.get("fallback"):
            problems.append(f"{entry['kind']}: no row editor")
            continue
        if normal(entry["before"]) != normal(entry["first"]):
            problems.append(f"{entry['kind']}: changed {entry['before']} -> {entry['first']}")
        if entry["raw"]:
            problems.append(f"{entry['kind']}: kept as raw text {entry['raw']}")
    check(not problems, "\n".join(problems))
    for entry in out:
        if entry.get("edited"):
            _, report = compile_src(HEAD + "\n".join(entry["edited"]) + "\n")
            check(not report.errors, f"{entry['kind']} after adding a row should build: {report.errors}")


def test_offered_in_insert_and_found_by_words(app):
    app.fresh()
    app.settled(60)
    found = app.js(
        """((terms) => {
      const items = typeof insertItems === 'function' ? insertItems() : TEMPLATES;
      const mine = ['boxfields', 'crossword', 'lined', 'cloze'].map((id) => items.find((item) => item.id === id)).map((item) => item ? item.group : null);
      const hits = {};
      Object.keys(terms).forEach((term) => {
        const list = typeof insertFind === 'function' ? insertFind(items, term, 8) : items.filter((item) => `${item.label} ${item.words}`.toLowerCase().includes(term));
        hits[term] = list.map((item) => item.label);
      });
      return { mine, hits };
    })(%s)"""
        % json.dumps(SEARCH)
    )
    check(found["mine"] == ["Forms", "Puzzles", "Paper", "Worksheets"], f"the blocks should be offered in their groups: {found['mine']}")
    missed = {term: hits for term, hits in found["hits"].items() if SEARCH[term] not in hits[:5]}
    check(not missed, f"search should find the blocks by everyday words: {missed}")


def test_panels_round_trip_and_show_real_controls(app):
    app.fresh()
    app.settled(60)
    found = app.js(
        """((list) => {
      const bad = [];
      const out = {};
      list.forEach((item) => {
        const model = parseBlock(item.id, item.lines);
        S.panel = { range: { id: `t-${item.id}`, start: 1, end: item.lines.length, kind: item.id, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${item.id}: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        if (panel.querySelector('.row label[title]')) bad.push(`${item.id}: raw key row`);
        if (item.body && item.id !== 'cryptogram' && (!panel.querySelector('.data-sec') || panel.querySelector('.data-lost'))) bad.push(`${item.id}: no row editor`);
        out[item.id] = serializeBlock(S.panel.model);
      });
      S.panel = null;
      closePanel();
      return { bad, out };
    })(%s)"""
        % json.dumps(blocks())
    )
    check(not found["bad"], f"panels should show real controls: {found['bad']}")
    for item in blocks():
        before, _ = compile_src(HEAD + "\n".join(item["lines"]) + "\n")
        after, report = compile_src(HEAD + "\n".join(found["out"][item["id"]]) + "\n")
        check(before == after and not report.errors, f"{item['id']}: the panel changed what prints: {found['out'][item['id']]}")


def test_inserted_blocks_draw_on_the_page(app):
    app.fresh()
    app.settled(60)
    for kind in ("tickboxes", "crossword", "sudoku", "signin"):
        app.caret_to_paragraph("Newcomen")
        app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === {json.dumps(kind)})); 0")
        time.sleep(0.6)
        app.js("closePanel && closePanel(); 0")
    app.settled(90)
    check(not app.js("(S.errors || []).length"), f"new blocks should not be problems: {app.js('S.errors')}")
    for kind in ("tickboxes", "crossword", "sudoku", "signin"):
        check(app.js(f"S.source.includes(':::{kind}')"), f"{kind} should be in the document")
    drawn = app.js("[...document.querySelectorAll('.fb[data-kind=sudoku] .fb-crop, .fb[data-kind=signin] .fb-crop')].length")
    check(drawn >= 2, f"the sudoku and the sign-in sheet should draw on the page: {drawn}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


PLAIN = [
    test_every_block_starts_empty_without_problems,
    test_bad_options_are_plain_problems,
    test_generated_puzzles_are_valid,
    test_word_search_takes_many_words_a_file_and_chosen_directions,
    test_same_seed_prints_the_same_puzzle,
    test_names_are_unique,
    test_text_follows_house_rules,
    test_row_editors_round_trip,
    test_every_block_builds_and_prints_its_text,
    test_paper_is_exact_to_the_millimetre,
]
BROWSER = [
    test_offered_in_insert_and_found_by_words,
    test_panels_round_trip_and_show_real_controls,
    test_inserted_blocks_draw_on_the_page,
]


def main():
    words = [word.lower() for word in sys.argv[1:]]
    chosen = lambda test: not words or any(word in test.__name__ for word in words)
    failed = passed = 0
    for test in [test for test in PLAIN if chosen(test)]:
        started = time.time()
        try:
            test()
            passed += 1
            print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)")
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {error}")
    browser = [test for test in BROWSER if chosen(test)]
    if browser:
        app = App()
        try:
            for test in browser:
                started = time.time()
                try:
                    test(app)
                    passed += 1
                    print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)")
                except AssertionError as error:
                    failed += 1
                    print(f"  FAIL  {test.__name__}  {error}")
        finally:
            app.close()
    print(f"{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
