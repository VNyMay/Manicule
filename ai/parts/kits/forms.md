### Forms, worksheets, puzzles and paper (things printed for people to fill in by hand)

None of these blocks take a caption and none count towards the word count. Options go first, then `---`, then the body. Generated blocks (puzzles, shuffles, sums) take `seed: 7`; the same seed always prints the same result, so copy a block with the same seed and `answers: yes` to print an answer key later in the document. `*2` after a label makes it twice as wide as the others.

| Block | What to write |
|---|---|
| `:::boxfields` | Boxed form cells with a small label in each. One row per line, `\|` between cells: `Surname *2 \| First name \| Title`, `Address: 3 lines` for a taller cell. Options `title: Your details` (a band on top), `shade: yes`. |
| `:::officeuse` | Same as boxfields, shaded, headed "For office use only" (`title:` changes it). |
| `:::charboxes` | One box per character: `Postcode: 8`, `Date of birth: DD/MM/YYYY` (faint letters in the boxes), `Number: 4-4-4`. |
| `:::tickboxes` | `Title: Mr; Mrs; Ms; Other...` (a choice ending in `...` gets a line to write on), `How did you hear about us? Friend; Online`, or a lone line `I agree to the terms` for one box. Options `layout: row` or `column`, `columns: 2` (with column), `shape: box` or `circle`. |
| `:::surveyscale` | One statement per line, each with a row of circles. `scale:` is `agree` (default, five points), `agree4`, `frequency`, `satisfaction`, `quality`, `yes-no`, `yes-no-unsure`, `true-false`, `1-5`, `1-10`, or your own list `Never, Sometimes, Often`. Options `numbers: yes`, `mark: box`, `title:` (heading over the statements). |
| `:::selfcheck` | "I can" statements with tick boxes under `Not yet, Nearly, Got it` (change with `scale:`). `title: I can...`. |
| `:::truefalse` | Numbered statements with True and False boxes. `[T] The Sun is a star.` / `[F] Bats are birds.` records the answer; `answers: yes` ticks them. `scale: yes-no` for Yes and No. |
| `:::replyslip` | A dashed cut line with scissors, then the slip: a plain sentence, `[ ] Yes [ ] No` ticks, `Name *2 \| Class` writing lines side by side, `Comments: 2 lines`. Options `title: Reply slip`, `cut: no`. |
| `:::filltable` | A table with empty rows. `columns: Word, Meaning *3`, `rows: 12`, `numbers: yes`, `height: 9mm` (row height), `title:`, `fields: Name, Date` (writing lines above). Body lines fill the first rows, cells split by `\|`. |
| `:::signin` | A numbered sign-in sheet (filltable with columns Name, Signature, Time and 20 rows by default); same options. |
| `:::lines` | Ruled answer lines. `count: 4`, `spacing: 8mm`, `style: solid`, `dotted` or `dashed`, `label: Answer:`, `numbers: yes`, `margin: yes`, `page: yes` (fills a new page). |
| `:::answerbox` | A framed space. `height: 6` (lines) or `50mm`, `label: Show your working`, `fill: blank`, `lines`, `squares` or `dots`, `spacing: 5mm`, `marks: 4` (prints [4] under it). |
| `:::cloze` | Sentences with each missing word in brackets: `Plants need [light] to grow.` Options `bank: yes` (shuffled word box, default), `extra: oxygen, roots` (wrong words in the bank), `gaps: equal` or `fit`, `numbers: yes`, `title:`, `answers: yes`. |
| `:::matching` | `Paris = France` per line; the right side prints shuffled and lettered. `write: lines` (dots to join) or `letters` (boxes), `extra: Germany`, `title:`, `answers: yes`. |
| `:::ordering` | Items in the right order, one per line; they print shuffled with a box to number each. `title:`, `answers: yes`. |
| `:::markgrid` | `1: 6` per line (question: marks); prints Question, Out of, Mark and the total. `questions: 5` without lines, `layout: across` or `down`, `title: For examiner's use`. |
| `:::rubric` | `levels: Beginning (1), Developing (2), Secure (3)`, then `Criterion: level 1 text; level 2 text; level 3 text` per line. `score: yes` adds a score column, `title:` heads the first column. |
| `:::cards` | One card per line on a grid with dashed cut lines; `\|` starts a new line on a card. `columns: 2`, `height: 55mm`, `lines: 3` (ruled lines on each card), `repeat: 4` (copies, for exit tickets), `align: center`, `size: large` (name cards). |
| `:::flashcards` | `Front: back` per line. Prints a page of fronts, then a page of backs mirrored for double-sided printing. `columns: 2`, `rows: 4`, `backs: no`. |
| `:::bingo` | Words one per line or split by commas. `size: 5` (3 to 6), `count: 4` cards, `free: yes` (odd sizes), `title: Vocabulary bingo`. Needs at least size times size words. |
| `:::seating` | Names in seat order, front row first, `-` for an empty desk. `rows: 5`, `columns: 6`, `group: 2` (desks together between aisles), `front: Front` (or `no`), `numbers: yes`. |
| `:::arithmetic` | No body. `ops: + - x /`, `range: 1-12`, `count: 20`, `columns: 4`, `layout: across` or `stacked`, `missing: yes` (a gap anywhere in the sum), `negatives: yes`, `title:`, `answers: yes`. Division always comes out whole. |
| `:::crossword` | `answer: clue` per line; the grid and numbering are built for you, answers of two or more letters, spaces allowed (`ice cream: ...` shows (3,5)). Options `title:`, `lengths: no`, `cell: 8` (square size in mm), `answers: yes`. Words that cannot cross another are reported. |
| `:::wordsearch` | Words split by commas, spaces or new lines (a phrase on its own line or between commas stays together); up to about 100. `file: words.txt` adds words from a text file. Directions are switches: `right`, `down`, `down-right`, `up-right` (on by default), `left`, `up`, `down-left`, `up-left` (off), each `yes` or `no`; or `directions: all` or a list like `directions: right, down, up-left`. `level: easy`, `medium` or `hard` still works as a starting set. `shape: square`, `circle`, `diamond` or `heart`. `message: well done` hides a message in the leftover letters. `size: 12` (up to 40), `list: no`, `title:`, `answers: yes` (highlights every word). |
| `:::scramble` | One word per line, with an optional hint after a colon: `comet: orbits the Sun`. `title:`, `answers: yes`. |
| `:::sudoku` | No body. `level: easy`, `medium` or `hard`, `size: 9`, `6` or `4`, `count: 2` (up to 6), `answers: yes`. Every puzzle has exactly one solution. |
| `:::maze` | No body. `size: 15` (width in squares), `rows: 20`, `labels: no`, `answers: yes` (draws the path). |
| `:::cryptogram` | The message as the body. `hints: 2` (letters given), `key: no` (hides the A to Z table), `title:`, `answers: yes`. |
| `:::lined` `:::squared` `:::dotgrid` `:::graphpaper` `:::isometric` `:::hexpaper` `:::staves` `:::handwriting` | Printable paper, exact to the millimetre. `height: page` (default, fills a new page) or `80mm`. `fields: Name, Date` adds writing lines on top. Spacing: `spacing: 8mm` (lined, plus `margin: no`), `size: 5mm` (squared, dotgrid, hexpaper side, isometric `size: 10mm` with `style: dots` or `lines`), graphpaper `size: 2mm` and `major: 10mm`, staves `size: 8mm` (staff height) and `count: 10`, handwriting `size: 10mm` (letter height) and `descenders: no`. |
| `:::polar` | Polar graph paper. `rings: 10`, `step: 15` (degrees), `size: 150mm`, `labels: no`. |
| `:::cornell` | A full Cornell notes page. `fields: Topic *3, Date` (default; `no` removes), `spacing: 8mm`, `summary: 55mm`. |
| `:::storyboard` | Frames with lines under each; body lines are captions in order. `columns: 3`, `rows: 2`, `ratio: 16:9`, `lines: 2`, `numbers: no`. |

```
:::cloze
title: Fill in the gaps
extra: oxygen
---
Plants make their own food by [photosynthesis].
They take in [carbon dioxide] through their [leaves].
:::

:::replyslip
title: Science museum trip
---
I give permission for my child to go on the trip on Friday 14 May.
[ ] Yes [ ] No
Child's name *2 | Class
Signature *2 | Date
:::
```
