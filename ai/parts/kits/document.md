### Document parts (letters, memos, forms, front matter, quotes, poems, QR codes, PDF pages)

Every block below is closed with `:::`, except `:::contents`, `:::list-of-figures`, `:::list-of-tables` and `:::numbering`, which are one line.

**Landscape pages.** Put `:::landscape-start` (then `:::`) before wide blocks and `:::landscape-end` (then `:::`) after them: every block in between, of any kind, prints on sideways pages, and a level-1 heading in between starts a new sideways page. The short form `:::landscape` ... `:::` still works for a plain table or text with no blocks inside it. The setting `orientation: landscape` turns the whole document sideways (then the same markers give upright pages).

**Contents where you want it.** `:::contents` prints the contents page at that spot instead of after the cover (for example after an abstract or a title page). `:::list-of-figures` and `:::list-of-tables` print those lists, each on its own page, where they stand. Without these blocks the settings `contents:`, `list-of-figures:` and `list-of-tables:` place them at the front as usual.

**Appendix.** `:::appendix Interview transcript` then `:::` prints a level-1 heading "Appendix A: Interview transcript"; the next is B, then C. It is listed in the contents, is outside the word count, and numbers its figures and tables A1, A2. A typed `# Appendix A: ...` heading still works.

**Page numbering from here.** `:::numbering start` (or `restart`, `restart 5`, `hide`, `skip`, plus a style word `numbers`, `roman`, `Roman`, `letters`) changes the numbers from the page where the next block begins.

**Watermark from here.** `:::watermark` with `text: Draft` prints a faint diagonal word on every page from the page where the next block begins. A later `:::watermark` with no text stops it. The setting `watermark: Draft` puts it on every page.

**Not counted.** `:::nocount` wraps text that prints normally but is left out of the word count (a research question box, a transcript excerpt).

**Divider.** `:::divider` draws a hairline across the text. `look: short` draws a short centred rule, `look: stars` three spaced stars (a scene break).

**Pull quote** `:::pullquote` (options `by:`, `align: center`, then `---`, then the quote): a line from your own text set large between two rules; it is not counted twice. **Epigraph** `:::epigraph` (option `by:`): a short quotation at the start of a chapter, set on the right with its author under it.

**Poem or verse** `:::verse` keeps every line break. Options: `title:`, `by:`, `numbers: 5` (a line number every 5 lines). Then `---` and the lines; spaces at the start of a line indent it (two spaces per step), a blank line starts a new stanza.

```
:::verse
by: Robert Frost
numbers: 5
---
Two roads diverged in a yellow wood,
And sorry I could not travel both
  And be one traveler, long I stood
:::
```

**Letter heading** `:::letter` with `date:` (a date or `today`) and `layout: block` (everything on the left; the default `classic` puts your address and the date on the right), then `---`, then `From:` and `To:` each followed by one address line per line.

```
:::letter
date: today
---
From:
Jane Smith
12 High Street
To:
Ali Hassan
4 Mill Lane
:::
```

**Memo heading** `:::memo` with option lines only: `to:`, `from:`, `cc:`, `date:` (or `today`), `subject:`, and `title: memorandum` or `title: none` (default Memo). Empty lines are left out.

**Signature lines** `:::signature` (option `date: yes` adds a date line beside each), then `---`, then one person per line as `Name | Role` (role optional). Two signers sit side by side. An empty block prints one blank line marked Signature.

**Form fields** `:::form` then one field per line: `Full name` (a label with a line), `Date: half` (two halves share a row), `Comments: 4 lines` (writing space under the label), `I agree: tick` (a tick box).

**QR code** `:::qr` with `link:` (a web address; `https://` is added when missing), optional `label:` (printed above the link), `text: no` (do not print the link), `size: small | medium | large`, `align: left | center | right`.

**Pages from a PDF** `:::pdf` with `src:` (a PDF file), optional `pages: 1-3, 5` (all pages when left out) and `frame: no`. Each page is scaled to fit inside the margins on its own page; put an `:::appendix` above it to list it in the contents.

**Images side by side** `:::figures` with `cols: 2`, `caption:`, then `---` and one `path | sub-caption` per line: each image gets a letter (a), (b) under one numbered caption. **Tree** `:::tree` takes an indented outline (two spaces per level) and draws it top down (a classification, a family, any hierarchy).
