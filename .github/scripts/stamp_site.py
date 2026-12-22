import hashlib
import json
import re
import sys
from pathlib import Path

CODE = {".css", ".js"}
PARTS = r"(?:css|js|webp|png|jpg|svg|mp4|woff2)"
LINK = re.compile(rf"(?<![\w./?=-])((?:\.\.?/)*(?:[\w-]+/)*[\w.-]+\.{PARTS})(?![\w?.])")


def digest(parts):
    total = hashlib.sha256()
    for part in parts:
        total.update(part)
    return total.hexdigest()[:10]


def site_files(site):
    return sorted(path for path in site.rglob("*") if path.is_file() and path.relative_to(site).parts[0] != "app" and path.name != "build.json")


def stamp(site):
    files = site_files(site)
    own = {path: path.read_bytes() for path in files}
    code = digest(own[path] for path in files if path.suffix in CODE)
    marks = {path.resolve(): code if path.suffix in CODE else digest([own[path]]) for path in files}
    build = digest(f"{path.relative_to(site).as_posix()}:".encode() + own[path] for path in files)

    def fix(home):
        def swap(found):
            mark = marks.get((home / found[1]).resolve())
            return f"{found[1]}?v={mark}" if mark else found[1]

        return swap

    for path in files:
        if path.suffix not in CODE | {".html"}:
            continue
        text = own[path].decode("utf-8")
        text = LINK.sub(fix(path.parent), text)
        if path.suffix == ".html":
            text = text.replace("<html ", f'<html data-build="{build}" ', 1)
        path.write_bytes(text.encode("utf-8"))
    (site / "build.json").write_text(json.dumps({"build": build}), encoding="utf-8")
    return build


if __name__ == "__main__":
    print(stamp(Path(sys.argv[1])))
