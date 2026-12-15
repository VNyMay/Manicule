import shutil
import sys
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image

HERE = Path(__file__).resolve().parent
STARTERS = HERE.parent / "studio" / "starters"
WIDTH = 420
QUALITY = 82
sys.path.insert(0, str(HERE))

import webp_out  # noqa: E402
from build import build  # noqa: E402


def render(source, work):
    essay = work / source.name
    shutil.copyfile(source, essay)
    pdf = work / f"{source.stem}.pdf"
    build(str(essay), str(pdf))
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        zoom = max(WIDTH / page.rect.width, WIDTH * 297 / 210 / page.rect.height)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    webp_out.save(Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples), STARTERS / f"{source.stem}.webp", QUALITY)
    (STARTERS / f"{source.stem}.png").unlink(missing_ok=True)


def main():
    wanted = set(sys.argv[1:])
    failed = []
    with tempfile.TemporaryDirectory() as folder:
        for source in sorted(STARTERS.glob("*.txt")):
            if wanted and source.stem not in wanted:
                continue
            try:
                render(source, Path(folder))
                print(f"made {source.stem}.webp")
            except BaseException as error:
                failed.append(source.stem)
                print(f"failed {source.stem}: {error}")
    if failed:
        sys.exit(f"{len(failed)} starter(s) failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
