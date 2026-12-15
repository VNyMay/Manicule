import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import webp_out

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent / "studio"
SOURCE = STUDIO / "previews"
OUT = SOURCE / "thumbs"
BOX = (480, 360)
QUALITY = 80
MOST_UP = 1.6
WIDEST = 1500
STRIP = 1000
TALLEST = 1125
TALL = 1.45
WHOLE = {"masthead", "letterhead", "quotation", "invoice", "receipt"}
DRAWN = {"divider"}
CLOSE = {"code": 640, "pseudocode": 700, "definition": 720, "sql": 700, "annotated": 760, "codecompare": 700}
INK = (34, 34, 34)
SOFT = (150, 150, 146)
FAINT = (205, 205, 200)
PROSE = (
    "The harbour keeper wrote in the logbook every night, and the harbour master read it each morning. "
    "Ships came in on the tide and the town grew along the quay. By 1850 the mills had moved closer to the water, "
    "where coal arrived by barge and cloth left by rail. Rents rose, the old market moved inland, and new streets "
    "of brick houses filled the fields behind the church."
)

IDS = """
const fs = require('fs');
const out = new Function(fs.readFileSync('blocks.js', 'utf8') + '; return TEMPLATES')().map((t) => t.id);
const later = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push(k.kind));
for (const f of fs.readdirSync('.').filter((f) => /^kit-(?!bundle).*\\.js$/.test(f))) {
  try {
    new Function('registerKit', 'TEMPLATES', 'BLOCKS', fs.readFileSync(f, 'utf8'))(registerKit, later, { map: true });
  } catch (error) {
    process.stderr.write(`${f}: ${error.message}\\n`);
  }
}
later.forEach((t) => out.push(t.id));
process.stdout.write(JSON.stringify([...new Set(out)]));
"""


def template_ids():
    return json.loads(subprocess.run(["node", "-e", IDS], cwd=STUDIO, capture_output=True, text=True, check=True).stdout)


def font(size, style=""):
    names = {"": ("cambria.ttc", "georgia.ttf"), "i": ("cambriai.ttf", "georgiai.ttf"), "b": ("cambriab.ttf", "georgiab.ttf")}[style]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def paper(image):
    pixels = np.asarray(image.convert("RGB")).copy()
    pixels[(pixels > 244).all(axis=2)] = 255
    return pixels


def ink_of(pixels):
    return (255 - pixels.min(axis=2)) > 14


def bounds(ink):
    rows = np.flatnonzero(ink.any(axis=1))
    cols = np.flatnonzero(ink.any(axis=0))
    if not len(rows):
        return None
    return cols[0], rows[0], cols[-1] + 1, rows[-1] + 1


def gap(counts, low, high):
    low, high = max(0, low), min(high, len(counts))
    if high <= low:
        return high, False
    floor = counts[low:high].min()
    best, run, start = None, 0, low
    for at in range(low, high):
        if counts[at] <= floor:
            if run == 0:
                start = at
            run += 1
            if not best or run >= best[0]:
                best = (run, start)
        else:
            run = 0
    if not best or (floor > 0 and best[0] < 6):
        return None, False
    return best[1] + best[0] // 2, floor == 0 and best[0] >= 12


def spans(rows):
    found, start = [], None
    for at, filled in enumerate(rows):
        if filled and start is None:
            start = at
        elif not filled and start is not None:
            found.append((start, at))
            start = None
    if start is not None:
        found.append((start, len(rows)))
    return found


def wordy(ink):
    rows = ink.any(axis=1)
    bands = [end - start for start, end in spans(rows)]
    return len(bands) >= 4 and float(np.median(bands)) < 90 and max(bands) < max(130, len(rows) * 0.22) and sum(bands) > len(rows) * 0.35


def centred(ink, left, right, far_left, far_right, band):
    cols = np.flatnonzero(ink[band[0] : band[1], far_left:far_right].any(axis=0))
    if not len(cols) or band[1] - band[0] >= 60:
        return False
    first, last = far_left + cols[0], far_left + cols[-1]
    inset = first - far_left > (far_right - far_left) * 0.15
    return inset and (first < left or last >= right)


def captionless(ink, left, top, right, bottom, far_left, far_right):
    bands = [(top + a, top + b) for a, b in spans(ink[top:bottom, far_left:far_right].any(axis=1))]
    if len(bands) < 3:
        return top, bottom
    if centred(ink, left, right, far_left, far_right, bands[0]):
        bands = bands[1:]
    if len(bands) >= 3 and centred(ink, left, right, far_left, far_right, bands[-1]):
        bands = bands[:-1]
    return bands[0][0], bands[-1][1]


def window(ink, left, top, right, bottom, limit):
    area = ink[top:bottom, left:right]
    wide = right - left
    rules = area.sum(axis=1) > wide * 0.6
    weight = area[~rules].sum(axis=0).astype(np.int64)
    total = np.concatenate([[0], np.cumsum(weight)])

    def score(start):
        return total[start + limit] - total[start]

    starts = [0, (wide - limit) // 2, wide - limit]
    best = 0
    for start in starts[1:]:
        if score(start) > score(best) * 4:
            best = start
    cols = area.sum(axis=0)
    edge = {}
    begin, end = best, best + limit
    if begin > 0:
        at, clean = gap(cols, begin - limit // 10, begin + limit // 10)
        begin = at if at is not None else begin
        edge["left"] = not clean
    if end < wide:
        at, clean = gap(cols, end - limit // 4, end)
        end = at if at is not None else end
        edge["right"] = not clean
    return left + begin, left + end, edge


def cut(ink, box, whole=False, close=0):
    left, top, right, bottom = box
    far_left, far_right = left, right
    wide, tall = right - left, bottom - top
    limit_w = wide
    tallest = TALLEST
    if tall < wide * 0.55 and not whole:
        limit_w = int(min(WIDEST, max(STRIP, tall * 1.9)))
    texty = not whole and wordy(ink[top:bottom, left:right])
    if texty:
        limit_w = min(limit_w, STRIP)
        tallest = int(STRIP * 0.8)
    if close:
        limit_w = min(limit_w, close)
    edge = {}
    if wide > limit_w:
        left, right, edge = window(ink, left, top, right, bottom, limit_w)
        wide = right - left
        if edge:
            top, bottom = captionless(ink, left, top, right, bottom, far_left, far_right)
            tall = bottom - top
    limit_h = min(tallest, max(wide if texty or close else int(wide * TALL), 1))
    if tall > limit_h:
        rows = ink[top:bottom, left:right].sum(axis=1)
        at, clean = gap(rows, int(limit_h * 0.6), limit_h)
        bottom = top + (at if at is not None else limit_h)
        edge["bottom"] = not clean
    edge = {side for side, soft in edge.items() if soft}
    inner = bounds(ink[top:bottom, left:right])
    if inner:
        new_left = left if "left" in edge else left + inner[0]
        new_right = right if "right" in edge else left + inner[2]
        new_bottom = bottom if "bottom" in edge else top + inner[3]
        left, right, top, bottom = new_left, new_right, top + inner[1], new_bottom
    return (left, top, right, bottom), edge


def fade(part, edge):
    part = part.astype(np.float32)
    tall, wide = part.shape[:2]
    span_w, span_h = max(8, int(wide * 0.16)), max(8, int(tall * 0.16))
    if "right" in edge:
        part += (255 - part) * np.clip((np.arange(wide) - (wide - span_w)) / span_w, 0, 1)[None, :, None]
    if "left" in edge:
        part += (255 - part) * np.clip((span_w - np.arange(wide)) / span_w, 0, 1)[None, :, None]
    if "bottom" in edge:
        part += (255 - part) * np.clip((np.arange(tall) - (tall - span_h)) / span_h, 0, 1)[:, None, None]
    return part.round().astype(np.uint8)


def frame(pixels, box, edge):
    left, top, right, bottom = box
    part = fade(pixels[top:bottom, left:right], edge)
    wide, tall = right - left, bottom - top
    margin = max(4, round(max(wide, tall) * 0.06))
    canvas = Image.new("RGB", (wide + margin * 2, tall + margin * 2), "white")
    canvas.paste(Image.fromarray(part), (margin, margin))
    return canvas


def fit(image):
    scale = min(BOX[0] / image.width, BOX[1] / image.height, MOST_UP)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image.resize(size, Image.LANCZOS)


def shaped(image, whole=False, close=0):
    pixels = paper(image)
    ink = ink_of(pixels)
    box = bounds(ink)
    if not box:
        return fit(Image.fromarray(pixels))
    return fit(frame(pixels, *cut(ink, box, whole, close)))


def wrap(draw, text, face, width):
    words, lines, line = text.split(), [], ""
    for word in words:
        probe = f"{line} {word}".strip()
        if draw.textlength(probe, font=face) <= width:
            line = probe
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


def prose(draw, left, top, width, count, size=30, gap=1.5, text=PROSE, last=True):
    face = font(size)
    lines = wrap(draw, text, face, width)[:count]
    step = round(size * gap)
    for index, line in enumerate(lines):
        y = top + index * step
        words = line.split()
        full = index < len(lines) - 1 or not last
        if full and len(words) > 1:
            room = width - sum(draw.textlength(w, font=face) for w in words)
            space = room / (len(words) - 1)
            x = left
            for word in words:
                draw.text((x, y), word, fill=INK, font=face)
                x += draw.textlength(word, font=face) + space
        else:
            draw.text((left, y), line, fill=INK, font=face)
    return top + len(lines) * step


def dashed(draw, y, left, right, dash=14, gap=10, fill=SOFT, width=2):
    x = left
    while x < right:
        draw.line([x, y, min(x + dash, right), y], fill=fill, width=width)
        x += dash + gap


def page(draw, box, fill="white"):
    draw.rectangle(box, fill=fill, outline=SOFT, width=2)


def drawn(kind):
    image = Image.new("RGB", (800, 600), "white")
    draw = ImageDraw.Draw(image)
    w, h = image.size
    left, right = 60, w - 60
    if kind == "pagebreak":
        prose(draw, left, 40, right - left, 4)
        dashed(draw, 300, left, right)
        label = font(22, "i")
        tag = "Page break"
        span = draw.textlength(tag, font=label) + 24
        draw.rectangle([w / 2 - span / 2, 286, w / 2 + span / 2, 314], fill="white")
        draw.text((w / 2, 300), tag, fill=SOFT, font=label, anchor="mm")
        prose(draw, left, 360, right - left, 4, text=PROSE[180:] + " " + PROSE)
    elif kind == "spacer":
        prose(draw, left, 40, right - left, 3)
        for y in (200, 400):
            dashed(draw, y, left, right, 8, 8, FAINT)
        draw.line([w / 2, 214, w / 2, 386], fill=SOFT, width=3)
        draw.polygon([(w / 2 - 11, 230), (w / 2 + 11, 230), (w / 2, 210)], fill=SOFT)
        draw.polygon([(w / 2 - 11, 370), (w / 2 + 11, 370), (w / 2, 390)], fill=SOFT)
        draw.text((w / 2 + 22, 300), "12 mm", fill=SOFT, font=font(24, "i"), anchor="lm")
        prose(draw, left, 420, right - left, 3, text=PROSE[180:] + " " + PROSE)
    elif kind == "blank":
        page(draw, [110, 40, 370, 400])
        prose(draw, 140, 70, 200, 10, size=17, gap=1.45)
        draw.text((240, 380), "1", fill=SOFT, font=font(16), anchor="mm")
        page(draw, [430, 40, 690, 400])
        draw.text((560, 380), "2", fill=SOFT, font=font(16), anchor="mm")
    elif kind in ("landscape-start", "landscape-end"):
        tall_box, wide_box = [60, 50, 300, 390], [340, 110, 740, 390]
        if kind == "landscape-end":
            tall_box, wide_box = [500, 50, 740, 390], [60, 110, 460, 390]
        page(draw, tall_box)
        prose(draw, tall_box[0] + 26, tall_box[1] + 26, tall_box[2] - tall_box[0] - 52, 13, size=16, gap=1.45)
        page(draw, wide_box)
        x0, y0, x1 = wide_box[0] + 28, wide_box[1] + 34, wide_box[2] - 28
        face = font(17)
        heads = ["Year", "Q1", "Q2", "Q3", "Q4", "Total"]
        rows = [["2023", "11", "14", "16", "19", "60"], ["2024", "12", "15", "18", "20", "65"], ["2025", "14", "17", "21", "25", "77"]]
        step = (x1 - x0) / len(heads)
        draw.line([x0, y0 - 8, x1, y0 - 8], fill=INK, width=2)
        for c, head in enumerate(heads):
            draw.text((x0 + c * step + 6, y0), head, fill=INK, font=font(17, "b"))
        draw.line([x0, y0 + 30, x1, y0 + 30], fill=INK, width=1)
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                draw.text((x0 + c * step + 6, y0 + 44 + r * 34), cell, fill=INK, font=face)
        draw.line([x0, y0 + 44 + 3 * 34, x1, y0 + 44 + 3 * 34], fill=INK, width=2)
        prose(draw, x0, y0 + 170, x1 - x0, 2, size=16, gap=1.45)
    elif kind == "divider":
        prose(draw, left, 60, right - left, 4)
        draw.line([left, 300, right, 300], fill=SOFT, width=3)
        prose(draw, left, 350, right - left, 4, text=PROSE[180:] + " " + PROSE)
    elif kind == "numbering":
        prose(draw, left, 40, right - left, 7)
        draw.text((w / 2, 500), "12", fill=INK, font=font(30), anchor="mm")
    elif kind == "watermark":
        prose(draw, left, 40, right - left, 11, size=28, gap=1.55, last=False, text=PROSE + " " + PROSE)
        mark = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(mark).text((w // 2, h // 2), "DRAFT", fill=(196, 70, 64, 96), font=font(190, "b"), anchor="mm")
        mark = mark.rotate(24, resample=Image.BICUBIC)
        image.paste(mark, (0, 0), mark)
    else:
        prose(draw, left, 60, right - left, 8)
    return image


def make(kind, master=None):
    if master is not None and kind not in DRAWN:
        return shaped(master, kind in WHOLE, CLOSE.get(kind, 0))
    return shaped(drawn(kind))


def main():
    import make_previews

    OUT.mkdir(exist_ok=True)
    wanted = set(sys.argv[1:])
    ids = template_ids()
    chosen = [kind for kind in ids if not wanted or kind in wanted]
    built = {kind for kind in make_previews.templates() if kind not in make_previews.SKIP and kind not in DRAWN}
    made, failed = 0, []
    if any(kind in built for kind in chosen):
        for kind, pair, error in make_previews.pictures({kind for kind in chosen if kind in built}):
            if not pair:
                failed.append(f"{kind}: {error}")
                continue
            webp_out.save(make(kind, pair[0]), OUT / f"{kind}.webp", QUALITY)
            made += 1
    for kind in chosen:
        if kind not in built:
            webp_out.save(make(kind), OUT / f"{kind}.webp", QUALITY)
            made += 1
    names = set(ids)
    for old in OUT.glob("*.webp"):
        if old.stem not in names:
            old.unlink()
    total = sum(file.stat().st_size for file in OUT.glob("*.webp"))
    print(f"{made} thumbnails, {total // 1024} KB")
    if failed:
        sys.exit("could not draw: " + "; ".join(failed))


if __name__ == "__main__":
    main()
