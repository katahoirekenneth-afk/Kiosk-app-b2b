# The cube engine at work on the economy

The economics section of `index.html` ends with a panel, **The cube engine at work on this economy** (`#applied`).
Each card takes one tool from the cube engine, the compute pipeline or the ζ ladder, applies it to the live
hexagamma model, and runs its own checks. The cards recompute whenever the model changes (the economics
script fires a `tl:econ` event and exposes `window.__tensorLabEcon`).

| # | Cube-engine tool | Economic question | How it is applied |
|---|---|---|---|
| 1 | Series regression, companion matrix | How much local income does local spending create? | Re-spending rounds X·rⁿ (r = c·l as p/10000) go to `compute({kind:'series'})`; the pipeline finds a(n) = r·a(n−1), a 1 × 1 companion matrix with eigenvalue r < 1; X ÷ (1 − r) equals X·k. |
| 2 | 2 × 2 matrix, Cayley–Hamilton | Where does spending end up when it circulates between households and local firms? | M = [[0, w], [c·l, b]] goes to `compute({kind:'matrix2'})`; the recurrence a(n) = tr·a(n−1) − det·a(n−2) is recovered, ρ(M) < 1, and (I − M)⁻¹ (Leontief) equals Σ Mⁿ. |
| 3 | Laplacian spectrum, diffusion | How evenly is value spread over the six hexagamma nodes? | The C6 ring Laplacian (eigenvalues 0, 1, 1, 3, 3, 4). Γ(√6)² is exactly the energy share of the λ = 0 mode. Diffusion at h = 0.25 keeps the total. |
| 4 | Lehmer state numbering, C(n,k)·k! | In which order should an entrant take the five B2B markets with limited capital? | All 5! = 120 orders are numbered by the Lehmer code and simulated (enter when cash allows, NPV at the model's rate). The best order is compared with two rules of thumb. |
| 5 | Beatty sequences (β = φ + κ, γ) | How should days be split between Needs and Wants lines? | Day d goes to Needs when ⌊(d + 1)p⌋ steps up (a balanced word): every prefix stays within one day of the share. With p = 1/β the days are exactly ⌊nβ⌋ and the rest ⌊nγ⌋. |
| 6 | 3 × 3 × 3 tensor regression, lattice spectrum | Which assumption moves entrant NPV most, and do they interact? | 27 scenarios (capture × margin × rate) go to `compute({kind:'tensor'})`. The slopes are the main effects; the λ = 2 modes are the two-factor interactions. |
| 7 | Column matching | Which numbers in the B2B client table are inputs? | `__tensorLabColumns.analyse` finds λ = n·p and the derived share column. |

## Not applied, and why

- **ζ ladder.** Its method is reused: when a result is linear in a parameter, solve for the parameter in closed form, as k is. The ζ-shaped curve itself has no economic basis yet.
- **Zeration, layer turns, God's number.** No economic meaning was found, so they are not forced in.

## Charts on the website

Cards 1, 2, 3, 4 and 6 each carry an SVG chart drawn from the same live numbers as the card's tables, so a chart
changes whenever the model or the card's input changes: the re-spending rounds (1), household and enterprise
receipts by round (2), the energy share of each hexagon pattern (3), the NPV of all 120 entry orders with the
orders tied for best highlighted (4), and the share of NPV variation by factor (6). Card 5 shows its rotation as a
strip of days. The charts are laid out at the width of the page, so their text stays 12 px on a phone.

## In the workbook

The same seven cards are the **Applied maths** tab of the project workbook. They are written as live formulas
linked to the Model, Reflex-Hexagamma, Enterprise and Poisson tabs, and each card ends with checks that read TRUE.
The workbook runs the cards on its own model, so its numbers can differ from the website's. Card 4 lists all
120 entry orders (Lehmer numbers 0–119), and each row simulates entry when cash allows, all in formulas.

The tab also has six charts that redraw from its cells:

| Card | Chart | Anchored at |
|---|---|---|
| 1 Multiplier | Re-spending rounds a(n), bars | E18 |
| 2 Two sectors | Households h(n) and enterprises f(n), rounds 0–10, lines | E48 |
| 3 Hexagon | Share of value-energy in each Laplacian pattern, lying bars | F93 |
| 4 Sequencing | NPV of all 120 entry orders; the 24 orders tied for best (first: 33) are highlighted | K134 |
| 5 Rotation | First 28 days of the Needs/Wants rotation, from B169 | E163 |
| 6 Scenarios | Share of NPV variation by factor, lying bars | L186 |

Card 7 (the audit) has no chart: its results are TRUE/FALSE checks.
