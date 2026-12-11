### Planning, meetings, money and office blocks

Columns inside a line are split with ` | `. Group headings start with `# `. Options are `key: value` lines before `---`. Blocks marked *table* or *figure* are numbered and take `caption`, `id` and `source`; figures also take `width`, `align`, `wrap`. The others are document parts with no caption. Every total, time, score and balance is worked out by the builder; never type computed figures yourself.

Money blocks take `currency:` (a code like GBP, EUR, USD, JPY, INR, or a sign like $) and `locale:` (en, en-us, en-in, de, fr, es, it, nl, pt, pt-br, de-ch, sv, ja; default follows the document language). Amounts may be sums: `4 x 85`, `1200 + 300`, `(500)` for minus 500. Dates read `15 March 2027`, `2027-03-15` or `15/03/2027`.

| Block | What to write |
|---|---|
| `:::calendar` | `month: March 2027`, optional `start: sunday`. Lines `12: Spring fair`, `12-14: Conference`. |
| `:::timetable` | Lines `Mon 09:00-10:30: Maths | Room 4`; a column list `Mon, Wed 11:00-12:00: Lab`. Options `title`, `columns: Mon, Tue` (order), `step: 30`, `clock: 12`. |
| `:::agenda` | `title`, `date`, `start: 18:30`, `place`. Lines `Item | minutes | lead`. Items named Break, Lunch or Coffee are not numbered. |
| `:::milestones` *figure* | Lines `2027-03-15: Pilot opens`; `today: 2027-03-01` fills the ones already reached. |
| `:::roadmap` *figure* | `# Lane`, then `Item: Q1-Q2` (quarters, months like `Feb-Apr`, or numbers). `periods: Q1 2027, Q2 2027` names the columns. |
| `:::status` *table* | `Workstream | status | notes | owner`; status is on track, at risk, off track, done, in progress, not started or on hold. |
| `:::minutes` | `title`, `date`, `time`, `place`, `chair`, `present`, `apologies`, `next`. Body: `# Item`, plain lines, `Decision: ...`, `Action: Owner | task | due`. Actions are also listed in a table at the end. |
| `:::actions` *table* | `Action | owner | due | status`; `as-of: 1 April 2027` marks overdue lines; `sort: due` or `owner`. |
| `:::raci` *table* | `roles: Lead, Designer, Client`, then `Task | A | R | C` (one letter group per role). Each task needs exactly one A. |
| `:::risks` *table* | `Risk | likelihood | impact | owner | response`; 1 to 5 or words (rare, unlikely, possible, likely, almost certain; negligible, minor, moderate, major, severe). `scale: 3`, `sort: yes`. |
| `:::riskmatrix` *figure* | Same lines as risks; draws a likelihood by impact grid with R1, R2 marks. |
| `:::issues` *table* | `Issue | high, medium or low | owner | date raised | status`. |
| `:::versions` | `Version | date | changes | by` (a version history). |
| `:::decisions` *table* | `Date | decision | made by | reason`. |
| `:::okr` | `# Objective`, then `Key result | start | target | now` or `Key result | 60%`. |
| `:::kpi` | `Name | value | previous | lower` (the last two optional; `lower` when falling is good). `period: on last year`. |
| `:::budget` *table* | `# Income` / `# Costs` groups, lines `Item | budget | actual`. Variance is marked F or A; the last line is the surplus or deficit. `columns: Plan, Spent` renames the columns. |
| `:::invoice` | `number`, `date`, `due: 30 days`, `paid`, `seller`, `seller-address`, `seller-details` (parts split by `|`), `buyer`, `buyer-address`, `tax: 20%`, `tax-name: VAT`, `payment`, `notes`. Lines `Description | quantity | unit price | tax %`, or `Description | amount`. |
| `:::quotation` | As invoice, with `valid: 30 days`. |
| `:::receipt` | As invoice, with `method: Card`. |
| `:::pricelist` | `# Section`, `Name | price | note`; prices like `35`, `70-95`, `from 60`. `columns: 2`, `title`. |
| `:::expenses` | `name`, `period`, `mileage: 0.45`, `unit: km`, `advance`. Lines `Date | description | category | amount`; a Mileage line takes a distance. |
| `:::pnl` *table* | Groups `# Revenue`, `# Cost of sales`, `# Other income`, `# Expenses`, `# Finance costs`, `# Tax`; lines `Item | this year | last year`. `years: 2026, 2025`. |
| `:::balancesheet` *table* | Groups `# Non-current assets`, `# Current assets`, `# Current liabilities`, `# Non-current liabilities`, `# Equity`; lines as pnl. Warns when it does not balance. |
| `:::loan` *table* | No body: `amount`, `rate: 6.5` (yearly %), `term: 3 years` or `36 months`, `frequency: monthly`, `start: January 2027`, `show: all` or `yearly`. |
| `:::bmc` / `:::leancanvas` *figure* | `Key partners: item; item` and the other boxes (lean: Problem, Solution, Key metrics, Unique value proposition, Unfair advantage, Channels, Customer segments, Cost structure, Revenue streams). |
| `:::eisenhower` *figure* | `Do first:`, `Schedule:`, `Delegate:`, `Don't do:` with `;` items. |
| `:::moscow` *figure* | `Must have:`, `Should have:`, `Could have:`, `Won't have:`. |
| `:::persona` | `name`, `role`, `age`, `location`, `quote`, `photo`; body groups `Goals: a; b`. |
| `:::journeymap` *figure* | `stages: Discover, Sign up, Use`; rows `Doing: a; b; c`; a `Feeling:` row takes -2 to 2 and is drawn as a line. |
| `:::comparison` *table* | `columns: Us, Rival A`, `highlight: Us`; lines `Feature | yes | no | partly | any text`. |
| `:::pricing` | `plans: Solo, Team`, `highlight`, `per: month`, money options; rows `Price | 9 | 29`, `For | ...`, then features with yes or no. |
| `:::proscons` | `title`; lines `+ Pro | weight`, `- Con | weight` (weight optional). |
| `:::decisionmatrix` *table* | `options: A, B, C`, `scale: 5`; lines `Criterion | weight | score A | score B | score C`. |
| `:::forcefield` *figure* | `change: ...`; lines `+ Force for | 1-5`, `- Force against | 1-5`. |
| `:::scorecard` *table* | `# Perspective`, then `Objective | measure | target | initiative`. |
| `:::contact` | Options only: `name`, `role`, `organisation`, `address` (lines split by `|`), `phone`, `email`, `web`. |
| `:::team` | `Name | role | email | phone`; `columns: 3`. |
| `:::jobdesc` | `title`, `reports-to`, `location`, `hours`, `contract`, `salary`, `closing`; body `# Section`, `- point` lines and paragraphs. |
| `:::interview` | `candidate`, `role`, `interviewer`, `date`, `scale: 5`; lines `Criterion | weight | score | note`. Without scores it prints a form with circles to mark. |

```
:::invoice
number: INV-1042
date: 15 March 2027
due: 30 days
currency: GBP
tax: 20%
tax-name: VAT
seller: Ada Studio
seller-address: 4 Mill Lane, Leeds LS1 4AB
buyer: Northwind Ltd
---
Brand workshop | 2 days | 450
Logo artwork | 1 | 1200
:::

:::minutes
title: Committee meeting
date: 12 March 2027
present: Ana Silva, Raj Patel
---
# Summer fair
Stalls are 80% booked.
Decision: Hire two marshals.
Action: Raj | Book marshals | 30 March 2027
:::
```
