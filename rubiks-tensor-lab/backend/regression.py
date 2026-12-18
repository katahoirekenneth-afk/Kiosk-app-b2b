"""Input -> computation -> output, with every result verified.

Three kinds of input, one pipeline:

  series   a list of numbers a(0), a(1), ...
           1. sequential operations: differences and ratios
           2. regression generation: find the generating rule, exactly (Fractions), from a library of models
              - polynomial a(n) of degree d (finite differences)
              - linear recurrence a(n) = c1 a(n-1) + ... + ck a(n-k), k <= 4 (geometric is k = 1, Fibonacci k = 2)
              - hyperoperation recurrence a(n) = H_h(a(n-1), a(n-2)) for h = 0 (zeration), 1 (+), 2 (x)
              - Beatty a(n) = floor(r n): the exact interval of r, and which named constants fall in it
           3. matrix-array matching: the recurrence as a k x k companion matrix M (2 x 2 for order 2), checked
              by M^n s0 = s(n) for every term; eigenvalues give the growth rate
           4. output: the best rule, the next terms, every check
  matrix2  a 2 x 2 matrix M and a seed vector: generates the series (M^n s)[0], then runs the series pipeline on it
           and checks that it recovers the Cayley-Hamilton recurrence a(n) = tr M a(n-1) - det M a(n-2)
  table    columns of numbers: which columns are functions of which (columns.py), and, for a zeta-ladder table,
           a column-by-column comparison with its exact rebuild (zeta_ladder.py)
  tensor   an n x n x n array of values (or a series filled into the cells in index order)
           1. linear regression v ~ c0 + cx x + cy y + cz z (exact least squares)
           2. spectral regression: coefficients on the Laplacian eigenbasis, energy per eigenvalue, low-pass fit
           3. Rubik's layer turns on the tensor, with their invariants
           4. output: the fits, residuals, reconstruction and invariant checks

Zeration (hyperoperation H0, Romerio and Rubtsov): a o b = a + 1 if a > b, b + 1 if b > a, a + 2 if a = b.
"""
import cmath, math
from fractions import Fraction
from itertools import product

import cube_engine as ce

MAX_TERMS = 200
MAX_N = 7
NAMED = {"kappa": float(ce.KAPPA), "phi": float(ce.PHI), "beta": float(ce.BETA), "gamma": float(ce.GAMMA),
         "1/phi": float(1 / ce.PHI), "sqrt2": math.sqrt(2), "sqrt3": math.sqrt(3), "sqrt5": math.sqrt(5),
         "sqrt6": math.sqrt(6), "e": math.e, "pi": math.pi}


def F(x):
    if isinstance(x, Fraction):
        return x
    if isinstance(x, bool):
        raise ValueError("numbers only")
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ValueError("numbers must be finite")
        return Fraction(repr(x))
    s = str(x).strip()
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"not a number: {s!r}")


def out(x):
    """Fractions as exact strings plus a float."""
    if isinstance(x, Fraction):
        return {"exact": str(x), "value": float(x)}
    return x


def check(name, ok, detail=""):
    return {"check": name, "pass": bool(ok), "detail": detail}


# ================================================================ zeration and hyperoperations
def zeration(a, b):
    if a > b:
        return a + 1
    if b > a:
        return b + 1
    return a + 2


def hyper(h, a, b):
    if h == 0:
        return zeration(a, b)
    if h == 1:
        return a + b
    if h == 2:
        return a * b
    raise ValueError("h must be 0, 1 or 2")


# ================================================================ exact linear algebra
def solve(A, b):
    """Gauss-Jordan over Fractions. Returns None when A is singular."""
    n = len(A)
    M = [list(map(Fraction, row)) + [Fraction(v)] for row, v in zip(A, b)]
    for c in range(n):
        p = next((r for r in range(c, n) if M[r][c] != 0), None)
        if p is None:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c and M[r][c] != 0:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def matmul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]


def matvec(A, v):
    return [sum(a * x for a, x in zip(row, v)) for row in A]


def poly_roots(c):
    """Roots of x^k - c1 x^(k-1) - ... - ck (Durand-Kerner for k > 2)."""
    k = len(c)
    if k == 1:
        return [complex(float(c[0]))]
    if k == 2:
        d = cmath.sqrt(float(c[0]) ** 2 + 4 * float(c[1]))
        return [(float(c[0]) + d) / 2, (float(c[0]) - d) / 2]
    coef = [1.0] + [-float(x) for x in c]
    f = lambda z: sum(a * z ** (k - i) for i, a in enumerate(coef))
    R = 1 + max(abs(x) for x in coef[1:])
    z = [R * cmath.exp(2j * math.pi * (i + 0.25) / k) for i in range(k)]
    for _ in range(500):
        nz = []
        for i in range(k):
            den = 1
            for j in range(k):
                if j != i:
                    den *= z[i] - z[j]
            nz.append(z[i] - f(z[i]) / den if den else z[i])
        if max(abs(a - b) for a, b in zip(nz, z)) < 1e-15:
            z = nz
            break
        z = nz
    return z


def name_constant(x, tol=1e-9):
    for k, v in NAMED.items():
        if abs(abs(x) - v) < tol * max(1, v):
            return ("-" if x < 0 else "") + k
    return None


def croot(z):
    z = complex(z)
    return {"re": z.real, "im": z.imag if abs(z.imag) > 1e-12 else 0.0, "abs": abs(z), "named": name_constant(z.real) if abs(z.imag) < 1e-12 else None}


# ================================================================ series: sequential operations
def operations(a):
    diffs, rows = [], list(a)
    for _ in range(min(4, len(a) - 1)):
        rows = [y - x for x, y in zip(rows, rows[1:])]
        diffs.append([str(v) for v in rows])
    ratios = [str(y / x) if x != 0 else None for x, y in zip(a, a[1:])]
    return {"differences": diffs, "ratios": ratios,
            "ratio_last": float(a[-1] / a[-2]) if len(a) > 1 and a[-2] != 0 else None}


# ================================================================ series: regression generation
def fit_polynomial(a, max_deg=5):
    m = len(a)
    for d in range(0, min(max_deg, m - 2) + 1):
        A = [[Fraction(n) ** p for p in range(d + 1)] for n in range(d + 1)]
        coef = solve(A, a[:d + 1])
        if coef is None:
            continue
        f = lambda n: sum(cf * Fraction(n) ** p for p, cf in enumerate(coef))
        if all(f(n) == a[n] for n in range(m)):
            terms = " + ".join(f"{c}·n^{p}" if p > 1 else (f"{c}·n" if p == 1 else f"{c}") for p, c in enumerate(coef) if c != 0) or "0"
            return {"model": "polynomial", "degree": d, "params": d + 1, "formula": f"a(n) = {terms}",
                    "coefficients": [str(c) for c in coef], "confirmations": m - (d + 1), "next": lambda n, f=f: f(n)}
    return None


def fit_recurrence(a, max_k=4):
    m = len(a)
    for k in range(1, max_k + 1):
        if m < 2 * k + 1:
            break
        A = [[a[n - j] for j in range(1, k + 1)] for n in range(k, 2 * k)]
        c = solve(A, a[k:2 * k])
        if c is None:
            continue
        if all(sum(c[j - 1] * a[n - j] for j in range(1, k + 1)) == a[n] for n in range(k, m)):
            if all(x == 0 for x in c) and k > 1:
                continue
            terms = " + ".join(f"{cj}·a(n-{j})" for j, cj in enumerate(c, 1) if cj != 0) or "0"
            seq = list(a)

            def nxt(n, seq=seq, c=c, k=k):
                while len(seq) <= n:
                    seq.append(sum(c[j - 1] * seq[-j] for j in range(1, k + 1)))
                return seq[n]
            return {"model": "linear recurrence", "order": k, "params": 2 * k, "formula": f"a(n) = {terms}",
                    "coefficients": [str(x) for x in c], "initial": [str(x) for x in a[:k]], "confirmations": m - 2 * k, "next": nxt, "_c": c}
    return None


def fit_hyper(a):
    """a(n) = H_h(a(n-1), a(n-2)): zeration (h = 0), addition (1), multiplication (2)."""
    m = len(a)
    found = []
    if m < 4:
        return found
    for h, name in ((0, "zeration"), (1, "addition"), (2, "multiplication")):
        if all(hyper(h, a[n - 1], a[n - 2]) == a[n] for n in range(2, m)):
            sym = {0: "∘", 1: "+", 2: "×"}[h]
            seq = list(a)

            def nxt(n, seq=seq, h=h):
                while len(seq) <= n:
                    seq.append(hyper(h, seq[-1], seq[-2]))
                return seq[n]
            found.append({"model": f"hyperoperation H{h} ({name})", "rank": h, "params": 2,
                          "formula": f"a(n) = a(n-1) {sym} a(n-2)", "initial": [str(x) for x in a[:2]], "confirmations": m - 2, "next": nxt})
    return found


def fit_beatty(a):
    """a(n) = floor(r n) for n = 1, 2, ...: r lies in [max a(n)/n, min (a(n)+1)/n)."""
    if len(a) < 3 or any(x.denominator != 1 for x in a):
        return None
    lo = max(a[i] / (i + 1) for i in range(len(a)))
    hi = min((a[i] + 1) / (i + 1) for i in range(len(a)))
    if lo >= hi:
        return None
    named = [k for k, v in NAMED.items() if lo <= Fraction(repr(v)) < hi]
    r = Fraction(repr(NAMED[named[0]])) if named else (lo + hi) / 2
    return {"model": "Beatty", "params": 2, "formula": "a(n) = ⌊r·n⌋, n = 1, 2, …", "r_interval": [str(lo), str(hi)],
            "r_interval_float": [float(lo), float(hi)], "named_constants_in_interval": named, "confirmations": len(a) - 2,
            "next": lambda n, r=r: Fraction(math.floor(r * (n + 1)))}


def matrix_match(rec, a):
    """Companion matrix of the recurrence and the check M^n s(0) = s(n), s(n) = (a(n+k-1), ..., a(n))."""
    c, k = rec["_c"], rec["order"]
    M = [list(c)] + [[Fraction(1 if j == i else 0) for j in range(k)] for i in range(k - 1)]
    s0 = [a[k - 1 - i] for i in range(k)]
    P = [[Fraction(1 if i == j else 0) for j in range(k)] for i in range(k)]
    ok = True
    for n in range(len(a) - k + 1):
        s = matvec(P, s0)
        if s != [a[n + k - 1 - i] for i in range(k)]:
            ok = False
            break
        P = matmul(M, P)
    roots = poly_roots(c)
    dom = max(roots, key=abs)
    res = {"size": f"{k}×{k}", "matrix": [[str(x) for x in r] for r in M], "state0": [str(x) for x in s0], "verified": ok,
           "eigenvalues": [croot(z) for z in roots], "growth_rate": abs(dom), "dominant_named": name_constant(abs(dom))}
    if k == 2:
        tr, det = c[0], -c[1]
        res["trace"], res["determinant"] = str(tr), str(det)
    return res


BIG = Fraction(10) ** 300


def series(values, predict=5, _cap=50):
    a = [F(v) for v in values]
    if not 3 <= len(a) <= MAX_TERMS:
        raise ValueError(f"give between 3 and {MAX_TERMS} terms")
    if any(abs(x) > BIG for x in a):
        raise ValueError("terms must be below 10^300 in size")
    predict = max(0, min(int(predict), _cap))
    models = [m for m in [fit_polynomial(a), fit_recurrence(a)] + fit_hyper(a) + [fit_beatty(a)] if m]
    order_pref = {"polynomial": 0, "linear recurrence": 1, "Beatty": 3}
    models.sort(key=lambda m: (-(m["confirmations"] >= 2), m["params"], order_pref.get(m["model"], 2)))
    checks = []
    result = {"input": {"kind": "series", "terms": [str(x) for x in a], "count": len(a)}, "operations": operations(a), "models": []}
    for m in models:
        nxt = m.pop("next")
        rec_c = m.pop("_c", None)
        repro = [nxt(n) for n in range(len(a))] if m["model"] != "Beatty" else [nxt(n) for n in range(len(a))]
        ok = repro == a
        m["reproduces_input"] = ok
        pred = []
        for n in range(len(a), len(a) + predict):
            v = nxt(n)
            if abs(v) > BIG:
                m["prediction_stopped"] = "the next term exceeds 10^300"
                break
            pred.append(str(v))
        m["prediction"] = pred
        if rec_c is not None:
            m["_c"] = rec_c
            m["matrix"] = matrix_match(m, a)
            checks.append(check(f"{m['model']} order {m['order']}: M^n·s(0) = s(n) for every n", m["matrix"]["verified"], m["matrix"]["size"]))
            del m["_c"]
        checks.append(check(f"{m['model']} reproduces all {len(a)} input terms", ok, f"{m['confirmations']} terms beyond those used to fit"))
        result["models"].append(m)
    if not models:
        checks.append(check("a generating rule was found", False, "no model in the library fits; give more terms or another kind of series"))
    best = result["models"][0] if result["models"] else None
    result["solution"] = ({"rule": best["formula"], "model": best["model"], "next_terms": best["prediction"],
                           "strength": "strong" if best["confirmations"] >= 2 else "weak: fewer than 2 terms confirm it"} if best else None)
    result["checks"] = checks
    return result


def matrix2(M, seed=(1, 0), terms=12):
    M = [[F(x) for x in row] for row in M]
    if len(M) != 2 or any(len(r) != 2 for r in M):
        raise ValueError("matrix must be 2×2")
    terms = max(5, min(int(terms), 60))
    s = [F(x) for x in seed]
    vals, v = [], s
    for _ in range(terms):
        vals.append(v[0])
        v = matvec(M, v)
    tr, det = M[0][0] + M[1][1], M[0][0] * M[1][1] - M[0][1] * M[1][0]
    res = series(vals, 5)
    res["input"] = {"kind": "matrix2", "matrix": [[str(x) for x in r] for r in M], "seed": [str(x) for x in s], "terms": terms}
    res["generated"] = [str(x) for x in vals]
    rec = next((m for m in res["models"] if m["model"] == "linear recurrence"), None)
    want = [str(tr), str(-det)]
    if rec and rec["order"] == 2:
        res["checks"].append(check("Cayley–Hamilton: recovered a(n) = tr·a(n-1) − det·a(n-2)", rec["coefficients"] == want, f"tr = {tr}, det = {det}"))
    elif rec and rec["order"] == 1:
        lam = F(rec["coefficients"][0])
        res["checks"].append(check("the seed lies on an eigenvector: its ratio λ solves λ² − tr·λ + det = 0",
                                   lam * lam - tr * lam + det == 0, f"λ = {lam}, tr = {tr}, det = {det}"))
    disc = tr * tr - 4 * det
    res["matrix_facts"] = {"trace": str(tr), "determinant": str(det), "discriminant": str(disc),
                           "eigenvalues": [croot(z) for z in poly_roots([tr, -det])]}
    return res


# ================================================================ tensor: n x n x n
def turn(values, n, axis, layer, q=1):
    """Quarter-turn layer `layer` of the n x n x n tensor about axis 0 (x), 1 (y) or 2 (z), q times."""
    L = ce.Lattice(n)
    v = list(values)
    for _ in range(q % 4):
        w = list(v)
        for i, (x, y, z) in enumerate(L.coords):
            c = [x, y, z]
            if c[axis] != layer:
                continue
            a, b = [d for d in range(3) if d != axis]
            nc = list(c)
            nc[a], nc[b] = c[b], n - 1 - c[a]
            w[L.index(*nc)] = v[i]
        v = w
    return v


def parse_turns(s, n):
    """'x0 y2' z12': axis letter, one layer digit (n <= 7), then ' (counter-clockwise) or 2 (half turn)."""
    out, i, s = [], 0, s.replace("’", "'")
    while i < len(s):
        if s[i].isspace() or s[i] == ",":
            i += 1
            continue
        if s[i] not in "xyz":
            raise ValueError(f"turn {s[i]!r} at position {i + 1}: use x, y or z followed by a layer number")
        j = i + 2
        if j > len(s) or not s[i + 1].isdigit():
            raise ValueError(f"turn at position {i + 1} needs a layer digit, e.g. x0, y2', z12 (layer 1, half turn)")
        layer = int(s[i + 1])
        if not 0 <= layer < n:
            raise ValueError(f"layer {layer} is outside 0..{n - 1}")
        q = 1
        if j < len(s) and s[j] in "2'":
            q = 2 if s[j] == "2" else 3
            j += 1
        out.append(("xyz".index(s[i]), layer, q))
        i = j
    return out


def tensor(n=3, values=None, fill=None, turns="", cutoff=None):
    n = int(n)
    if not 1 <= n <= MAX_N:
        raise ValueError(f"n must be between 1 and {MAX_N}")
    L = ce.Lattice(n)
    N = L.N
    filled = None
    if values is None:
        if fill is None:
            raise ValueError("give values (n³ numbers) or fill (a series to repeat its rule over the cells)")
        s = series(fill, predict=max(0, N - len(fill)), _cap=N)
        if not s["solution"]:
            raise ValueError("the fill series has no rule in the library")
        vals = [F(x) for x in fill][:N] + [F(x) for x in s["solution"]["next_terms"]]
        vals = vals[:N]
        if len(vals) < N:
            raise ValueError(f"the fill rule {s['solution']['rule']} grows past 10^300 before filling {N} cells")
        filled = {"rule": s["solution"]["rule"], "series": s}
    else:
        vals = [F(x) for x in values]
    if len(vals) != N:
        raise ValueError(f"an {n}×{n}×{n} tensor needs {N} values, got {len(vals)}")
    if any(abs(v) > BIG for v in vals):
        raise ValueError("values must be below 10^300 in size")
    checks = []
    # 1. linear regression on centred coordinates (orthogonal on the grid, so each slope is a ratio of sums)
    cc = [[Fraction(2 * v - (n - 1), 2) for v in c] for c in L.coords]
    mean = sum(vals) / N
    sxx = sum(c[0] ** 2 for c in cc)
    slopes = [sum(c[d] * v for c, v in zip(cc, vals)) / sxx if sxx else Fraction(0) for d in range(3)]
    fit = [mean + sum(s * c[d] for d, s in enumerate(slopes)) for c in cc]
    sst = sum((v - mean) ** 2 for v in vals)
    sse = sum((v - f) ** 2 for v, f in zip(vals, fit))
    r2 = 1 - sse / sst if sst else Fraction(1)
    # normal equations hold: residuals orthogonal to 1, x, y, z
    resid = [v - f for v, f in zip(vals, fit)]
    ortho = sum(resid) == 0 and all(sum(r * c[d] for r, c in zip(resid, cc)) == 0 for d in range(3))
    checks.append(check("linear fit: residuals are orthogonal to 1, x, y, z (normal equations hold exactly)", ortho))
    # 2. spectral regression on the orthonormal Laplacian eigenbasis
    pe = L.path_eigen()
    def basis1(k):
        w = [math.cos(math.pi * k * (x + 0.5) / n) for x in range(n)]
        s = math.sqrt(sum(t * t for t in w))
        return [t / s for t in w]
    B1 = [basis1(k) for k in range(n)]
    fv = [float(v) for v in vals]
    coef, energy = {}, {}
    for ka, kb, kc in product(range(n), repeat=3):
        vec = [B1[ka][x] * B1[kb][y] * B1[kc][z] for x, y, z in L.coords]
        cf = sum(a * b for a, b in zip(vec, fv))
        lam = round(pe[ka] + pe[kb] + pe[kc], 9)
        coef[(ka, kb, kc)] = (cf, lam, vec)
        energy[lam] = energy.get(lam, 0.0) + cf * cf
    recon = [0.0] * N
    lam_cut = cutoff if cutoff is not None else (sorted(energy)[min(1, len(energy) - 1)] if len(energy) > 1 else 0)
    low = [0.0] * N
    for cf, lam, vec in coef.values():
        for i in range(N):
            recon[i] += cf * vec[i]
            if lam <= lam_cut + 1e-12:
                low[i] += cf * vec[i]
    err = max(abs(a - b) for a, b in zip(recon, fv))
    tot = sum(x * x for x in fv)
    pars = abs(sum(energy.values()) - tot) <= 1e-9 * max(1, tot)
    checks.append(check("spectral: all modes rebuild the input", err < 1e-9 * max(1, max(abs(x) for x in fv)), f"max error {err:.2e}"))
    checks.append(check("spectral: Parseval, Σv² = Σ coefficient²", pars, f"{tot:g}"))
    lap_energy = float(sum(v * w for v, w in zip(vals, L.apply(L.laplacian(), vals))))
    lap_spec = sum(lam * e for lam, e in energy.items())
    checks.append(check("spectral: vᵀLv = Σ λ·energy(λ)", abs(lap_energy - lap_spec) <= 1e-9 * max(1, abs(lap_energy)), f"{lap_energy:g}"))
    low_sse = sum((a - b) ** 2 for a, b in zip(fv, low))
    # 3. Rubik's layer turns
    turned = None
    if turns and turns.strip():
        T = parse_turns(turns, n)
        if len(T) > 200:
            raise ValueError("at most 200 turns")
        v = list(vals)
        for ax, ly, q in T:
            v = turn(v, n, ax, ly, q)
        same_multiset = sorted(v) == sorted(vals)
        four = all(turn(vals, n, ax, ly, 4) == vals for ax, ly, _ in T)
        checks.append(check("layer turns keep the sum", sum(v) == sum(vals), str(sum(v))))
        checks.append(check("layer turns only move values (same multiset)", same_multiset))
        checks.append(check("each layer turn has order 4 (four quarter turns = identity)", four))
        # where does each cell's value end up? A lattice symmetry maps neighbours to neighbours and keeps vᵀLv
        pos = list(range(N))
        for ax, ly, q in T:
            pos = turn(pos, n, ax, ly, q)
        where = {src: dst for dst, src in enumerate(pos)}
        sym = all(where[j] in L.neighbours(where[i]) for i in range(N) for j in L.neighbours(i))
        e0 = sum(a * b for a, b in zip(vals, L.apply(L.laplacian(), vals)))
        lv = sum(a * b for a, b in zip(v, L.apply(L.laplacian(), v)))
        if sym:
            checks.append(check("the turns add up to a symmetry of the block, so vᵀLv is kept", lv == e0, f"{float(e0):g}"))
        turned = {"turns": turns.strip(), "values": [str(x) for x in v], "laplacian_energy": float(lv), "symmetry_of_block": sym,
                  "note": "a single layer turn breaks contact with the neighbouring layers, so vᵀLv can change; a whole-block rotation keeps it"}
    res = {"input": {"kind": "tensor", "n": n, "cells": N, "values": [str(x) for x in vals]},
           "linear": {"mean": out(mean), "slopes": {"x": out(slopes[0]), "y": out(slopes[1]), "z": out(slopes[2])},
                      "formula": f"v ≈ {float(mean):g} + {float(slopes[0]):g}·(x − {(n - 1) / 2:g}) + {float(slopes[1]):g}·(y − {(n - 1) / 2:g}) + {float(slopes[2]):g}·(z − {(n - 1) / 2:g})",
                      "r2": out(r2), "sse": out(sse), "fitted": [float(x) for x in fit]},
           "spectral": {"energy_by_eigenvalue": [{"eigenvalue": lam, "energy": e, "share": e / tot if tot else 0} for lam, e in sorted(energy.items())],
                        "cutoff": lam_cut, "lowpass": low, "lowpass_sse": low_sse, "laplacian_energy": lap_energy},
           "checks": checks}
    if filled:
        res["fill"] = {"rule": filled["rule"]}
    if turned:
        res["turned"] = turned
    res["solution"] = {"linear_r2": float(r2), "smooth_share": (energy.get(0.0, 0) + sum(e for lam, e in energy.items() if 0 < lam <= lam_cut)) / tot if tot else 1.0,
                       "summary": f"{'linear trend explains' if sst else 'constant tensor:'} {float(r2) * 100:.2f}% of the variation; modes with λ ≤ {lam_cut:g} hold {((sum(e for lam, e in energy.items() if lam <= lam_cut + 1e-12)) / tot * 100 if tot else 100):.2f}% of the energy"}
    return res


def compute(req):
    """One entry point: {'kind': 'series' | 'matrix2' | 'tensor' | 'table', ...}."""
    k = req.get("kind")
    if k == "series":
        return series(req.get("values") or [], req.get("predict", 5))
    if k == "matrix2":
        return matrix2(req.get("matrix"), req.get("seed", [1, 0]), req.get("terms", 12))
    if k == "tensor":
        return tensor(req.get("n", 3), req.get("values"), req.get("fill"), req.get("turns", ""), req.get("cutoff"))
    if k == "table":
        import columns
        return columns.analyse(req.get("table") or "")
    raise ValueError("kind must be series, matrix2, tensor or table")
