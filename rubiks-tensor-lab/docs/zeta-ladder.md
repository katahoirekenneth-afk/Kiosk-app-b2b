# The ζ ladder: review and integration

`backend/zeta_ladder.py` rebuilds the ladder table from its rule at 110 significant digits, with no outside library.
`backend/columns.py` matches columns against each other. Both are on the API (`GET /v1/ladder`, and
`POST /v1/compute` with `kind: "table"`) and on the page (the ζ ladder panel, and the "Table of columns" mode in Compute).

## The rule

```
ξ(4) = 0,  ξ(n) = ξ(n−1) + k·(ζ(n) − 1) + σ²·ω(n)·cos θ(n),   n = 5 … 105
θ(n) = π(n − 5)/100          π/2 at step 55, π at step 105
cycle = ⌊(n − 1)/15⌋ + 1    15 steps a cycle, 7 cycles
ω(n) = (8 − cycle)/7, held through a cycle; ω(105) = 0
block: 4 steps sin/cos, 6 steps sec/tan, 5 steps csc/cot in every cycle
σ² = 0.0025; k fixed by csch ξ(105) = 0.52790
```

## Review of the corrected file

| Item | Finding |
|---|---|
| Every column, steps 1–105 | Matches the 110-digit rebuild to all 20 printed digits once k is exact |
| k | ξ(105) = k·S + D is linear in k, so k = (asinh(1/0.5279) − D)/S = 19.040685586706258092296… in closed form. The rounded k = 19.0406856 gives csch ξ(105) = 0.5278999994, not 0.52790. Store k to full precision or solve it in the generator |
| S | Σ(ζ(n) − 1) for n = 5…105 = 0.0706857962810410866. Because Σ over n ≥ 2 of (ζ(n) − 1) = 1 exactly, S = 4 − ζ(2) − ζ(3) − ζ(4) − (tail ≈ 2⁻¹⁰⁵): an exact check |
| Σ cos θ = 0 | True (θ and π − θ cancel), but the ω-weighted sum does not cancel: D = 0.04943360766, 3.54% of ξ(105). ω falls from 1 to 1/7, so the rising half outweighs the falling half |
| ω(105) = 0 | Contradicts "held constant within each cycle" (step 105 is in cycle 7, where ω = 1/7). It removes the last cosine term (−σ²/7), so step 105 adds only k·(ζ(105) − 1) ≈ 4.7·10⁻³¹: ξ(105) and ξ(104) agree to 30 digits. With ω(105) = 1/7, ξ(105) would be 1.394982 for the same k |
| Laplacian Σ = 0 | Holds for every vector (1ᵀL = 0 for L = D − A). It confirms the column is Lξ; it says nothing about ξ |
| Largest |Lξ| after cycle 1 | Steps 104 (−3.6·10⁻⁴), 90, 30, 75, 16, 45: four of the six are cycle ends, as designed; step 104 is the ω(105) = 0 edit |
| ξ maximum | Step 55, ξ = 1.41533788522, where θ = π/2 |
| Poles | Exactly steps 55 (sec/tan, cos θ = 0) and 105 (csc/cot, sin θ = 0) |
| Redundant columns | log_coth = −log_tanh, bijunct_partner = −log_tanh_half, st_real = θ, st_imag = σ·ω: they repeat information and serve as checks |

## What the column matcher finds

On the 28-column file: 26 numeric columns, 11 independent, 15 derived.

- Independent: step, cycle, omega, dev, zeta_m1, one_minus_eta, xi, f1_circ, f2_circ, f1_hyp, f2_hyp.
- Derived from ξ: log_tanh, log_coth, csch, log_tanh_half, bijunct_partner, exp_xi, log_xi, laplacian_DminusA, and inc (its first difference).
- Derived from the others: θ and st_real (linear in the step, slope π/100), st_imag (0.05·ω), log₂ columns, η = 1 − (1 − η).
- In double precision, one_minus_eta cannot be recovered from eta (1 − η underflows past step 53). That is why the 20-digit column is worth keeping.
- dev = σ²·ω·cos θ is a product of two columns, and the f-pairs switch function with the block, so pairwise matching leaves them independent.

## Cube mapping

Step n is the cube state (R U)ⁿ. R U has order 105 = 7 × 15. (R U)¹⁵, one cycle, has order 7, and (R U)¹⁰⁵ is solved. The order of (R U)ⁿ is 105/gcd(n, 105), checked for every step, and the 105 states are all different.

## Checks run on every rebuild

The closed-form k hits the target, and Σ(ζ(n) − 1) = 1. The engine also checks:

- ζ(2) = π²/6, ζ(4) = π⁴/90, and ζ(3) against the Markov series;
- η = (1 − 2¹⁻ⁿ)ζ on every row;
- log₂(ζ(n) − 1) + n > 0 and falling;
- the bijunct map is its own inverse, and the half-angle identity holds;
- ξ > 0, the Laplacian sum, Σ cos θ = 0, and the exact pole set;
- Parseval, and ξᵀLξ = Σλ·energy on the chain spectrum;
- the four cube checks.

ζ(n) − 1 is computed from 1 − η(n) by Borwein's algorithm with 160 terms (error below 10⁻¹²⁰). It matches mpmath to every digit tested.
