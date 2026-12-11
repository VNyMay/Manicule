import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PREVIEWS = ROOT / "studio" / "previews"
THUMBS = PREVIEWS / "thumbs"
sys.path.insert(0, str(ROOT / "engine"))

import make_thumbs


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def grey(path):
    return np.asarray(Image.open(path).convert("L"))


def ring(pixels, width=2):
    return np.concatenate([pixels[:width].ravel(), pixels[-width:].ravel(), pixels[:, :width].ravel(), pixels[:, -width:].ravel()])


def test_every_block_has_a_thumbnail():
    ids = make_thumbs.template_ids()
    missing = [kind for kind in ids if not (THUMBS / f"{kind}.webp").exists()]
    check(not missing, f"run engine/make_thumbs.py, missing: {missing[:12]}")


def test_no_thumbnail_is_mostly_blank():
    blank = []
    for path in sorted(THUMBS.glob("*.webp")):
        ink = float((grey(path) < 235).mean())
        if ink < 0.01:
            blank.append(f"{path.stem} {ink:.3f}")
    check(not blank, f"mostly blank: {blank[:12]}")


def test_nothing_touches_the_edge():
    touching = []
    for path in sorted(THUMBS.glob("*.webp")):
        edge = ring(grey(path))
        if (edge < 235).mean() > 0.001 or edge.mean() < 253:
            touching.append(path.stem)
    check(not touching, f"content or grey paper at the edge: {touching[:12]}")


def test_thumbnails_are_sharp():
    soft = []
    for path in sorted(THUMBS.glob("*.webp")):
        longest = max(Image.open(path).size)
        source = PREVIEWS / path.name
        small = source.exists() and max(Image.open(source).size) < 300
        if longest < 300 and not small:
            soft.append(f"{path.stem} {longest}px")
    check(not soft, f"thumbnails should be made at twice the shown size: {soft[:12]}")


def test_thumbnails_stay_small():
    total = sum(path.stat().st_size for path in THUMBS.glob("*.webp"))
    check(total < 4 * 1024 * 1024, f"thumbnails should stay under 4 MB: {total // 1024} KB")


TESTS = [
    test_every_block_has_a_thumbnail,
    test_no_thumbnail_is_mostly_blank,
    test_nothing_touches_the_edge,
    test_thumbnails_are_sharp,
    test_thumbnails_stay_small,
]


def main():
    only = sys.argv[1:]
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    failed = []
    started = time.time()
    for test in chosen:
        began = time.time()
        try:
            test()
            print(f"  pass  {test.__name__[5:]}  ({time.time() - began:.1f}s)", flush=True)
        except Exception as error:
            failed.append(test.__name__)
            print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
    print(f"\n{len(chosen) - len(failed)} passed, {len(failed)} failed in {time.time() - started:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
