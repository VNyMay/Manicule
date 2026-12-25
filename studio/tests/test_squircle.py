import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
ROOT = STUDIO.parent
APP = ROOT / "site" / "app"
RADIUS = re.compile(r"(?<![\w-])border-radius\s*:\s*([^;}]*)")
SHAPE = re.compile(r"(?<![\w-])corner-shape\s*:\s*([^;}]*)")
TOKEN = re.compile(r"^var\(--corner-(2xs|xs|s|m|l|xl|2xl|3xl|4xl|max)\)$")
SCALE = ["2xs", "xs", "s", "m", "l", "xl", "2xl", "3xl", "4xl", "max"]
PAPER = re.compile(
    r"\.flow-doc|\.pg-sheet|\.flow-sheet|\.flow-page-sheet|(^|[\s,>])\.fb(?![\w-])|\.fb::|\.fb-(frame|wait|info|cap|size|math|starter)|\.fcall-|\.fchip"
    r"|\.home-stack|\.home-sheet|\.home-tile-page|(?<!as-list )button\.sheet|\.feel-page|\.pb-sheet|\.sview-paper|\.theme-sheet|\.ch-paper|\.word::|\.hit\b|\.hit\.sel"
    r"|\bimg\b|\.sheet-(glide|guide|ghost|grip|table)|div\.sheet\b|\.lift-ghost|\.flow-ghost|\.ev-page|\.pf-fi(?![\w-])|\.ins-marker|\.marquee|\.page-drop|\.brand \.logo"
)
DRAWN = {".home-hello i::before", ":is(.nf-day, .nf-cell).on::after"}
COPIES = {"shell.js": "getComputedStyle(row)", "ui.js": "getComputedStyle(target)", "feel.js": "getComputedStyle(target)"}


def blank(text):
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def rules():
    for path in sorted(STUDIO.glob("*.css")):
        text = blank(path.read_text(encoding="utf-8"))
        for block in re.finditer(r"([^{}]*)\{([^{}]*)\}", text):
            sel = " ".join(block.group(1).split())
            if not sel or sel.startswith("@"):
                continue
            body = block.group(2)
            radius = RADIUS.findall(body)
            if radius:
                line = text.count("\n", 0, block.start(2)) + 1
                yield f"{path.name}:{line} {sel[:70]}", sel, radius[-1].strip(), [s.strip() for s in SHAPE.findall(body)]


def parts(value):
    return re.findall(r"var\([^)]*\)|calc\((?:[^()]|\([^()]*\))*\)|\S+", value.replace("!important", "").strip())


def px(part):
    m = re.fullmatch(r"([\d.]+)px", part)
    return float(m.group(1)) if m else None


def is_pill(part):
    return part == "50%" or (px(part) or 0) >= 999


def is_flat(part):
    return part == "0" or (px(part) is not None and px(part) < 3)


def kind(sel, value):
    bare = value.replace("!important", "").strip()
    if bare in ("0", "0px", "initial", "unset"):
        return "flat"
    if bare == "inherit":
        return "inherit"
    if PAPER.search(sel) or "sheet-ui" in bare or sel in DRAWN:
        return "paper"
    pieces = parts(bare)
    if all(is_flat(p) for p in pieces):
        return "flat"
    if all(is_pill(p) for p in pieces):
        return "pill"
    return "widget"


def expand(pieces):
    return (pieces * 4)[:4] if len(pieces) == 1 else pieces if len(pieces) == 4 else [pieces[0], pieces[1], pieces[0], pieces[1]] if len(pieces) == 2 else [pieces[0], pieces[1], pieces[2], pieces[1]]


def test_tokens_follow_the_approved_squircle_scale():
    text = (STUDIO / "studio.css").read_text(encoding="utf-8")
    root = re.search(r":root\s*\{([^}]*)\}", text).group(1)
    assert re.search(r"--corner-shape:\s*squircle;", root), "studio.css :root should set --corner-shape: squircle"
    sizes = []
    for name in SCALE:
        m = re.search(rf"--corner-{re.escape(name)}:\s*([\d.]+)px;", root)
        assert m, f"--corner-{name} is missing from studio.css :root"
        sizes.append(float(m.group(1)))
    assert sizes == sorted(sizes) and len(set(sizes)) == len(sizes), f"the corner scale should grow step by step: {sizes}"
    assert sizes[-1] == 40, "large surfaces cap at 40px"
    assert abs(sizes[SCALE.index("m")] - 8 * 1.7) < 1 and abs(sizes[SCALE.index("l")] - 10 * 1.7) < 1, "controls grow by 1.7 like the approved mock-up"


def test_every_rounded_widget_is_a_squircle_token():
    bad = []
    seen = 0
    for where, sel, value, shapes in rules():
        what = kind(sel, value)
        important = "!important" in value
        if what in ("flat", "paper"):
            continue
        seen += 1
        if not shapes:
            bad.append(f"{where}: no corner-shape next to border-radius {value}")
            continue
        shape = shapes[-1]
        if ("!important" in shape) != important:
            bad.append(f"{where}: corner-shape and border-radius differ in !important")
        shape_parts = expand(parts(shape))
        if what == "inherit":
            if shape.replace("!important", "").strip() != "inherit":
                bad.append(f"{where}: inherited radius needs corner-shape: inherit")
            continue
        if what == "pill":
            if any(p != "round" for p in shape_parts):
                bad.append(f"{where}: a full pill keeps corner-shape: round, got {shape}")
            continue
        for corner, shape_part in zip(expand(parts(value)), shape_parts):
            if is_flat(corner):
                continue
            if is_pill(corner):
                if shape_part != "round":
                    bad.append(f"{where}: pill corner {corner} should be round")
                continue
            if not (TOKEN.match(corner) or (corner.startswith("calc(") and "var(--corner-" in corner)):
                bad.append(f"{where}: {corner} should be a --corner-* token")
            if shape_part != "var(--corner-shape)":
                bad.append(f"{where}: corner {corner} should use corner-shape: var(--corner-shape), got {shape_part}")
    assert seen > 400, f"only {seen} rounded rules found: the parser lost the stylesheets"
    assert not bad, f"{len(bad)} rounded rules are not squircle tokens:\n" + "\n".join(bad[:40])


def test_paper_keeps_its_plain_corners():
    bad = []
    for where, sel, value, shapes in rules():
        if kind(sel, value) == "paper" and any("squircle" in s or "--corner-shape" in s for s in shapes):
            bad.append(where)
        if kind(sel, value) == "paper" and "--corner-" in value:
            bad.append(where)
    assert not bad, "pages, thumbnails, images and paper must keep their corners:\n" + "\n".join(bad)


def test_highlights_copy_the_corner_shape():
    bad = []
    for name, source in COPIES.items():
        text = (STUDIO / name).read_text(encoding="utf-8")
        for m in re.finditer(r"(\w+)\.style\.borderRadius = [^\n]*\n([^\n]*)", text):
            if not re.search(rf"\b{m.group(1)}\.style\.cornerShape = (?:{re.escape(source)}|look)\.cornerShape", m.group(2)):
                bad.append(f"{name}: {m.group(0).splitlines()[0].strip()}")
    assert not bad, "a highlight that copies a radius must copy the corner shape too:\n" + "\n".join(bad)


def test_web_app_carries_the_same_stylesheets():
    if not APP.is_dir():
        return
    stale = [path.name for path in sorted(STUDIO.glob("*.css")) if (APP / path.name).is_file() and (APP / path.name).read_bytes().replace(b"\r\n", b"\n").replace(b"url('/Manicule/app/", b"url('/") != path.read_bytes().replace(b"\r\n", b"\n")]
    assert not stale, f"site/app has old copies of: {stale}"


TESTS = [
    test_tokens_follow_the_approved_squircle_scale,
    test_every_rounded_widget_is_a_squircle_token,
    test_paper_keeps_its_plain_corners,
    test_highlights_copy_the_corner_shape,
    test_web_app_carries_the_same_stylesheets,
]


def main():
    words = sys.argv[1:]
    failed = 0
    ran = 0
    for test in TESTS:
        if words and not any(word in test.__name__ for word in words):
            continue
        ran += 1
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
        except Exception as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {error}", flush=True)
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
