# Rubik's Tensor Lab

A single-page research and planning workbench for Rubik's cube algorithms.

- **Lab**: parse Singmaster notation (faces, wide `r`/`Rw`, slices `M E S`, rotations `x y z`, `( )n` repeats, `[A,B]` commutators, `[A:B]` conjugates), then invert, mirror or simplify.
- **Sequencer**: step through every move on an isometric cube, with a per-step displacement trace.
- **Tensor**: the 54×54 sticker permutation matrix, order (LCM of cycle lengths), and corner/edge cycles with twist/flip markers.
- **Reflex hexagamma economics**: needs × Ω(√5) = φ, wants × ℧(√5) = 1/φ, scored on a six-node Γ(√6) network mapped to the cube's faces; official figures by web search, finance functions (PMT, NPV, IRR, payback), macro projection and income shocks.
- **Five essential institutions**: squeeze and stretch of household spending through community banks, schools, hospitals, retail and insurers, at the individual and group locus, with a Schlegel diagram of individuals' needs.
- **Enterprise**: the same analysis for a business: five business needs served by banks, logistics and communication firms, insurers, media outlets and lawyers, a profit and loss, and six goals (profitability, operations continuity, growth, stability, balance, breakeven) scored on a Γ(√6) hexagon.
- **Manufacturing pillars**: five factory and assembly pillars: (1) spare parts and repair tools, (2) essentials and staple goods for households and enterprise manufacturers, (3) chemical refiners and processors, (4) textile and food processing, (5) private-label, outsourced manufacturing, assembly and refinement. Each pillar is a set of UN ISIC Rev.4 Section C codes; the page checks that the five sets partition the 33 leaves of Section C (union = U, pairwise disjoint, Σ|Pᵢ| = |U|). Each pillar shows household and enterprise demand, imports leaving, import substitution at target, local value added, Ω/℧-weighted open margin, communal opportunity cost (imports leaving × value added × k), jobs, per-plant NPV, IRR and payback for its entry vehicle, and the economic triad (θ, tilt, balance margin). Results are exposed to scripts as `window.__tensorLabMf`.
- **Clients an entrant wins**: for each B2B market, p = (target − now) ÷ entrants and λ = n·p; break-even clients k* = ⌈PMT ÷ margin per client⌉; C(n,k*), k*! and their product nPk*; binomial and Poisson P(X = k*) and P(X ≥ k*), computed in log space; a density chart and a step-by-step calculation trace.
- **Monte Carlo of entrant clients**: each trial draws the number of entrants (1 + Poisson rivals) and the clients won (binomial) by inverse CDF, with R₂ quasi-random draws that match the spreadsheet's Monte Carlo tab exactly, or seeded pseudo-random draws; reports simulated against exact mean clients, P(X ≥ k*), NPV and P(NPV < 0), with z-scores, a histogram and the first trials step by step.
- **Official figures**: UBOS census 2024, UNHS 2023/24, CPI, Census of Business Establishments, Bank of Uganda rates and URA tax, each linked, with checks that flag model inputs that do not reconcile.
- **Orthocentre theory**: upright and inverse isometric pyramids P↑/P↓ on the cube's corners. With tilt h = tan ψ the face orthocentre is H_F = (h², h², h)/(2h² + 1); the slider shows the Pons gap Δ = α − γ, the nebula N = exp(−Δ²/2ε²), the base and apex angles, face area ½√(2h² + 1), volume 2h/3 and u = arsinh h. It checks dΔ/dψ = −√2 and dΔ/du = −1 at the centre.
- **Corner solver from a scramble**: the eight corners as the eight orthocentres H1…H8 (P↑ top, P↓ bottom). It checks that the corner state matches the 54-sticker tensor, checks the invariants (twist ≡ 0 mod 3, edge flips even, corner parity = edge parity), and finds an optimal corner solution by IDA* with pattern databases. It also gives an orthocentre sign-flip lower bound.
- **Economic triad**: for each B2B market, x = entrant margin after PMT, y = local suppliers and workers, z = community ripple. These give the tilt h = ((x + y)/2)/z, the equalization gap θ and the Pons-balance margin m_b = (1 + PMT/R)/2. Includes a Monte Carlo of θ over client draws and impact sliders for rate, multiplier k and margin, with the orthocentre's movement.
- **Network economics**: the six-node Γ(√6) octahedron, with the entrant at the top, the smallest pillar at the bottom and the rest on the equator. Its eight triad faces are ranked by θ.
- **C(n,k)·k! fact ledger**: a SHA-256 hash chain of the exact C(n,k), k!, nPk and the binomial and Poisson P(X = k) for each market (`ledger/`). The page verifies the chain in the browser and can append new blocks and download them; `python3 ledger/verify.py` (or a downloaded `ckk-ledger.json`) checks every hash and recomputes every fact exactly. It is machine-readable as JSONL, as JSON, embedded in the page as `<script type="application/json" id="ckkLedger">`, and as schema.org Dataset JSON-LD.
  - **Bitcoin timestamp (OpenTimestamps):** `ledger/ckk-ledger.jsonl.ots` timestamps the file's SHA-256 `4ef10178bbc5dc27c0fff85c4cb533fcfef454745b7fff2d7957e3e0dddcb07b`, which commits to the whole chain up to head `4140cdf2…580f`. It was submitted on 2026-12-17 to four calendars and is **confirmed in Bitcoin block 980546** (mined 2026-12-17 13:14:12 UTC, block hash `00000000000000000000eb9153f20231442663e32fe5ac1434baed83c3a5ff6b`), and also in block 980547. The proof is self-contained: `ots verify ledger/ckk-ledger.jsonl.ots` checks it against a Bitcoin node, or replay the proof's operations and compare with the block header's merkle root on any block explorer. Appending blocks changes the file, so a new chain needs a new stamp.
- **Notebook and planner** (self): private saved algorithms with notes, and a Question → Experiment → Verified → Shared board.
- **Community**: a shared library of published algorithms (needs the claude.ai artifact runtime; falls back to browser storage elsewhere).

Open `index.html` in a browser; it works without a server.

## Data backend

The economics figures and assumptions live in `data/` as a Frictionless Data Package. Its code lists are standard: UN ISIC Rev.4, UN COICOP 2018, ISO 3166, ISO 4217, UCUM and ISO 8601. `backend/tl.py` (Python standard library only) works on it:
- **Validate**: types, keys, hierarchies, set algebra (the manufacturing pillars must partition ISIC Section C) and the alignment of units, periods, official figures and derived inputs.
- **Build**: JSON-stat 2.0 tensors, plus the data embedded in `index.html`.
- **Release**: appends releases to a hash chain that continues the C(n,k)·k! ledger.

GitHub Actions runs the validator, the tests and an up-to-date check on every push. See `data/README.md`.

## Data API

`api/` is a read-only FastAPI service over the same package. It offers:
- table queries with filters, sorting and paging;
- figures by measure, area (`within` an ISO 3166 area) and overlapping ISO 8601 periods;
- set-membership queries over ISIC and COICOP (`/v1/classify?code=29`);
- JSON-stat tensor slicing;
- the manufacturing model run on the server with your own inputs, matching the page's results to 1e-12.

Run it with `uvicorn api.app:app` or the `Dockerfile`. Interactive docs are at `/docs`. See `api/README.md`.

Model: each sticker is a 3D position plus outward normal; a move rotates one layer 90° about its axis, which yields a permutation of 54 indices. Mirror moves are derived geometrically by reflecting every sticker through the left–right plane.

### Deploying to Google Cloud Run

A manual GitHub Actions workflow (`.github/workflows/deploy-cloudrun.yml`) builds the image and deploys it to Cloud Run with keyless Workload Identity Federation. One-time setup and costs: [`deploy/README.md`](deploy/README.md).

### Cube engine

`backend/cube_engine.py`: the 27-cell lattice with its exact Laplacian spectrum and diffusion, a one-to-one numbering of all
43,252,003,274,489,856,000 cube states with face turns and element orders, κ = ζ(3)/ζ(2), φ, β and their Beatty sequences, and
the priced growth paths. The page section "Cube engine" runs the same code in the browser. Corrections to the prototype:
[`docs/cube-engine-audit.md`](docs/cube-engine-audit.md).

### Compute pipeline

`backend/regression.py` and the page's "Compute" panel: give a series, a 2×2 matrix or an n×n×n tensor; the engine finds
its generating rule (polynomial, linear recurrence matched to a companion matrix, zeration/addition/multiplication
recurrence, Beatty), regresses tensors on x, y, z and the lattice spectrum, applies Rubik's layer turns, and verifies every
result. [`docs/compute-pipeline.md`](docs/compute-pipeline.md).

### ζ ladder and column matching

`backend/zeta_ladder.py` rebuilds the ζ ladder (ξ(n) = ξ(n−1) + k(ζ(n) − 1) + σ²ω cos θ, steps 5–105) at 110 digits, solves k in closed form, and maps each step to the cube state (R U)ⁿ, a 105-step period. `backend/columns.py` finds which columns of a table are functions of which. Review and checks: `docs/zeta-ladder.md`. API: `GET /v1/ladder`, `POST /v1/compute` with `kind: "table"`.

## The cube engine applied to the economy

The economics section ends with seven live cards that apply the cube engine's tools to the hexagamma model: the multiplier as a series, two-sector circulation as a 2 × 2 matrix, the hexagon's Laplacian spectrum, entry sequencing by Lehmer numbering, Beatty rotations, a 27-scenario tensor and a column audit. See [docs/applied-maths.md](docs/applied-maths.md).
