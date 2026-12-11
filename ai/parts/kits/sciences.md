### Sciences (chemistry, physics, biology, Earth, lab reports)

Every block below is a numbered figure or table that takes `caption`, `id`, `source`, `width` and `align`. Options come first as `key: value` lines; content lines come after an optional `---`. Units can be typed as `mol dm^-3` or `cm^3`. Values are worked out for you (images, wavelengths, Rf values, means, uncertainties), so give real numbers and never type the answers yourself.

**Chemistry**

`:::periodictable` the whole table with IUPAC masses. `show: number symbol name mass en`, `shade: metals | blocks | none`, `highlight: group 17, period 3, Na, 1-20, s-block`, `key: no`, `decimals: 1`.

`:::element` large tiles: `element: Fe, Co, Ni` (up to 8), `show:` as above.

`:::electrons` `element: Fe`, `charge: 2+`, `show: shells config boxes`, `order: energy` (4s before 3d), `mark: cross`. Elements 1 to 103.

`:::phscale` one substance per line: `Lemon juice: 2.2`. `colours: no` for a plain scale.

`:::spectrum` `type: mass | ir | nmr`, then one peak per line. Mass: `43: 100, CH3CO+` (m/z: abundance, label), `average: yes`. IR: `1715: strong C=O` (wavenumber: strong/medium/weak, broad/sharp, label). NMR: `1.2: 3 triplet` (shift: hydrogens, splitting), `tms: yes`.

`:::boltzmann` `temperatures: 300 K, 400 K` (one to three), `catalyst: yes`, `ea: no`.

`:::heatingcurve` water by default: `mass: 100 g`, `power: 500 W`, `start: -20`, `end: 120`, `cooling: yes`. Another substance: `substance: naphthalene`, `melting: 80`, `boiling: 218`.

`:::chromatogram` `front: 8.0 cm` then lanes `Ink A: 2.1, 5.6` (spot distances from the baseline). `rf: no`.

`:::reactionscheme` molecules as SMILES on their own lines, optional name in brackets, with arrow lines between: `-> reagents | conditions`.

```
:::reactionscheme
caption: Oxidation of ethanol.
---
CCO (ethanol)
-> K2Cr2O7 / H+ | distil
CC=O (ethanal)
:::
```

`:::dilution` `stock: 1.0 mol dm^-3`, `volume: 10 cm^3`, then target concentrations `0.2, 0.4, 0.8` (a table of stock and water volumes); with no list, `factor: 10` and `steps: 5` give a serial dilution.

`:::hazards` GHS pictograms: `show: flammable, corrosive, toxic, harmful, oxidising, explosive, gas, health, environment`, `codes: yes`.

**Physics**

`:::raydiagram` `type: converging lens | diverging lens | concave mirror | convex mirror`, `focal: 10 cm`, `object: 25 cm`, `values: no`.

`:::refraction` `n1: 1.00`, `n2: 1.50`, `angle: 40`, `media: air, glass`, `reflected: yes`. Total internal reflection is shown when it happens.

`:::motiongraphs` one stage per line: `4 s at 2 m/s^2`, `6 s steady`, `2 s braking at 4 m/s^2`. `graphs: s v a`, `u: 0` (starting velocity).

`:::fieldlines` `type: charges | magnet | solenoid | wire | plates`. Charges one per line: `+1 at -1, 0`. Wire: `current: in | out`.

`:::standingwave` `type: string | open pipe | closed pipe`, `harmonic: 3`, `length: 1.2 m`, `speed: 340 m/s`.

`:::emspectrum` optional uses, one band per line: `microwaves: cooking, radar`. `frequency: no`, `visible: no`.

`:::energylevels` hydrogen when no levels are given; otherwise `n = 2: -3.40` per line (eV). `transitions: 3 -> 2, 2 -> 1` (arrows labelled with photon wavelengths).

`:::energyflow` outputs one per line: `Light: 10 J useful`, `Heat: 90 J wasted`. Optional `input: 100 J electrical` must equal the total. Prints the efficiency.

`:::halflife` `halflife: 5730 years`, `initial: 800 Bq`, `halflives: 4`.

`:::decaychain` `start: U-238`, then the decays `alpha, beta, beta` (also `beta+`, `gamma`). `style: equations` for nuclear equations.

`:::constants` CODATA values: `show: c, h, e, me, mp, mn, u, na, k, r, f, g, gn, e0, mu0, ke, sigma, b, ev, vm, kw`, `figures: 3`.

`:::siunits` `show: prefixes | base | derived`, `range: all`.

`:::uncertainty` measurements one per line `m = 25.0 ± 0.1 g` (or `+/-`, or `5%`), `result: ρ = m / V`, `unit: g cm^-3`, `method: quadrature`.

**Biology**

`:::cladogram` an indented list; a group with groups under it is a clade, and `| trait` marks the shared trait.

```
:::cladogram
caption: Vertebrates.
---
Vertebrates | backbone
  Lamprey
  Jawed vertebrates | jaws
    Shark
    Tetrapods | four limbs
      Frog
      Mouse
:::
```

`:::codons` the genetic code: `type: dna`, `letters: one | names`, `highlight: AUG, UGA`.

`:::protein` `dna: TACGGTCAAGCT` (template strand; `strand: coding` for the coding strand, or `mrna:`), `start: aug`.

`:::cellcycle` typical phases by default; `durations: G1: 11, S: 8, G2: 4, M: 1`, `unit: h`.

`:::krebs` and `:::calvin` fixed, accurate cycles. `carbons: no` hides carbon numbers.

`:::dichotomouskey` one choice per line: `1a Has legs -> 2`, `1b No legs -> Earthworm`. `style: tree`.

`:::enzyme` `against: temperature | ph | substrate`, `optimum: 37`, `inhibitor: competitive | non-competitive`.

`:::popgrowth` `type: logistic | exponential | both | bacteria`, `k: 1000`, `r: 0.4`.

`:::gel` lanes `Sample A: 300, 750` (base pairs), `ladder: 100 bp | 1 kb | none`, `labels: yes`.

**Earth and space**

`:::earthlayers` the Earth to scale; `show: atmosphere` for the atmosphere with its temperature profile.

`:::planets` NASA data: `show: diameter mass distance period gravity temperature density day`.

**Lab reports**

`:::variables` one per line: `independent: Temperature | water bath`, `dependent: Time | stopwatch`, `controlled: Volume of acid | pipette`.

`:::results` `independent: Temperature / °C`, `dependent: Time / s`, `uncertainty: 0.01`, then rows `20: 45.21, 44.80, 46.02` (trials). Mean and half range are added; `mean: no`, `spread: no`.

`:::riskassessment` one hazard per line with parts separated by `|`: `Ethanol | catches fire | keep away from flames`. `columns: Hazard, Risk, Precaution, Level`.
