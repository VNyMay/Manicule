### Citations and the reference list (automatic)

Students never format citations by hand. List the sources once, cite them with `[@key]`, and the builder writes the in-text citations and the reference list in the chosen style.

Setting (top of the file): `citations: apa` (default), `mla`, `harvard`, `chicago` (author-date), `chicago-notes` (notes and bibliography: each citation becomes a footnote) or `ieee` (numbered). A sources file can also be named there: `sources: references.bib` (BibTeX) or a CSL-JSON `.json` export from Zotero or Mendeley.

Sources are typed in a `:::sources` block. Each source starts with `@key` on its own line, then `field: value` lines, and sources are separated by a blank line.

```
:::sources
@smith2020
type: book
author: Smith, John; Lee, Ann
year: 2020
title: The Industrial Revolution
publisher: Oxford University Press
city: Oxford

@lee2019
type: article
author: Lee, Ann
year: 2019
title: Steam and the city
journal: Journal of Economic History
volume: 79
issue: 3
pages: 645-690
doi: 10.1017/s0022050719000421

@bbc2021
type: website
author: {BBC News}
date: 2021-05-02
title: How the Industrial Revolution changed Britain
site: BBC
url: https://www.bbc.co.uk/news/example
accessed: 2026-11-01

@wave1831
type: image
author: Hokusai, Katsushika
year: 1831
title: The Great Wave off Kanagawa
site: Wikimedia Commons
url: https://commons.wikimedia.org/wiki/File:Great_Wave.jpg
licence: Public domain
:::
```

Types: `book`, `article`, `website`, `chapter`, `report`, `thesis`, `newspaper`, `video`, `dataset`, `ai`, `lecture`, `interview`, `image`, `social`. Fields: `author` (several separated by `;`, written `Last, First`; an organisation in braces `{BBC News}`), `editor`, `translator`, `year` or `date` (`2021-05-02`), `title`, `journal`/`site`/`book`/`newspaper`/`container`, `publisher`, `city`, `volume`, `issue`, `number`, `pages`, `edition`, `url`, `doi`, `accessed`, `school`, `degree`, `version`, `medium`, `licence` (for pictures, e.g. `CC BY-SA 4.0`).

**Missing details.** Manicule's Check warns about every cited source that lacks a detail its style prints, for example "Smith 2020 has no publisher": the author, title, year (or date for websites and videos), the publisher of a book or chapter, the journal and the volume or pages of an article, the book title of a chapter, the newspaper's name, the link of a website or video, and the access date of a website or video in MLA, Harvard and IEEE. The student can fill them in on the source card, but it is better to get them right first: ask the student for each of these fields for every source, write only what they give you, and never guess. If a detail does not exist (an undated web page), say so in your notes.

In the text:

| Write | Result (APA) |
|---|---|
| `[@smith2020]` | (Smith & Lee, 2020) |
| `[@smith2020, p. 14]` | (Smith & Lee, 2020, p. 14) |
| `[@smith2020; @lee2019]` | (Lee, 2019; Smith & Lee, 2020) |
| `[-@smith2020]` | (2020) |
| `@smith2020` | Smith and Lee (2020) |
| `[@smith2020]{sentence}` | Smith and Lee (2020), for any key |
| `[@smith2020]{full}` | the whole entry, exactly as the reference list prints it |
| `[@smith2020]{title}` | *The Industrial Revolution* (quoted or italic, as the style wants) |
| `[@bbc2021]{title link}` | the title as a link to the source |
| `[@bbc2021]{link}` | https://www.bbc.co.uk/news/example |
| `[@wave1831]{by}` | By K. Hokusai, Public domain, via Wikimedia Commons |
| `[@lee2019]{adapted}` | Adapted from “Steam and the City,” by A. Lee, 2019, ... |
| `[@lee2019, p. 650]{data}` | Data from “Steam and the City,” by A. Lee, 2019, ..., p. 650 (...) |
| `[@bbc2021]{courtesy}` | Courtesy of BBC |
| `[@wave1831]{photo}` | Photo: K. Hokusai, Public domain, via Wikimedia Commons |
| `[@wave1831]{prefix="Image:"}` | Image: K. Hokusai, Public domain, via Wikimedia Commons |
| `[@smith2020]{unlisted}` | (Smith & Lee, 2020), but left out of the reference list |

Words in `{...}` combine, like `{by unlisted}`. A page prints with brackets, sentence, year, `adapted` and `data` only. Several sources share one lead: `[@smith2020; @lee2019]{by}` gives "By J. Smith and A. Lee; A. Lee". In Harvard, Chicago and MLA a listed source is credited short ("Adapted from Lee (2019, p. 650)"), an unlisted one in full. A `source:` line that starts with a `by`, `adapted`, `data`, `courtesy`, `photo` or `prefix` citation gets no extra "Source:" label; `source: [@key]{full}` prints "Source:" and the whole entry. `unlisted` keeps a mention out of the list unless the source is cited normally elsewhere. In IEEE, `adapted` and `data` point to the number ("Adapted from [3, p. 5]") and an unlisted mention shows the author and year instead of a number. In `chicago-notes`, `full`, `title`, `link` and the credits stay in the text instead of becoming a footnote, and credits use the note form.

Put the list where it belongs: a `# References` heading followed by `:::bibliography` (add `all: yes` to list sources that were not cited). Only cited sources are listed, sorted for the style (numbered in order of appearance for IEEE), with hanging indents and italics. Missing keys are reported with a "did you mean" hint, and uncited sources are warned about.
