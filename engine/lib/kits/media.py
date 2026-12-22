import re
from urllib.parse import urlparse

from .. import codes
from ..inline import attr, escape
from ..util import MM_PX, Options, caption_text, css_length, length_px, paper_size
from . import FIGURE_KEYS
from . import mediatools as mt

PICTURE_KEYS = FIGURE_KEYS | {"src", "alt", "border"}
CROP_KEYS = PICTURE_KEYS | {"ratio", "focus", "zoom", "shape"}
PAGE_KEYS = {"src", "alt", "caption", "id", "source", "focus"}
SIDE_KEYS = PICTURE_KEYS | {"side", "ratio", "focus"}
LABEL_KEYS = PICTURE_KEYS | {"style", "scale"}
PAIR_KEYS = FIGURE_KEYS | {"before", "after", "labels", "ratio", "focus", "style", "alt"}
GRID_KEYS = FIGURE_KEYS | {"cols", "ratio", "layout", "gap", "focus"}
PORTRAIT_KEYS = {"src", "name", "role", "shape", "size", "side", "focus", "quote"}
SHOT_KEYS = PICTURE_KEYS | {"frame", "address", "title"}
LINK_KEYS = {"link", "title", "site", "about", "image", "qr"}
VIDEO_KEYS = {"link", "title", "channel", "length", "image", "qr"}
READING_KEYS = {"qr", "numbers"}
BOOK_KEYS = {"isbn", "title", "author", "publisher", "year", "cover", "barcode"}
POST_KEYS = {"name", "handle", "date", "platform", "link", "image", "qr"}
CODE_KEYS = {"type", "text", "size", "align", "height"}
WIFI_KEYS = {"network", "password", "security", "hidden", "show-password", "label", "size", "align"}
VCARD_KEYS = {"name", "org", "job", "phone", "mobile", "email", "web", "address", "size", "align", "details"}
EVENT_KEYS = {"title", "start", "end", "place", "about", "size", "align"}
ICON_KEYS = {"layout", "size", "colour", "color", "align"}
FLAG_KEYS = {"layout", "size", "names", "align"}
QR_SIZES = {"small": 18, "medium": 26, "large": 36}
CODE_SCALE = {"small": 0.8, "medium": 1.0, "large": 1.5}
ICON_SIZES = {"small": 7, "medium": 10, "large": 14}
FLAG_SIZES = {"small": 7, "medium": 11, "large": 16}
FACE_SIZES = {"small": 18, "medium": 26, "large": 36}
QUIET = {"EAN13": (11, 7), "ISBN": (11, 7), "EAN8": (7, 7), "UPCA": (9, 9), "UPCE": (9, 7), "ITF14": (1, 1)}
SECURITY = {"wpa": "WPA", "wpa2": "WPA", "wpa3": "WPA", "wep": "WEP", "none": "nopass", "open": "nopass", "nopass": "nopass"}
TRACKING = re.compile(r"^(utm_\w+|fbclid|gclid|mc_cid|mc_eid|ref|si|igshid)$", re.I)
LINK_LINE = re.compile(r"^(https?://|www\.)\S+$", re.I)
POINT_LINE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*%?\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*%?\s*\|\s*(.*)$")


def short_link(link, limit=46):
    text = str(link or "").strip()
    parts = urlparse(text if re.match(r"^[a-z][\w+.-]*://", text, re.I) else "https://" + text)
    if parts.scheme in {"mailto", "tel"}:
        return text.split(":", 1)[1]
    host = parts.netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    path = re.sub(r"/(index|default)\.(html?|php|aspx?)$", "/", parts.path).rstrip("/")
    query = [part for part in parts.query.split("&") if part and not TRACKING.match(part.split("=")[0])]
    if query and len(host + path) < 30:
        path += "?" + "&".join(query)
    shown = host + path
    if len(shown) > limit:
        keep = limit - len(host) - 2
        shown = host + (path[: max(keep, 8)].rstrip("/-_") + "\u2026" if keep > 8 else "/\u2026")
    return shown


def wrap_words(text, chars):
    words, lines, current = text.split(), [], ""
    for word in words:
        if current and len(current) + 1 + len(word) > chars:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    return lines or [""]


class Kit:
    DIRS = {
        "crop",
        "banner",
        "fullpage",
        "sidecap",
        "labelled",
        "beforeafter",
        "photogrid",
        "portrait",
        "screenshot",
        "linkcard",
        "videocard",
        "readinglist",
        "bookcard",
        "socialpost",
        "barcode",
        "wifi",
        "vcard",
        "eventqr",
        "icons",
        "flags",
    }
    PIP = [("zxingcpp", "zxing-cpp", False), ("segno", "segno", False)]

    def media_opts(self, body, line, keys):
        head, rest = self.split_options(body, known=keys)
        return Options.parse(head, self.report, line.where), rest

    def media_choice(self, opts, key, allowed, default, line):
        value = (opts.get(key) or default).strip().lower()
        if value not in allowed:
            self.report.error(line.where, f"{key} must be one of: {', '.join(sorted(allowed))}")
            return default
        return value

    def media_skip(self, html):
        self.emit("<!--WC-SKIP-->")
        self.emit(html)
        self.emit("<!--/WC-SKIP-->")

    def media_lines(self, rest):
        return [ln for ln in rest if ln.text.strip() and not re.match(r"^\s*(%%|//(\s|$))", ln.text)]

    def media_ratio(self, opts, line, default=None):
        value = opts.get("ratio")
        try:
            return mt.ratio_of(value) if value else default
        except ValueError:
            self.report.error(line.where, f"ratio must look like 4:3, 16:9 or 1:1, not '{value}'")
            return default

    def media_focus(self, opts, line, default=(0.5, 0.5)):
        value = opts.get("focus")
        if not value:
            return default
        try:
            return mt.focus_of(value)
        except ValueError:
            self.report.error(line.where, f"focus must be top, bottom, left, right, center or two percentages like 30% 40%, not '{value}'")
            return default

    def media_picture(self, src, line, ratio=None, focus=(0.5, 0.5), zoom=1.0):
        path = self.image_file(src, line)
        if path is None:
            return None, None
        if path.suffix.lower() not in mt.RASTER:
            if ratio is None:
                return path, None
            return path, (ratio[0], ratio[1])
        try:
            target, size = mt.cropped(path, ratio, focus, zoom)
        except Exception as error:
            self.report.error(line.where, f"{path.name} could not be read as a picture: {error}")
            return None, None
        if not hasattr(self, "media_names"):
            self.media_names = {}
        self.media_names[target] = (path.name, size[0])
        return target, size

    def media_img(self, path, size, alt, classes="", style=""):
        aspect = f"aspect-ratio:{mt.fmt(size[0])}/{mt.fmt(size[1])};" if size else ""
        fit = "object-fit:cover;" if size and path.suffix.lower() not in mt.RASTER else ""
        return f'<img class="km-pic{classes}" src="{path.as_uri()}" alt="{attr(alt)}" style="{aspect}{fit}{style}">'

    def media_alt(self, opts):
        from ..inline import plain

        return opts.get("alt") or plain(caption_text(opts))

    def media_figure(self, opts, line, inner, kind, default_width, numbered=False):
        wrap, classes, margin = self.layout(opts, line)
        width = css_length(opts.get("width") or ("40%" if wrap else default_width), self.report, line.where) or default_width
        if opts.get("caption") or numbered:
            anchor, cap, _ = self.caption("fig", opts, line)
        else:
            self.plain_figures += 1
            anchor, cap = f"fig-plain{self.plain_figures}", ""
        source = self.source_line(opts, line)
        self.emit(f'<figure class="fig km {kind}{classes}" id="{anchor}" style="width:{width};{margin}">{inner}{cap}{source}</figure>')
        return width

    def media_dpi(self, path, width, line, share=1.0, shown=None):
        name, pixels = getattr(self, "media_names", {}).get(path, (None, None))
        if not name:
            return
        try:
            shown = shown or length_px(width, self.text_width_px()) * share
        except Exception:
            return
        dpi = pixels / (shown / 96)
        if dpi < 110:
            self.report.warn(line.where, f"{name} is only {round(dpi)} dpi at this size ({pixels}px wide); it will look blurry in print")

    def media_qr(self, text, line):
        try:
            return codes.qr_svg(text)
        except ImportError:
            self.report.error(line.where, "QR codes need the segno package (python -m pip install segno)")
        except Exception as error:
            self.report.error(line.where, f"this cannot be made into a QR code: {error}")
        return ""

    def media_cropped(self, body, line, kind, ratio_default, width_default):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, CROP_KEYS)
        src = (opts.get("src") or "").strip()
        ratio = self.media_ratio(opts, line, ratio_default)
        focus = self.media_focus(opts, line)
        zoom = opts.number("zoom", 1.0)
        if not 1 <= zoom <= 5:
            self.report.error(line.where, "zoom must be between 1 and 5")
            zoom = min(max(zoom, 1.0), 5.0)
        shape = self.media_choice(opts, "shape", {"rectangle", "circle"}, "rectangle", line)
        if shape == "circle":
            ratio = (1, 1)
        border = opts.flag("border")
        alt = self.media_alt(opts)
        opts.get("caption")
        if not src:
            opts.finish(CROP_KEYS)
            return
        path, size = self.media_picture(src, line, ratio, focus, zoom)
        if path is None:
            opts.finish(CROP_KEYS)
            return
        classes = (" km-circle" if shape == "circle" else "") + (" border" if border else "")
        width = self.media_figure(opts, line, self.media_img(path, size, alt, classes), f"km-{kind}", width_default or self.cfg["image-width"])
        self.media_dpi(path, width, line)
        opts.finish(CROP_KEYS)

    def dir_crop(self, args, body, line):
        self.media_cropped(body, line, "crop", None, None)

    def dir_banner(self, args, body, line):
        self.media_cropped(body, line, "banner", (3, 1), "100%")

    def dir_fullpage(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, PAGE_KEYS)
        src = (opts.get("src") or "").strip()
        focus = self.media_focus(opts, line)
        alt = self.media_alt(opts)
        if not src:
            opts.finish(PAGE_KEYS)
            return
        paper = paper_size(self.cfg)
        path, size = self.media_picture(src, line, paper, focus)
        if path is None:
            opts.finish(PAGE_KEYS)
            return
        band = ""
        if opts.get("caption"):
            anchor, cap, _ = self.caption("fig", opts, line)
            band = cap
        else:
            self.plain_figures += 1
            anchor = f"fig-plain{self.plain_figures}"
        band += self.source_line(opts, line)
        band = f'<div class="km-plate-band">{band}</div>' if band else ""
        position = f"object-position:{mt.fmt(focus[0] * 100)}% {mt.fmt(focus[1] * 100)}%"
        self.pending_numbers.append(f"pn-{line.no}-hide")
        self.emit(f'<div class="km-plate" id="{anchor}" style="zoom:{1 / self.zoom():.4f}"><img class="km-pic" src="{path.as_uri()}" alt="{attr(alt)}" style="{position}">{band}</div>')
        self.media_dpi(path, "100%", line, shown=paper[0] * MM_PX)
        opts.finish(PAGE_KEYS)

    def dir_sidecap(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, SIDE_KEYS)
        src = (opts.get("src") or "").strip()
        side = self.media_choice(opts, "side", {"left", "right"}, "right", line)
        ratio = self.media_ratio(opts, line)
        focus = self.media_focus(opts, line)
        share = css_length(opts.get("width") or "60%", self.report, line.where) or "60%"
        if not share.endswith("%") or not 25 <= float(share[:-1]) <= 80:
            self.report.error(line.where, "width must be a percentage between 25% and 80% (the picture's share of the line)")
            share = "60%"
        border = opts.flag("border")
        alt = self.media_alt(opts)
        for key in ("align", "wrap"):
            opts.get(key)
        if not src:
            opts.finish(SIDE_KEYS)
            return
        path, size = self.media_picture(src, line, ratio, focus)
        if path is None:
            opts.finish(SIDE_KEYS)
            return
        anchor, cap, _ = self.caption("fig", opts, line)
        source = self.source_line(opts, line)
        picture = self.media_img(path, size, alt, " border" if border else "")
        self.emit(
            f'<figure class="fig km km-sidecap km-cap-{side}" id="{anchor}"><div class="km-sc-pic" style="flex-basis:{share}">{picture}</div>'
            f'<div class="km-sc-text">{cap}{source}</div></figure>'
        )
        self.media_dpi(path, share, line)
        opts.finish(SIDE_KEYS)

    def dir_labelled(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, LABEL_KEYS)
        src = (opts.get("src") or "").strip()
        style = self.media_choice(opts, "style", {"numbers", "labels"}, "numbers", line)
        scale = (opts.get("scale") or "").strip()
        alt = self.media_alt(opts)
        border = opts.flag("border")
        points = []
        for ln in self.media_lines(rest):
            match = POINT_LINE.match(ln.text)
            if not match:
                self.report.error(ln.where, f"write each label as 'across%, down% | text', like 30%, 40% | Nucleus, not '{ln.text.strip()[:40]}'")
                continue
            x, y, text = float(match.group(1)), float(match.group(2)), match.group(3).strip()
            if not (0 <= x <= 100 and 0 <= y <= 100):
                self.report.error(ln.where, f"'{ln.text.strip()[:40]}' is off the picture: both numbers must be from 0% to 100%")
                continue
            points.append((x / 100, y / 100, text))
        bar = None
        if scale:
            match = re.match(r"^(.+?)\s*(?:=|,|\|)\s*(\d+(?:\.\d+)?)\s*%$", scale)
            if match and 0 < float(match.group(2)) <= 90:
                bar = (match.group(1).strip(), float(match.group(2)) / 100)
            else:
                self.report.error(line.where, f"scale must say what the bar means and how much of the picture's width it covers, like 50 \u00b5m = 20%, not '{scale}'")
        if not src:
            opts.finish(LABEL_KEYS)
            return
        path, size = self.media_picture(src, line)
        if path is None:
            opts.finish(LABEL_KEYS)
            return
        if size is None:
            try:
                size = mt.picture_size(path)
            except Exception:
                self.report.error(line.where, f"{path.name} must be a PNG or JPEG picture for labels")
                opts.finish(LABEL_KEYS)
                return
        if style == "labels" and points:
            width = css_length(opts.get("width") or "100%", self.report, line.where) or "100%"
            figure_mm = length_px(width, self.text_width_px()) / MM_PX
            inner = self.media_label_svg(path, size, points, bar, figure_mm, alt, border)
            opts.get("wrap")
            self.media_figure(opts, line, inner, "km-labelled km-lines", width)
            self.media_dpi(path, width, line, 0.6)
        else:
            marks = "".join(
                f'<span class="km-mark" style="left:{mt.fmt(x * 100)}%;top:{mt.fmt(y * 100)}%">{n}</span>' for n, (x, y, _) in enumerate(points, 1)
            )
            scale_html = ""
            if bar:
                scale_html = f'<span class="km-scale" style="width:{mt.fmt(bar[1] * 100)}%"><span class="km-scale-text">{escape(bar[0])}</span></span>'
            legend = "".join(f'<li><span class="km-ln">{n}</span><span>{self.inline(text, line)}</span></li>' for n, (_, _, text) in enumerate(points, 1))
            legend = f'<ol class="km-legend{" km-two" if len(points) > 4 else ""}">{legend}</ol>' if points else ""
            picture = self.media_img(path, size, alt, " border" if border else "")
            inner = f'<div class="km-stage">{picture}{marks}{scale_html}</div>{legend}'
            width = self.media_figure(opts, line, inner, "km-labelled", self.cfg["image-width"])
            self.media_dpi(path, width, line)
        opts.finish(LABEL_KEYS)

    def media_label_svg(self, path, size, points, bar, figure_mm, alt, border):
        font, lead, gap = 3.1, 1.28, 3.0
        left = sorted([p for p in points if p[0] < 0.5], key=lambda p: p[1])
        right = sorted([p for p in points if p[0] >= 0.5], key=lambda p: p[1])
        widest = max(len(re.sub(r"[*_`]", "", text)) for _, _, text in points) * font * 0.5
        column = min(max(widest, 16.0), 40.0, figure_mm * 0.26)
        sides = (1 if left else 0) + (1 if right else 0)
        picture_w = figure_mm - sides * (column + gap)
        picture_h = picture_w * size[1] / size[0]
        if picture_h > 170:
            picture_h = 170.0
            picture_w = picture_h * size[0] / size[1]
        used = picture_w + sides * (column + gap)
        x0 = column + gap if left else 0.0
        chars = max(8, int(column / (font * 0.5)))
        parts = []
        outline = ' stroke="#b9b9b2" stroke-width="0.18"' if border else ""
        parts.append(f'<image href="{path.as_uri()}" x="{mt.fmt(x0)}" y="0" width="{mt.fmt(picture_w)}" height="{mt.fmt(picture_h)}" preserveAspectRatio="none"/>')
        if border:
            parts.append(f'<rect x="{mt.fmt(x0)}" y="0" width="{mt.fmt(picture_w)}" height="{mt.fmt(picture_h)}" fill="none"{outline}/>')
        bottom = picture_h

        def place(group, on_left):
            nonlocal bottom
            boxes = []
            for x, y, text in group:
                rows = wrap_words(re.sub(r"[*_`]", "", text), chars)
                height = len(rows) * font * lead
                boxes.append([y * picture_h - font * lead / 2, height, x, y, rows])
            floor = 0.0
            for box in boxes:
                box[0] = max(box[0], floor)
                floor = box[0] + box[1] + 1.4
            limit = max(picture_h, floor - 1.4)
            for box in reversed(boxes):
                if box[0] + box[1] > limit:
                    box[0] = limit - box[1]
                limit = box[0] - 1.4
            shift = min([box[0] for box in boxes] + [0.0])
            for box in boxes:
                box[0] -= shift
                bottom = max(bottom, box[0] + box[1])
                top, _, x, y, rows = box
                px, py = x0 + x * picture_w, y * picture_h
                anchor_x = column if on_left else x0 + picture_w + gap
                text_y = top + font * 0.82
                line_y = top + font * lead / 2
                end_x = anchor_x + (0.9 if on_left else -0.9)
                parts.append(f'<path d="M{mt.fmt(end_x)} {mt.fmt(line_y)} L{mt.fmt(px)} {mt.fmt(py)}" stroke="#ffffff" stroke-width="0.75" fill="none" stroke-linecap="round"/>')
                parts.append(f'<path d="M{mt.fmt(end_x)} {mt.fmt(line_y)} L{mt.fmt(px)} {mt.fmt(py)}" stroke="#141414" stroke-width="0.28" fill="none" stroke-linecap="round"/>')
                parts.append(f'<circle cx="{mt.fmt(px)}" cy="{mt.fmt(py)}" r="0.85" fill="#141414" stroke="#ffffff" stroke-width="0.4"/>')
                tspans = "".join(f'<tspan x="{mt.fmt(anchor_x + (-1.8 if on_left else 1.8))}" dy="{mt.fmt(0 if k == 0 else font * lead)}">{escape(row)}</tspan>' for k, row in enumerate(rows))
                parts.append(f'<text y="{mt.fmt(text_y)}" font-size="{mt.fmt(font)}" text-anchor="{"end" if on_left else "start"}" fill="#141414">{tspans}</text>')

        place(left, True)
        place(right, False)
        if bar:
            length = picture_w * bar[1]
            x2 = x0 + picture_w * 0.96
            x1 = x2 - length
            y = picture_h * 0.94
            parts.append(f'<rect x="{mt.fmt(x1 - 0.35)}" y="{mt.fmt(y - 0.95)}" width="{mt.fmt(length + 0.7)}" height="1.9" fill="#ffffff"/>')
            parts.append(f'<rect x="{mt.fmt(x1)}" y="{mt.fmt(y - 0.6)}" width="{mt.fmt(length)}" height="1.2" fill="#141414"/>')
            wide = len(bar[0]) * 2.8 * 0.56 + 1.6
            parts.append(f'<rect x="{mt.fmt((x1 + x2) / 2 - wide / 2)}" y="{mt.fmt(y - 4.6)}" width="{mt.fmt(wide)}" height="3.5" fill="#ffffff"/>')
            parts.append(f'<text x="{mt.fmt((x1 + x2) / 2)}" y="{mt.fmt(y - 2.0)}" font-size="2.8" text-anchor="middle" fill="#141414">{escape(bar[0])}</text>')
        height = max(bottom, picture_h)
        return (
            f'<svg class="km-label-svg" viewBox="0 0 {mt.fmt(used)} {mt.fmt(height)}" role="img" aria-label="{attr(alt)}" '
            f'style="width:{mt.fmt(min(100.0, 100 * used / figure_mm))}%;height:auto;display:block;margin:0 auto;font-family:inherit">{"".join(parts)}</svg>'
        )

    def dir_beforeafter(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, PAIR_KEYS)
        before, after = (opts.get("before") or "").strip(), (opts.get("after") or "").strip()
        style = self.media_choice(opts, "style", {"side", "split"}, "side", line)
        names = [part.strip() for part in (opts.get("labels") or "Before, After").replace("\u060c", ",").split(",")]
        if len(names) != 2:
            self.report.error(line.where, "labels must be two words separated by a comma, like Before, After")
            names = ["Before", "After"]
        ratio = self.media_ratio(opts, line)
        focus = self.media_focus(opts, line)
        alt = self.media_alt(opts)
        if not before or not after:
            if before or after:
                self.report.error(line.where, "a before and after needs both pictures ('before:' and 'after:')")
            opts.finish(PAIR_KEYS)
            return
        one, two = self.image_file(before, line), self.image_file(after, line)
        if one is None or two is None:
            opts.finish(PAIR_KEYS)
            return
        try:
            ratio = ratio or mt.picture_size(one)
        except Exception as error:
            self.report.error(line.where, f"{one.name} could not be read as a picture: {error}")
            opts.finish(PAIR_KEYS)
            return
        labels = "".join(f'<span class="km-ba-label">{self.inline(name, line)}</span>' for name in names)
        if style == "split":
            try:
                path, size = mt.split_pair(one, two, ratio, focus)
            except Exception as error:
                self.report.error(line.where, f"the pictures could not be joined: {error}")
                opts.finish(PAIR_KEYS)
                return
            inner = f'{self.media_img(path, size, alt)}<div class="km-ba-labels">{labels}</div>'
            width = self.media_figure(opts, line, inner, "km-ba km-split", self.cfg["image-width"])
            self.media_dpi(path, width, line)
        else:
            cells = []
            for path_in, name in ((one, names[0]), (two, names[1])):
                path, size = self.media_picture(str(path_in), line, ratio, focus)
                if path is None:
                    opts.finish(PAIR_KEYS)
                    return
                cells.append(f'<div class="km-ba-cell">{self.media_img(path, size, alt)}<span class="km-ba-label">{self.inline(name, line)}</span></div>')
            width = self.media_figure(opts, line, f'<div class="km-ba-pair">{"".join(cells)}</div>', "km-ba", "100%")
            self.media_dpi(path, width, line, 0.5)
        opts.finish(PAIR_KEYS)

    def dir_photogrid(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, GRID_KEYS)
        layout = self.media_choice(opts, "layout", {"grid", "feature"}, "grid", line)
        ratio = self.media_ratio(opts, line, (4, 3))
        focus = self.media_focus(opts, line)
        gap = css_length(opts.get("gap") or "2mm", self.report, line.where) or "2mm"
        entries = []
        for ln in self.media_lines(rest):
            src, _, sub = ln.text.strip().partition("|")
            entries.append((src.strip(), sub.strip(), ln))
        cols = int(opts.number("cols", 3 if layout == "feature" else min(max(len(entries), 1), 3)))
        if not 2 <= cols <= 5:
            self.report.error(line.where, "cols must be 2, 3, 4 or 5")
            cols = 3
        if layout == "feature" and cols < 3:
            self.report.error(line.where, "a feature grid needs at least 3 columns")
            cols = 3
        if not entries:
            opts.finish(GRID_KEYS)
            return
        cells, subs = [], any(sub for _, sub, _ in entries)
        last = None
        for k, (src, sub, ln) in enumerate(entries):
            path, size = self.media_picture(src, ln, ratio, focus)
            if path is None:
                continue
            last = path
            feature = layout == "feature" and k == 0
            note = f'<div class="km-sub">{self.inline(sub, line)}</div>' if subs and sub else ""
            cells.append(f'<div class="km-cell{" km-feature" if feature else ""}">{self.media_img(path, size, sub)}{note}</div>')
        if not cells:
            opts.finish(GRID_KEYS)
            return
        inner = f'<div class="km-grid{" km-has-sub" if subs else ""}" style="--cols:{cols};--gap:{gap};--ratio:{mt.fmt(ratio[0])}/{mt.fmt(ratio[1])}">{"".join(cells)}</div>'
        width = self.media_figure(opts, line, inner, "km-photogrid", "100%")
        self.media_dpi(last, width, line, 1 / cols)
        opts.finish(GRID_KEYS)

    def dir_portrait(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, PORTRAIT_KEYS)
        src = (opts.get("src") or "").strip()
        name, role = (opts.get("name") or "").strip(), (opts.get("role") or "").strip()
        shape = self.media_choice(opts, "shape", {"circle", "square"}, "circle", line)
        size = self.media_choice(opts, "size", set(FACE_SIZES), "medium", line)
        side = self.media_choice(opts, "side", {"left", "right"}, "left", line)
        focus = self.media_focus(opts, line, (0.5, 0.35))
        quoted = opts.flag("quote", False)
        opts.finish(PORTRAIT_KEYS)
        text = [ln for ln in rest if ln.text.strip()]
        if not (src or name or text):
            return
        face = ""
        if src:
            path, dims = self.media_picture(src, line, (1, 1), focus)
            if path is not None:
                face = self.media_img(path, dims, name, " km-face" + (" km-circle" if shape == "circle" else ""), f"width:{FACE_SIZES[size]}mm")
        words = f'<div class="km-pt-body">{self.sub_html(rest, line)}</div>' if text else ""
        who = f'<div class="km-pt-name">{self.inline(name, line)}</div>' if name else ""
        job = f'<div class="km-pt-role">{self.inline(role, line)}</div>' if role else ""
        self.media_skip(f'<div class="km-portrait km-pt-{side}{" km-pt-quote" if quoted else ""}">{face}<div class="km-pt-text">{words}{who}{job}</div></div>')

    def dir_screenshot(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, SHOT_KEYS)
        src = (opts.get("src") or "").strip()
        frame = self.media_choice(opts, "frame", {"browser", "window", "phone", "none"}, "browser", line)
        address, title = (opts.get("address") or "").strip(), (opts.get("title") or "").strip()
        alt = self.media_alt(opts)
        opts.get("border")
        if not src:
            opts.finish(SHOT_KEYS)
            return
        path, size = self.media_picture(src, line)
        if path is None:
            opts.finish(SHOT_KEYS)
            return
        picture = self.media_img(path, size, alt)
        if frame == "browser":
            shown = escape(short_link(address, 70)) if address else ""
            inner = f'<div class="km-shot km-browser"><div class="km-bar"><span class="km-addr">{shown}</span></div>{picture}</div>'
        elif frame == "window":
            inner = f'<div class="km-shot km-window"><div class="km-bar"><span class="km-wtitle">{self.inline(title, line) if title else ""}</span></div>{picture}</div>'
        elif frame == "phone":
            inner = f'<div class="km-shot km-phone">{picture}</div>'
        else:
            inner = f'<div class="km-shot km-plain">{picture}</div>'
        width = self.media_figure(opts, line, inner, f"km-screenshot km-f-{frame}", "34%" if frame == "phone" else self.cfg["image-width"])
        self.media_dpi(path, width, line)
        opts.finish(SHOT_KEYS)

    def media_local_picture(self, src, line, ratio):
        if not src:
            return ""
        path, size = self.media_picture(src, line, ratio)
        if path is None:
            return ""
        return self.media_img(path, size, "", " km-card-pic")

    def media_card(self, kind, picture, lines, link, qr, line):
        code = ""
        if link and qr:
            svg = self.media_qr(link, line)
            code = f'<div class="km-card-qr">{svg}</div>' if svg else ""
        pic = f'<div class="km-card-media">{picture}</div>' if picture else ""
        self.media_skip(f'<div class="km-card km-{kind}{" km-has-pic" if picture else ""}">{pic}<div class="km-card-text">{"".join(lines)}</div>{code}</div>')

    def dir_linkcard(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, LINK_KEYS)
        link = (opts.get("link") or "").strip()
        title, site, about = ((opts.get(key) or "").strip() for key in ("title", "site", "about"))
        image = (opts.get("image") or "").strip()
        qr = opts.flag("qr", True)
        opts.finish(LINK_KEYS)
        if not link:
            return
        lines = []
        if site:
            lines.append(f'<div class="km-site">{self.inline(site, line)}</div>')
        lines.append(f'<div class="km-title">{self.inline(title, line) if title else escape(short_link(link))}</div>')
        if about:
            lines.append(f'<div class="km-about">{self.inline(about, line)}</div>')
        lines.append(f'<div class="km-url">{escape(short_link(link))}</div>')
        self.media_card("link", self.media_local_picture(image, line, (1.91, 1)), lines, link, qr, line)

    def dir_videocard(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, VIDEO_KEYS)
        link = (opts.get("link") or "").strip()
        title, channel, length = ((opts.get(key) or "").strip() for key in ("title", "channel", "length"))
        image = (opts.get("image") or "").strip()
        qr = opts.flag("qr", True)
        opts.finish(VIDEO_KEYS)
        if not link:
            return
        if length and not re.fullmatch(r"(\d+:)?\d{1,2}:\d{2}", length):
            self.report.error(line.where, f"length must look like 12:34 or 1:02:03, not '{length}'")
            length = ""
        meta = " \u00b7 ".join(part for part in ["Video", escape(length), self.inline(channel, line) if channel else ""] if part)
        lines = [f'<div class="km-site">{meta}</div>', f'<div class="km-title">{self.inline(title, line) if title else escape(short_link(link))}</div>', f'<div class="km-url">{escape(short_link(link))}</div>']
        self.media_card("video", self.media_local_picture(image, line, (16, 9)), lines, link, qr, line)

    def dir_readinglist(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, READING_KEYS)
        qr = opts.flag("qr", True)
        numbered = opts.flag("numbers", False)
        opts.finish(READING_KEYS)
        items = []
        for ln in self.media_lines(rest):
            parts = [part.strip() for part in ln.text.strip().split("|")]
            links = [part for part in parts if LINK_LINE.match(part)]
            if not links:
                self.report.error(ln.where, f"each line needs a web address, like Title | https://example.com, not '{ln.text.strip()[:40]}'")
                continue
            link = links[0]
            at = parts.index(link)
            title, note = " ".join(part for part in parts[:at] if part), " | ".join(part for part in parts[at + 1 :] if part)
            items.append((title, note, link if "://" in link else "https://" + link))
        if not items:
            return
        rows = []
        for title, note, link in items:
            host = short_link(link)
            head = f'<div class="km-rl-title">{self.inline(title, line) if title else escape(host)}</div>'
            text = f'<div class="km-rl-note">{self.inline(note, line)}</div>' if note else ""
            url = f'<div class="km-url">{escape(host)}</div>'
            code = ""
            if qr:
                svg = self.media_qr(link, line)
                code = f'<div class="km-rl-qr">{svg}</div>' if svg else ""
            rows.append(f"<li><div class=\"km-rl-text\">{head}{text}{url}</div>{code}</li>")
        tag = "ol" if numbered else "ul"
        self.media_skip(f'<{tag} class="km-reading{" km-numbered" if numbered else ""}">{"".join(rows)}</{tag}>')

    def dir_bookcard(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, BOOK_KEYS)
        isbn = re.sub(r"[^\dXx]", "", opts.get("isbn") or "")
        typed = (opts.get("isbn") or "").strip()
        title, author, publisher, year = ((opts.get(key) or "").strip() for key in ("title", "author", "publisher", "year"))
        cover = (opts.get("cover") or "").strip()
        barcode = opts.flag("barcode", True)
        opts.finish(BOOK_KEYS)
        if not (title or isbn):
            return
        if isbn and len(isbn) not in {10, 13}:
            self.report.error(line.where, f"an ISBN has 10 or 13 digits, not {len(isbn)}")
            isbn = ""
        lines = [f'<div class="km-title">{self.inline(title, line)}</div>'] if title else []
        if author:
            lines.append(f'<div class="km-by">{self.inline(author, line)}</div>')
        made = ", ".join(part for part in (publisher, year) if part)
        if made:
            lines.append(f'<div class="km-pub">{self.inline(made, line)}</div>')
        if [ln for ln in rest if ln.text.strip()]:
            lines.append(f'<div class="km-note">{self.sub_html(rest, line)}</div>')
        code = ""
        if isbn and barcode:
            code = self.media_barcode_svg("ISBN", isbn, typed, 0.8, None, True, line) or ""
        elif isbn:
            lines.append(f'<div class="km-url">ISBN {escape(typed)}</div>')
        picture = self.media_local_picture(cover, line, None)
        tail = f'<div class="km-card-code">{code}</div>' if code else ""
        pic = f'<div class="km-card-media">{picture}</div>' if picture else ""
        self.media_skip(f'<div class="km-card km-book{" km-has-pic" if picture else ""}">{pic}<div class="km-card-text">{"".join(lines)}</div>{tail}</div>')

    def dir_socialpost(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, POST_KEYS)
        name, handle, when, platform, link = ((opts.get(key) or "").strip() for key in ("name", "handle", "date", "platform", "link"))
        image = (opts.get("image") or "").strip()
        qr = opts.flag("qr", bool(link))
        opts.finish(POST_KEYS)
        if not [ln for ln in rest if ln.text.strip()] and not image:
            return
        head = ""
        if name or handle:
            shown = escape(handle if handle.startswith("@") or not handle else "@" + handle)
            tag = f' <span class="km-post-handle">{shown}</span>' if handle else ""
            head = f'<div class="km-post-head"><span class="km-post-name">{self.inline(name, line)}</span>{tag}</div>'
        text = f'<div class="km-post-body">{self.sub_html(rest, line)}</div>' if [ln for ln in rest if ln.text.strip()] else ""
        picture = ""
        if image:
            path, size = self.media_picture(image, line)
            if path is not None:
                picture = f'<div class="km-post-pic">{self.media_img(path, size, "")}</div>'
        meta = " \u00b7 ".join(escape(part) for part in (platform, when) if part)
        url = f'<span class="km-url">{escape(short_link(link))}</span>' if link else ""
        code = ""
        if link and qr:
            svg = self.media_qr(link, line)
            code = f'<div class="km-post-qr">{svg}</div>' if svg else ""
        foot = f'<div class="km-post-foot"><div class="km-post-meta">{f"<span>{meta}</span>" if meta else ""}{url}</div>{code}</div>' if meta or url or code else ""
        self.media_skip(f'<div class="km-post">{head}{text}{picture}{foot}</div>')

    def media_barcode_svg(self, kind, value, shown_value, scale, height, show_text, line):
        try:
            value = mt.code_value(kind, value)
        except ValueError as error:
            self.report.error(line.where, f"'{shown_value}' is not a valid {mt.CODE_NAMES[kind]} code: {error}")
            return None
        try:
            text, width, tall, rects = codes.symbol(kind, value)
        except ImportError:
            self.report.error(line.where, "barcodes need the zxing-cpp package (python -m pip install zxing-cpp)")
            return None
        except Exception as error:
            message = re.sub(r"^Error \d+:\s*|\s*\(retval: \d+\)$", "", str(error)).strip()
            self.report.error(line.where, f"'{shown_value}' cannot be made into a {mt.CODE_NAMES[kind]} code: {message}")
            return None
        matrix = kind in mt.MATRIX
        unit = (0.6 if kind in {"DataMatrix", "Aztec"} else 0.33) * scale
        font = 3.0 * scale
        parts = []
        if matrix:
            quiet = 2 if kind != "PDF417" else 4
            total_w, total_h = (width + 2 * quiet) * unit, (tall + 2 * quiet) * unit
            for x, y, w, h in rects:
                parts.append(f'<rect x="{mt.fmt((x + quiet) * unit)}" y="{mt.fmt((y + quiet) * unit)}" width="{mt.fmt(w * unit)}" height="{mt.fmt(h * unit)}"/>')
            text_y = total_h + font * 0.9
            if show_text:
                parts.append(f'<text x="{mt.fmt(total_w / 2)}" y="{mt.fmt(text_y)}" font-size="{mt.fmt(font * 0.9)}" text-anchor="middle">{escape(shown_value)}</text>')
                total_h = text_y + font * 0.35
            return self.media_svg_box(parts, total_w, total_h, kind, shown_value)
        font = 2.75 * scale
        bars = (height or (22.85 if kind in mt.RETAIL else 15.0)) * scale
        step = bars / 50.0
        left_q, right_q = QUIET.get(kind, (10, 10))
        top = font * 1.3 if kind == "ISBN" and show_text else 0.0
        addon = [r for r in rects if r[0] >= 95] if kind in {"EAN13", "ISBN"} and "+" in value else []
        for x, y, w, h in rects:
            parts.append(f'<rect x="{mt.fmt((x + left_q) * unit)}" y="{mt.fmt(top + y * step)}" width="{mt.fmt(w * unit)}" height="{mt.fmt(h * step)}"/>')
        total_w = (width + left_q + right_q) * unit
        total_h = top + tall * step
        if show_text:
            base_y = top + bars + 0.3 * scale + font * 0.72 if kind in mt.RETAIL else top + tall * step + font * 1.0
            if kind in mt.RETAIL:
                parts.extend(self.media_retail_text(kind, value, text, unit, left_q, base_y, font))
                total_h = max(total_h, base_y + font * 0.25)
            else:
                parts.append(f'<text x="{mt.fmt(total_w / 2)}" y="{mt.fmt(base_y)}" font-size="{mt.fmt(font)}" text-anchor="middle">{escape(shown_value)}</text>')
                total_h = base_y + font * 0.3
            if kind == "ISBN":
                label = shown_value if shown_value.upper().startswith("ISBN") else f"ISBN {shown_value.split('+')[0].strip()}"
                parts.append(f'<text x="{mt.fmt(left_q * unit + 47.5 * unit)}" y="{mt.fmt(font * 0.85)}" font-size="{mt.fmt(font * 0.92)}" text-anchor="middle">{escape(label)}</text>')
            if addon:
                low = min(r[0] for r in addon)
                high = max(r[0] + r[2] for r in addon)
                digits = value.split("+")[1]
                pitch = (high - low) / len(digits)
                for k, digit in enumerate(digits):
                    cx = (low + pitch * (k + 0.5) + left_q) * unit
                    parts.append(f'<text x="{mt.fmt(cx)}" y="{mt.fmt(top + min(r[1] for r in addon) * step - 0.35 * scale)}" font-size="{mt.fmt(font)}" text-anchor="middle">{digit}</text>')
        return self.media_svg_box(parts, total_w, total_h, kind, shown_value)

    def media_retail_text(self, kind, value, text, unit, left_q, base_y, font):
        out = []

        def put(x, digit, size=font, anchor="middle"):
            out.append(f'<text x="{mt.fmt((x + left_q) * unit)}" y="{mt.fmt(base_y)}" font-size="{mt.fmt(size)}" text-anchor="{anchor}">{digit}</text>')

        def group(start, end, digits):
            step = (end - start) / len(digits)
            for k, digit in enumerate(digits):
                put(start + step * (k + 0.5), digit)

        digits = re.sub(r"\D", "", text)
        if kind in {"EAN13", "ISBN"}:
            main = digits[:13]
            put(-1.6, main[0], anchor="end")
            group(3, 45, main[1:7])
            group(50, 92, main[7:13])
        elif kind == "EAN8":
            group(3, 31, digits[:4])
            group(36, 64, digits[4:8])
        elif kind == "UPCA":
            upc = digits[-12:]
            put(-1.6, upc[0], font * 0.78, "end")
            group(10, 45, upc[1:6])
            group(50, 85, upc[6:11])
            put(96.6, upc[11], font * 0.78, "start")
        elif kind == "UPCE":
            raw = re.sub(r"\D", "", value)
            system, six = (raw[0], raw[1:7])
            put(-1.6, system, font * 0.78, "end")
            group(3, 45, six)
            put(52.6, digits[-1], font * 0.78, "start")
        return out

    def media_svg_box(self, parts, width, height, kind, label):
        zoom = self.zoom()
        return (
            f'<svg class="km-code-svg" viewBox="0 0 {mt.fmt(width)} {mt.fmt(height)}" style="width:{mt.fmt(width / zoom)}mm;height:{mt.fmt(height / zoom)}mm" '
            f'role="img" aria-label="{attr(mt.CODE_NAMES[kind] + " " + label)}" fill="#111111">{"".join(parts)}</svg>'
        )

    def dir_barcode(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, CODE_KEYS)
        name = (opts.get("type") or args.strip() or "code128").strip()
        kind = mt.code_format(name)
        if kind is None:
            self.report.error(line.where, f"type must be one of: ean13, ean8, upca, upce, isbn, code128, code39, itf14, codabar, datamatrix, pdf417, aztec (not '{name}')")
            kind = "Code128"
        size = self.media_choice(opts, "size", set(CODE_SCALE), "medium", line)
        align = self.media_choice(opts, "align", {"left", "center", "right"}, "center", line)
        show = opts.flag("text", kind not in mt.MATRIX)
        height = None
        if opts.get("height"):
            length = css_length(opts.get("height"), self.report, line.where)
            if length and length.endswith("mm") and 5 <= float(length[:-2]) <= 60:
                height = float(length[:-2])
            else:
                self.report.error(line.where, "height must be in millimetres, from 5mm to 60mm")
        opts.finish(CODE_KEYS)
        cells = []
        for ln in self.media_lines(rest):
            value, _, label = ln.text.strip().partition("|")
            svg = self.media_barcode_svg(kind, value.strip(), value.strip(), CODE_SCALE[size], height, show, ln)
            if svg:
                tag = f'<div class="km-code-label">{self.inline(label.strip(), line)}</div>' if label.strip() else ""
                cells.append(f'<div class="km-code">{svg}{tag}</div>')
        if cells:
            self.media_skip(f'<div class="km-codes km-al-{align}{" km-many" if len(cells) > 1 else ""}">{"".join(cells)}</div>')

    def media_qr_card(self, kind, data, title, rows, opts, line, keys):
        size = self.media_choice(opts, "size", set(QR_SIZES), "medium", line)
        align = self.media_choice(opts, "align", {"left", "center", "right"}, "left", line)
        opts.finish(keys)
        svg = self.media_qr(data, line)
        if not svg:
            return
        head = f'<div class="km-qr-title">{title}</div>' if title else ""
        items = "".join(f'<div class="km-qr-row"><span class="km-qr-key">{key}</span><span class="km-qr-val">{value}</span></div>' for key, value in rows if value)
        self.media_skip(f'<div class="km-qrcard km-{kind} km-al-{align}"><div class="km-qr" style="--qr:{codes.physical_mm(QR_SIZES[size], self.zoom())}">{svg}</div><div class="km-qr-text">{head}{items}</div></div>')

    def dir_wifi(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, WIFI_KEYS)
        network, password = (opts.get("network") or "").strip(), (opts.get("password") or "").strip()
        word = (opts.get("security") or ("wpa" if password else "none")).strip().lower()
        security = SECURITY.get(word)
        if security is None:
            self.report.error(line.where, f"security must be WPA, WEP or none, not '{word}'")
            security = "WPA"
        hidden = opts.flag("hidden", False)
        shown = opts.flag("show-password", True)
        label = (opts.get("label") or "").strip()
        if not network:
            opts.finish(WIFI_KEYS)
            return
        if security != "nopass" and not password:
            self.report.error(line.where, "this network needs a password (or set security: none)")
        rows = [("Network", self.inline(network, line))]
        if password and shown and security != "nopass":
            rows.append(("Password", f'<span class="km-mono">{escape(password)}</span>'))
        title = self.inline(label, line) if label else ""
        self.media_qr_card("wifi", mt.wifi_text(network, password, security, hidden), title, rows, opts, line, WIFI_KEYS)

    def dir_vcard(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, VCARD_KEYS)
        fields = {key: (opts.get(key) or "").strip() for key in ("name", "org", "job", "email", "web", "address")}
        fields["phones"] = [value.strip() for value in (opts.get("phone"), opts.get("mobile")) if value and value.strip()]
        details = opts.flag("details", True)
        if not fields["name"]:
            opts.finish(VCARD_KEYS)
            return
        if fields["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", fields["email"]):
            self.report.error(line.where, f"'{fields['email']}' does not look like an email address")
        rows = []
        if details:
            work = ", ".join(part for part in (fields["job"], fields["org"]) if part)
            rows = [("", escape(work)), *(("", escape(phone)) for phone in fields["phones"]), ("", escape(fields["email"])), ("", escape(short_link(fields["web"])) if fields["web"] else ""), ("", escape(fields["address"]))]
        title = self.inline(fields["name"], line) if details else ""
        self.media_qr_card("vcard", mt.vcard_text(fields), title, rows, opts, line, VCARD_KEYS)

    def dir_eventqr(self, args, body, line):
        self.ensure_section(line)
        opts, _ = self.media_opts(body, line, EVENT_KEYS)
        title, place, about = ((opts.get(key) or "").strip() for key in ("title", "place", "about"))
        start_text, end_text = (opts.get("start") or "").strip(), (opts.get("end") or "").strip()
        if not (title and start_text):
            if title or start_text:
                self.report.error(line.where, "an event needs a title and a start, like start: 2027-03-14 19:00")
            opts.finish(EVENT_KEYS)
            return
        try:
            start = mt.when_of(start_text)
        except ValueError:
            self.report.error(line.where, f"start must be a date like 2027-03-14 19:00 or 14 March 2027, not '{start_text}'")
            opts.finish(EVENT_KEYS)
            return
        end = None
        if re.fullmatch(r"\d{1,2}:\d{2}", end_text) and int(end_text.split(":")[0]) < 24 and int(end_text.split(":")[1]) < 60:
            hour, minute = (int(part) for part in end_text.split(":"))
            end = (start[0].replace(hour=hour, minute=minute), True)
        elif end_text:
            try:
                end = mt.when_of(end_text)
            except ValueError:
                self.report.error(line.where, f"end must be a date like 2027-03-14 21:00, or just a time like 21:00, not '{end_text}'")
        if end_text:
            if end and end[0] < start[0]:
                self.report.error(line.where, "the event ends before it starts")
                end = None
        rows = [("When", escape(mt.event_when(start, end))), ("Where", self.inline(place, line) if place else "")]
        self.media_qr_card("event", mt.event_text(title, start, end, place, about), self.inline(title, line), rows, opts, line, EVENT_KEYS)

    def dir_icons(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, ICON_KEYS)
        layout = self.media_choice(opts, "layout", {"row", "list"}, "row", line)
        size = self.media_choice(opts, "size", set(ICON_SIZES), "medium", line)
        colour = self.media_choice(opts, "colour", {"ink", "accent"}, (opts.get("color") or "ink").strip().lower() or "ink", line)
        align = self.media_choice(opts, "align", {"left", "center"}, "center" if layout == "row" else "left", line)
        opts.finish(ICON_KEYS)
        items = []
        for ln in self.media_lines(rest):
            parts = [part.strip() for part in ln.text.strip().split("|")]
            found, hint = mt.icon_find(parts[0])
            if found is None:
                tip = f" (did you mean '{hint}'?)" if hint else ""
                self.report.error(ln.where, f"there is no icon called '{parts[0]}'{tip}")
                continue
            label = f'<div class="km-ic-label">{self.inline(parts[1], line)}</div>' if len(parts) > 1 and parts[1] else ""
            text = f'<div class="km-ic-text">{self.inline(parts[2], line)}</div>' if len(parts) > 2 and parts[2] else ""
            glyph = mt.icon_svg(found, "var(--accent)" if colour == "accent" else "currentColor", 1.5)
            items.append(f'<div class="km-ic"><span class="km-glyph">{glyph}</span><div class="km-ic-words">{label}{text}</div></div>')
        if items:
            self.media_skip(f'<div class="km-icons km-{layout} km-al-{align}" style="--icon:{ICON_SIZES[size]}mm;--n:{min(len(items), 5)}">{"".join(items)}</div>')

    def dir_flags(self, args, body, line):
        self.ensure_section(line)
        opts, rest = self.media_opts(body, line, FLAG_KEYS)
        layout = self.media_choice(opts, "layout", {"row", "list"}, "row", line)
        size = self.media_choice(opts, "size", set(FLAG_SIZES), "medium", line)
        names = opts.flag("names", True)
        align = self.media_choice(opts, "align", {"left", "center"}, "center" if layout == "row" else "left", line)
        opts.finish(FLAG_KEYS)
        items = []
        for ln in self.media_lines(rest):
            country, _, note = ln.text.strip().partition("|")
            code, hint = mt.flag_find(country)
            if code is None:
                tip = f" (did you mean {hint}?)" if hint else ""
                self.report.error(ln.where, f"no flag found for '{country.strip()}'{tip}")
                continue
            label = country.strip() if len(country.strip()) > 3 else mt.flag_set()[code][0]
            img = f'<img class="km-flag" src="{mt.flag_uri(code)}" alt="{attr(label)}">'
            words = f'<div class="km-fl-name">{self.inline(label, line)}</div>' if names else ""
            extra = f'<div class="km-fl-note">{self.inline(note.strip(), line)}</div>' if note.strip() else ""
            items.append(f'<div class="km-fl">{img}<div class="km-fl-words">{words}{extra}</div></div>')
        if items:
            self.media_skip(f'<div class="km-flags km-{layout} km-al-{align}" style="--flag:{FLAG_SIZES[size]}mm">{"".join(items)}</div>')
