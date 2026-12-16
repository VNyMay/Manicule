import re
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
THEMED = {"themes.css"}


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def test_no_texture_film_over_surfaces():
    found = []
    for path in sorted(STUDIO.glob("*.css")):
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), 1):
            if "feTurbulence" in line or re.search(r"var\(--grain[\w-]*\)", line):
                found.append(f"{path.name}:{number}")
    check(not found, f"no grain or noise texture may lie over the app's surfaces: {found}")


def test_default_surfaces_stay_cool_white():
    text = (STUDIO / "themes.css").read_text(encoding="utf-8")
    block = text.split("[data-theme='periwinkle'] {", 1)[1].split("}", 1)[0]
    surfaces = dict(re.findall(r"--(surface|sheet):\s*(#[0-9a-fA-F]{6})", block))
    for name, value in surfaces.items():
        r, g, b = (int(value[i:i + 2], 16) for i in (1, 3, 5))
        check(b >= r and b >= g - 2, f"the default theme's {name} {value} must not lean warm")


def main():
    failed = 0
    for test in (test_no_texture_film_over_surfaces, test_default_surfaces_stay_cool_white):
        try:
            test()
            print(f"  pass  {test.__name__[5:]}")
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__[5:]}  {error}")
    print(f"{2 - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
