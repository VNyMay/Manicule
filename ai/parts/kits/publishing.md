### Publishing (books, letters, CVs, papers, news, scripts)

**Book parts.** `:::dropcap` sets its first paragraph with a dropped initial and the first line in small caps (`lines: 2|3|4`, `smallcaps: line|none|<number of words>`, `color: ink|accent`). `:::ornament` is a scene break mark (`mark: asterism|dinkus|hedera|dots`, or `:::ornament hedera`). `:::chapter The Storm` opens a chapter on a new page, lower down, numbered and listed in the contents (`look: classic|numeral|part`, `label: Chapter` or `none`, `numbers: digits|words|roman`, `number: 3` to restart or `none`). Parts keep their own count. `:::dedication` (one line per line) and `:::copyright` (small type at the page foot; `place: bottom|top|here`) each take a page of their own without a page number (`folio: yes` keeps it). `:::bio About the author` with `name:` and optional `photo:` runs the name in small caps into the text.

```
:::chapter The Keeper's Log
look: numeral
:::

:::dropcap
The storm came in from the west on a Tuesday...
:::

:::ornament
:::
```

**Letters and CVs.** `:::letterhead Name` (`layout: centered|left|split`, `logo:`, `rule: no`); body lines are detail rows, items separated by `|`. `:::closing` with `close: Yours sincerely,`, `name:`, `role:`, `signature: image.png` (else a space to sign), `enclosures:`, `copies:`, `align: left|right`. `:::experience` and `:::education`: entry lines `Role | Organisation | 2019 - now`, then `- point` lines under an entry. `:::skills`: `Area: item, item` lines.

```
:::experience
Senior editor | Northern Press, Whitby | 2019 - now
- Led a team of six editors
:::
```

**Papers and reports.** `:::titleblock Title` (`subtitle:`, `date:`, `align: center|left`): one author per line, `Name | Affiliation; Affiliation | email`; affiliations are numbered for you and an email marks the corresponding author. `:::keypoints` (title in the opening line, default Key points): one point per line. `:::paragraphs` numbers paragraphs separated by blank lines; indent two spaces for 1.1 and four for 1.1.1 (`style: decimal|legal` gives 1, (a), (i); `start: 1`); the count continues across blocks. `:::passage` prints line numbers beside every fifth printed line (`every: 5`, `start: 1`, title in the opening line). `:::sidebar Title` floats a narrow box beside the text (`side: right|left`, `width: 38%`). `:::interlinear` numbers language examples: lines are the words, a gloss with one item per word (capital labels print in small caps), and a translation; `[Language]` as a first line names it; a blank line adds sub-example b. `:::abbreviations` lists every `Full Name (ABBR)` found in the text plus `ABBR: meaning` lines (`auto: no` for only your own). `:::index` (place it after the text): one term per line, `term: other forms`, indented sub-entries, `term: see other`; page numbers come from the finished pages (`columns: 1|2|3`, `letters: no`). `:::facts Document control` with `Label: value` lines. `:::notice Confidential` sets small print with a run-in title.

**News.** `:::masthead Name` with `tagline:`, `issue:`, `date:`, `price:`. `:::headline Headline` with `kicker:`, `byline:`, `dateline:`, then the standfirst as the body.

**Scripts.** `:::screenplay` uses Fountain rules: `INT. PLACE - NIGHT` scene headings, a NAME in capitals on its own line followed by dialogue, `(parenthetical)`, `CUT TO:`, `> centred <`, `===` page break (`font: courier|document`). `:::play`: `# Act`, `## Scene`, `(direction)` on its own line, `Name: speech` (`names: beside|above`). `:::transcript`: `[00:01:23] Name: words` lines (`style: transcript|interview`; interview sets the first speaker's questions in bold). `:::parallel` (`left:`, `right:` headings): the original, a line `===`, then the translation; paragraphs pair in order.
