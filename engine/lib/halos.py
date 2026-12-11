import html
import re

HALOED = re.compile(r"<text\b([^>]*\bpaint-order\s*=\s*\"stroke\"[^>]*)>(.*?)</text>", re.S)
SVG_SIZE = re.compile(r"<svg\b[^>]*\bstyle=\"[^\"]*font-size:\s*([\d.]+)px", re.S)
TAG = re.compile(r"<[^>]+>")


def attribute(attrs, name, default=None):
    found = re.search(rf'(?<![\w-]){name}\s*=\s*"([^"]*)"', attrs)
    return found.group(1) if found else default


def number(text, default):
    try:
        return float(str(text).split()[0])
    except (TypeError, ValueError, IndexError):
        return default


def plain_attrs(attrs):
    for name in ("stroke", "stroke-width", "stroke-linejoin", "paint-order", "stroke-opacity"):
        attrs = re.sub(rf'\s(?<![\w-]){name}\s*=\s*"[^"]*"', "", attrs)
    return attrs


def backing(attrs, inner, size):
    x, y = number(attribute(attrs, "x"), None), number(attribute(attrs, "y"), None)
    if x is None or y is None:
        return ""
    size = number(attribute(attrs, "font-size"), size)
    words = html.unescape(TAG.sub("", inner)).replace("​", "")
    if not words.strip():
        return ""
    bold = attribute(attrs, "font-weight", "") in {"bold", "600", "700", "800", "900"}
    width = len(words) * size * (0.6 if bold else 0.54)
    pad = number(attribute(attrs, "stroke-width"), 3) / 2
    anchor = attribute(attrs, "text-anchor", "start")
    left = x - (width / 2 if anchor == "middle" else width if anchor == "end" else 0) - pad
    top = y - size * 0.8 - pad
    turn = attribute(attrs, "transform")
    fill = attribute(attrs, "stroke", "#ffffff")
    spin = f' transform="{turn}"' if turn else ""
    return f'<rect x="{left:.2f}" y="{top:.2f}" width="{width + 2 * pad:.2f}" height="{size * 1.08 + 2 * pad:.2f}" fill="{fill}"{spin}/>'


def settle_svg(svg):
    found = SVG_SIZE.search(svg)
    base = float(found.group(1)) if found else 11.0
    return HALOED.sub(lambda m: backing(m.group(1), m.group(2), base) + f"<text{plain_attrs(m.group(1))}>{m.group(2)}</text>", svg)


def settle(markup):
    if "paint-order" not in markup:
        return markup
    return re.sub(r"<svg\b.*?</svg>", lambda m: settle_svg(m.group(0)) if "paint-order" in m.group(0) else m.group(0), markup, flags=re.S)
