import json
import os
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
ROOT = STUDIO.parent
SITE = ROOT / "site"
APP = SITE / "app"
MASTERS = Path(os.environ.get("MANICULE_BRAND") or ROOT.parent / "Manicule Design" / "brand" / "final2")
SKY = "#1f2660"
SAME = {
    "studio/icon.ico": "icon.ico",
    "studio/icon.png": "png/icon-512.png",
    "studio/brand-mark.svg": "icon.svg",
    "studio/brand-mark.png": "png/brand-mark.png",
    "studio/logo.svg": "icon.svg",
    "studio/hand.png": "png/hand-white.png",
    "studio/launch.webp": "launch/launch.webp",
    "studio/launch-loop.webp": "launch/launch-loop.webp",
    "site/favicon.svg": "favicon.svg",
    "site/favicon-32.png": "png/favicon-32.png",
    "site/apple-touch-icon.png": "png/apple-touch-icon.png",
    "site/img/brand/icon.svg": "icon.svg",
    "site/img/brand/lockup.svg": "lockup.svg",
    "site/img/brand/lockup-white.svg": "lockup-white.svg",
    "site/app/brand-mark.svg": "icon.svg",
    "site/app/brand-mark.png": "png/brand-mark.png",
    "site/app/logo.svg": "icon.svg",
    "site/app/hand.png": "png/hand-white.png",
    "site/app/icon.ico": "icon.ico",
    "site/app/icon.png": "png/icon-512.png",
    "site/app/icons/apple-touch-icon.png": "png/apple-touch-icon.png",
    "site/app/icons/icon-192.png": "png/icon-192.png",
    "site/app/icons/icon-512.png": "png/icon-512.png",
    "site/app/icons/maskable-192.png": "png/maskable-192.png",
    "site/app/icons/maskable-512.png": "png/maskable-512.png",
    "site/app/icons/brand-mark.svg": "icon.svg",
    "site/app/icons/brand-mark.png": "png/brand-mark.png",
}

sys.path.insert(0, str(STUDIO))

from reel import Reel, frame_at


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def stamps_of(path):
    image = Image.open(path)
    out = []
    for index in range(image.n_frames):
        image.seek(index)
        image.load()
        out.append(image.info["timestamp"])
    return out, out[-1] + image.info["duration"]


def test_icons_match_the_masters():
    if not MASTERS.is_dir():
        print(f"        masters not found at {MASTERS}, set MANICULE_BRAND to compare")
        return
    wrong = [name for name, master in SAME.items() if (ROOT / name).read_bytes() != (MASTERS / master).read_bytes()]
    check(not wrong, f"these files differ from the final2 masters: {wrong}")
    page = (SITE / "index.html").read_text(encoding="utf-8")
    check(all(name in page for name in ("img/brand/lockup.svg", "img/brand/lockup-white.svg", "favicon-32.png")), "the site should show the new lockups and favicon")
    check(not (SITE / "img" / "hand.webp").exists(), "the old textured hand should be gone from the site")


def test_icons_are_the_new_mark():
    for name in ("studio/brand-mark.svg", "studio/logo.svg", "site/app/logo.svg"):
        text = (ROOT / name).read_text(encoding="utf-8")
        check('rx="232"' in text and SKY in text and "#323d96" in text, f"{name} should be the navy tile with radius 232")
    sizes = sorted(Image.open(STUDIO / "icon.ico").info["sizes"])
    check(sizes == [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)], f"icon.ico sizes: {sizes}")
    tile = Image.open(STUDIO / "icon.png").convert("RGB").getpixel((256, 120))
    check(tile[2] > tile[0] * 1.8 and max(tile) < 0xA0, f"the tile should be deep navy, got {tile}")
    favicon = (SITE / "favicon.svg").read_text(encoding="utf-8")
    check("#ffe45c" in favicon, "the favicon should carry the yellow stroke")
    hand = Image.open(STUDIO / "hand.png")
    check(hand.size == (264, 161), f"hand.png should be the 264 wide traced hand, got {hand.size}")


def test_web_app_wears_the_new_identity():
    manifest = json.loads((APP / "manifest.webmanifest").read_text(encoding="utf-8"))
    check(manifest["background_color"] == SKY and manifest["theme_color"] == SKY, f"manifest colours: {manifest['background_color']} {manifest['theme_color']}")
    html = (APP / "index.html").read_text(encoding="utf-8")
    splash = re.search(r'<div id="bootSplash"[^>]*>(.*?)</div>', html, re.S)
    check(splash and splash.group(1).startswith("<svg") and "<img" not in splash.group(1), "the boot screen should be the inline lockup, not a picture")
    check('class="bs-pen"' in splash.group(1) and "calc(1 - var(--boot,0))" in html, "the pen underline should follow --boot")
    check("linear-gradient(162deg,#191f4c 0%,#252e74 58%,#36429c 100%)" in html, "the boot screen should be the launch sky")
    check(f'name="theme-color" content="{SKY}"' in html, "the theme colour should be the tile navy")
    check("boot-intro" in html, "the boot screen should hold until the intro has played")
    shots = sorted((APP / "splash").glob("*.png"))
    check(len(shots) == 44, f"there should be 44 startup images, found {len(shots)}")
    still = Image.open(APP / "splash" / "1170x2532.png").convert("RGB")
    check(still.getpixel((10, 10))[2] < 0x70 and still.crop((0, 1100, 1170, 1300)).getextrema()[0][1] == 255, "the startup image should be the sky with the white lockup")


def test_reels_are_the_new_launch():
    intro, length = stamps_of(STUDIO / "launch.webp")
    check(Image.open(STUDIO / "launch.webp").size == (1120, 680), "the intro reel is 1120 x 680")
    check(len(intro) == 72 and length == 1466, f"the intro should be 72 frames over 1466 ms, got {len(intro)} over {length}")
    loop, length = stamps_of(STUDIO / "launch-loop.webp")
    check(len(loop) == 59 and length == 1900, f"the loop should be 59 frames over 1900 ms, got {len(loop)} over {length}")


def test_splash_picks_frames_by_timestamp():
    for name, loops in (("launch.webp", False), ("launch-loop.webp", True)):
        stamps, length = stamps_of(STUDIO / name)
        reel = Reel(STUDIO / name)
        counted = 0
        for elapsed in range(0, length * 2, 7):
            index, frame = reel.at(elapsed, loop=loops)
            at = elapsed % length if loops else elapsed
            want = max(i for i, stamp in enumerate(stamps) if stamp <= at)
            check(index == want, f"{name} at {elapsed} ms showed frame {index}, the frame due is {want}")
            counted += index != min(len(stamps) - 1, int(at / 1000 * 60))
        check(loops or counted > 40, f"{name}: timestamps and the old count / 60 rule should disagree")
        check(reel.length == length, f"{name} length {reel.length}")
    check(Reel(STUDIO / "launch-loop.webp").at(1500, loop=True)[0] == 58, "the loop holds its last frame from 966 ms to 1900 ms")
    check(frame_at([0, 66, 83], 65) == 0 and frame_at([0, 66, 83], 66) == 1 and frame_at([0, 66, 83], 500) == 2, "frame_at picks the last frame at or before the time")
    reel = Reel(STUDIO / "launch.webp")
    direct = Image.open(STUDIO / "launch.webp")
    for elapsed in (0, 300, 301, 820, 1465, 5000):
        index, frame = reel.at(elapsed)
        direct.seek(index)
        check(not ImageChops.difference(frame, direct.convert("RGB")).getbbox(), f"frame {index} at {elapsed} ms should be the decoded frame")
    check(reel.done(1466) and not reel.done(1465), "the intro ends at 1466 ms")


def test_desktop_splash_uses_the_reels():
    source = (ROOT / "Manicule.pyw").read_text(encoding="utf-8")
    body = source[source.index("def splash():") : source.index("def main():")]
    check('Reel(STUDIO / "launch.webp")' in body and 'Reel(STUDIO / "launch-loop.webp")' in body, "the splash should play the intro then the loop")
    check("* 60" not in body and "/ 60" not in body, "frames must not be picked by count / 60")
    check("round(560 * scale), round(340 * scale)" in body and 'bg="#1f2660"' in body and "0x4C1F19" in body, "the splash is 560 x 340 on the tile navy")
    check("round(268 * scale)" in body and "#c3c8e6" in body.lower(), "the status note sits at y 268 in the soft white")
    check("create_line" not in body, "the old track and moving line are gone")


TESTS = [
    test_icons_match_the_masters,
    test_icons_are_the_new_mark,
    test_web_app_wears_the_new_identity,
    test_reels_are_the_new_launch,
    test_splash_picks_frames_by_timestamp,
    test_desktop_splash_uses_the_reels,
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
