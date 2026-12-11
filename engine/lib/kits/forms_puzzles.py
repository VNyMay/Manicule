import re
import string
from collections import deque

from .forms import EXERCISE_KEYS, choose, mm, num, page_box, quiet, read, seeded, title_html, used, whole

LETTERS = string.ascii_uppercase
LEVELS = {
    "easy": [(0, 1), (1, 0)],
    "medium": [(0, 1), (1, 0), (1, 1), (-1, 1)],
    "hard": [(0, 1), (1, 0), (1, 1), (-1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1)],
}
SUDOKU = {4: (2, 2), 6: (2, 3), 9: (3, 3)}
CLUES = {4: {"easy": 8, "medium": 6, "hard": 5}, 6: {"easy": 18, "medium": 14, "hard": 11}, 9: {"easy": 38, "medium": 31, "hard": 25}}


def letters_of(word):
    return "".join(ch for ch in word.upper() if ch.isalpha())


def runs_of(word):
    parts = [len(letters_of(part)) for part in re.split(r"[\s-]+", word) if letters_of(part)]
    return ",".join(str(part) for part in parts)


def fits(grid, word, r, c, dr, dc):
    if (r - dr, c - dc) in grid or (r + dr * len(word), c + dc * len(word)) in grid:
        return -1
    crossings = 0
    for i, ch in enumerate(word):
        cell = (r + dr * i, c + dc * i)
        if cell in grid:
            letter, ways = grid[cell]
            if letter != ch or (dr, dc) in ways:
                return -1
            crossings += 1
            continue
        if (cell[0] + dc, cell[1] + dr) in grid or (cell[0] - dc, cell[1] - dr) in grid:
            return -1
    return crossings


def lay(grid, word, r, c, dr, dc):
    for i, ch in enumerate(word):
        cell = (r + dr * i, c + dc * i)
        letter, ways = grid.get(cell, (ch, set()))
        grid[cell] = (letter, ways | {(dr, dc)})


def spots(grid, word):
    for (r, c), (letter, _) in list(grid.items()):
        for i, ch in enumerate(word):
            if ch != letter:
                continue
            for dr, dc in ((0, 1), (1, 0)):
                yield r - dr * i, c - dc * i, dr, dc


def crossword_try(answers, rng, shuffle):
    order = sorted(range(len(answers)), key=lambda k: (-len(answers[k]), rng.random() if shuffle else k))
    if shuffle and len(order) > 2:
        head, rest = order[:1], order[1:]
        rng.shuffle(rest)
        order = head + sorted(rest, key=lambda k: -len(answers[k]) + rng.random() * 3)
    grid, placed = {}, {}
    first = order[0]
    lay(grid, answers[first], 0, 0, 0, 1)
    placed[first] = (0, 0, 0, 1)
    waiting = order[1:]
    for _ in range(3):
        left = []
        for k in waiting:
            best, score = None, -1
            for r, c, dr, dc in spots(grid, answers[k]):
                crossings = fits(grid, answers[k], r, c, dr, dc)
                if crossings <= 0:
                    continue
                rows = [cell[0] for cell in grid] + [r, r + dr * len(answers[k])]
                cols = [cell[1] for cell in grid] + [c, c + dc * len(answers[k])]
                span = (max(rows) - min(rows) + 1) * (max(cols) - min(cols) + 1)
                value = crossings * 40 - span * 0.12 - abs((max(rows) - min(rows)) - (max(cols) - min(cols))) * 1.5 + rng.random()
                if value > score:
                    best, score = (r, c, dr, dc), value
            if best:
                lay(grid, answers[k], *best)
                placed[k] = best
            else:
                left.append(k)
        if not left or len(left) == len(waiting):
            waiting = left
            break
        waiting = left
    return grid, placed


def crossword(answers, rng, tries=80):
    found = {}
    for attempt in range(tries):
        grid, placed = crossword_try(answers, rng, attempt > 0)
        rows = [cell[0] for cell in grid]
        cols = [cell[1] for cell in grid]
        height, width = max(rows) - min(rows) + 1, max(cols) - min(cols) + 1
        crossings = sum(1 for _, ways in grid.values() if len(ways) > 1)
        score = (len(placed), crossings * 3 - height * width * 0.05 - abs(height - width) * 0.5 - max(0, height - width) * 0.8)
        shape = frozenset((r - min(rows), c - min(cols), letter) for (r, c), (letter, _) in grid.items())
        if shape not in found or score > found[shape][0]:
            found[shape] = (score, grid, placed)
    ranked = sorted(found.values(), key=lambda item: item[0], reverse=True)
    top = [item for item in ranked if item[0][0] == ranked[0][0][0] and item[0][1] >= ranked[0][0][1] - 4][:4]
    _, grid, placed = rng.choice(top)
    top = min(cell[0] for cell in grid)
    left = min(cell[1] for cell in grid)
    letters = {(r - top, c - left): letter for (r, c), (letter, _) in grid.items()}
    where = {k: (r - top, c - left, dr, dc) for k, (r, c, dr, dc) in placed.items()}
    return letters, where


def crossword_runs(letters):
    found = set()
    for (r, c) in letters:
        for dr, dc in ((0, 1), (1, 0)):
            if (r - dr, c - dc) in letters or (r + dr, c + dc) not in letters:
                continue
            word, k = "", 0
            while (r + dr * k, c + dc * k) in letters:
                word += letters[(r + dr * k, c + dc * k)]
                k += 1
            found.add((r, c, dr, dc, word))
    return found


def crossword_valid(letters, where, answers):
    wanted = {(r, c, dr, dc, answers[k]) for k, (r, c, dr, dc) in where.items()}
    return crossword_runs(letters) == wanted


def word_search(words, size, directions, rng):
    for grow in range(12):
        side = size + grow
        for _ in range(40):
            grid, where = {}, {}
            for k in sorted(range(len(words)), key=lambda k: -len(words[k])):
                word = words[k]
                options = []
                for dr, dc in directions:
                    rows = range(side) if dr == 0 else range(side - len(word) + 1) if dr > 0 else range(len(word) - 1, side)
                    cols = range(side) if dc == 0 else range(side - len(word) + 1) if dc > 0 else range(len(word) - 1, side)
                    for r in rows:
                        for c in cols:
                            cells = [(r + dr * i, c + dc * i) for i in range(len(word))]
                            if all(grid.get(cell, ch) == ch for cell, ch in zip(cells, word)):
                                shared = sum(1 for cell in cells if cell in grid)
                                options.append((shared, rng.random(), r, c, dr, dc))
                if not options:
                    break
                options.sort(reverse=True)
                pick = options[0] if rng.random() < 0.35 else rng.choice(options)
                _, _, r, c, dr, dc = pick
                for i, ch in enumerate(word):
                    grid[(r + dr * i, c + dc * i)] = ch
                where[k] = (r, c, dr, dc)
            if len(where) == len(words):
                pool = "".join(words) + LETTERS
                for r in range(side):
                    for c in range(side):
                        if (r, c) not in grid:
                            grid[(r, c)] = rng.choice(pool) if rng.random() < 0.3 else rng.choice(LETTERS)
                return side, grid, where
    return None


def sudoku_candidates(grid, n, br, bc, r, c):
    used_here = set(grid[r]) | {grid[k][c] for k in range(n)}
    top, left = r - r % br, c - c % bc
    used_here |= {grid[top + i][left + j] for i in range(br) for j in range(bc)}
    return [v for v in range(1, n + 1) if v not in used_here]


def sudoku_solve(grid, n, br, bc, rng=None, limit=2):
    found = []

    def go():
        best = None
        for r in range(n):
            for c in range(n):
                if not grid[r][c]:
                    options = sudoku_candidates(grid, n, br, bc, r, c)
                    if best is None or len(options) < len(best[2]):
                        best = (r, c, options)
                        if len(options) <= 1:
                            break
            if best and len(best[2]) <= 1:
                break
        if best is None:
            found.append([row[:] for row in grid])
            return len(found) >= limit
        r, c, options = best
        if rng:
            rng.shuffle(options)
        for value in options:
            grid[r][c] = value
            if go():
                grid[r][c] = 0
                return True
            grid[r][c] = 0
        return False

    go()
    return found


def sudoku(n, level, rng):
    br, bc = SUDOKU[n]
    full = sudoku_solve([[0] * n for _ in range(n)], n, br, bc, rng, 1)[0]
    puzzle = [row[:] for row in full]
    cells = [(r, c) for r in range(n) for c in range(n)]
    rng.shuffle(cells)
    clues = n * n
    for r, c in cells:
        if clues <= CLUES[n][level]:
            break
        keep = puzzle[r][c]
        puzzle[r][c] = 0
        if len(sudoku_solve([row[:] for row in puzzle], n, br, bc, None, 2)) != 1:
            puzzle[r][c] = keep
        else:
            clues -= 1
    return puzzle, full


def maze(cols, rows, rng):
    seen = {(0, 0)}
    open_ways = set()
    stack = [(0, 0)]
    while stack:
        r, c = stack[-1]
        nexts = [(r + dr, c + dc) for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0)) if 0 <= r + dr < rows and 0 <= c + dc < cols and (r + dr, c + dc) not in seen]
        if not nexts:
            stack.pop()
            continue
        step = rng.choice(nexts)
        open_ways.add(frozenset(((r, c), step)))
        seen.add(step)
        stack.append(step)
    return open_ways


def maze_path(cols, rows, open_ways):
    start, goal = (0, 0), (rows - 1, cols - 1)
    back = {start: None}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        if cell == goal:
            break
        r, c = cell
        for step in ((r, c + 1), (r + 1, c), (r, c - 1), (r - 1, c)):
            if step not in back and frozenset((cell, step)) in open_ways:
                back[step] = cell
                queue.append(step)
    path, cell = [], goal
    while cell is not None:
        path.append(cell)
        cell = back.get(cell)
    return path[::-1]


def derange(rng):
    order = list(LETTERS)
    while True:
        rng.shuffle(order)
        if all(a != b for a, b in zip(LETTERS, order)):
            return dict(zip(LETTERS, order))


def grid_svg(doc, width, height, inner):
    return (
        f'<svg class="fm-pz-art" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {num(width)} {num(height)}" '
        f'width="{mm(doc, width)}" height="{mm(doc, height)}">{inner}</svg>'
    )


class Kit:
    DIRS = {"crossword", "wordsearch", "scramble", "sudoku", "maze", "cryptogram"}

    def dir_crossword(self, args, body, line):
        keys = EXERCISE_KEYS | {"lengths", "cell"}
        opts, rest = read(self, body, line, keys)
        answers_on = opts.flag("answers", False)
        lengths = opts.flag("lengths", True)
        cell_mm = whole(self, opts, "cell", 8, 5, 14, line)
        top = title_html(self, opts, line)
        entries = []
        for ln in used(rest):
            word, colon, clue = ln.text.strip().partition(":")
            if not colon or not clue.strip():
                self.report.error(ln.where, f"write each entry as 'answer: clue', not '{ln.text.strip()[:40]}'")
                continue
            if len(letters_of(word)) < 2:
                self.report.error(ln.where, f"'{word.strip()}' needs at least two letters")
                continue
            entries.append((word.strip(), clue.strip()))
        rng = seeded(opts, *[f"{a}:{b}" for a, b in entries])
        opts.finish(keys)
        if len(entries) < 2:
            if entries:
                self.report.error(line.where, "a crossword needs at least two answers")
            return
        answers = [letters_of(word) for word, _ in entries]
        letters, where = crossword(answers, rng)
        missing = [entries[k][0] for k in range(len(entries)) if k not in where]
        if missing:
            self.report.warn(line.where, f"could not fit {', '.join(missing)} into the crossword; try fewer or longer words")
        starts = sorted({(r, c) for r, c, _, _ in where.values()})
        number = {cell: k + 1 for k, cell in enumerate(starts)}
        height = max(r for r, _ in letters) + 1
        width = max(c for _, c in letters) + 1
        room = page_box(self)[0]
        cell = min(float(cell_mm), room / width)
        accent = self.cfg.get("accent") or "#1f4e79"
        boxes, marks, shown = [], [], []
        for (r, c), letter in sorted(letters.items()):
            x, y = c * cell, r * cell
            boxes.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(cell)}" height="{num(cell)}"/>')
            if (r, c) in number:
                marks.append(f'<text x="{num(x + cell * 0.08)}" y="{num(y + cell * 0.3)}">{number[(r, c)]}</text>')
            if answers_on:
                shown.append(f'<text x="{num(x + cell / 2)}" y="{num(y + cell * 0.72)}">{letter}</text>')
        art = (
            f'<g fill="#fff" stroke="#141414" stroke-width="0.3">{"".join(boxes)}</g>'
            f'<g font-size="{num(cell * 0.27)}" fill="#141414">{"".join(marks)}</g>'
            f'<g font-size="{num(cell * 0.55)}" text-anchor="middle" fill="{accent}">{"".join(shown)}</g>'
        )
        pad = 0.3
        board = grid_svg(self, width * cell + 2 * pad, height * cell + 2 * pad, f'<g transform="translate({pad} {pad})">{art}</g>')
        lists = []
        for way, name in (((0, 1), "Across"), ((1, 0), "Down")):
            items = sorted((number[(r, c)], k) for k, (r, c, dr, dc) in where.items() if (dr, dc) == way)
            if not items:
                continue
            rows = "".join(
                f'<li><b>{n}</b><span>{self.inline(entries[k][1], line)}' + (f" <em>({runs_of(entries[k][0])})</em>" if lengths else "") + "</span></li>"
                for n, k in items
            )
            lists.append(f'<div class="fm-cw-list"><div class="fm-cw-head">{name}</div><ol>{rows}</ol></div>')
        quiet(self, f'<div class="fm fm-cw">{top}<div class="fm-pz-board">{board}</div><div class="fm-cw-clues">{"".join(lists)}</div></div>')

    def dir_wordsearch(self, args, body, line):
        keys = EXERCISE_KEYS | {"size", "level", "list"}
        opts, rest = read(self, body, line, keys)
        answers_on = opts.flag("answers", False)
        level = choose(self, opts, "level", list(LEVELS), "medium", line)
        listing = opts.flag("list", True)
        top = title_html(self, opts, line)
        shown, words = [], []
        for ln in used(rest):
            for part in re.split(r"\s*,\s*", ln.text.strip()):
                word = letters_of(part)
                if len(word) < 2:
                    if part.strip():
                        self.report.error(ln.where, f"'{part.strip()}' needs at least two letters")
                    continue
                if word not in words:
                    words.append(word)
                    shown.append(part.strip())
        longest = max((len(word) for word in words), default=0)
        total = sum(len(word) for word in words)
        side = whole(self, opts, "size", max(10, longest + 2, int((total * 2.4) ** 0.5) + 1), 5, 30, line)
        rng = seeded(opts, level, *words)
        opts.finish(keys)
        if not words:
            return
        if longest > side:
            self.report.error(line.where, f"the longest word has {longest} letters; size must be at least {longest}")
            side = longest
        made = word_search(words, side, LEVELS[level], rng)
        if made is None:
            self.report.error(line.where, "these words do not fit; use a bigger size or fewer words")
            return
        side, grid, where = made
        if side > 30:
            self.report.error(line.where, "these words need a grid bigger than 30; use fewer words")
            return
        cell = min(7.5, page_box(self)[0] / side)
        accent = self.cfg.get("accent") or "#1f4e79"
        rings = []
        if answers_on:
            for k, (r, c, dr, dc) in where.items():
                end = len(words[k]) - 1
                x1, y1 = (c + 0.5) * cell, (r + 0.5) * cell
                x2, y2 = (c + dc * end + 0.5) * cell, (r + dr * end + 0.5) * cell
                rings.append(f'<line x1="{num(x1)}" y1="{num(y1)}" x2="{num(x2)}" y2="{num(y2)}"/>')
        glyphs = "".join(f'<text x="{num((c + 0.5) * cell)}" y="{num((r + 0.5) * cell + cell * 0.19)}">{grid[(r, c)]}</text>' for r in range(side) for c in range(side))
        art = (
            f'<g stroke="{accent}" stroke-opacity="0.22" stroke-width="{num(cell * 0.74)}" stroke-linecap="round">{"".join(rings)}</g>'
            f'<g font-size="{num(cell * 0.52)}" text-anchor="middle" fill="#141414">{glyphs}</g>'
            f'<rect x="0" y="0" width="{num(side * cell)}" height="{num(side * cell)}" fill="none" stroke="#141414" stroke-width="0.35"/>'
        )
        board = grid_svg(self, side * cell, side * cell, art)
        names = "".join(f"<span>{self.inline(word, line)}</span>" for word in sorted(shown, key=str.casefold)) if listing else ""
        bank = f'<div class="fm-ws-list">{names}</div>' if names else ""
        quiet(self, f'<div class="fm fm-ws">{top}<div class="fm-pz-board">{board}</div>{bank}</div>')

    def dir_scramble(self, args, body, line):
        opts, rest = read(self, body, line, EXERCISE_KEYS)
        answers_on = opts.flag("answers", False)
        top = title_html(self, opts, line)
        entries = []
        for ln in used(rest):
            word, colon, hint = ln.text.strip().partition(":")
            if len(letters_of(word)) < 2:
                self.report.error(ln.where, f"'{word.strip()}' needs at least two letters")
                continue
            entries.append((word.strip(), hint.strip()))
        rng = seeded(opts, *[word for word, _ in entries])
        opts.finish(EXERCISE_KEYS)
        if not entries:
            return
        rows = []
        for index, (word, hint) in enumerate(entries):
            letters = list(letters_of(word))
            for _ in range(30):
                rng.shuffle(letters)
                if "".join(letters) != letters_of(word):
                    break
            said = f'<span class="fm-sc-hint">{self.inline(hint, line)}</span>' if hint else ""
            answer = self.inline(word, line) if answers_on else ""
            rows.append(
                f'<div class="fm-sc-row"><span class="fm-n">{index + 1}.</span><span class="fm-sc-word">{" ".join(letters)}</span>'
                f'<span class="fm-sc-line">{answer}</span>{said}</div>'
            )
        quiet(self, f'<div class="fm fm-sc">{top}{"".join(rows)}</div>')

    def dir_sudoku(self, args, body, line):
        keys = {"level", "size", "count", "answers", "seed"}
        opts, rest = read(self, body, line, keys)
        level = choose(self, opts, "level", ["easy", "medium", "hard"], "medium", line)
        raw = (opts.get("size") or "9").strip()
        n = int(raw) if raw in {"4", "6", "9"} else 9
        if raw not in {"4", "6", "9"}:
            self.report.error(line.where, f"size must be 4, 6 or 9, not '{raw}'")
        count = whole(self, opts, "count", 1, 1, 6, line)
        answers_on = opts.flag("answers", False)
        rng = seeded(opts, "sudoku", level, n, count)
        opts.finish(keys)
        accent = self.cfg.get("accent") or "#1f4e79"
        br, bc = SUDOKU[n]
        cell = {4: 13.0, 6: 11.0, 9: 9.0}[n] if count == 1 else {4: 11.0, 6: 9.5, 9: 8.0}[n]
        boards = []
        for index in range(count):
            puzzle, full = sudoku(n, level, rng)
            side = n * cell
            thin, thick, digits = [], [], []
            for k in range(1, n):
                target = thick if k % bc == 0 else thin
                target.append(f'<line x1="{num(k * cell)}" y1="0" x2="{num(k * cell)}" y2="{num(side)}"/>')
                target = thick if k % br == 0 else thin
                target.append(f'<line x1="0" y1="{num(k * cell)}" x2="{num(side)}" y2="{num(k * cell)}"/>')
            for r in range(n):
                for c in range(n):
                    value = puzzle[r][c] or (full[r][c] if answers_on else 0)
                    if value:
                        tone = "" if puzzle[r][c] else f' fill="{accent}" font-weight="400"'
                        digits.append(f'<text x="{num((c + 0.5) * cell)}" y="{num((r + 0.5) * cell + cell * 0.2)}"{tone}>{value}</text>')
            art = (
                f'<g stroke="#8a8a84" stroke-width="0.2">{"".join(thin)}</g><g stroke="#141414" stroke-width="0.55">{"".join(thick)}</g>'
                f'<rect x="0" y="0" width="{num(side)}" height="{num(side)}" fill="none" stroke="#141414" stroke-width="0.7"/>'
                f'<g font-size="{num(cell * 0.56)}" text-anchor="middle" font-weight="600" fill="#141414">{"".join(digits)}</g>'
            )
            pad = 0.35
            label = f'<div class="fm-sd-no">{index + 1}</div>' if count > 1 else ""
            inner = f'<g transform="translate({pad} {pad})">{art}</g>'
            boards.append(f'<div class="fm-sd-one">{label}{grid_svg(self, side + 2 * pad, side + 2 * pad, inner)}</div>')
        quiet(self, f'<div class="fm fm-sd{" many" if count > 1 else ""}">{"".join(boards)}</div>')

    def dir_maze(self, args, body, line):
        keys = {"size", "rows", "answers", "seed", "labels"}
        opts, rest = read(self, body, line, keys)
        cols = whole(self, opts, "size", 15, 4, 60, line)
        rows = whole(self, opts, "rows", cols, 4, 80, line)
        answers_on = opts.flag("answers", False)
        labels = opts.flag("labels", True)
        rng = seeded(opts, "maze", cols, rows)
        opts.finish(keys)
        width_room, height_room = page_box(self)
        cell = min(9.0, width_room / cols, (height_room - 20) / rows)
        ways = maze(cols, rows, rng)
        walls = []
        for r in range(rows + 1):
            run = None
            for c in range(cols + 1):
                closed = c < cols and (r in (0, rows) or frozenset(((r - 1, c), (r, c))) not in ways)
                if r == 0 and c == 0 or r == rows and c == cols - 1:
                    closed = False
                if closed and run is None:
                    run = c
                if not closed and run is not None:
                    walls.append(f'<line x1="{num(run * cell)}" y1="{num(r * cell)}" x2="{num(c * cell)}" y2="{num(r * cell)}"/>')
                    run = None
        for c in range(cols + 1):
            run = None
            for r in range(rows + 1):
                closed = r < rows and (c in (0, cols) or frozenset(((r, c - 1), (r, c))) not in ways)
                if closed and run is None:
                    run = r
                if not closed and run is not None:
                    walls.append(f'<line x1="{num(c * cell)}" y1="{num(run * cell)}" x2="{num(c * cell)}" y2="{num(r * cell)}"/>')
                    run = None
        accent = self.cfg.get("accent") or "#1f4e79"
        route = ""
        if answers_on:
            path = maze_path(cols, rows, ways)
            points = [(0.5 * cell, -0.6 * cell)] + [((c + 0.5) * cell, (r + 0.5) * cell) for r, c in path] + [((cols - 0.5) * cell, (rows + 0.6) * cell)]
            trail = " ".join(f"{num(x)},{num(y)}" for x, y in points)
            route = f'<polyline points="{trail}" fill="none" stroke="{accent}" stroke-width="{num(max(0.5, cell * 0.12))}" stroke-linejoin="round" stroke-linecap="round"/>'
        pad = 6.0 if labels else 1.0
        words = ""
        if labels:
            words = (
                f'<g font-size="3.2" fill="#5d5d58"><text x="{num(cell * 1.15)}" y="-1.6">Start</text>'
                f'<text x="{num((cols - 1.15) * cell)}" y="{num(rows * cell + 4.2)}" text-anchor="end">Finish</text></g>'
            )
        inner = f'<g transform="translate(1 {num(pad)})">{route}<g stroke="#141414" stroke-width="{num(max(0.35, cell * 0.06))}" stroke-linecap="square">{"".join(walls)}</g>{words}</g>'
        board = grid_svg(self, cols * cell + 2, rows * cell + 2 * pad, inner)
        quiet(self, f'<div class="fm fm-mz"><div class="fm-pz-board">{board}</div></div>')

    def dir_cryptogram(self, args, body, line):
        keys = EXERCISE_KEYS | {"hints", "key"}
        opts, rest = read(self, body, line, keys)
        answers_on = opts.flag("answers", False)
        hints = whole(self, opts, "hints", 2, 0, 20, line)
        table = opts.flag("key", True)
        top = title_html(self, opts, line)
        text = " ".join(ln.text.strip() for ln in used(rest))
        rng = seeded(opts, text)
        opts.finish(keys)
        plain = text.upper()
        if not any(ch in LETTERS for ch in plain):
            return
        code = derange(rng)
        present = sorted({ch for ch in plain if ch in LETTERS})
        given = set(rng.sample(present, min(hints, max(0, len(present) - 1))))
        words = []
        for word in plain.split():
            cells = []
            for ch in word:
                if ch in LETTERS:
                    known = ch in given
                    shown = ch if known or answers_on else ""
                    tone = " given" if known else ""
                    cells.append(f'<span class="fm-cg-cell{tone}"><b>{shown}</b><i>{code[ch]}</i></span>')
                else:
                    cells.append(f'<span class="fm-cg-mark">{ch}</span>')
            words.append(f'<span class="fm-cg-word">{"".join(cells)}</span>')
        key_html = ""
        if table:
            back = {v: k for k, v in code.items()}
            slots = []
            for ch in LETTERS:
                source = back[ch]
                shown = source if source in given or answers_on and source in present else ""
                tone = " given" if source in given else ""
                slots.append(f'<span class="fm-cg-cell{tone}"><i>{ch}</i><b>{shown}</b></span>')
            key_html = f'<div class="fm-cg-key">{"".join(slots)}</div>'
        quiet(self, f'<div class="fm fm-cg">{top}<div class="fm-cg-text">{"".join(words)}</div>{key_html}</div>')
