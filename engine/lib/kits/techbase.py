import html

from ..util import Options, css_length
from . import FIGURE_KEYS
from .csdraw import COMMENT, Context
from .svgcs import WIDTH, Bad, share

TABLE_STYLES = {"classic", "grid", "striped", "minimal"}


class Job(Context):
    def __init__(self, compiler, opts, rest, line):
        lines = [ln for ln in rest if ln.text.strip() and not COMMENT.match(ln.text)]
        super().__init__(compiler, opts, lines, line)
        self.raw = list(rest)

    def inline(self, text):
        return self.compiler.inline(str(text), self.line)

    def esc(self, text):
        return html.escape(str(text), quote=False)

    def figure(self, svg, width, after="", kind="csdraw tech"):
        natural = min(86.0, max(18.0, width / WIDTH * 86.0))
        if self.opts.get("width") or (self.opts.get("wrap") or "no").lower() not in {"no", ""}:
            self.compiler.emit_figure(self.opts, self.line, svg + after, kind, default_width=share(width))
            return
        box = 100.0 if "<table" in after else max(natural, 62.0)
        inner = svg.replace("width:100%;", f"width:{natural / box * 100:.1f}%;margin:0 auto;", 1)
        self.compiler.emit_figure(self.opts, self.line, inner + after, kind, default_width=f"{box:.0f}%")

    def free_figure(self, inner, kind):
        compiler = self.compiler
        wrap, classes, margin = compiler.layout(self.opts, self.line)
        given = self.opts.get("width")
        width = css_length(given, compiler.report, self.where) if given else ("40%" if wrap else "")
        style = f' style="width:{width};{margin}"' if width else (f' style="{margin}"' if margin else "")
        anchor, cap, _ = compiler.caption("fig", self.opts, self.line)
        source = compiler.source_line(self.opts, self.line)
        compiler.emit(f'<figure class="fig tech {kind}{classes}" id="{anchor}"{style}>{inner}{cap}{source}</figure>')

    def listing(self, inner, kind):
        anchor, caption = "", ""
        if self.opts.get("caption") is not None or self.opts.get("id"):
            anchor, cap, _ = self.compiler.caption("code", self.opts, self.line)
            caption = cap.replace("figcaption", "div")
        ident = f' id="{anchor}"' if anchor else ""
        self.compiler.emit(f'<div class="listing tech {kind}"{ident}>{caption}{inner}</div>')

    def cells(self, row, tag, aligns):
        out = []
        for index, cell in enumerate(row):
            if cell is None:
                continue
            body, cls, extra = (cell, "", "") if isinstance(cell, str) else (list(cell) + ["", ""])[:3]
            align = aligns[index] if aligns and index < len(aligns) else ""
            classes = " ".join(part for part in (align, cls) if part)
            out.append(f"<{tag}{f' class={chr(34)}{classes}{chr(34)}' if classes else ''}{extra}>{body}</{tag}>")
        return "".join(out)

    def table(self, head, rows, aligns=None, style="classic", cls="", note="", foot=None, wide=None, after=""):
        compiler = self.compiler
        chosen = (self.get("style") or style).strip().lower()
        if chosen not in TABLE_STYLES:
            raise Bad(f"style must be one of: {', '.join(sorted(TABLE_STYLES))}", self.where)
        heads = head if head and isinstance(head[0], list) else ([head] if head else [])
        top = "".join(f"<tr>{self.cells(row, 'th', aligns)}</tr>" for row in heads)
        body = "".join(
            f"<tr{f' class={chr(34)}{row[0]}{chr(34)}' if isinstance(row, tuple) else ''}>"
            f"{self.cells(row[1] if isinstance(row, tuple) else row, 'td', aligns)}</tr>"
            for row in rows
        )
        if foot:
            body += f'<tr class="total">{self.cells(foot, "td", aligns)}</tr>'
        count = max([len(r[1] if isinstance(r, tuple) else r) for r in rows] + [len(r) for r in heads] + [1])
        wrap, classes, _ = compiler.layout(self.opts, self.line)
        given = self.opts.get("width")
        box = ""
        if wrap:
            table_style = "width:100%"
            box = f' style="width:{css_length(given, compiler.report, self.where) if given else "40%"}"'
        elif given:
            edge = {"left": "0 auto 0 0", "right": "0 0 0 auto"}.get((self.get("align") or "center").lower(), "0 auto")
            table_style = f"width:{css_length(given, compiler.report, self.where)};margin:{edge}"
        elif wide if wide is not None else count > 3:
            table_style = ""
        else:
            edge = {"left": "0 auto 0 0", "right": "0 0 0 auto"}.get((self.get("align") or "center").lower(), "0 auto")
            table_style = f"width:auto;min-width:62%;margin:{edge}"
        breakable = " breakable" if len(rows) > 24 else ""
        anchor, cap, _ = compiler.caption("tbl", self.opts, self.line)
        source = compiler.source_line(self.opts, self.line)
        extra = f'<div class="src tnote">{note}</div>' if note else ""
        attr = f' style="{table_style}"' if table_style else ""
        compiler.emit(
            f'<figure class="tbl tech{breakable}{classes}" id="{anchor}"{box}>{cap}'
            f'<table class="data table-{chosen} {cls}"{attr}><thead>{top}</thead><tbody>{body}</tbody></table>'
            f"{after}{source}{extra}</figure>"
        )


def run(compiler, body, line, keys, build):
    compiler.ensure_section(line)
    head_lines, rest = compiler.split_options(body, known=keys)
    opts = Options.parse(head_lines, compiler.report, line.where)
    job = Job(compiler, opts, rest, line)
    try:
        build(job)
    except Bad as error:
        compiler.report.error(error.where or line.where, error.message)
    except (ValueError, KeyError, IndexError, ZeroDivisionError, OverflowError, TypeError, RecursionError) as error:
        compiler.report.error(line.where, f"this block could not be drawn ({type(error).__name__}: {error})")
    opts.finish(keys)


def keys(*names):
    return FIGURE_KEYS | {"style", "place"} | set(names)
