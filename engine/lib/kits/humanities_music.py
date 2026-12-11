import math
import re

from . import FIGURE_KEYS
from .drawing import accent_of, tint
from .humanities_charts import figure
from .humanities_svg import FS, HAIR, INK, MUTE, choice, circle, deep, key_value, line, options, path, rect, svg, text
from ..util import css_length, suggest

W = 520.0
LETTERS = "CDEFGAB"
NATURAL = [0, 2, 4, 5, 7, 9, 11]
SHARP, FLAT = "♯", "♭"
GUITAR = {
    "C": "x32010", "C7": "x32310", "Cmaj7": "x32000", "Cadd9": "x32033", "Cm": "x35543",
    "D": "xx0232", "D7": "xx0212", "Dm": "xx0231", "Dm7": "xx0211", "Dsus2": "xx0230", "Dsus4": "xx0233", "Dmaj7": "xx0222",
    "E": "022100", "E7": "020100", "Em": "022000", "Em7": "022030", "Esus4": "022200",
    "F": "133211", "Fmaj7": "xx3210", "Fm": "133111",
    "G": "320003", "G7": "320001", "Gm": "355333",
    "A": "x02220", "A7": "x02020", "Am": "x02210", "Am7": "x02010", "Asus2": "x02200", "Asus4": "x02230", "Amaj7": "x02120",
    "B": "x24442", "B7": "x21202", "Bm": "x24432", "Bb": "x13331",
}
UKULELE = {
    "C": "0003", "C7": "0001", "Cm": "0333", "Cmaj7": "0002",
    "D": "2220", "D7": "2223", "Dm": "2210",
    "E": "4442", "E7": "1202", "Em": "0432",
    "F": "2010", "F7": "2313", "Fm": "1013",
    "G": "0232", "G7": "0212", "Gm": "0231",
    "A": "2100", "A7": "0100", "Am": "2000", "Am7": "0000",
    "B": "4322", "B7": "2322", "Bm": "4222", "Bb": "3211",
}
TUNINGS = {"guitar": 6, "ukulele": 4}
SCALES = {
    "major": ([0, 2, 4, 5, 7, 9, 11], [0, 1, 2, 3, 4, 5, 6], 0),
    "ionian": ([0, 2, 4, 5, 7, 9, 11], [0, 1, 2, 3, 4, 5, 6], 0),
    "natural minor": ([0, 2, 3, 5, 7, 8, 10], [0, 1, 2, 3, 4, 5, 6], 5),
    "minor": ([0, 2, 3, 5, 7, 8, 10], [0, 1, 2, 3, 4, 5, 6], 5),
    "aeolian": ([0, 2, 3, 5, 7, 8, 10], [0, 1, 2, 3, 4, 5, 6], 5),
    "harmonic minor": ([0, 2, 3, 5, 7, 8, 11], [0, 1, 2, 3, 4, 5, 6], 5),
    "melodic minor": ([0, 2, 3, 5, 7, 9, 11], [0, 1, 2, 3, 4, 5, 6], 5),
    "dorian": ([0, 2, 3, 5, 7, 9, 10], [0, 1, 2, 3, 4, 5, 6], 1),
    "phrygian": ([0, 1, 3, 5, 7, 8, 10], [0, 1, 2, 3, 4, 5, 6], 2),
    "lydian": ([0, 2, 4, 6, 7, 9, 11], [0, 1, 2, 3, 4, 5, 6], 3),
    "mixolydian": ([0, 2, 4, 5, 7, 9, 10], [0, 1, 2, 3, 4, 5, 6], 4),
    "locrian": ([0, 1, 3, 5, 6, 8, 10], [0, 1, 2, 3, 4, 5, 6], 6),
    "major pentatonic": ([0, 2, 4, 7, 9], [0, 1, 2, 4, 5], 0),
    "pentatonic": ([0, 2, 4, 7, 9], [0, 1, 2, 4, 5], 0),
    "minor pentatonic": ([0, 3, 5, 7, 10], [0, 2, 3, 4, 6], 5),
    "blues": ([0, 3, 5, 6, 7, 10], [0, 2, 3, 3, 4, 6], 5),
    "whole tone": ([0, 2, 4, 6, 8, 10], [0, 1, 2, 3, 4, 5], None),
    "chromatic": (list(range(12)), None, None),
}
MODE_SHIFT = {0: (0, 0), 1: (-1, -2), 2: (-2, -4), 3: (-3, -5), 4: (-4, -7), 5: (2, 3), 6: (1, 1)}
MAJOR_KEYS = {"C", "G", "D", "A", "E", "B", "F#", "C#", "F", "Bb", "Eb", "Ab", "Db", "Gb", "Cb"}
CIRCLE_MAJOR = ["C", "G", "D", "A", "E", "B", "F#/Gb", "Db", "Ab", "Eb", "Bb", "F"]
CIRCLE_MINOR = ["Am", "Em", "Bm", "F#m", "C#m", "G#m", "Ebm/D#m", "Bbm", "Fm", "Cm", "Gm", "Dm"]
CIRCLE_SIGNS = ["", "1#", "2#", "3#", "4#", "5#", "6#/6b", "5b", "4b", "3b", "2b", "1b"]
NOTE = re.compile(r"^([A-Ga-g])(##|bb|x|#|b|♯|♭)?(-?\d)?$")


def pretty(name):
    return name.replace("#", SHARP).replace("b", FLAT) if re.match(r"^[A-G]", name) else name


def pretty_note(letter, accidental):
    return letter + {-2: FLAT * 2, -1: FLAT, 0: "", 1: SHARP, 2: "\U0001d12a"}.get(accidental, "")


def parse_note(token, octave=None):
    found = NOTE.match(token.strip())
    if not found:
        return None
    letter = found.group(1).upper()
    accidental = {"##": 2, "x": 2, "#": 1, SHARP: 1, "b": -1, FLAT: -1, "bb": -2}.get(found.group(2) or "", 0)
    level = int(found.group(3)) if found.group(3) is not None else octave
    return letter, accidental, level


def midi(letter, accidental, level):
    return 12 * (level + 1) + NATURAL[LETTERS.index(letter)] + accidental


def spell(tonic, accidental, intervals, offsets):
    base = LETTERS.index(tonic)
    root = NATURAL[base] + accidental
    notes = []
    for interval, offset in zip(intervals, offsets):
        letter = LETTERS[(base + offset) % 7]
        target = (root + interval) % 12
        shift = (target - NATURAL[LETTERS.index(letter)] + 6) % 12 - 6
        notes.append((letter, shift))
    return notes


def chromatic(tonic, accidental, flats):
    names = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"] if flats else ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    root = (NATURAL[LETTERS.index(tonic)] + accidental) % 12
    out = []
    for step in range(12):
        name = names[(root + step) % 12]
        out.append((name[0], {"#": 1, "b": -1}.get(name[1:], 0)))
    if out[0] != (tonic, accidental):
        out[0] = (tonic, accidental)
    return out


def signature_of(tonic, accidental, mode):
    if mode is None:
        return None, {}
    letters, semis = MODE_SHIFT[mode]
    base = LETTERS.index(tonic)
    letter = LETTERS[(base + letters) % 7]
    target = (NATURAL[base] + accidental + semis) % 12
    shift = (target - NATURAL[LETTERS.index(letter)] + 6) % 12 - 6
    name = letter + {1: "#", -1: "b", 0: ""}.get(shift, "?")
    if name not in MAJOR_KEYS:
        return None, {}
    marks = dict(spell(letter, shift, [0, 2, 4, 5, 7, 9, 11], [0, 1, 2, 3, 4, 5, 6]))
    return name, {key: value for key, value in marks.items() if value}


def abc_note(letter, accidental, level, signature):
    mark = ""
    if signature.get(letter, 0) != accidental:
        mark = {2: "^^", 1: "^", 0: "=", -1: "_", -2: "__"}[accidental]
    body = letter if level <= 4 else letter.lower()
    if level >= 6:
        body += "'" * (level - 5)
    if level <= 3:
        body += "," * (4 - level)
    return mark + body


def scale_abc(spec, clef, octaves, both, names, degrees, keysig, report, where):
    words = spec.strip().split(None, 1)
    note = parse_note(words[0]) if words else None
    kind = (words[1] if len(words) > 1 else "major").strip().lower()
    if note is None:
        report.error(where, f"cannot read the scale '{spec}' (write 'D major' or 'F# harmonic minor')")
        return None
    if kind not in SCALES:
        report.error(where, f"unknown scale '{kind}'{suggest(kind, SCALES)}")
        return None
    tonic, accidental, _ = note
    intervals, offsets, mode = SCALES[kind]
    flats = accidental < 0 or tonic == "F"
    notes = chromatic(tonic, accidental, flats) if offsets is None else spell(tonic, accidental, intervals, offsets)
    if any(abs(a) > 1 for _, a in notes) and kind != "chromatic":
        report.warn(where, f"{spec} needs double sharps or flats")
    name, signature = signature_of(tonic, accidental, mode) if keysig else (None, {})
    centre = {"treble": 71, "bass": 50, "alto": 60, "tenor": 57}[clef]
    start = min((midi(tonic, accidental, level) for level in range(1, 7)), key=lambda pitch: abs(pitch + 6 * octaves - centre))

    def run(spelled, steps, marks_):
        out = []
        for octave in range(octaves):
            for (letter, acc), interval, mark in zip(spelled, steps, marks_):
                out.append((letter, acc, start + 12 * octave + interval, mark))
        top = "8" if len(steps) == 7 and degrees else marks_[0]
        out.append((spelled[0][0], spelled[0][1], start + 12 * octaves, top))
        return out

    def marks_of(steps, letters_):
        if letters_ is None:
            return [""] * len(steps)
        major = [0, 2, 4, 5, 7, 9, 11]
        return [{-1: FLAT, 1: SHARP}.get(step - major[offset], "") + str(offset + 1) for step, offset in zip(steps, letters_)]

    sequence = run(notes, intervals, marks_of(intervals, offsets))
    if both:
        back = sequence
        if kind == "melodic minor":
            steps, letters_, _ = SCALES["natural minor"]
            back = run(spell(tonic, accidental, steps, letters_), steps, marks_of(steps, letters_))
        sequence = sequence + back[-2::-1]
    tokens, labels = [], []
    for letter, acc, pitch, mark in sequence:
        level = (pitch - acc - NATURAL[LETTERS.index(letter)]) // 12 - 1
        tokens.append(abc_note(letter, acc, level, signature))
        labels.append((mark or "*") if degrees else pretty_note(letter, acc))
    body = " ".join(tokens) + " |]"
    words_line = "w: " + " ".join(labels) if names or degrees else ""
    return f"K:{name or 'C'} clef={clef}\n" + body + ("\n" + words_line if words_line else "")


def musicscale(doc, body, line_):
    keys = FIGURE_KEYS | {"clef", "octaves", "direction", "names", "degrees", "signature", "notes"}
    opts, rest = options(doc, body, line_, keys)
    clef = choice(doc, opts, "clef", ("treble", "bass", "alto", "tenor"), "treble", line_.where)
    octaves = int(opts.number("octaves", 1) or 1)
    if octaves not in (1, 2):
        doc.report.error(line_.where, "octaves must be 1 or 2")
        octaves = 1
    both = choice(doc, opts, "direction", ("up", "both"), "up", line_.where) == "both"
    degrees = opts.flag("degrees", False)
    names = opts.flag("names", not degrees)
    keysig = opts.flag("signature", True)
    length = choice(doc, opts, "notes", ("whole", "half", "quarter"), "whole", line_.where)
    specs = [ln for ln in rest]
    if not specs:
        doc.report.error(line_.where, "musicscale needs a scale per line, like 'D major' or 'A harmonic minor'")
        return
    unit = {"whole": "1", "half": "1/2", "quarter": "1/4"}[length]
    face = re.sub(r"[^A-Za-z0-9 -]", "", doc.cfg.get("font", "Cambria")).strip() or "serif"
    wrap, classes, margin = doc.layout(opts, line_)
    width = css_length(opts.get("width") or ("40%" if wrap else "100%"), doc.report, line_.where) or "100%"
    staves = []
    for ln in specs:
        made = scale_abc(ln.text.strip(), clef, octaves, both, names, degrees, keysig, doc.report, ln.where)
        if not made:
            continue
        source = f'X:1\nM:none\nL:{unit}\n%%vocalfont "{face}" 13\n{made}\n'
        index = len(doc.jobs)
        doc.jobs.append({"kind": "music", "source": source, "width": width, "line": ln.where})
        title = ln.text.strip()
        title = title[:1].upper() + title[1:]
        staves.append(f'<div class="hm-scale"><div class="hm-scale-name">{doc.inline(title, ln)}</div><!--@SVG:{index}@--></div>')
    if not staves:
        return
    anchor, cap, _ = doc.caption("fig", opts, line_)
    source_line = doc.source_line(opts, line_)
    opts.finish(keys)
    doc.emit(f'<figure class="fig science hm-staff{classes}" id="{anchor}" style="width:{width};{margin}">{"".join(staves)}{cap}{source_line}</figure>')


def frets_of(shape, strings):
    shape = shape.strip()
    tokens = re.split(r"[\s,]+", shape) if re.search(r"[\s,]", shape) else list(shape)
    if len(tokens) != strings:
        return None
    out = []
    for token in tokens:
        token = token.lower()
        if token in {"x", "-"}:
            out.append(None)
        elif token.isdigit() and int(token) <= 24:
            out.append(int(token))
        else:
            return None
    return out


def draw_chord(parts, x, y, name, frets, fingers, accent):
    strings = len(frets)
    gap = 12.0 if strings == 6 else 14.0
    span = gap * (strings - 1)
    rows = 5 if strings == 6 else 4
    fret_h = 15.0
    used = [f for f in frets if f]
    base = 1
    if used and max(used) > rows:
        base = min(used)
    top = y + 34
    parts.append(text(x + span / 2, y + 12, pretty(name), FS + 1, "middle", "bold"))
    for k in range(rows + 1):
        yy = top + k * fret_h
        parts.append(line(x, yy, x + span, yy, INK if k else INK, 3.2 if k == 0 and base == 1 else 0.9))
    for s in range(strings):
        xx = x + s * gap
        parts.append(line(xx, top, xx, top + rows * fret_h, INK, 0.9))
        value = frets[s]
        if value is None:
            d = 3.2
            parts.append(line(xx - d, top - 11 - d, xx + d, top - 11 + d, INK, 1.1) + line(xx - d, top - 11 + d, xx + d, top - 11 - d, INK, 1.1))
        elif value == 0:
            parts.append(circle(xx, top - 11, 3.4, "none", INK, 1.1))
    if base > 1:
        parts.append(text(x - 7, top + fret_h * 0.5 + 4, f"{base}fr", FS - 3, "end", fill=MUTE))
    low = min(used) if used else 0
    barre = [s for s, value in enumerate(frets) if value == low and low > 0]
    if (len(barre) >= 3 or (len(barre) == 2 and barre[-1] - barre[0] >= 3)) and all(frets[s] is not None and frets[s] >= low for s in range(barre[0], barre[-1] + 1)):
        row = low - base
        yy = top + (row + 0.5) * fret_h
        parts.append(rect(x + barre[0] * gap - 4.6, yy - 4.6, (barre[-1] - barre[0]) * gap + 9.2, 9.2, accent, rx="4.6"))
    else:
        barre = []
    for s, value in enumerate(frets):
        if value and not (barre and value == low and barre[0] <= s <= barre[-1]):
            row = value - base
            if 0 <= row < rows:
                parts.append(circle(x + s * gap, top + (row + 0.5) * fret_h, 4.6, accent))
    if fingers:
        for s, finger in enumerate(fingers[:strings]):
            if finger not in {"0", "x", "-", ""}:
                parts.append(text(x + s * gap, top + rows * fret_h + 13, finger, FS - 3, "middle", fill=MUTE))
    return top + rows * fret_h + (18 if fingers else 6) - y


def chords(doc, body, line_):
    keys = FIGURE_KEYS | {"instrument"}
    opts, rest = options(doc, body, line_, keys)
    instrument = choice(doc, opts, "instrument", tuple(TUNINGS), "guitar", line_.where)
    strings = TUNINGS[instrument]
    library = GUITAR if instrument == "guitar" else UKULELE
    found = []
    for ln in rest:
        stripped = ln.text.strip()
        name, content = key_value(stripped)
        if name is None:
            for word in stripped.split():
                shape = library.get(word.replace(SHARP, "#").replace(FLAT, "b"))
                if shape is None:
                    doc.report.error(ln.where, f"'{word}' is not in the built-in {instrument} chords; write its shape, like '{word}: {'x32010' if strings == 6 else '0003'}'")
                    continue
                found.append((word, frets_of(shape, strings), None))
            continue
        shape, _, finger = content.partition("|")
        frets = frets_of(shape, strings) if shape.strip() else frets_of(library.get(name, ""), strings)
        if frets is None:
            doc.report.error(ln.where, f"'{content or name}' must give {strings} strings, low to high, like '{'x32010' if strings == 6 else '0003'}' (x = not played)")
            continue
        fingers = list(re.sub(r"[\s,]", "", finger)) if finger.strip() else None
        found.append((name, frets, fingers))
    if not found:
        doc.report.error(line_.where, f"chords needs chord names like 'C G Am F' or shapes like 'C: {'x32010' if strings == 6 else '0003'}'")
        return
    accent = accent_of(doc)
    cell = 92.0 if strings == 6 else 80.0
    per = max(1, int(W // cell))
    per = min(per, len(found))
    width = per * cell
    parts, y, height = [], 0.0, 0.0
    for index, (name, frets, fingers) in enumerate(found):
        row, col = divmod(index, per)
        if col == 0 and index:
            y += height + 10
            height = 0.0
        gap = 12.0 if strings == 6 else 14.0
        in_row = min(per, len(found) - row * per)
        x = (per - in_row) * cell / 2 + col * cell + (cell - gap * (strings - 1)) / 2
        height = max(height, draw_chord(parts, x, y, name, frets, fingers, accent))
    total_h = y + height
    share = min(100.0, width / W * 100 * (0.86 if strings == 6 else 0.8) + 4)
    figure(doc, opts, line_, svg(width, total_h + 2, parts, "Chord diagrams"), keys, f"{share:.0f}%")


def piano_range(notes, low, high):
    if low is None:
        low = (min(n[2] for n in notes) // 12) * 12 if notes else 60
    if high is None:
        high = (max(n[2] for n in notes) // 12) * 12 + 11 if notes else 71
        if high - low < 11:
            high = low + 11
    return low, high


def piano(doc, body, line_):
    keys = FIGURE_KEYS | {"from", "to", "names"}
    opts, rest = options(doc, body, line_, keys)
    labelled = opts.flag("names", True)
    bounds = []
    for key in ("from", "to"):
        given = opts.get(key)
        if given:
            note = parse_note(given, 4)
            if note is None:
                doc.report.error(line_.where, f"{key} must be a note like C4")
                bounds.append(None)
            else:
                bounds.append(midi(*note))
        else:
            bounds.append(None)
    boards = []
    for ln in rest:
        name, content = key_value(ln.text.strip())
        if name is None:
            name, content = "", ln.text.strip()
        notes = []
        for token in re.split(r"[\s,]+", content.strip()):
            if not token:
                continue
            note = parse_note(token, 4)
            if note is None:
                doc.report.error(ln.where, f"'{token}' is not a note (write C4, F#4 or Bb3)")
                continue
            notes.append((note[0], note[1], midi(*note)))
        boards.append((name, notes))
    if not boards:
        doc.report.error(line_.where, "piano needs notes like 'C major: C4 E4 G4'")
        return
    all_notes = [n for _, notes in boards for n in notes]
    low, high = piano_range(all_notes, *bounds)
    low -= {1: 1, 3: 1, 6: 1, 8: 1, 10: 1}.get(low % 12, 0)
    high += {1: 1, 3: 1, 6: 1, 8: 1, 10: 1}.get(high % 12, 0)
    whites = [m for m in range(low, high + 1) if m % 12 not in (1, 3, 6, 8, 10)]
    key_w = min(24.0, (W - 4) / len(whites))
    key_h = key_w * 4.6
    black_w, black_h = key_w * 0.6, key_h * 0.62
    accent = accent_of(doc)
    width = key_w * len(whites)
    parts, y = [], 0.0
    for name, notes in boards:
        marked = {n[2]: n for n in notes}
        if name:
            parts.append(text(0, y + 13, name, FS, weight="bold"))
            y += 22
        position = {}
        for index, m in enumerate(whites):
            x = index * key_w
            position[m] = x
            fill = tint(accent, 0.45) if m in marked else "#ffffff"
            parts.append(rect(x, y, key_w, key_h, fill, INK, 0.9))
            if m in marked and labelled:
                letter, acc, _ = marked[m]
                parts.append(text(x + key_w / 2, y + key_h - 8, pretty_note(letter, acc), FS - 2.5, "middle", "bold", fill=deep(accent)))
        for m in range(low, high + 1):
            if m % 12 in (1, 3, 6, 8, 10):
                x = position[m - 1] + key_w - black_w / 2
                fill = accent if m in marked else INK
                parts.append(rect(x, y, black_w, black_h, fill, INK, 0.9))
                if m in marked and labelled:
                    letter, acc, _ = marked[m]
                    parts.append(text(x + black_w / 2, y - 4, pretty_note(letter, acc), FS - 2.5, "middle", "bold", fill=deep(accent)))
        parts.append(line(0, y, width, y, INK, 1.6))
        y += key_h + 14
    share = min(100.0, width / W * 86 + 2)
    figure(doc, opts, line_, svg(width, y - 10, parts, "Keyboard"), keys, f"{share:.0f}%")


def fifths(doc, body, line_):
    keys = FIGURE_KEYS | {"key", "minor", "signatures", "related"}
    opts, _ = options(doc, body, line_, keys)
    marked = (opts.get("key") or "").strip()
    inner = opts.flag("minor", True)
    signs = opts.flag("signatures", True)
    related = opts.flag("related", False)
    opts.finish(keys)
    accent = accent_of(doc)
    spot, minor_spot = None, None
    if marked:
        clean = marked.replace(SHARP, "#").replace(FLAT, "b").strip()
        minor = clean.lower().endswith("m") or clean[:1].islower()
        name = clean[:-1] if clean.lower().endswith("m") else clean
        name = name[:1].upper() + name[1:]
        table = CIRCLE_MINOR if minor else CIRCLE_MAJOR
        for index, entry in enumerate(table):
            options_ = [item.rstrip("m") for item in entry.split("/")]
            if name in options_:
                if minor:
                    minor_spot = index
                else:
                    spot = index
        if spot is None and minor_spot is None:
            doc.report.error(line_.where, f"key '{marked}' is not on the circle (write C, F#, Bb or Am)")
    cx, cy = W / 2, 190.0
    outer, mid, hole = 160.0, 112.0 if inner else 70.0, 70.0
    parts = []
    marked_index = spot if spot is not None else minor_spot

    def sector(r0, r1, index, fill):
        a0, a1 = math.radians(index * 30 - 15), math.radians(index * 30 + 15)
        p = lambda r, a: (cx + r * math.sin(a), cy - r * math.cos(a))
        q1, q2, q3, q4 = p(r1, a0), p(r1, a1), p(r0, a1), p(r0, a0)
        return path(f"M{q1[0]:.2f},{q1[1]:.2f} A{r1},{r1} 0 0 1 {q2[0]:.2f},{q2[1]:.2f} L{q3[0]:.2f},{q3[1]:.2f} A{r0},{r0} 0 0 0 {q4[0]:.2f},{q4[1]:.2f} Z", fill=fill, stroke="none", sw=0)

    if marked_index is not None:
        if related:
            for neighbour in ((marked_index - 1) % 12, (marked_index + 1) % 12):
                parts.append(sector(mid if spot is not None else hole, outer if spot is not None else mid, neighbour, tint(accent, 0.86)))
        if spot is not None:
            parts.append(sector(mid, outer, spot, tint(accent, 0.62)))
        if minor_spot is not None:
            parts.append(sector(hole, mid, minor_spot, tint(accent, 0.62)))
    for radius in (outer, mid, hole) if inner else (outer, hole):
        parts.append(circle(cx, cy, radius, "none", INK, 1.0))
    for index in range(12):
        a = math.radians(index * 30 - 15)
        parts.append(line(cx + hole * math.sin(a), cy - hole * math.cos(a), cx + outer * math.sin(a), cy - outer * math.cos(a), HAIR, 0.8))
    for index in range(12):
        a = math.radians(index * 30)
        r = (outer + mid) / 2
        label = CIRCLE_MAJOR[index]
        bold = "bold" if index == spot else None
        if "/" in label:
            first, second = label.split("/")
            parts.append(text(cx + r * math.sin(a), cy - r * math.cos(a) - 3, pretty(first), FS + 1, "middle", bold))
            parts.append(text(cx + r * math.sin(a), cy - r * math.cos(a) + 12, pretty(second), FS - 1, "middle", bold, fill=MUTE))
        else:
            parts.append(text(cx + r * math.sin(a), cy - r * math.cos(a) + 5, pretty(label), FS + 2, "middle", bold or "bold"))
        if inner:
            r2 = (mid + hole) / 2
            minor_label = CIRCLE_MINOR[index].split("/")[0]
            parts.append(text(cx + r2 * math.sin(a), cy - r2 * math.cos(a) + 4, pretty(minor_label), FS - 1, "middle", "bold" if index == minor_spot else None))
        if signs:
            r3 = outer + 14
            sign = CIRCLE_SIGNS[index].replace("#", SHARP).replace("b", FLAT) or "0"
            parts.append(text(cx + r3 * math.sin(a), cy - r3 * math.cos(a) + 4, sign, FS - 2, "middle", fill=MUTE))
    if inner:
        parts.append(text(cx, cy - 4, "Major outside", FS - 3, "middle", fill=MUTE))
        parts.append(text(cx, cy + 9, "minor inside", FS - 3, "middle", fill=MUTE))
    doc.emit_figure(opts, line_, svg(W, cy + outer + 30, parts, "Circle of fifths"), "kit drawing hm-draw", "62%")
