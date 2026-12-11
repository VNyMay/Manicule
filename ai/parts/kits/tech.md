### Code, software, computer science, electronics and data blocks

Options go above a line containing only `---`, the content below it. Figures and tables take `caption`, `id`, `source`, `width`, `align`. Code blocks print as numbered listings. Mistakes are reported with a line number.

**Diff** `:::diff`: lines starting `+` (added), `-` (removed) or a space (unchanged); `@@ -3,5 +3,5 @@` sets line numbers. Pasting `git diff` output works. Or write the old code, a line of `===`, then the new code and the diff is made for you. `name: file.py` (picks the colours), `lang: python`, `numbers: no`, `context: all` (whole file when diffing two versions).

```
:::diff
caption: Fixing the loop.
name: total.py
---
     result = 0
-    for i in range(1, len(items)):
+    for i in range(len(items)):
     return result
:::
```

**Code before and after** `:::codecompare`: old code, a line of `===`, new code; printed side by side with changed lines marked. `lang:`, `before: Old`, `after: New`.

**Code with callouts** `:::annotated`: end code lines with `# (1)`, `// (2)` or `<3>`; after a line of `===` write `1. note`. `lang: python`.

```
:::annotated
caption: Reading a file.
lang: python
---
with open(path) as f:  # (1)
    data = f.read()    # (2)
===
1. Opens the file and closes it again.
2. Reads the whole file.
:::
```

**File tree** `:::filetree`: one name per line, indented under its folder; `name  # note` adds a note; `highlight: main.py`. Output of the `tree` command also works.

**Keyboard shortcuts** `:::shortcuts`: `Ctrl+Shift+P: Command palette`; `Ctrl+K Ctrl+S` for a sequence; `Ctrl+Y, Ctrl+Shift+Z` for alternatives; `# Section` lines. `platforms: Windows, Mac` then `Ctrl+C | Cmd+C: Copy`. `symbols: yes` shows Mac key symbols.

**Command reference** `:::commands`: `git add <file>: Stage a file` (command, colon and space, description); `# Section` lines.

**API endpoint** `:::endpoint`: `method: POST`, `path: /users/{id}/orders`, `auth: Bearer token`. Body: a description, then sections `# Parameters` (rows `name | in | type | required | description`, fewer cells allowed), `# Request`, `# Response 201` (JSON bodies are coloured).

**SQL query and result** `:::sql`: small tables as `# students` followed by pipe rows (first row = column names), then the SQL. The query runs when the PDF is made and the result table is printed under it. `data: school.db` or `data: students.csv` loads tables from files, `tables: yes` prints the input tables, `show: query|result|both`, `rows: 20` limits the result.

```
:::sql
caption: Students older than 17.
---
# students
| name | age |
| Ana | 17 |
| Ben | 18 |

SELECT name FROM students WHERE age > 17;
:::
```

**Changelog** `:::changelog`: `## 1.2.0 - 2024-05-01` per version, then `Added: ...`, `Changed:`, `Deprecated:`, `Removed:`, `Fixed:`, `Security:` or `- plain item`. No caption.

**Regex diagram** `:::regex`: one regular expression, drawn as a railroad diagram. `flags: i`.

**Grammar diagram** `:::grammar`: EBNF rules, one per line: `digits = digit { digit } ;` with `"text"`, `|`, `[ optional ]`, `{ repeat }`, `( group )`, `"0" .. "9"`, and `? * +`. BNF `<name> ::= ...` also works.

**Test cases** `:::testcases`: a header row then pipe rows; the result column (last, or one named Result/Status) takes `pass`, `fail`, `skip`. Without a header, 5 cells mean ID | Test | Expected | Actual | Result and 6 add Data. A pass/fail count is printed.

**Requirements** `:::requirements`: `ID | Requirement | Priority | Status` rows; priorities `must, should, could, won't` or `high, medium, low`; `sort: priority`.

**Traceability matrix** `:::traceability`: `R1 Login: T1, T2` per requirement; uncovered requirements are flagged. `tests: T1, T2, T3` fixes the column order.

**User story** `:::userstory Title`: lines `As a ...`, `I want ...`, `So that ...`, then `Given/When/Then/And` acceptance criteria (each Given starts a scenario, `Scenario: name` names one). `id: US-12`, `priority: must`, `points: 3`. No caption.

**Use case diagram** `:::usecase System name`: `Member: Borrow a book, Return a book` per actor; `Borrow a book includes Check membership`; `Pay a fine extends Return a book`.

**Database table** `:::dbtable Students`: header `Field | Type | Key | Description`, rows like `class_id | INTEGER | FK classes.id | The class`. Rows after a line of `===` are sample data.

**Karnaugh map** `:::kmap`: `m(0, 2, 5, 7)` ones, `d(1)` don't cares, `M(...)` zeros, or a Boolean expression (`A AND NOT B OR C`). 2 to 4 variables; `vars: A, B, C, D`, `form: pos` for product of sums. Draws the groups and prints the simplified expression.

```
:::kmap
caption: Simplifying F.
---
m(0, 2, 5, 7, 8, 10, 13, 15)
:::
```

**Finite automaton** `:::automaton`: `q0 -> q1 : a, b` per transition (`eps` for an empty move); `start: q0`, `accept: q2, q3`, `layout: line|circle`, `table: yes` adds the transition table.

**Turing machine tape** `:::tape`: `q1: 1 0 [1] 1 _` (head in brackets, `_` blank); several lines show steps.

**Memory layout** `:::memory`: rows `0xFFFF | Stack | down` (address, content, note; `up`/`down` draw growth arrows), `...` for a break, `*Code` highlights, `# main()` groups the rows below as a stack frame.

**Bit fields** `:::bitfield`: `Version: 4` per field (width in bits), `Flag: 1 = 1` shows the value in bits, `reserved` is shaded. `bits: 32` per row, `numbers: lsb|msb|none`.

**Binary arithmetic** `:::binarith`: one sum, `0110 + 0111`, `1101 - 0110` or `1011 x 101`; carries and borrows shown. `bits: 4` shows overflow and makes subtraction use two's complement; `base: 16`.

**Floating point** `:::ieee754`: a number (`-6.25`), or a bit pattern (`0x40490FDB`); `format: single|double|half`. Shows the bits and the working.

**Trie** `:::trie`: words separated by commas; `highlight: cart`, `compact: yes`.

**Huffman coding** `:::huffman`: a message, or counts `A: 5, B: 2, C: 1`; prints the tree and the code table. `show: tree|table|both`.

**Dynamic programming table** `:::dptable`: `problem: lcs` or `edit` with two lines of text; `problem: knapsack` with `capacity: 7` and items `Map: 1, 1` (weight, value); `problem: coins` with `amount: 11` and coin values `1, 2, 5`.

**Complexity table** `:::complexity`: algorithm names, one per line (bubble, insertion, selection, merge, quick, heap, counting, radix, bucket and tim sort; linear, binary, jump and interpolation search; bfs, dfs, dijkstra, bellman-ford, floyd-warshall, prim, kruskal, topological sort), or `My sort: n, n^2, n^2, 1` (best, average, worst, space). `highlight: merge sort`.

**CPU scheduling** `:::scheduling`: `P1 | 0 | 5` (name, arrival, burst, optional priority); `algorithm: fcfs|sjf|srtf|priority|ppriority|rr`, `quantum: 2`. Prints a Gantt chart and the waiting and turnaround times.

**Page replacement** `:::paging`: the reference string; `algorithm: fifo|lru|optimal`, `frames: 3`.

**Subnet** `:::subnet`: `192.168.10.77/26` per line; `split: 4` divides one network into subnets.

**Timing diagram** `:::timing`: `name: wave labels` per signal in WaveDrom wave notation (`p n` clocks, `0 1` levels, `x` unknown, `z` high impedance, `=` data, `.` continue, `|` gap); data labels follow the wave (`data: x.=.=.x. A1, A2`); `# Group` headings; `ticks: yes`.

```
:::timing
caption: A read cycle.
---
clk: p.......
addr: x.=...x. A1
rd: 1.0...1.
:::
```

**Pinout** `:::pinout NE555`: `1: GND` per pin, `!RESET` for active low, `*PB5` highlights; `package: dip|header`.

**Bill of materials** `:::bom`: header `Ref | Part | Qty | Unit cost`, rows `R1, R2 | Resistor 10k | 2 | 0.05` (empty Qty counts the refs); `currency: $`. Totals are added up.

**Resistor colour code** `:::resistor`: `4.7k 5%` or `yellow violet red gold` per line; `bands: 4|5`.

**Control loop** `:::controlloop`: options only: `controller:`, `actuator:`, `plant:`, `sensor:`, `disturbance:`, `reference:`, `output:`, `loop: open`.

**Confusion matrix** `:::confusion`: optional header `Actual | Cat | Dog`, then rows `Cat | 50 | 3` (actual class first). `percent: yes`, `metrics: no` hides the precision and recall table.

**Model comparison** `:::metrics`: a table with a header row; the best value of each number column is bold (lower wins for loss, error, RMSE, time; `lower: Size` adds more).
