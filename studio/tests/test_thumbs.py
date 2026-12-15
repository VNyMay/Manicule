import re
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PREVIEWS = ROOT / "studio" / "previews"
THUMBS = PREVIEWS / "thumbs"
STARTERS = ROOT / "studio" / "starters"
PREVIEW_BUDGET = 14 * 1024 * 1024
THUMB_BUDGET = 3.5 * 1024 * 1024
STARTER_BUDGET = 400 * 1024
BIGGEST = (2384, 2420)
SHARP = float(re.search(r"^SHARP = ([\d.]+)", (ROOT / "engine" / "make_previews.py").read_text(encoding="utf-8"), re.M).group(1))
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
        small = source.exists() and max(Image.open(source).size) < 300 * SHARP
        if longest < 300 and not small:
            soft.append(f"{path.stem} {longest}px")
    check(not soft, f"thumbnails should be made at twice the shown size: {soft[:12]}")


def test_thumbnails_stay_small():
    total = sum(path.stat().st_size for path in THUMBS.glob("*.webp"))
    check(total < THUMB_BUDGET, f"thumbnails should stay under {THUMB_BUDGET / 1048576:.1f} MB: {total // 1024} KB")


def webp(path):
    head = path.read_bytes()[:12]
    return head[:4] == b"RIFF" and head[8:12] == b"WEBP"


def test_previews_stay_small():
    total = sum(path.stat().st_size for path in PREVIEWS.glob("*.webp"))
    check(total < PREVIEW_BUDGET, f"block previews should stay under {PREVIEW_BUDGET // 1048576} MB (run engine/make_previews.py): {total // 1024} KB")


def test_previews_fit_the_bigger_view():
    big = [f"{path.stem} {Image.open(path).size}" for path in sorted(PREVIEWS.glob("*.webp")) if Image.open(path).width > BIGGEST[0] or Image.open(path).height > BIGGEST[1]]
    check(not big, f"previews larger than twice the Bigger view waste space: {big[:12]}")
    wrong = [path.stem for path in sorted(PREVIEWS.glob("*.webp")) if not webp(path)]
    check(not wrong, f"previews should be WebP: {wrong[:12]}")


def test_bigger_view_matches_the_preview_scale():
    css = (ROOT / "studio" / "press.css").read_text(encoding="utf-8")
    check(f"var(--wide) * 1px / {SHARP:g})" in css, f"the Bigger view should show previews at the scale make_previews draws them ({SHARP:g})")


def test_previews_keep_their_captions():
    import make_previews

    lost = [f"{ident}: {error}" for ident, pair, error in make_previews.pictures({"table", "mindmap"}) if not pair]
    check(not lost, f"sample captions should be drawn in the previews: {lost}")


def test_starters_are_sharp_webp():
    missing, soft = [], []
    for text in sorted(STARTERS.glob("*.txt")):
        picture = text.with_suffix(".webp")
        if not picture.is_file() or not webp(picture):
            missing.append(text.stem)
        elif Image.open(picture).width < 420:
            soft.append(f"{text.stem} {Image.open(picture).size}")
    check(not missing, f"every starter needs a WebP page (run engine/make_starters.py): {missing}")
    check(not soft, f"starter pages should be at least 420 px wide for the gallery on a 2x screen: {soft}")
    old = [path.name for path in STARTERS.glob("*.png")]
    check(not old, f"old PNG starter pages should be gone: {old}")
    total = sum(path.stat().st_size for path in STARTERS.glob("*.webp"))
    check(total < STARTER_BUDGET, f"starter pages should stay under {STARTER_BUDGET // 1024} KB: {total // 1024} KB")


TESTS = [
    test_every_block_has_a_thumbnail,
    test_no_thumbnail_is_mostly_blank,
    test_nothing_touches_the_edge,
    test_thumbnails_are_sharp,
    test_thumbnails_stay_small,
    test_previews_stay_small,
    test_previews_fit_the_bigger_view,
    test_bigger_view_matches_the_preview_scale,
    test_previews_keep_their_captions,
    test_starters_are_sharp_webp,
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
