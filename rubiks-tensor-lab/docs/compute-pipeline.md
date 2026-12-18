# Input → computation → output: how the pipeline integrates

`backend/regression.py` (server, `POST /v1/compute`) and the "Compute" panel in the Cube engine section of `index.html`
(browser) run the same pipeline. `api/tests` and a browser test check they give identical results.

```
INPUT                      COMPUTATION                                                     OUTPUT
series a(0..m-1)  ──► sequential operations (Δ¹..Δ⁴, ratios)                          ──► rule + next terms
                  ──► regression generation over a model library (exact fractions):       + every model that fits
                        polynomial (finite differences)                                   + checks
                        linear recurrence order k ≤ 4  ──► matrix-array matching:
                                                            k×k companion matrix M,
                                                            Mⁿ·s(0) = s(n) for all n,
                                                            eigenvalues = growth rates
                        hyperoperation recurrence a(n) = a(n-1) Hₕ a(n-2),
                          H0 zeration, H1 +, H2 ×
                        Beatty ⌊r n⌋: exact interval of r, named constants in it
2×2 matrix + seed ──► generate (Mⁿ·seed)[0] ──► series pipeline                        ──► + Cayley–Hamilton check:
                                                                                            recovered rule must be
                                                                                            a(n) = tr·a(n-1) − det·a(n-2)
n×n×n tensor      ──► (or a series whose rule fills the n³ cells in index order)
(n = 1..7)        ──► linear regression on x, y, z (exact; normal equations checked)  ──► R², slopes, residuals
                  ──► spectral regression on the lattice Laplacian eigenbasis          ──► energy per eigenvalue,
                        (Parseval, full rebuild, vᵀLv = Σλ·energy checked)                   low-pass fit
                  ──► Rubik's layer turns (x0 y2' z12 …)                               ──► turned tensor; sum, multiset,
                                                                                            order 4, and vᵀLv when the
                                                                                            turns form a block symmetry
```

## Model ranking

A rule confirmed by at least 2 terms beyond those used to fit it beats one that is not; then fewer parameters win;
then polynomial, recurrence, hyperoperation, Beatty. A solution confirmed by fewer than 2 terms is marked "weak".

## Zeration

Zeration is the hyperoperation below addition (H0; Romerio, Rubtsov): a ∘ b = a + 1 if a > b, b + 1 if b > a, a + 2 if
a = b. The natural numbers 0, 1, 2, … satisfy a(n) = a(n-1) ∘ a(n-2), and the pipeline finds that rule. In this
project "zeration group" earlier meant the cube's state space; that is `cube_engine.CubeState`, a separate thing.

## What a check means

Every output lists its checks. A ✗ means the result must not be used: for a series it means no model in the library
fits, which is reported rather than forced. Limits: 3–200 terms, values below 10³⁰⁰, n ≤ 7, 200 turns.
