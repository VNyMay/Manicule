### Charts and data display

These blocks extend `:::chart` (which already does line, scatter, bar, side bars, histogram, pie, donut, formula, error bars, trend lines and log axes; use it for those). Every block below is a numbered figure (the table blocks `datatable`, `compare` and `sparklines` are numbered tables) and takes `caption`, `id`, `source`, `width`, `align`, `wrap`. Colours come from the document accent; `colors: #1f4e79, #c0392b` overrides them in order. Number options on every block: `decimals: 1`, `prefix: $`, `unit: %` (printed after each number; `°C`, `kg` work too).

Table blocks take a pipe table after `---` (first row = column names, first column = labels), or `src: data.csv` / `src: book.xlsx` with `sheet: Name` to read a file in the document folder.

| Block | What to write |
|---|---|
| `:::stackedbar` | Table: one row per bar, one column per part. `percent: yes` (100% bars), `direction: across`, `labels: yes` (values in segments), `total: yes`, `ylabel`, `xlabel`, `legend: none`. |
| `:::area` | Table: first column the time (numbers or names), one column per area. Stacked by default (`stacked: no` overlaps); `percent: yes`. Notes: `band: 2008 to 2009 | Recession`, `mark: 2020, 340 | Peak` (repeatable). |
| `:::combo` | Table: bars for every column except those in `line: Margin, Target`. `right: yes` gives the line its own right axis (`y2label`, `right-unit: %`). Also `band`, `mark`, `labels`. |
| `:::radar` | Table: one row per spoke (3 or more), one column per shape. `max: 10`, `levels: 5`, `fill: no`, `values: yes`. |
| `:::heatmap` | Table of numbers with row and column labels. `scheme: sequential` or `diverging` (`mid: 0`), `values: no`, `key: no`, `min`, `max`. |
| `:::slope` | Table: name, before, after (more columns add stages). `highlight: Name, Name` greys the rest. Rising lines in the accent, falling in red. |
| `:::dotplot` | Table: name and one or two value columns (two are joined, a dumbbell). `sort: down`, `values: yes`, `xlabel`. |
| `:::multiples` | Table: first column the time, one small chart per other column. `cols: 3`, `kind: line`, `area` or `bar`, `same-scale: no`. |
| `:::candlestick` | Table with Date, Open, High, Low, Close. `style: colour` (green and red; default black and white). |
| `:::poppyramid` | Table: age group, then two columns (like Male, Female). Youngest drawn at the bottom. `percent: yes`, `xlabel`. |
| `:::likert` | Table: one row per statement, one column per answer from most negative to most positive (counts or %). `sort: down`, `values: no`. |
| `:::datatable` | Table of numbers. `total: row`, `column` or `both`, `average: row`, `column` or `both`, `shade: yes`, `column` or `row`, `best: max` or `min` (bold), `size: small`. A column named Year is kept as labels. |
| `:::bubble` | Table: name, x, y, size, optional group. `xlabel`, `ylabel`, `size-label: population`, `xlog: yes`, `labels: no`. |
| `:::compare` | Table: options across the top, features down the side. Cells `yes`, `no`, `partly`, or Harvey balls `empty`, `quarter`, `half`, `three-quarters`, `full`; other text prints as written. `best: Plus` shades a column, `key: yes`. |
| `:::sparklines` | Lines `North: 32, 35, 31, 40`. `period: Last 8 weeks`, `change: percent`, `value` or `no`, `show: latest, min, max, first, average`. |
| `:::waterfall` | Start value, then changes: `Revenue: 500`, `Costs: -210`, `Other income: +15`, `Gross profit: total` (subtotal bar). `labels: no`, `connectors: no`. |
| `:::funnel` | `Stage: 12000` largest first. `percent: first`, `previous`, `both` or `no`. |
| `:::pareto` | `Cause: 42`. Sorted bars plus cumulative %; `cutoff: 80`, `ylabel`. |
| `:::lollipop` | `Name: 82`. `sort: down` (default) or `none`, `values: no`. |
| `:::waffle` | `Agree: 54%` (or counts). 10 by 10 squares; `split: yes` draws one grid per line; `total: 250`. |
| `:::progress` | `Survey: 75%` or `Raised: 7200 / 10000`. |
| `:::bullet` | `Revenue: 270, target 250, ranges 150 225 300` (optional `max 320`). `same-scale: yes`. |
| `:::gauge` | `This year: 78` (one dial per line) or options `value: 78`, `label`. `min: 0`, `max: 100`, `bands: 50, 80`, `target: 85`. |
| `:::treemap` | `Transport: 240`; a group line `Housing:` with indented `  Rent: 1200` lines. `percent: yes`, `values: no`. |
| `:::sankey` | `Salary -> Budget: 3000`, one flow per line, no loops. `values: no`. |
| `:::keyfigures` | `Revenue: $4.2m | +12% on last year` (figure as typed, optional change after `|`; + or - adds an arrow). `cols: 3`. |
| `:::rating` | `Screen: 4` or `Camera: 7/10`. `out-of: 5`, `shape: bar`, `values: no`. |
| `:::parliament` | `Party: seats` in seating order. `majority: no`, `colors` for party colours. |
| `:::rangebar` | `Jan: -2 to 6` (a third number `Jan: -2, 6, 2` marks a middle). `direction: across`, `values: no`. |

```
:::stackedbar
caption: Electricity by source.
ylabel: TWh
total: yes
---
| Year | Coal | Gas | Wind |
|---|---|---|---|
| 2022 | 84 | 190 | 80 |
| 2023 | 61 | 172 | 82 |
:::

:::waterfall
caption: From revenue to profit ($k).
---
Revenue: 500
Cost of sales: -210
Gross profit: total
Wages: -120
Net profit: total
:::

:::keyfigures
Revenue: $4.2m | +12% on last year
Staff: 64
:::
```
