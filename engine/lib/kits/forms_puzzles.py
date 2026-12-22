import math
import re
import string
from collections import deque

from ..util import resolve
from .forms import EXERCISE_KEYS, choose, listed, mm, num, page_box, quiet, read, seeded, title_html, used, whole
from .script import FOLD, plural, term, writing
from .script import digits as numerals
from .script import letters_of as script_letters

LETTERS = string.ascii_uppercase
LEVELS = {
    "easy": [(0, 1), (1, 0)],
    "medium": [(0, 1), (1, 0), (1, 1), (-1, 1)],
    "hard": [(0, 1), (1, 0), (1, 1), (-1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1)],
}
WAYS = {
    "right": (0, 1),
    "down": (1, 0),
    "down-right": (1, 1),
    "up-right": (-1, 1),
    "left": (0, -1),
    "up": (-1, 0),
    "up-left": (-1, -1),
    "down-left": (1, -1),
}
WORD_FILE_LIMIT = 200000
SHAPES = ("square", "circle", "diamond", "heart")
POINTED = ("diamond", "heart")
MARKERS = ("#f6d94f", "#f3a6c3", "#a3d99b", "#9bcdf0", "#f6b673", "#c8b4f0")
SUDOKU = {4: (2, 2), 6: (2, 3), 9: (3, 3)}
CLUES = {4: {"easy": 8, "medium": 6, "hard": 5}, 6: {"easy": 18, "medium": 14, "hard": 11}, 9: {"easy": 38, "medium": 31, "hard": 25}}


def letters_of(word, how=None):
    return script_letters(word, how)


def runs_of(word, how=None):
    parts = [len(letters_of(part, how)) for part in re.split(r"[\s-]+", word) if letters_of(part, how)]
    return numerals(",".join(str(part) for part in parts), how) if how else ",".join(str(part) for part in parts)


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


def word_parts(text):
    pieces = [part.strip() for part in re.split(r"[,;\t\u060c\u061b]+", text)]
    if len(pieces) == 1 and len(text.split()) >= 4:
        pieces = text.split()
    return [part for part in pieces if part]


def shape_outline(shape):
    if shape == "circle":
        return [(math.cos(k * math.pi / 180), math.sin(k * math.pi / 180)) for k in range(360)]
    if shape == "diamond":
        return [(0, -1), (1, 0), (0, 1), (-1, 0)]
    if shape == "heart":
        return heart_outline()
    return [(-1, -1), (1, -1), (1, 1), (-1, 1)]


HEART_LOBE = (0.48, -0.44, 0.52)
HEART_TIP = 1.22


def heart_outline():
    cx, cy, radius = HEART_LOBE
    span = math.hypot(cx, HEART_TIP - cy)
    touch = math.atan2(HEART_TIP - cy, -cx) - math.acos(radius / span)
    start = math.atan2(-math.sqrt(radius * radius - cx * cx), -cx)
    right = [(cx + radius * math.cos(start + (touch - start) * k / 90), cy + radius * math.sin(start + (touch - start) * k / 90)) for k in range(91)]
    x0, y0 = right[-1]
    length = math.hypot(x0, HEART_TIP - y0)
    ux, uy = -x0 / length, (HEART_TIP - y0) / length
    turn = math.radians(-6)
    wx, wy = ux * math.cos(turn) - uy * math.sin(turn), ux * math.sin(turn) + uy * math.cos(turn)
    x1, y1 = x0 + ux * length * 0.5, y0 + uy * length * 0.5
    x2, y2 = -wx * length * 0.28, HEART_TIP - wy * length * 0.28
    for k in range(1, 61):
        s = k / 60
        a, b, c, d = (1 - s) ** 3, 3 * s * (1 - s) ** 2, 3 * s * s * (1 - s), s ** 3
        right.append((a * x0 + b * x1 + c * x2, a * y0 + b * y1 + c * y2 + d * HEART_TIP))
    points = right + [(-x, y) for x, y in reversed(right[:-1])]
    top = cy - radius
    middle, half = (HEART_TIP + top) / 2, (HEART_TIP - top) / 2
    return [(x, (y - middle) / half) for x, y in points]


def inside(x, y, outline):
    hit = False
    for (x1, y1), (x2, y2) in zip(outline, outline[1:] + outline[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def shape_cells(shape, side):
    if shape == "square":
        return {(r, c) for r in range(side) for c in range(side)}
    outline = shape_outline(shape)
    return {(r, c) for r in range(side) for c in range(side) if inside((c + 0.5) / side * 2 - 1, (r + 0.5) / side * 2 - 1, outline)}


def tinted(colour, share=0.06):
    found = re.fullmatch(r"#([0-9a-fA-F]{6})", colour.strip())
    if not found:
        return "#f2f4f7"
    parts = [int(found.group(1)[i : i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(255 + (part - 255) * share):02x}" for part in parts)


def word_spots(word, side, directions, grid, rng, allowed=None):
    spans = []
    for dr, dc in directions:
        rows = range(side) if dr == 0 else range(side - len(word) + 1) if dr > 0 else range(len(word) - 1, side)
        cols = range(side) if dc == 0 else range(side - len(word) + 1) if dc > 0 else range(len(word) - 1, side)
        if len(rows) and len(cols):
            spans.append((dr, dc, rows, cols))
    total = sum(len(rows) * len(cols) for _, _, rows, cols in spans)

    def fits(r, c, dr, dc):
        cells = [(r + dr * i, c + dc * i) for i in range(len(word))]
        if allowed is not None and not all(cell in allowed for cell in cells):
            return None
        if all(grid.get(cell, ch) == ch for cell, ch in zip(cells, word)):
            return (sum(1 for cell in cells if cell in grid), rng.random(), r, c, dr, dc)
        return None

    if total > 1200 and spans:
        found = []
        for _ in range(260):
            dr, dc, rows, cols = rng.choice(spans)
            spot = fits(rng.choice(rows), rng.choice(cols), dr, dc)
            if spot:
                found.append(spot)
        if found:
            return found
    return [spot for dr, dc, rows, cols in spans for r in rows for c in cols for spot in [fits(r, c, dr, dc)] if spot]


def word_search(words, size, directions, rng, shape="square", alphabet=LETTERS):
    tries = 40 if len(words) <= 40 else 8
    pointed = shape in POINTED
    if pointed and size % 2 == 0:
        size += 1
    for grow in range(12):
        side = size + grow * (2 if pointed else 1)
        allowed = None if shape == "square" else shape_cells(shape, side)
        for _ in range(tries):
            grid, where = {}, {}
            for k in sorted(range(len(words)), key=lambda k: -len(words[k])):
                word = words[k]
                options = word_spots(word, side, directions, grid, rng, allowed)
                if not options:
                    break
                options.sort(reverse=True)
                pick = options[0] if rng.random() < 0.35 else rng.choice(options)
                _, _, r, c, dr, dc = pick
                for i, ch in enumerate(word):
                    grid[(r + dr * i, c + dc * i)] = ch
                where[k] = (r, c, dr, dc)
            if len(where) == len(words):
                pool = "".join(words) + alphabet
                for r in range(side):
                    for c in range(side):
                        if (r, c) not in grid and (allowed is None or (r, c) in allowed):
                            grid[(r, c)] = rng.choice(pool) if rng.random() < 0.3 else rng.choice(alphabet)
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


def letters_of_text(text, how):
    import unicodedata

    text = unicodedata.normalize("NFC", text).replace("\u0640", "")
    text = "".join(ch for ch in text if unicodedata.category(ch) not in {"Mn", "Me"})
    return text.translate(FOLD).upper() if how.script == "arabic" else text.upper()


def derange(rng, alphabet=LETTERS):
    order = list(alphabet)
    while True:
        rng.shuffle(order)
        if all(a != b for a, b in zip(alphabet, order)):
            return dict(zip(alphabet, order))


def grid_svg(doc, width, height, inner):
    return (
        f'<svg class="fm-pz-art" xmlns="http://www.w3.org/2000/svg" direction="ltr" viewBox="0 0 {num(width)} {num(height)}" '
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
        how = writing(self, *[ln.text.partition(":")[0] for ln in used(rest)])
        entries = []
        for ln in used(rest):
            word, colon, clue = ln.text.strip().partition(":")
            if not colon or not clue.strip():
                self.report.error(ln.where, f"write each entry as 'answer: clue', not '{ln.text.strip()[:40]}'")
                continue
            if len(letters_of(word, how)) < 2:
                self.report.error(ln.where, f"'{word.strip()}' needs at least two letters")
                continue
            entries.append((word.strip(), clue.strip()))
        rng = seeded(opts, *[f"{a}:{b}" for a, b in entries])
        opts.finish(keys)
        if len(entries) < 2:
            if entries:
                self.report.error(line.where, "a crossword needs at least two answers")
            return
        answers = [letters_of(word, how) for word, _ in entries]
        letters, where = crossword(answers, rng)
        missing = [entries[k][0] for k in range(len(entries)) if k not in where]
        if missing:
            self.report.warn(line.where, f"could not fit {', '.join(missing)} into the crossword; try fewer or longer words")
        starts = sorted({(r, c) for r, c, _, _ in where.values()}, key=lambda cell: (cell[0], -cell[1] if how.rtl else cell[1]))
        number = {cell: k + 1 for k, cell in enumerate(starts)}
        height = max(r for r, _ in letters) + 1
        width = max(c for _, c in letters) + 1
        flip = (lambda c: width - 1 - c) if how.rtl else (lambda c: c)
        room = page_box(self)[0]
        cell = min(float(cell_mm), room / width)
        accent = self.cfg.get("accent") or "#1f4e79"
        boxes, marks, shown = [], [], []
        for (r, c), letter in sorted(letters.items()):
            x, y = flip(c) * cell, r * cell
            boxes.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(cell)}" height="{num(cell)}"/>')
            if (r, c) in number:
                spot = f'x="{num(x + cell * 0.92)}" text-anchor="end"' if how.rtl else f'x="{num(x + cell * 0.08)}"'
                marks.append(f'<text {spot} y="{num(y + cell * 0.3)}">{numerals(number[(r, c)], how)}</text>')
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
        for way, name in (((0, 1), term(how, "Across")), ((1, 0), term(how, "Down"))):
            items = sorted((number[(r, c)], k) for k, (r, c, dr, dc) in where.items() if (dr, dc) == way)
            if not items:
                continue
            rows = "".join(
                f'<li><b>{numerals(n, how)}</b><span>{self.inline(entries[k][1], line)}' + (f" <em>({runs_of(entries[k][0], how)})</em>" if lengths else "") + "</span></li>"
                for n, k in items
            )
            lists.append(f'<div class="fm-cw-list"><div class="fm-cw-head">{name}</div><ol>{rows}</ol></div>')
        quiet(self, f'<div class="fm fm-cw"{how.dir}>{top}<div class="fm-pz-board">{board}</div><div class="fm-cw-clues">{"".join(lists)}</div></div>')

    def dir_wordsearch(self, args, body, line):
        keys = EXERCISE_KEYS | {"size", "level", "list", "file", "directions", "shape", "message"} | set(WAYS)
        opts, rest = read(self, body, line, keys)
        answers_on = opts.flag("answers", False)
        level = choose(self, opts, "level", list(LEVELS), "medium", line)
        ways = set(LEVELS[level])
        named = opts.get("directions")
        if named and named.strip():
            picked = [part.strip().lower().replace(" ", "-") for part in re.split(r"[,;\u060c\u061b]+", named) if part.strip()]
            wrong = [part for part in picked if part != "all" and part not in WAYS]
            if wrong:
                self.report.error(line.where, f"directions must be all, or any of {listed(WAYS)}, not '{wrong[0]}'")
            else:
                ways = set(WAYS.values()) if "all" in picked else {WAYS[part] for part in picked}
        for name, way in WAYS.items():
            if opts.get(name) is not None:
                (ways.add if opts.flag(name, False) else ways.discard)(way)
        if not ways:
            self.report.error(line.where, "choose at least one direction for the words")
            ways = set(LEVELS["easy"])
        ways = [way for way in WAYS.values() if way in ways]
        listing = opts.flag("list", True)
        top = title_html(self, opts, line)
        sources = [(ln.where, ln.text.strip()) for ln in used(rest)]
        named_file = opts.get("file")
        if named_file and named_file.strip():
            path = resolve(named_file, self.bases)
            if path is None:
                self.report.error(line.where, f"word file not found: {named_file.strip()}")
            elif path.stat().st_size > WORD_FILE_LIMIT:
                self.report.error(line.where, f"{path.name} is too big for a word list")
            else:
                raw = path.read_bytes()
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw.decode("cp1252", "replace")
                sources += [(line.where, row.strip()) for row in text.splitlines() if row.strip()]
        how = writing(self, *[text for _, text in sources])
        shown, words = [], []
        for where_at, text in sources:
            for part in word_parts(text):
                word = letters_of(part, how)
                if len(word) < 2:
                    self.report.error(where_at, f"'{part}' needs at least two letters")
                    continue
                if word not in words:
                    words.append(word)
                    shown.append(part)
        longest = max((len(word) for word in words), default=0)
        total = sum(len(word) for word in words)
        shape = choose(self, opts, "shape", list(SHAPES), "square", line)
        secret = letters_of(opts.get("message") or "", how)
        need = total * 2.4 + len(secret)
        least = 10 if shape == "square" else 15
        fit = next((n for n in range(least, 41) if len(shape_cells(shape, n)) >= need and n >= longest + 2 and (n % 2 or shape not in POINTED)), 39 if shape in POINTED else 40)
        side = whole(self, opts, "size", fit, 5, 40, line)
        rng = seeded(opts, level, shape, *[f"{dr},{dc}" for dr, dc in ways], *words)
        opts.finish(keys)
        if not words:
            return
        if longest > side:
            self.report.error(line.where, f"the longest word has {longest} letters; size must be at least {longest}")
            side = longest
        made = word_search(words, side, ways, rng, shape, how.alphabet)
        if made is None:
            self.report.error(line.where, "these words do not fit; use a bigger size, more directions or fewer words")
            return
        side, grid, where = made
        if side > 40:
            self.report.error(line.where, "these words need a grid bigger than 40; use more directions or fewer words")
            return
        taken = {(r + dr * i, c + dc * i) for k, (r, c, dr, dc) in where.items() for i in range(len(words[k]))}
        spare = sorted(cell for cell in grid if cell not in taken)
        if secret and len(secret) > len(spare):
            self.report.error(line.where, f"the message has {len(secret)} letters but only {len(spare)} squares are free; shorten it or use a bigger size")
            secret = ""
        for cell, letter in zip(spare, secret):
            grid[cell] = letter
        cell = min(8.0, (page_box(self)[0] - 4) / side)
        accent = self.cfg.get("accent") or "#1f4e79"
        edge = cell * 0.3
        pad = cell * 0.55 if shape == "square" else edge + 0.7
        full = side * cell + pad * 2
        tint = tinted(accent)
        flip = (lambda c: side - 1 - c) if how.rtl else (lambda c: c)
        at = lambda r, c: ((flip(c) + 0.5) * cell + pad, (r + 0.5) * cell + pad)
        if shape == "square":
            frame = f'<rect x="{num(pad * 0.3)}" y="{num(pad * 0.3)}" width="{num(full - pad * 0.6)}" height="{num(full - pad * 0.6)}" rx="{num(cell * 0.55)}" fill="{tint}" stroke="{accent}" stroke-width="0.5"/>'
        else:
            tiles = "".join(f"M{num(flip(c) * cell + pad)} {num(r * cell + pad)}h{num(cell)}v{num(cell)}h{num(-cell)}z" for r, c in sorted(grid))
            frame = (
                f'<path d="{tiles}" fill="{accent}" stroke="{accent}" stroke-width="{num(edge * 2 + 0.55)}" stroke-linejoin="round"/>'
                f'<path d="{tiles}" fill="{tint}" stroke="{tint}" stroke-width="{num(edge * 2 - 0.55)}" stroke-linejoin="round"/>'
            )
        marks = []
        if answers_on:
            for order, (k, (r, c, dr, dc)) in enumerate(sorted(where.items())):
                end = len(words[k]) - 1
                (x1, y1), (x2, y2) = at(r, c), at(r + dr * end, c + dc * end)
                marks.append(f'<line x1="{num(x1)}" y1="{num(y1)}" x2="{num(x2)}" y2="{num(y2)}" stroke="{MARKERS[order % len(MARKERS)]}"/>')
        glyphs = "".join(f'<text x="{num(at(r, c)[0])}" y="{num(at(r, c)[1] + cell * 0.2)}">{letter}</text>' for (r, c), letter in sorted(grid.items()))
        art = (
            frame
            + f'<g stroke-opacity="0.72" stroke-width="{num(cell * 0.7)}" stroke-linecap="round">{"".join(marks)}</g>'
            + f'<g font-size="{num(cell * 0.56)}" font-weight="600" text-anchor="middle" fill="#141414">{glyphs}</g>'
        )
        board = grid_svg(self, full, full, art)
        arrows = []
        for name, (dr, dc) in WAYS.items():
            on = (dr, dc) in ways
            size_ = math.hypot(dr, dc)
            ux, uy = (-dc if how.rtl else dc) / size_, dr / size_
            if not on:
                arrows.append(f'<circle cx="{num(15 + ux * 9)}" cy="{num(15 + uy * 9)}" r="0.9" fill="#c4c4be"/>')
                continue
            x1, y1, x2, y2 = 15 + ux * 5, 15 + uy * 5, 15 + ux * 13, 15 + uy * 13
            hx, hy = x2 - ux * 3.4, y2 - uy * 3.4
            head = f"M{num(hx - uy * 2.2)} {num(hy + ux * 2.2)}L{num(x2)} {num(y2)}L{num(hx + uy * 2.2)} {num(hy - ux * 2.2)}"
            arrows.append(f'<path d="M{num(x1)} {num(y1)}L{num(x2)} {num(y2)}{head}" stroke="{accent}" stroke-width="1.7"/>')
        rose = (
            '<svg class="fm-ws-rose" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 30" width="12mm" height="12mm" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            + "".join(arrows)
            + f'<circle cx="15" cy="15" r="2.6" fill="{accent}"/></svg>'
        )
        count = f'<span class="fm-ws-count"><b>{numerals(len(words), how)}</b> {plural(how, len(words), "word", "words")}</span>'
        head = f'<div class="fm-ws-top">{top or "<span></span>"}<div class="fm-ws-meta">{count}{rose}</div></div>'
        tick = '<i class="on"></i>' if answers_on else "<i></i>"
        names = "".join(f"<span>{tick}{self.inline(word, line)}</span>" for word in sorted(shown, key=str.casefold)) if listing else ""
        bank = f'<div class="fm-ws-list{" many" if len(shown) > 40 else ""}">{names}</div>' if names else ""
        hidden = ""
        if secret:
            raw = (opts.get("message") or "").strip()
            groups = [letters_of(part, how) for part in raw.split() if letters_of(part, how)]
            blanks = "".join('<span class="fm-ws-word">' + "".join(f"<i>{letter if answers_on else ''}</i>" for letter in group) + "</span>" for group in groups)
            said = term(how, "The first {n} letters left over, read row by row, spell").replace("{n}", numerals(len(secret), how))
            hidden = f'<div class="fm-ws-msg"><span>{said}</span><div class="fm-ws-blanks">{blanks}</div></div>'
        quiet(self, f'<div class="fm fm-ws"{how.dir}>{head}<div class="fm-pz-board">{board}</div>{bank}{hidden}</div>')

    def dir_scramble(self, args, body, line):
        opts, rest = read(self, body, line, EXERCISE_KEYS)
        answers_on = opts.flag("answers", False)
        top = title_html(self, opts, line)
        how = writing(self, *[ln.text.partition(":")[0] for ln in used(rest)])
        entries = []
        for ln in used(rest):
            word, colon, hint = ln.text.strip().partition(":")
            if len(letters_of(word, how)) < 2:
                self.report.error(ln.where, f"'{word.strip()}' needs at least two letters")
                continue
            entries.append((word.strip(), hint.strip()))
        rng = seeded(opts, *[word for word, _ in entries])
        opts.finish(EXERCISE_KEYS)
        if not entries:
            return
        rows = []
        for index, (word, hint) in enumerate(entries):
            letters = list(letters_of(word, how))
            for _ in range(30):
                rng.shuffle(letters)
                if "".join(letters) != letters_of(word, how):
                    break
            said = f'<span class="fm-sc-hint">{self.inline(hint, line)}</span>' if hint else ""
            answer = self.inline(word, line) if answers_on else ""
            rows.append(
                f'<div class="fm-sc-row"><span class="fm-n">{numerals(index + 1, how)}.</span><span class="fm-sc-word">{" ".join(letters)}</span>'
                f'<span class="fm-sc-line">{answer}</span>{said}</div>'
            )
        quiet(self, f'<div class="fm fm-sc"{how.dir}>{top}{"".join(rows)}</div>')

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
        how = writing(self)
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
                        digits.append(f'<text x="{num((c + 0.5) * cell)}" y="{num((r + 0.5) * cell + cell * 0.2)}"{tone}>{numerals(value, how)}</text>')
            art = (
                f'<g stroke="#8a8a84" stroke-width="0.2">{"".join(thin)}</g><g stroke="#141414" stroke-width="0.55">{"".join(thick)}</g>'
                f'<rect x="0" y="0" width="{num(side)}" height="{num(side)}" fill="none" stroke="#141414" stroke-width="0.7"/>'
                f'<g font-size="{num(cell * 0.56)}" text-anchor="middle" font-weight="600" fill="#141414">{"".join(digits)}</g>'
            )
            pad = 0.35
            label = f'<div class="fm-sd-no">{numerals(index + 1, how)}</div>' if count > 1 else ""
            inner = f'<g transform="translate({pad} {pad})">{art}</g>'
            boards.append(f'<div class="fm-sd-one">{label}{grid_svg(self, side + 2 * pad, side + 2 * pad, inner)}</div>')
        quiet(self, f'<div class="fm fm-sd{" many" if count > 1 else ""}"{how.dir}>{"".join(boards)}</div>')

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
            how = writing(self)
            words = (
                f'<g font-size="3.2" fill="#5d5d58"><text x="{num(cell * 1.15)}" y="-1.6">{term(how, "Start")}</text>'
                f'<text x="{num((cols - 1.15) * cell)}" y="{num(rows * cell + 4.2)}" text-anchor="end">{term(how, "Finish")}</text></g>'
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
        how = writing(self, text)
        alphabet = how.alphabet
        plain = letters_of_text(text, how)
        if not any(ch in alphabet for ch in plain):
            return
        code = derange(rng, alphabet)
        present = sorted({ch for ch in plain if ch in alphabet})
        given = set(rng.sample(present, min(hints, max(0, len(present) - 1))))
        words = []
        for word in plain.split():
            cells = []
            for ch in word:
                if ch in alphabet:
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
            for ch in alphabet:
                source = back[ch]
                shown = source if source in given or answers_on and source in present else ""
                tone = " given" if source in given else ""
                slots.append(f'<span class="fm-cg-cell{tone}"><i>{ch}</i><b>{shown}</b></span>')
            key_html = f'<div class="fm-cg-key">{"".join(slots)}</div>'
        quiet(self, f'<div class="fm fm-cg"{how.dir}>{top}<div class="fm-cg-text">{"".join(words)}</div>{key_html}</div>')
