# Rubik's Tensor Lab

A single-page research and planning workbench for Rubik's cube algorithms.

- **Lab**: parse Singmaster notation (faces, wide `r`/`Rw`, slices `M E S`, rotations `x y z`, `( )n` repeats, `[A,B]` commutators, `[A:B]` conjugates), then invert, mirror or simplify.
- **Sequencer**: step through every move on an isometric cube, with a per-step displacement trace.
- **Tensor**: the 54×54 sticker permutation matrix, order (LCM of cycle lengths), and corner/edge cycles with twist/flip markers.
- **Reflex hexagamma economics**: needs × Ω(√5) = φ, wants × ℧(√5) = 1/φ, scored on a six-node Γ(√6) network mapped to the cube's faces; official figures by web search, finance functions (PMT, NPV, IRR, payback), macro projection and income shocks.
- **Five essential institutions**: squeeze and stretch of household spending through community banks, schools, hospitals, retail and insurers, at the individual and group locus, with a Schlegel diagram of individuals' needs.
- **Enterprise**: the same analysis for a business: five business needs served by banks, logistics and communication firms, insurers, media outlets and lawyers, a profit and loss, and six goals (profitability, operations continuity, growth, stability, balance, breakeven) scored on a Γ(√6) hexagon.
- **Clients an entrant wins**: for each B2B market, p = (target − now) ÷ entrants and λ = n·p; break-even clients k* = ⌈PMT ÷ margin per client⌉; C(n,k*), k*! and their product nPk*; binomial and Poisson P(X = k*) and P(X ≥ k*), computed in log space; a density chart and a step-by-step calculation trace.
- **Monte Carlo of entrant clients**: each trial draws the number of entrants (1 + Poisson rivals) and the clients won (binomial) by inverse CDF, with R₂ quasi-random draws that match the spreadsheet's Monte Carlo tab exactly, or seeded pseudo-random draws; reports simulated against exact mean clients, P(X ≥ k*), NPV and P(NPV < 0), with z-scores, a histogram and the first trials step by step.
- **Official figures**: UBOS census 2024, UNHS 2023/24, CPI, Census of Business Establishments, Bank of Uganda rates and URA tax, each linked, with checks that flag model inputs that do not reconcile.
- **Notebook and planner** (self): private saved algorithms with notes, and a Question → Experiment → Verified → Shared board.
- **Community**: a shared library of published algorithms (needs the claude.ai artifact runtime; falls back to browser storage elsewhere).

Open `index.html` in a browser. No build step.

Model: each sticker is a 3D position plus outward normal; a move rotates one layer 90° about its axis, which yields a permutation of 54 indices. Mirror moves are derived geometrically by reflecting every sticker through the left–right plane.
