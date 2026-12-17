"""Rubik's cube computational tensor engine, corrected and exact.

A rewrite of the September 2026 prototype (rubiks-computational-tensor-engine.py). Standard library only; every count
is an exact integer or Fraction, and irrational constants are computed to 50 digits with Decimal. What changed and
why is in docs/cube-engine-audit.md; backend/tests/test_cube.py pins each fix.

Four parts:
  Lattice     the 3x3x3 block as 27 cells: one cell ordering throughout, distances to the centre, the neighbour
              (adjacency) matrix, the graph Laplacian, its exact spectrum and diffusion over the cells.
  CubeState   the reachable states of the puzzle as 8 corner and 12 edge pieces (Kociemba's cubie model): the six
              face turns, element orders, and a one-to-one numbering of all 43,252,003,274,489,856,000 states.
  sequences   kappa = zeta(3)/zeta(2), phi, beta = phi + kappa, Fibonacci, the Beatty sequences of beta and of its
              complement, which partition the positive integers.
  growth      the prototype's two area paths (Fibonacci and beta^n) priced and discounted, labelled as assumptions.
"""
import math
from decimal import Decimal, getcontext
from fractions import Fraction
from itertools import product

getcontext().prec = 60
DIGITS = 50


# ================================================================ constants (50 digits)
def _pi():
    """Pi by the Python decimal-module recipe (a series in 1/8 steps), to the current precision."""
    getcontext().prec += 2
    three = Decimal(3)
    lasts, t, s, n, na, d, da = 0, three, 3, 1, 0, 0, 24
    while s != lasts:
        lasts = s
        n, na = n + na, na + 8
        d, da = d + da, da + 32
        t = (t * n) / d
        s += t
    getcontext().prec -= 2
    return +s


def _zeta3():
    """Apery's constant by Markov's series zeta(3) = 5/2 * sum (-1)^(n+1) / (n^3 C(2n, n)); each term shrinks ~4x."""
    s, n, term = Decimal(0), 1, Decimal(1)
    while abs(term) > Decimal(10) ** -(getcontext().prec + 2):
        term = Decimal((-1) ** (n + 1)) / (Decimal(n) ** 3 * math.comb(2 * n, n))
        s += term
        n += 1
    return Decimal(5) / 2 * s


PI = _pi()
ZETA2 = PI * PI / 6
ZETA3 = _zeta3()
KAPPA = ZETA3 / ZETA2                      # 0.73076296940143...
PHI = (1 + Decimal(5).sqrt()) / 2          # 1.61803398874989...
BETA = PHI + KAPPA                         # 2.34879695815133...
GAMMA = BETA / (BETA - 1)                  # complement: 1/beta + 1/gamma = 1


def dec(x, digits=DIGITS):
    return format(+x, f".{digits}f")


# ================================================================ sequences
def fibonacci(n):
    """F(0) = 0, F(1) = 1, F(n) = F(n-1) + F(n-2). Exact integers."""
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def beatty(r, n):
    """floor(r * n) for n >= 1, with r held to 60 digits so the floor is exact for any n below 10^50."""
    return int((r * n).to_integral_value(rounding="ROUND_FLOOR"))


def beatty_partition(N):
    """Rayleigh's theorem: for irrational r > 1 and s = r/(r-1), the sequences floor(r n) and floor(s n) together
    hold every positive integer exactly once. Check it on 1..N for r = beta."""
    a = {beatty(BETA, n) for n in range(1, N + 1) if beatty(BETA, n) <= N}
    b = {beatty(GAMMA, n) for n in range(1, N + 1) if beatty(GAMMA, n) <= N}
    return {"N": N, "beta_terms": len(a), "gamma_terms": len(b), "disjoint": not (a & b),
            "covers": (a | b) == set(range(1, N + 1)),
            "density_beta": float(1 / BETA), "density_gamma": float(1 / GAMMA)}


def sequences(n_terms=12, N=1000):
    return {
        "kappa": dec(KAPPA), "phi": dec(PHI), "beta": dec(BETA), "gamma": dec(GAMMA),
        "zeta2": dec(ZETA2), "zeta3": dec(ZETA3),
        "ln_kappa": float(KAPPA.ln()), "ln_phi": float(PHI.ln()), "ln_beta": float(BETA.ln()),
        "beta_doubling_periods": float(Decimal(2).ln() / BETA.ln()),
        "fibonacci": [fibonacci(n) for n in range(n_terms)],
        "beatty_beta": [beatty(BETA, n) for n in range(1, n_terms + 1)],
        "beatty_gamma": [beatty(GAMMA, n) for n in range(1, n_terms + 1)],
        "beatty_phi": [beatty(PHI, n) for n in range(1, n_terms + 1)],
        "partition": beatty_partition(N),
        "notes": ["A Beatty sequence floor(r n) grows linearly, by r per step on average; it is not exponential.",
                  "beta^n is the exponential path; it shares the constant beta but is a different object.",
                  "kappa^n = exp(n ln kappa) decays: kappa < 1."],
    }


# ================================================================ lattice: the 27 cells
class Lattice:
    """An n x n x n block of cells. Cell i has coordinates coords[i]; index(x, y, z) = (x*n + y)*n + z everywhere.
    Distances are measured from the block's centre, in cell units, and kept exact as squared distances."""

    def __init__(self, n=3):
        if not 1 <= n <= 9:
            raise ValueError("n must be between 1 and 9")
        self.n = n
        self.coords = [c for c in product(range(n), repeat=3)]
        self.N = n ** 3

    def index(self, x, y, z):
        n = self.n
        if not all(0 <= v < n for v in (x, y, z)):
            raise ValueError("coordinate outside the block")
        return (x * n + y) * n + z

    def coord(self, i):
        return self.coords[i]

    def d2(self, i):
        """Squared distance to the centre, exact: sum ((2v - (n-1))/2)^2."""
        return sum(Fraction(2 * v - (self.n - 1), 2) ** 2 for v in self.coords[i])

    def outer(self, i):
        return any(v in (0, self.n - 1) for v in self.coords[i])

    def kind(self, i):
        """How many coordinates sit on the outer layer: 3 corner, 2 edge, 1 face, 0 interior."""
        k = sum(v in (0, self.n - 1) for v in self.coords[i])
        return {3: "corner", 2: "edge", 1: "face", 0: "interior"}[k] if self.n > 1 else "corner"

    def neighbours(self, i):
        x, y, z = self.coords[i]
        out = []
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            a, b, c = x + dx, y + dy, z + dz
            if 0 <= a < self.n and 0 <= b < self.n and 0 <= c < self.n:
                out.append(self.index(a, b, c))
        return sorted(out)

    def adjacency(self):
        A = [[0] * self.N for _ in range(self.N)]
        for i in range(self.N):
            for j in self.neighbours(i):
                A[i][j] = 1
        return A

    def degrees(self):
        return [len(self.neighbours(i)) for i in range(self.N)]

    def links(self):
        return sum(self.degrees()) // 2

    def laplacian(self):
        A = self.adjacency()
        deg = self.degrees()
        return [[(deg[i] if i == j else 0) - A[i][j] for j in range(self.N)] for i in range(self.N)]

    def weights(self, centre=1):
        """Proximity weight 1/distance. The centre cell has distance 0, so its weight is a convention (default 1)."""
        return [centre if self.d2(i) == 0 else 1 / math.sqrt(self.d2(i)) for i in range(self.N)]

    def path_eigen(self):
        """Eigenvalues of the Laplacian of a path of n cells: 2 - 2cos(pi k / n), k = 0..n-1. For n = 3: 0, 1, 3."""
        return [2 - 2 * math.cos(math.pi * k / self.n) for k in range(self.n)]

    def spectrum(self):
        """The block is the Cartesian product of three paths, so each Laplacian eigenvalue is a sum of three path
        eigenvalues and its eigenvector is a product of path eigenvectors. Returns [(value, multiplicity)]."""
        mult = {}
        for a, b, c in product(self.path_eigen(), repeat=3):
            v = round(a + b + c, 12)
            mult[v] = mult.get(v, 0) + 1
        return sorted(mult.items())

    def eigvec(self, ka, kb, kc):
        """Eigenvector for path indices (ka, kb, kc): prod cos(pi k (v + 1/2) / n)."""
        f = lambda k, v: math.cos(math.pi * k * (v + 0.5) / self.n)
        return [f(ka, x) * f(kb, y) * f(kc, z) for x, y, z in self.coords]

    def adjacency_max_eigen(self):
        """Largest adjacency eigenvalue: 3 * 2cos(pi/(n+1)) (for n = 3, 3*sqrt 2)."""
        return 3 * 2 * math.cos(math.pi / (self.n + 1))

    def apply(self, M, x):
        return [sum(M[i][j] * x[j] for j in range(self.N) if M[i][j]) for i in range(self.N)]

    def diffuse(self, x, h=Fraction(1, 10), steps=1):
        """Explicit heat steps x <- x - h L x. Exact with Fractions. The total is conserved (L has zero row sums) and
        the step is stable when h <= 2 / lambda_max (2/9 for n = 3)."""
        h = Fraction(h)
        L = self.laplacian()
        x = [Fraction(v) for v in x]
        for _ in range(steps):
            Lx = self.apply(L, x)
            x = [a - h * b for a, b in zip(x, Lx)]
        return x

    def summary(self):
        classes = {}
        for i in range(self.N):
            k = self.kind(i)
            c = classes.setdefault(k, {"kind": k, "cells": 0, "distance2": str(self.d2(i)), "distance": math.sqrt(self.d2(i)),
                                       "weight": None if self.d2(i) == 0 else 1 / math.sqrt(self.d2(i)), "neighbours": len(self.neighbours(i))})
            c["cells"] += 1
        order = ["corner", "edge", "face", "interior"]
        lam_max = max(v for v, _ in self.spectrum())
        return {
            "n": self.n, "cells": self.N, "outer_cells": sum(self.outer(i) for i in range(self.N)),
            "inner_cells": sum(not self.outer(i) for i in range(self.N)),
            "sticker_faces": 6 * self.n ** 2, "volume": self.N, "space_diagonal": self.n * math.sqrt(3),
            "links": self.links(), "classes": [classes[k] for k in order if k in classes],
            "laplacian_spectrum": [{"value": v, "multiplicity": m} for v, m in self.spectrum()],
            "laplacian_trace": sum(self.degrees()), "adjacency_max_eigenvalue": self.adjacency_max_eigen(),
            "stable_step_max": 2 / lam_max if lam_max else None,
            "index_rule": "index(x, y, z) = (x*n + y)*n + z",
            "centre_weight": "1 by convention (distance 0)",
        }


# ================================================================ cube states (cubie model)
CORNERS = ["URF", "UFL", "ULB", "UBR", "DFR", "DLF", "DBL", "DRB"]
EDGES = ["UR", "UF", "UL", "UB", "DR", "DF", "DL", "DB", "FR", "FL", "BL", "BR"]

# Kociemba's cubie-level face turns (clockwise quarter turns): piece permutation and orientation change.
_MOVES = {
    "U": ([3, 0, 1, 2, 4, 5, 6, 7], [0] * 8, [3, 0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11], [0] * 12),
    "R": ([4, 1, 2, 0, 7, 5, 6, 3], [2, 0, 0, 1, 1, 0, 0, 2], [8, 1, 2, 3, 11, 5, 6, 7, 4, 9, 10, 0], [0] * 12),
    "F": ([1, 5, 2, 3, 0, 4, 6, 7], [1, 2, 0, 0, 2, 1, 0, 0], [0, 9, 2, 3, 4, 8, 6, 7, 1, 5, 10, 11], [0, 1, 0, 0, 0, 1, 0, 0, 1, 1, 0, 0]),
    "D": ([0, 1, 2, 3, 5, 6, 7, 4], [0] * 8, [0, 1, 2, 3, 5, 6, 7, 4, 8, 9, 10, 11], [0] * 12),
    "L": ([0, 2, 6, 3, 4, 1, 5, 7], [0, 1, 2, 0, 0, 2, 1, 0], [0, 1, 10, 3, 4, 5, 9, 7, 8, 2, 6, 11], [0] * 12),
    "B": ([0, 1, 3, 7, 4, 5, 2, 6], [0, 0, 1, 2, 0, 0, 2, 1], [0, 1, 2, 11, 4, 5, 6, 10, 8, 9, 3, 7], [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 1]),
}

F8, F12 = math.factorial(8), math.factorial(12)
GROUP_ORDER = F8 * 3 ** 7 * (F12 // 2) * 2 ** 11       # 43,252,003,274,489,856,000
ASSEMBLIES = F8 * 3 ** 8 * F12 * 2 ** 12                # every way to put the pieces in, 12x the reachable states
GODS_NUMBER_HTM = 20                                    # Rokicki, Kociemba, Davidson, Dethridge (2010)


def parity(p):
    """0 for an even permutation, 1 for odd (count of inversions mod 2)."""
    return sum(1 for i in range(len(p)) for j in range(i + 1, len(p)) if p[i] > p[j]) % 2


def lehmer_rank(p):
    """Position of permutation p in lexicographic order (factorial number system)."""
    n, r = len(p), 0
    for i in range(n):
        r = r * (n - i) + sum(1 for j in range(i + 1, n) if p[j] < p[i])
    return r


def lehmer_unrank(r, n):
    digits = []
    for k in range(1, n + 1):
        digits.append(r % k)
        r //= k
    digits.reverse()
    pool, out = list(range(n)), []
    for d in digits:
        out.append(pool.pop(d))
    return out


class CubeState:
    """cp[i]: which corner piece sits in corner slot i; co[i]: its twist (0, 1, 2). ep, eo: the same for edges."""

    def __init__(self, cp=None, co=None, ep=None, eo=None):
        self.cp = list(range(8)) if cp is None else list(cp)
        self.co = [0] * 8 if co is None else list(co)
        self.ep = list(range(12)) if ep is None else list(ep)
        self.eo = [0] * 12 if eo is None else list(eo)

    def __eq__(self, o):
        return (self.cp, self.co, self.ep, self.eo) == (o.cp, o.co, o.ep, o.eo)

    def __mul__(self, b):
        """self then b (apply b's slot rearrangement to self)."""
        return CubeState([self.cp[b.cp[i]] for i in range(8)], [(self.co[b.cp[i]] + b.co[i]) % 3 for i in range(8)],
                         [self.ep[b.ep[i]] for i in range(12)], [(self.eo[b.ep[i]] + b.eo[i]) % 2 for i in range(12)])

    def to_dict(self):
        return {"cp": self.cp, "co": self.co, "ep": self.ep, "eo": self.eo}

    def problems(self):
        """Why this state cannot be reached by turning faces (empty when it can)."""
        p = []
        if sorted(self.cp) != list(range(8)) or sorted(self.ep) != list(range(12)):
            return ["cp must be a permutation of 0..7 and ep of 0..11"]
        if any(v not in (0, 1, 2) for v in self.co) or any(v not in (0, 1) for v in self.eo):
            return ["co values must be 0, 1 or 2 and eo values 0 or 1"]
        if sum(self.co) % 3:
            p.append("corner twists must add up to a multiple of 3")
        if sum(self.eo) % 2:
            p.append("edge flips must add up to an even number")
        if parity(self.cp) != parity(self.ep):
            p.append("corner and edge permutations must have the same parity")
        return p

    def rank(self):
        """A one-to-one number 0 .. GROUP_ORDER-1 for every reachable state; the solved cube is 0.
        Mixed radix: corner permutation (8!), corner twists of the first 7 corners (3^7), edge permutation among
        those of the right parity (12!/2), edge flips of the first 11 edges (2^11)."""
        bad = self.problems()
        if bad:
            raise ValueError("; ".join(bad))
        co = 0
        for v in self.co[:7]:
            co = co * 3 + v
        eo = 0
        for v in self.eo[:11]:
            eo = eo * 2 + v
        # lexicographic neighbours 2m, 2m+1 differ by swapping the last two items, so they have opposite parity
        return ((lehmer_rank(self.cp) * 3 ** 7 + co) * (F12 // 2) + lehmer_rank(self.ep) // 2) * 2 ** 11 + eo

    @classmethod
    def unrank(cls, r):
        if not 0 <= r < GROUP_ORDER:
            raise ValueError(f"index must be between 0 and {GROUP_ORDER - 1}")
        r, eo_r = divmod(r, 2 ** 11)
        r, ep_h = divmod(r, F12 // 2)
        cp_r, co_r = divmod(r, 3 ** 7)
        cp = lehmer_unrank(cp_r, 8)
        co = []
        for _ in range(7):
            co_r, d = divmod(co_r, 3)
            co.append(d)
        co.reverse()
        co.append((-sum(co)) % 3)
        eo = []
        for _ in range(11):
            eo_r, d = divmod(eo_r, 2)
            eo.append(d)
        eo.reverse()
        eo.append(sum(eo) % 2)
        ep = lehmer_unrank(2 * ep_h, 12)
        if parity(ep) != parity(cp):
            ep = lehmer_unrank(2 * ep_h + 1, 12)
        return cls(cp, co, ep, eo)


MOVES = {k: CubeState(*v) for k, v in _MOVES.items()}


def parse(seq):
    """'R U R\\' U2' -> list of (face, quarter turns). Accepts ' and 2, separated by spaces or not."""
    out, s, i = [], seq.replace("’", "'").strip(), 0
    while i < len(s):
        c = s[i]
        if c.isspace() or c in ",":
            i += 1
            continue
        if c not in MOVES:
            raise ValueError(f"unknown move {c!r} at position {i + 1}; use U R F D L B with ' or 2")
        q = 1
        if i + 1 < len(s) and s[i + 1] in "2'":
            q = 2 if s[i + 1] == "2" else 3
            i += 1
        out.append((c, q))
        i += 1
    if len(out) > 1000:
        raise ValueError("at most 1000 moves")
    return out


def apply(seq, state=None):
    s = state or CubeState()
    for f, q in parse(seq) if isinstance(seq, str) else seq:
        for _ in range(q):
            s = s * MOVES[f]
    return s


def order(seq, limit=10000):
    """Smallest m > 0 with seq repeated m times = solved. Every element of the cube group has order <= 1260."""
    g = apply(seq)
    s, solved = g, CubeState()
    for m in range(1, limit + 1):
        if s == solved:
            return m
        s = s * g
    return None


def describe(seq):
    s = apply(seq)
    return {"moves": " ".join(f + {1: "", 2: "2", 3: "'"}[q] for f, q in parse(seq)), "quarter_turns": sum(min(q, 4 - q) for _, q in parse(seq)),
            "state": s.to_dict(), "index": str(s.rank()), "order": order(seq), "solved": s == CubeState()}


def group_summary():
    return {
        "order": str(GROUP_ORDER), "order_float": float(GROUP_ORDER),
        "factors": "8! x 3^7 x 12!/2 x 2^11", "equivalent": "8! x 12! x 3^8 x 2^12 / 12",
        "assemblies": str(ASSEMBLIES), "assemblies_per_reachable": ASSEMBLIES // GROUP_ORDER,
        "ln_order": math.log(GROUP_ORDER), "log2_order": math.log2(GROUP_ORDER), "bits": GROUP_ORDER.bit_length(),
        "gods_number_htm": GODS_NUMBER_HTM,
        "gods_number_source": "Rokicki, Kociemba, Davidson, Dethridge (2010/2014): every position solves in 20 face turns or fewer",
        "constraints": ["corner twists add up to 0 mod 3", "edge flips add up to 0 mod 2", "corner and edge permutation parities are equal"],
        "examples": {k: describe(k) for k in ["R", "R U", "R U R' U'", "R2 U2", "R U2 D' B D'"]},
    }


# ================================================================ growth paths, priced (assumptions)
def growth(base=54, price=100, years=10, rate=17.4):
    """Year t = 1..years. Spectral path base*F(t+1) (1, 1, 2, 3, 5, ...); exponential path base*beta^(t-1).
    Revenue = price x area. NPV at the lending rate. Both paths are assumptions, not forecasts: the implied yearly
    growth is ~61.8% (Fibonacci ratio -> phi) and ~134.9% (beta) a year."""
    years = int(years)
    if not 1 <= years <= 60:
        raise ValueError("years must be between 1 and 60")
    r = rate / 100
    b = float(BETA)
    rows = []
    for t in range(1, years + 1):
        spec = base * fibonacci(t + 1)
        expo = base * b ** (t - 1)
        rows.append({"year": t, "spectral_area": spec, "exponential_area": expo, "mean_area": (spec + expo) / 2,
                     "spectral_revenue": spec * price, "exponential_revenue": expo * price, "mean_revenue": (spec + expo) / 2 * price})
    npv = lambda key: sum(x[key] / (1 + r) ** x["year"] for x in rows)
    out = {"inputs": {"base": base, "price": price, "years": years, "rate": rate}, "rows": rows,
           "total": {k: sum(x[k] for x in rows) for k in ("spectral_revenue", "exponential_revenue", "mean_revenue")},
           "npv": {k: npv(k) for k in ("spectral_revenue", "exponential_revenue", "mean_revenue")},
           "implied_growth": {"spectral_limit": float(PHI - 1), "exponential": b - 1}}
    return out


def engine(lattice_n=3, base=54, price=100, years=10, rate=17.4):
    return {"lattice": Lattice(lattice_n).summary(), "group": group_summary(), "sequences": sequences(),
            "growth": growth(base, price, years, rate)}


if __name__ == "__main__":
    import json
    print(json.dumps(engine(), indent=1, default=str)[:4000])
