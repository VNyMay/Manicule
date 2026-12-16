from bisect import bisect_right

from PIL import Image


def frame_at(stamps, elapsed):
    return max(0, bisect_right(stamps, elapsed) - 1)


class Reel:
    def __init__(self, path):
        self.image = Image.open(path)
        self.count = getattr(self.image, "n_frames", 1)
        self.stamps = []
        self.length = 0
        self.kept = {}

    def read(self, index):
        if index in self.kept:
            return self.kept[index]
        self.image.seek(index)
        self.image.load()
        if index == len(self.stamps):
            self.stamps.append(self.image.info.get("timestamp", 0))
            self.length = self.stamps[-1] + self.image.info.get("duration", 0)
        self.kept = {key: value for key, value in self.kept.items() if key == index - 1}
        self.kept[index] = self.image.convert("RGB")
        return self.kept[index]

    def complete(self):
        return len(self.stamps) == self.count

    def at(self, elapsed, loop=False):
        while not self.complete() and (not self.stamps or self.stamps[-1] <= elapsed):
            self.read(len(self.stamps))
        if loop and self.length and elapsed >= self.length:
            elapsed %= self.length
        index = frame_at(self.stamps, elapsed)
        return index, self.read(index)

    def done(self, elapsed):
        return self.complete() and elapsed >= self.length
