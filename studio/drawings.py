import contextlib
import itertools
import os
import re
import threading
import uuid

PICTURE = re.compile(r"p([0-9a-f]{40})-(\d{2,3})\.png")
PRINT = re.compile(r"d(\d+)\.pdf")
ASIDE = 6
WINDOWS = 8


class Drawing:
    def __init__(self, number, owner, pdf, keys, sheets, dpi):
        self.number = number
        self.owner = owner
        self.pdf = pdf
        self.keys = tuple(keys)
        self.sheets = tuple(sheets)
        self.dpis = {dpi}


def picture_name(key, dpi):
    return f"p{key}-{dpi}.png"


def put(target, write):
    partial = target.with_name(f".{uuid.uuid4().hex}.part")
    try:
        write(partial)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


class Drawings:
    def __init__(self, work):
        self.work = work
        self.lock = threading.RLock()
        self.ink = threading.Lock()
        self.turns = itertools.count(1)
        self.making = set()
        self.all = {}
        self.shown = {}
        self.gone = {}
        self.aside = []

    def place(self):
        with self.lock:
            number = next(self.turns)
            self.making.add(number)
            return number, self.work() / f"d{number}.pdf"

    def drop(self, number):
        with self.lock:
            self.making.discard(number)
            self.sweep()

    def show(self, page, *numbers):
        with self.lock:
            others = [(key, value) for key, value in self.shown.items() if key != page]
            seen = tuple(number for number in numbers if number in self.all and number > self.gone.get(page, 0))
            self.shown = dict([*others, (page, seen)][-WINDOWS:] if seen else others)
            self.sweep()

    def leave(self, page):
        with self.lock:
            self.gone = dict([*self.gone.items(), (page, next(self.turns))][-WINDOWS * 8 :])
            self.shown.pop(page, None)
            self.sweep()

    def add(self, number, owner, keys, sheets, dpi, page=None, before=0):
        with self.lock:
            self.all[number] = Drawing(number, owner, self.work() / f"d{number}.pdf", keys, sheets, dpi)
            self.making.discard(number)
            if page is None:
                self.aside = [*self.aside, number][-ASIDE:]
                self.sweep()
            else:
                self.show(page, before, number)
            return self.pages(number, dpi)

    def pages(self, number, dpi):
        with self.lock:
            drawing = self.all.get(number)
            if drawing is None:
                return []
            drawing.dpis.add(dpi)
            return [{"url": f"/pages/{picture_name(key, dpi)}", "w": w, "h": h, "label": label} for key, (w, h, label) in zip(drawing.keys, drawing.sheets)]

    def last_of(self, owner):
        with self.lock:
            return max((number for number, drawing in self.all.items() if drawing.owner == owner), default=0)

    def print_of(self, number, mine=None):
        with self.lock:
            drawing = self.all.get(number)
            return None if drawing is None or mine and not mine(drawing.owner) else drawing.pdf.read_bytes()

    def picture(self, name, save):
        match = PICTURE.fullmatch(name)
        if not match:
            return None
        key, dpi = match.group(1), int(match.group(2))
        with self.ink:
            with self.lock:
                file = self.work() / name
                if file.is_file():
                    return file.read_bytes()
                found = next((drawing for drawing in reversed(self.all.values()) if key in drawing.keys and dpi in drawing.dpis), None)
                if found is None:
                    return None
                data, index = found.pdf.read_bytes(), found.keys.index(key)
            import pymupdf

            with pymupdf.open("pdf", data) as doc:
                pixmap = doc[index].get_pixmap(dpi=dpi)
            made = save(pixmap)
            with self.lock:
                if any(key in drawing.keys for drawing in self.all.values()) and not file.is_file():
                    with contextlib.suppress(OSError):
                        put(file, lambda partial: partial.write_bytes(made))
            return made

    def sweep(self):
        with self.lock:
            live = {number for numbers in self.shown.values() for number in numbers} | set(self.aside)
            self.all = {number: drawing for number, drawing in self.all.items() if number in live}
            keys = {key for drawing in self.all.values() for key in drawing.keys}
            for file in self.work().iterdir():
                sheet, picture = PRINT.fullmatch(file.name), PICTURE.fullmatch(file.name)
                old = int(sheet.group(1)) not in live | self.making if sheet else picture and picture.group(1) not in keys
                if old:
                    try:
                        file.unlink(missing_ok=True)
                    except OSError:
                        continue
