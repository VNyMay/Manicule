import re

PATH_PART = re.compile(r"M([\d.]+) ([\d.]+)h([\d.]+)v([\d.]+)h-[\d.]+Z")


def matrix_svg(matrix, border=4, label="QR code"):
    size = len(matrix) + 2 * border
    runs = []
    for y, row in enumerate(matrix):
        x = 0
        while x < len(row):
            if row[x]:
                start = x
                while x < len(row) and row[x]:
                    x += 1
                runs.append(f"M{start + border} {y + border}h{x - start}v1.03h-{x - start}z")
            else:
                x += 1
    return f'<svg viewBox="0 0 {size} {size}" role="img" aria-label="{label}"><path fill="#111111" d="{"".join(runs)}"/></svg>'


def qr_svg(text, error="m"):
    import segno

    return matrix_svg(segno.make(text, error=error, micro=False).matrix, 4)


def physical_mm(size_mm, zoom):
    return f"{size_mm / zoom:.3f}".rstrip("0").rstrip(".") + "mm"


def symbol(kind, value):
    import zxingcpp

    made = zxingcpp.create_barcode(value, getattr(zxingcpp, kind))
    svg = made.to_svg(add_quiet_zones=kind == "ITF14")
    size = re.search(r'<svg width="([\d.]+)" height="([\d.]+)"', svg)
    rects = [tuple(float(n) for n in part) for part in PATH_PART.findall(svg)]
    return made.text, float(size.group(1)), float(size.group(2)), rects
