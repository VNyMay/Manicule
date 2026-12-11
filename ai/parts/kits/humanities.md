### Humanities (history, geography, languages, literature, music, art, philosophy)

Options go on the first lines, then (optionally after a line of `---`) the content lines. A line starting with `#` is a group heading in every block that lists rows. Drawn blocks are numbered figures and take `caption`, `id`, `source`, `width`, `align` and `wrap`; table blocks are numbered tables and take `caption`, `id`, `source`, `style` (classic, grid, striped, minimal), `size` (small, tiny), `note` and `heads` (new column names separated by commas). Text blocks (`extract`, `keypeople`, `closereading`, `scansion`, `chordsheet`, `artlabel`, `premises`) have no caption.

**Source extract** `:::extract`: `label: Source A`, `from: who made it and where`, `date:`, then the text of the source.

```
:::extract
label: Source A
from: From a speech by Winston Churchill at Fulton, Missouri
date: 5 March 1946
---
From Stettin in the Baltic to Trieste in the Adriatic, an iron curtain has descended across the Continent.
:::
```

**Source analysis** `:::sourceanalysis` (table): `# Source A: name` starts a source, then `Aspect: text` lines (any aspects, such as Origin, Purpose, Value, Limitation). Two or three sources print side by side.

**Causes and consequences** `:::causechain` (figure): `event:` is the box in the middle. Lines are `Group: point; point`. Groups whose name contains cause, trigger, background or long/short go on the left; consequence, effect, result, impact or outcome go on the right.

```
:::causechain
caption: Causes and consequences of the French Revolution.
event: The French Revolution (1789)
---
Long-term causes: Royal debt; Unfair taxation
Short-term causes: Bad harvests
Trigger: Storming of the Bastille
Consequences: End of the monarchy; Rise of Napoleon
:::
```

**Timeline to scale** `:::timescale` (figure): `1485-1603: Tudors` is a period (bar), `1588: Spanish Armada` an event (marked below the axis). Years may be `500 BC`, `43 CE`, `c. 1450` or `-500`; an end of `now` means the present. `# Name` puts the periods after it in their own labelled rows. Options `from`, `to`, `step`.

**Key people** `:::keypeople`: `title:` then `Name (1858-1928): what they did`.

**Historiography** `:::historiography` (table): `Historian (year): argument | evidence`, with `# School` headings. **Perspectives** `:::perspectives` (table): `Group: view | reason`.

**Climate graph** `:::climate` (figure): twelve lines `Jan: 5.2, 55` (mean temperature, rainfall), or the lines `Rainfall: 12 numbers` with `Temperature:` (or `Max:` and `Min:`) of 12 numbers. Options `units: imperial` (°F and inches), `totals: no`.

```
:::climate
caption: Climate graph.
---
Jan: 5.2, 55
Feb: 5.3, 41
Mar: 7.6, 42
Apr: 9.9, 44
May: 13.3, 49
Jun: 16.5, 45
Jul: 18.7, 45
Aug: 18.5, 50
Sep: 15.7, 49
Oct: 12.0, 69
Nov: 8.0, 59
Dec: 5.5, 55
:::
```

**Cross-section** `:::transect` and **river long profile** `:::longprofile` (figures): `distance: height`, optionally `| label`. Options `x` and `y` (axis titles; units in brackets such as `(m)` or `(km)` let the vertical exaggeration be printed), `smooth: no`.

**Wind rose** `:::windrose` (figure): `N: 12` per compass point (4, 8 or 16 points), or several numbers per line for speed bands; `bands: 1-10 km/h, 11-20 km/h`, `calm: 4`.

**Kite diagram** `:::kite` (figure): `at: 0, 10, 20, 30` (sample points), then `Species: cover at each point`; `x:` axis title.

**Triangular graph** `:::ternary` (figure): `a`, `b`, `c` name the top, left and right corners; lines `Sample 1: 20, 60, 20` (top, left, right, adding to 100).

**Storm hydrograph** `:::hydrograph` (figure): `time: rainfall, discharge` per line, like `6: 14, 5`. Peaks and lag time are marked; `labels: no` hides them. Options `time`, `rain`, `flow` (axis titles).

**Demographic transition model** `:::dtm` (figure): curves are drawn for you. Lines `Niger: 2` place countries under a stage; `mark: 3` shades a stage; `stages: 4`.

**Spearman's rank** `:::spearman` (table): `x:` and `y:` name the two measures, then `Site 1: 50, 820`. Ranks, d, d² and rs are worked out (rank 1 is the highest; `order: low` reverses).

**Verb table** `:::conjugation` (table): `verb: parler`, then one form per line (`je parle`), each tense starting with `# Present`. Endings are marked; `endings: no` turns this off, `stem:` fixes the stem, `pronouns: no` for languages written without them, `|` between pronoun and a form of several words (`nous | avons parlé`).

**Declension** `:::declension` (table): `columns: Singular, Plural`, then `Nominative: der Mann | die Männer`.

**Pronunciation** `:::ipa` (table): `word: transcription | meaning`. `brackets: square` or `none` (default slashes), `input: xsampa` to type X-SAMPA (`k{t` becomes kæt).

**Translation table** `:::translation` (table): `original | literal | idiomatic`.

**Annotated passage** `:::closereading`: one line of the passage per line; text after `||` is a margin note beside it. `numbers: 5` (line numbers every 5, 0 for none), `start:`, `title:`, `by:`. Blank lines are stanza gaps.

**Scansion** `:::scansion`: verse lines with syllables split by `-` (`com-pare`). `meter: iambic` (trochaic, anapestic, dactylic, spondaic, none) sets the marks; a line of `x` and `/` under a verse line sets its marks instead; `|` and `||` mark feet and caesura; `rhyme: ABAB`; `feet: no`; `marks: cross`.

```
:::scansion
rhyme: AB
---
Shall I com-pare thee to a sum-mer’s day?
Thou art more love-ly and more tem-per-ate:
:::
```

**Theme tracker** `:::motifs` (table): `parts: Act 1, Act 2, Act 3`, then `Theme: 1, 3, 5+` (part numbers or names; `+` is a strong appearance), optionally `| note`.

**Quotation bank** `:::quotebank` (table): `quotation | where | technique | effect`.

**Chord diagrams** `:::chords` (figure): chord names on a line (`C G Am F`, common chords are built in) or `Name: x32010` frets from the lowest string (`x` not played, spaces between frets above 9), optional `| fingers`. `instrument: ukulele`.

**Lyrics with chords** `:::chordsheet`: `title`, `by`, `key`, `capo`, `tempo`, `time`; chords in square brackets before the syllable (`[C]Twinkle, twinkle, [F]little [C]star`); `# Chorus` labels a section.

**Scale** `:::musicscale` (figure, drawn on a staff): one scale per line, `D major`, `A harmonic minor`, `E dorian`, `G blues`, `C chromatic` (also natural and melodic minor, the modes, major and minor pentatonic, whole tone). Options `clef` (treble, bass, alto, tenor), `octaves: 2`, `direction: both`, `degrees: yes`, `names: no`, `signature: no`, `notes: quarter`.

**Keyboard** `:::piano` (figure): `C major: C4 E4 G4` marks keys (C4 is middle C); `from`, `to` set the range; `names: no`.

**Circle of fifths** `:::fifths` (figure, no content): `key: G` marks a key (`Em` for a minor key), `related: yes`, `minor: no`, `signatures: no`.

**Set list** `:::setlist` (table): `title | key | tempo | 3:10`, `# Set` headings; the total time is added.

**Artwork label** `:::artlabel`: `artist`, `life`, `title`, `date`, `medium`, `size`, `collection`, `credit`, `number`, then optional text about the work; `wrap: right` floats it beside the text.

**Visual analysis** `:::visualanalysis` (table): `Element: observation`, with `# Elements` and `# Principles` headings.

**Argument in standard form** `:::premises`: one premise per line, `C: conclusion` for a conclusion (rule above, ∴ in front), `| reason` on the right. `therefore: word` or `none`, `numbers: p` (P1, P2, C) or `none`.

For a shaded world map or a location map with a scale bar and north arrow, use the Map block (`shade: here`, `scale: yes`, `north: yes`).
