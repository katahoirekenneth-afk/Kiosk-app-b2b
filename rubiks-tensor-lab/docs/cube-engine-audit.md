# Cube engine audit (prototype of 15 September 2026)

`backend/cube_engine.py` replaces the prototype `rubiks-computational-tensor-engine.py`. Each finding below was
reproduced by running the prototype's formulas, and each fix has a test in `backend/tests/test_cube.py`.

## Bugs fixed

| # | Prototype | What it did | Now |
|---|---|---|---|
| 1 | `RubikGeometry.surface_cells = 6·size²` | counted 54 stickers as cells, so `internal_cells` = 27 − 54 = **−27** | 26 outer cells, 1 inner cell; 54 sticker faces reported separately |
| 2 | `cell_index` z-first, `orthogonal_coordinates` x-first | **18 of 27** cells got a different index from the matrix rows | one rule everywhere: index = (x·n + y)·n + z |
| 3 | `ZerationGroup.state_hash` (weighted sum mod 10⁹, labelled "factorial number system") | 720 orderings of 6 items gave **36** values; a 27-tuple never exceeds 6,930 | a one-to-one number for all 43,252,003,274,489,856,000 states (Lehmer codes, mixed radix 8!·3⁷·12!/2·2¹¹), with inverse |
| 4 | `LogTables._beatty` used φ; `ExponentialGrowth.beatty` used β | two different sequences under one name | `beatty(r, n)` with r explicit; ⌊βn⌋, ⌊γn⌋ and ⌊φn⌋ named separately |
| 5 | log table keys `'n'` and `'fib'` | stored log(n+1) and log(F+1) | dropped: Python's `math.log` is already exact and fast; κⁿ = exp(n ln κ) shown directly |
| 6 | `delta_step_computation` used `state_idx % 100` | step 25 (state 100) looked up κ⁰ = 1; STEP 105 never reached | removed; see "combined" below |
| 7 | comment log size ≈ 44.4 | | ln(43,252,003,274,489,856,000) = 45.2136 |
| 8 | κ hard-coded as 0.730764 | | κ = ζ(3)/ζ(2) computed to 50 digits (Markov's series for ζ(3)) |

## Errors in the framework documents

- State count formula: 8!·12!·3⁷·2¹¹ / 12 = 7.2×10¹⁸. Correct: 8!·3⁷·12!·2¹¹ / 2 = 8!·12!·3⁸·2¹² / 12.
- Distance weights from the centre: face centres are at 1 (not √3), edges at √2, corners at √3 (weight 0.577, not 0.333).
- Neighbours: corners 3, edges 4, face centres 5, centre 6; 54 links in all (not "6 except corners").
- Fibonacci path: the product telescopes to 54·F(n), so A(10) = 2,970; 1,836 is A(9). Its first step divided by F(0) = 0.
- Beatty ⌊βn⌋ grows linearly; β^n is the exponential path. Doubling time is ln 2 / ln β = 0.81 periods, not 0.7.
- The revenue table runs Year 0–9 but is labelled as 10 years to Year 10.
- "$1.89M (USD 630K)": the table is already in US dollars.

## Removed

- The "combined" value Fib·2^(Beatty mod 10)·κ^step had no stated meaning and jumped (1.14, 1.30, 5.94, 10.16, 0.019 …).
- numpy: the engine is standard-library only, so counts stay exact (integers and Fractions).

## Added

- Exact Laplacian spectrum of the 27-cell lattice: 0, 1×3, 2×3, 3×4, 4×6, 5×3, 6×3, 7×3, 9 (sums of the path eigenvalues
  {0, 1, 3}); verified with integer eigenvectors. Largest adjacency eigenvalue 3√2.
- Diffusion x ← x − hLx over the cells, exact with Fractions, total conserved, stable for h ≤ 2/9.
- Face turns (Kociemba's cubie model), checked against known element orders: each face turn 4, R U 105,
  R U R' U' 6, R2 U2 6, R U2 D' B D' 1260 (the largest order in the group), and the superflip.
- Rayleigh's theorem checked: ⌊βn⌋ and ⌊γn⌋ with γ = β/(β−1) partition the positive integers.
- Growth paths priced and discounted at the Bank of Uganda lending rate, with inputs in the data package
  (`model_defaults.csv`, model `cube`): base, price and years are assumptions, the rate is the official figure.

## Claims not supported (shown on the page as open questions)

- Solver: God's number is 20 face turns (Rokicki, Kociemba, Davidson, Dethridge 2010); "<50 moves, within 10% of optimal"
  contradicts itself, and a heuristic that grows with moves made is not admissible for A*.
- Compression: 6²⁷ ≈ 2^69.8 > 2^65.2 states, so no exact encoding fits; a state number is not encryption.
- Rollup proofs: a state number does not replace a Merkle commitment.
- Navier–Stokes: an analogy, not an estimate that rules out blow-up.
