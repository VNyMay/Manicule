### Maths and statistics (graphs, algebra layouts, geometry, statistics)

Maths is always typed as plain maths, never LaTeX: `x^2`, `sqrt(x)/2`, `2sin(3x)`, `e^(-x)`, `ln(x)`, `|x - 1|`, `pi`, `theta`. Every number these blocks print (roots, areas, determinants, p-values) is worked out by the builder, so never type answers in. Figure blocks take `caption`, `id`, `source`, `width`, `align`, `wrap`; table blocks take `caption`, `id`, `source`. Options come first, then (optionally after `---`) the content lines.

**Function graph** `:::plot`: one curve or instruction per line. `y = x^2 - 3`, `f(x) = 2sin(x)` (named, reusable as `f`), `y = f(x - 2) + 1`, `y = 1/x : label`, `x = 3`, `A (2, 3)`, `area under f from 0 to 2`, `area between f and g` (bounds found where they cross), `tangent to f at 1`, `normal to f at 1`, `y = x^2 for 0 <= x < 2` (a piece). Options: `x: -5 to 5`, `y: -3 to 8`, `show: roots, intercepts, turning points, asymptotes, intersections` (or `all`), `xstep: pi/2`, `grid`, `places` (default 2), `equal: yes`, `angles: degrees`.

```
:::plot
caption: A cubic with its roots and turning points.
x: -3 to 4
show: roots, turning points, y-intercept
---
y = x^3 - 2x^2 - 3x
:::
```

**Piecewise function** `:::piecewise`: like `plot`, each line `y = ... for <condition>` (`x < 0`, `0 <= x < 2`, `x >= 2`); closed and open dots are drawn at the ends.

**Parametric curve** `:::parametric`: `x = 3cos(t), y = 2sin(t)` per line. Options `t: 0 to 2pi`, `mark: 0, pi/2`, `arrows: no`.

**Polar curve** `:::polarplot`: `r = 1 + cos(theta)` per line. Options `theta: 0 to 2pi`, `units: degrees`, `r: 3` (outer ring).

**Inequality region** `:::region`: one inequality per line (`x + y <= 8`, `y > 2x - 1`, `y >= x^2`, `1 <= x <= 5`). Strict boundaries are dashed; the region meeting all of them is shaded and its corners labelled. Options `objective: P = 3x + 2y`, `goal: max|min`, `shade: unwanted`, `lattice: yes`, `x`, `y`.

**Slope field** `:::slopefield`: `dy/dx = x - y`, then `through (0, 1)` lines for solution curves. Options `x`, `y`, `density`.

**Trig graph** `:::triggraph`: `y = 2sin(3x) + 1`. Marks amplitude, period and principal axis. Options `units: degrees`, `x: 0 to 2pi`, `show: amplitude, period, axis, max, min`.

**Unit circle** `:::unitcircle`: no content. Options `angles: all|30|45|quadrant|none`, `units: both|degrees|radians`, `angle: 135` (highlight one angle), `coordinates: no`.

**Sequence and series** `:::seqplot`: `u(n) = 1/n^2`, or a recurrence `u(n+1) = u(n)/2 + 3` with `u(1) = 1`. Options `n: 1 to 10`, `show: terms, sums, limit`, `values: yes`.

**Riemann sum** `:::riemann`: `y = x^2`. Options `from: 0 to 2`, `n: 6`, `method: left|right|midpoint|trapezium|upper|lower`, `show: sum, exact, error`.

**Matrices** `:::matrix` (no caption): `A = [2 1; 5 3]` (rows split by `;`), then lines to work out: `det A`, `A^-1`, `AB`, `A + B`, `2A`, `A^T`, `A^2`. Results are exact fractions. Option `brackets: round`.

**Simultaneous equations** `:::simultaneous` (no caption): one linear equation per line; lined up in columns with a brace and solved. Options `solve: no`, `brace: no`.

**Worked solution** `:::working` (no caption): one step per line, `maths | reason`; a line starting with `=` continues the previous one. The relation signs line up. Option `numbers: yes`.

```
:::working
2(x + 3) = 14 | given
x + 3 = 7 | divide both sides by 2
x = 4 | subtract 3 from both sides
:::
```

**Long division** `:::longdivision`: `7345 ÷ 6`. Options `method: short`, `decimals: 2`, `answer: no` (blank practice frame).

**Column arithmetic** `:::columnmethod`: `456 + 789`, `1203 - 478`, `47 × 23`. Options `carries: no`, `answer: no`.

**Factor tree** `:::factortree`: `360` (or `360, 84`). Option `split: balanced`.

**Table of values** `:::valuetable`: `y = x^2 - 1` per line. Options `x: -3 to 3`, `step: 0.5`, `values: 0, 1, 4`, `exact: yes`, `layout: down`.

**Formula sheet** `:::formulas` (no caption): `Name: formula` per line. Option `columns: 2`.

**Fraction wall** `:::fractionwall`: one row per line: `1`, `1/4` (quarters), `3/4` (three of four shaded).

**Number grid** `:::numbergrid`: no content. Options `type: hundred|times`, `from`, `to`, `columns`, `size` (times table up to), `shade: multiples of 3|primes|squares|even|odd|factors of 24|2, 3, 5`, `blank: yes`.

**Geometry figure** `:::geometry`: place points `A (0, 0)` (coordinates only fix the shape), then `triangle A B C`, `polygon A B C D`, `shade A B C`, `A - B`, `line A B`, `dashed A B`, `circle O 3`, `circle through A B C`, `P on circle O at 40°`, `tangent at P`, `angle A B C: 40°`, `right angle A B C`, `equal AB AC`, `parallel AB DC`, `label A B: 6 cm`, `midpoint M of A B`, `foot H of C on A B`, `regular 6 A B C D E F`.

**3D solid** `:::solid`: `type: cuboid|cube|cylinder|cone|sphere|hemisphere|pyramid|prism` with sizes `length`, `depth`, `height`, `radius`, `side`, `base`, and `units: cm`. Hidden edges are dashed; volume and surface area are printed (`show: volume, surface`).

**Net of a solid** `:::net`: `type: cube|cuboid|prism|pyramid|tetrahedron|cylinder|cone` with the same size options; drawn to scale with dashed fold lines.

**Bearings** `:::bearings`: `A (0, 0)`, then legs `B: 060° 5 km from A`. Option `find: A to C` prints that bearing and distance.

**Transformations** `:::transformation`: `shape: (1, 1), (3, 1), (1, 2)`, then one per line: `reflect in y = x` (or the x-axis, `x = 2`), `rotate 90° anticlockwise about (0, 0)`, `enlarge 2 about (0, 0)`, `translate (3, -2)`, `matrix [0 -1; 1 0]`. Options `name: A`, `chain: yes`.

**Argand diagram** `:::argand`: `z = 3 + 2i`, `w = 1 - 2i`, `z + w`, `zw`, `conj(z)`, `roots of z^3 = 8i`. Options `show: modulus, argument`, `vectors: no`.

**Histogram** `:::histogram`: classes `10-20: 8` (or `0 <= t < 10: 5`) or raw numbers. Unequal widths use frequency density. Options `xlabel`, `density: yes|no`, `polygon: yes`, `classwidth`, `start`, `values: yes`.

**Cumulative frequency** `:::cumfreq`: same input. Options `show: median, quartiles, percentile 90`, `read: 30`, `at: 25`, `curve: straight`, `xlabel`.

**Frequency table** `:::freqtable`: raw data (numbers or words). Options `show: tally, relative, percent, cumulative`, `group: 10` (class width), `mean: yes`.

**Two-way table** `:::twoway`: `Male: 12, 8` per row, `columns: Yes, No`. Options `show: probability|percent|row percent|column percent`, `totals: no`.

**Regression** `:::regression`: one `x, y` pair per line. Options `model: linear|quadratic|cubic|exponential|power|logarithmic`, `method: spearman`, `show: equation, r, r2`, `predict: 4.5`, `xlabel`, `ylabel`, `residuals: yes`, `places` (significant figures, default 3).

**Summary statistics** `:::summarystats`: `Class A: 12, 15, 18` per group. Options `show: n, mean, median, mode, min, q1, q3, max, range, iqr, sd, sdp, var, varp, sum`, `quartiles: linear`, `places`.

**Probability distribution** `:::probdist`: `x: 0, 1, 2, 3` and `P: 0.1, 2k, k, 0.3` (an unknown `k` is solved). Options `show: mean, variance, sd`, `variable: Y`.

**Binomial** `:::binomial` and **Poisson** `:::poisson`: no content. `n: 10`, `p: 0.3` (binomial) or `mean: 3` (Poisson); `shade: X <= 3` (also `X > 6`, `2 <= X <= 5`, `X = 4`) prints the probability; `show: mean`, `values: yes`.

**t distribution** `:::tdist` and **Chi-squared distribution** `:::chisquare`: `df: 10`, `alpha: 0.05`, `tails: two|left|right` (t only), `statistic: 2.4` (prints the p-value), `shade: |t| > 2`, `normal: yes` (t only).

**Chi-squared test** `:::chitest`: observed counts `Male: 12, 8` per row, `columns: Yes, No`, `alpha: 0.05`; one row is a goodness of fit test with `expected: uniform` or `expected: 10, 20, 30`. Option `yates: yes`.

**Confidence intervals** `:::confidence`: one per line: `Group A: mean 52.3, sd 4.1, n 30`, `p 0.42, n 200`, `12.1 to 15.3`. Options `level: 95`, `known: yes` (z instead of t), `reference: 50`, `xlabel`.

**Hypothesis test** `:::hypothesis`: options only: `h0: mu = 50`, `h1: mu > 50`, `test: t|z|chi-squared`, `statistic: 2.15`, `df: 29`, `alpha: 0.05`, optionally `p: 0.03`, `conclusion: ...`. Prints hypotheses, statistic, p-value, decision and a conclusion.

**Sample space** `:::samplespace`: `rows: 1-6`, `columns: 1-6` (or `H, T`), `cell: sum|product|difference|max|pair`, `shade: 7|> 8|even|doubles`, `labels: First die, Second die`.
