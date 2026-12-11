### Diagrams that show how things relate

Every block below is a numbered figure that takes `caption`, `id`, `source`, `width`, `align`, `wrap`. Write plain lines; the builder lays the diagram out in the document's font and accent colour. `Name: note` means a bold name with a short note under or beside it.

| Block | What to write |
|---|---|
| `:::orgchart` | One person per line as `Name: Role`; indent a team two spaces under its leader. `direction: right` for a left-to-right tree. Long teams hang in a column so the chart fits. Leave out roles for a plain hierarchy (`:::hierarchy` is the same block). |
| `:::familytree` | A person or a couple per line: `Ann (1950) + Bob (1948)`, dates in brackets. Indent children under their parents; put the family member first in a couple. `direction: right` also works. |
| `:::argument` | `Claim: ...` first, then indented `Because: ...` (reason), `But: ...` (objection), `However: ...` (rebuttal), `Evidence: ...` under the point each one answers. `+ text` and `- text` also mean reason and objection. |
| `:::cycle` | One stage per line (`Evaporation: the sun heats water`), 2 to 10; the last leads back to the first. `centre: Water cycle` prints a label in the middle. |
| `:::process` | One step per line, 2 to 8, notes after a colon separated by `;` (`Plan: set goals; gather data`). Drawn as joined chevrons; more than five steps wrap onto two rows. |
| `:::chain` | One cause or effect per line in order; rows wrap. A line `-> so` labels the next arrow; `link: leads to` labels every arrow. |
| `:::levels` | One level per line, top first, with an optional note (`Esteem: respect`). `shape: pyramid` (default), `inverted` (news writing) or `stack`. |
| `:::concentric` | The centre first, then each ring outwards, with an optional note (`Family: parents, siblings`). 2 to 7 rings. |
| `:::hub` | `centre: Business`, then one spoke per line (`Government: laws and taxes`). `arrows: in`, `out`, `both` or `none`. Without `centre:`, the first unindented line is the centre and the spokes are indented under it. |
| `:::quadrants` | Four lines in reading order (top left, top right, bottom left, bottom right) as `Title: point; point`. Axes: `x-axis: Urgency`, `x-ends: Urgent, Not urgent`, `y-axis: Importance`, `y-ends: Low, High`. |
| `:::continuum` | `left: Left`, `right: Right`, optional `middle: Centre`, then `Item: 30` (0 to 100, or `range: 1, 10`). Leave out every number to space items evenly in order. |
| `:::ladder` | One step per line, lowest first, with an optional note. Drawn as rising stairs. |
| `:::storyarc` | One stage per line with what happens (`Climax: the trial verdict`). The stage named Climax, Turning point, Crisis or Peak is the top; `peak: Stage name` chooses another. |
| `:::swimlane` | One step per line in order as `Lane: Step`; a step ending in `?` is a question. `[yes]` before a step labels the arrow into it. `A -no-> B` adds an extra arrow between two steps. Naming an earlier step again loops back to it, and the flow then continues from the last question. |
| `:::tchart` | Column titles ending in a colon (2 to 4), each followed by `- point` lines. `arrow: yes` puts an arrow between two columns (before and after). |
| `:::kanban` | Column titles ending in a colon (2 to 6), each followed by `- card` lines. Card counts are printed. |
| `:::flowchart` | One step per line. Under a question ending in `?`, indent each answer as `yes: Step` (further steps of that branch indent under it). Branches join at the next unindented step. `no: -> Step` jumps back to an earlier step. `End`, `Start`, `Stop` are drawn rounded. `direction: right`, `look: sketch`. |
| `:::conceptmap` | One link per line: `Plants -> Oxygen: release` (or `Plants -release-> Oxygen`, `Sun -- Earth` for a plain line, `A <-> B`). A line with one idea adds it alone. `direction: right`, `look: sketch`. |
| `:::blockdiagram` | Groups as `Backend: API, Worker`, then links `Web app -> API: HTTPS` between blocks or whole groups. Laid out left to right (`direction: down` to turn it). `look: sketch`. |
| `:::mermaid` | Raw Mermaid code for any diagram type (flowchart, sequenceDiagram, gitGraph, timeline, C4Context, architecture-beta, block-beta, kanban, sankey-beta, xychart-beta, packet-beta, ...). `look: sketch` for a hand-drawn look. Use the simpler blocks above when they fit. |

```
:::orgchart
caption: Company structure.
---
Maria Lopez: Chief Executive
  Sam Okafor: Finance
    Priya Shah: Accounts
  Lena Novak: Operations
:::

:::argument
caption: Should cities ban cars?
---
Claim: Cities should ban cars from the centre
  Because: Air quality improves
    Evidence: Madrid cut NO2 by a fifth
  But: Shops lose customers
    However: Footfall rose in most trials
:::

:::flowchart
caption: Getting ready.
---
Wake up
Is it raining?
  yes: Take an umbrella
  no: Wear sunglasses
Leave the house
:::

:::quadrants
caption: Effort and impact.
x-axis: Effort
y-axis: Impact
---
Quick wins: new menu
Big bets: second shop
Fill-ins: tidy the store
Money pits: own farm
:::
```
