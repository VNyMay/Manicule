import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from lib.parse import COVER_STYLES, compile_text  # noqa: E402

SCHOOL_ONLY = ("Research question", "Your research question", "Candidate number", "Supervisor", "Session")


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def cover(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "Doc.txt"
        path.write_text(text, encoding="utf-8")
        _, _, html, _, report = compile_text(path, text, studio=True)
    start = html.find('<section class="cover')
    return html[start : html.find("</section>", start)] if start >= 0 else ""


def test_blank_covers_show_no_school_fields():
    for style in [item for item in COVER_STYLES if item not in {"free", "image"}]:
        found = cover(f"title: Trip report\ncover: yes\ncover-style: {style}\n---\n\nBody.\n")
        check(found, f"{style}: no cover was drawn")
        shown = [word for word in SCHOOL_ONLY if word in found]
        check(not shown, f"{style}: a new cover shows school-only fields {shown}")


def test_school_fields_still_show_when_filled_in():
    found = cover("title: Steam\nquestion: To what extent did steam matter?\ncandidate: 000000\nsupervisor: Ms Lee\ncover: yes\ncover-style: classic\n---\n\nBody.\n")
    check("Research question" in found and "To what extent" in found, "a filled research question must still show")
    found = cover("title: Steam\ncandidate: 000000\nsupervisor: Ms Lee\ncover: yes\ncover-style: formal\n---\n\nBody.\n")
    check("Candidate number" in found and "000000" in found and "Ms Lee" in found, "filled candidate and supervisor must still show")


def main():
    failed = 0
    for name, test in sorted(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"ok: {name}")
            except AssertionError as error:
                failed += 1
                print(f"FAIL: {name}: {error}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
