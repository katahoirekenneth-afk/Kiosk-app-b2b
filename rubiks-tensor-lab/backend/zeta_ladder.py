"""The zeta ladder: a series xi(n) driven by zeta(n) - 1 and a damped cosine, rebuilt exactly and verified.

Rule (steps 5..105; steps 1..4 are initial rows where xi is undefined):

    xi(4) = 0,  xi(n) = xi(n-1) + k (zeta(n) - 1) + sigma^2 omega(n) cos theta(n)

    theta(n) = pi (n - 5) / 100        pi/2 at step 55, pi at step 105
    cycle(n) = floor((n - 1) / 15) + 1  15 steps a cycle, 7 cycles = 105 steps
    omega(n) = (8 - cycle) / 7, held within a cycle, and omega(105) = 0
    block    = position in the cycle: 4 steps sin/cos, 6 steps sec/tan, 5 steps csc/cot

k is not searched for. xi(105) is linear in k: xi(105) = k S + D with
S = sum of (zeta(n) - 1) and D = sum of sigma^2 omega cos theta, so the target csch(xi(105)) = c gives
k = (asinh(1/c) - D) / S in closed form.

Every number is a Decimal at 110 significant digits; zeta(n) comes from 1 - eta(n) by Borwein's algorithm
(error below 3 / (3 + sqrt 8)^N), with no outside library. The output keeps 20 significant digits.

Checks: the closed-form k hits the target; sum over n >= 2 of (zeta(n) - 1) = 1 (an exact identity);
zeta(2) = pi^2/6, zeta(4) = pi^4/90, zeta(3) = Apery's constant from the Markov series; eta = (1 - 2^(1-n)) zeta;
the bijunct map g(x) = -ln tanh(x/2) is its own inverse; tanh(x/2) = coth x - csch x; the Laplacian column is
L xi for L = D - A on the chain; the circular poles are exactly the steps where cos or sin vanishes in a
sec/tan or csc/cot block; step n maps to the cube state (R U)^n, whose order is 105 / gcd(n, 105).
"""
import math
from decimal import Decimal, localcontext

import cube_engine as ce

PREC = 110
START, END, CYCLE, BLOCKS = 5, 105, 15, (("sin/cos", 4), ("sec/tan", 6), ("csc/cot", 5))
SIGMA2 = "0.0025"
CSCH_TARGET = "0.52790"
CUBE_GENERATOR = "R U"


# ------------------------------------------------------------------ Decimal functions (call inside the context)
def _pi():
    return ce._pi()


def _cos_sin(x):
    """cos x and sin x by Taylor series after reducing x to [-pi/4, pi/4] with quarter turns."""
    pi = _pi()
    q = int((x / (pi / 2)).to_integral_value())
    r = x - q * pi / 2
    eps = Decimal(10) ** -(PREC + 5)
    c, s, t, i = Decimal(0), Decimal(0), Decimal(1), 0
    while True:
        if i % 2 == 0:
            c += t if i % 4 == 0 else -t
        else:
            s += t if i % 4 == 1 else -t
        i += 1
        t = t * r / i
        if abs(t) < eps:
            break
    return [(c, s), (-s, c), (-c, -s), (s, -c)][q % 4]


def _exp(x):
    return x.exp()


def _sinh(x):
    e = x.exp()
    return (e - 1 / e) / 2


def _cosh(x):
    e = x.exp()
    return (e + 1 / e) / 2


def _tanh(x):
    e2 = (2 * x).exp()
    return (e2 - 1) / (e2 + 1)


def _asinh(x):
    return (x + (x * x + 1).sqrt()).ln()


def _log2(x):
    return x.ln() / Decimal(2).ln()


def _borwein_d(N):
    """Borwein's integer weights d_0..d_N for the alternating series (Algorithm 2, 'An efficient algorithm for the
    Riemann zeta function', 1991)."""
    d, s = [], 0
    for i in range(N + 1):
        s += N * math.factorial(N + i - 1) * 4 ** i // (math.factorial(N - i) * math.factorial(2 * i))
        d.append(s)
    return d


_D = None


def one_minus_eta(n):
    """1 - eta(n) = 2^-n - 3^-n + 4^-n - ..., summed directly so no digits cancel. Borwein with N = 160 terms:
    absolute error below 3 / 5.83^160 ~ 1e-122."""
    global _D
    if _D is None:
        _D = _borwein_d(160)
    N, d = 160, _D
    # eta(n) = -1/d_N sum_{j<N} (-1)^j (d_j - d_N) / (j + 1)^n, whose j = 0 term is 1 - d_0/d_N, so
    # 1 - eta(n) = (d_0 + sum_{1<=j<N} (-1)^j (d_j - d_N) / (j + 1)^n) / d_N
    s = Decimal(d[0])
    for j in range(1, N):
        s += Decimal((-1) ** j * (d[j] - d[N])) / Decimal(j + 1) ** n
    return s / d[N]


def zeta_m1(n):
    """zeta(n) - 1 = (2^(1-n) - (1 - eta(n))) / (1 - 2^(1-n)) for n >= 2 (both terms ~2^-n, no cancellation)."""
    h = Decimal(2) ** (1 - n)
    return (h - one_minus_eta(n)) / (1 - h)


# ------------------------------------------------------------------ the ladder
def cycle(n):
    return (n - 1) // CYCLE + 1


def block(n):
    p = (n - 1) % CYCLE
    for name, w in BLOCKS:
        if p < w:
            return name
        p -= w


def omega(n):
    return Decimal(0) if n == END else Decimal(8 - cycle(n)) / 7


def S(x, digits=20):
    """A Decimal as a string with `digits` significant figures."""
    if x is None:
        return None
    if x == 0:
        return "0"
    return format(+x.normalize(), f".{digits - 1}e") if abs(x) < Decimal("1e-3") or abs(x) >= Decimal("1e6") else \
        format(x, f".{max(0, digits - 1 - x.adjusted())}f")


def check(name, ok, detail=""):
    return {"check": name, "pass": bool(ok), "detail": detail}


def _circ(name, th):
    c, s = _cos_sin(th)
    tiny = Decimal(10) ** -(PREC - 10)
    if name == "sin/cos":
        return s, c, None
    if name == "sec/tan":
        if abs(c) < tiny:
            return None, None, "pole: cos theta = 0, sec and tan undefined"
        return 1 / c, s / c, None
    if abs(s) < tiny:
        return None, None, "pole: sin theta = 0, csc and cot undefined"
    return 1 / s, c / s, None


def _hyp(name, x):
    if name == "sin/cos":
        return _sinh(x), _cosh(x)
    if name == "sec/tan":
        return 1 / _cosh(x), _tanh(x)
    return 1 / _sinh(x), 1 / _tanh(x)


def _bijunct(x):
    return -(_tanh(x / 2).ln())


def ladder(sigma2=SIGMA2, csch_target=CSCH_TARGET, k=None, digits=20, cube=True):
    """Rebuild the table. k = None solves k from the csch target in closed form."""
    if not 1 <= int(digits) <= 40:
        raise ValueError("digits must be 1 to 40")
    with localcontext() as ctx:
        ctx.prec = PREC
        sig2 = Decimal(str(sigma2))
        if not 0 <= sig2 <= 1:
            raise ValueError("sigma2 must be between 0 and 1")
        sigma = sig2.sqrt()
        target = Decimal(str(csch_target))
        if not 0 < target <= 100:
            raise ValueError("csch target must be above 0 and at most 100")
        pi = _pi()
        steps = range(1, END + 1)
        th = {n: pi * (n - START) / (END - START) for n in range(START, END + 1)}
        zm1 = {n: zeta_m1(n) for n in steps if n >= 2}
        ome = {n: one_minus_eta(n) for n in range(2, END + 1)}
        ome[1] = 1 - Decimal(2).ln()                                   # eta(1) = ln 2
        cs = {n: _cos_sin(th[n]) for n in th}
        dev = {n: sig2 * omega(n) * cs[n][0] for n in th}
        Ssum = sum(zm1[n] for n in th)
        Dsum = sum(dev.values())
        xi_end = _asinh(1 / target)
        k_closed = (xi_end - Dsum) / Ssum
        kk = k_closed if k is None else Decimal(str(k))
        xi, x = {}, Decimal(0)
        inc = {}
        for n in th:
            inc[n] = kk * zm1[n] + dev[n]
            x += inc[n]
            xi[n] = x
        ns = list(th)
        if any(v <= 0 for v in xi.values()):
            raise ValueError("with this k, xi falls to 0 or below, where ln tanh xi is undefined: choose a larger k or a smaller target")
        lap = {}
        for i, n in enumerate(ns):
            left = xi[ns[i - 1]] if i > 0 else None
            right = xi[ns[i + 1]] if i + 1 < len(ns) else None
            lap[n] = sum(xi[n] - y for y in (left, right) if y is not None)

        rows, poles = [], []
        for n in steps:
            r = {"step": n, "cycle": cycle(n), "block": block(n), "omega": S(Decimal(8 - cycle(n)) / 7 if n < START else omega(n), digits)}
            eta = 1 - ome[n]
            r.update({"eta": S(eta, digits), "one_minus_eta": S(ome[n], digits), "log2_one_minus_eta": S(_log2(ome[n]), digits)})
            if n >= 2:
                r.update({"zeta_m1": S(zm1[n], digits), "log2_zeta_m1": S(_log2(zm1[n]), digits)})
            if n < START:
                r["flag"] = ("zeta(1) pole; eta(1) = ln 2; " if n == 1 else "") + "initial row: xi undefined"
                rows.append(r)
                continue
            X = xi[n]
            lt = _tanh(X).ln()
            f1c, f2c, pole = _circ(block(n), th[n])
            f1h, f2h = _hyp(block(n), X)
            if pole:
                poles.append(n)
            r.update({"theta": S(th[n], digits), "st_real": S(th[n], digits), "st_imag": S(sigma * omega(n), digits),
                      "dev": S(dev[n], digits), "inc": S(inc[n], digits), "xi": S(X, digits),
                      "log_tanh": S(lt, digits), "log_coth": S(-lt, digits), "csch": S(1 / _sinh(X), digits),
                      "log_tanh_half": S(-_bijunct(X), digits), "bijunct_partner": S(_bijunct(X), digits),
                      "exp_xi": S(_exp(X), digits), "log_xi": S(X.ln(), digits), "laplacian_DminusA": S(lap[n], digits),
                      "f1_circ": S(f1c, digits), "f2_circ": S(f2c, digits), "f1_hyp": S(f1h, digits), "f2_hyp": S(f2h, digits)})
            if pole:
                r["flag"] = pole
            rows.append(r)

        # ---------------------------------------------------------- checks
        checks = []
        tol = Decimal(10) ** -(PREC - 20)
        got = 1 / _sinh(xi[END])
        checks.append(check(f"closed-form k = (asinh(1/c) - D) / S hits csch(xi({END})) = {target}",
                            k is not None or abs(got - target) < tol, f"csch(xi({END})) = {S(got, 25)}"))
        # sum_{n>=2} (zeta(n) - 1) = 1, with the exact tail sum_{n>END} k^-n = k^-END / (k - 1) summed over k >= 2
        tail = sum(Decimal(j) ** -END / (j - 1) for j in range(2, 400))
        total = sum(zm1[n] for n in range(2, END + 1)) + tail
        checks.append(check("sum over n >= 2 of (zeta(n) - 1) = 1 (exact identity; tail past step 105 added)",
                            abs(total - 1) < Decimal("1e-60"), f"1 - total = {S(1 - total, 3)}"))
        checks.append(check("zeta(2) = pi^2/6 and zeta(4) = pi^4/90",
                            abs(1 + zm1[2] - pi ** 2 / 6) < tol and abs(1 + zm1[4] - pi ** 4 / 90) < tol, ""))
        checks.append(check("zeta(3) = Apery's constant (Markov series, cube engine)", abs(1 + zm1[3] - ce.ZETA3) < Decimal("1e-55"), ""))
        worst = max(abs((1 - ome[n]) - (1 - Decimal(2) ** (1 - n)) * (1 + zm1[n])) / (1 + zm1[n]) for n in range(2, END + 1))
        checks.append(check("eta(n) = (1 - 2^(1-n)) zeta(n) on every row", worst < tol, f"worst relative gap {S(worst, 3)}"))
        d2 = [_log2(zm1[n]) + n for n in range(2, END + 1)]
        checks.append(check("log2(zeta(n) - 1) = -n + log2(1 + (2/3)^n + (2/4)^n + ...): the gap is positive and falls to 0",
                            all(v > 0 for v in d2) and all(a > b for a, b in zip(d2, d2[1:])), f"gap at step {END}: {S(d2[-1], 3)}"))
        invo = max(abs(_bijunct(_bijunct(xi[n])) - xi[n]) for n in th)
        checks.append(check("bijunct map g(x) = -ln tanh(x/2) is its own inverse: g(g(xi)) = xi", invo < tol, f"worst {S(invo, 3)}"))
        half = max(abs(_tanh(xi[n] / 2) - (1 / _tanh(xi[n]) - 1 / _sinh(xi[n]))) for n in th)
        checks.append(check("half-angle: tanh(xi/2) = coth xi - csch xi", half < tol, ""))
        checks.append(check("xi > 0 on the ladder, so the hyperbolic pairs are finite", all(v > 0 for v in xi.values()), ""))
        checks.append(check("Laplacian column sums to 0 (true of L x for every x: it confirms the column is L xi, not a property of xi)",
                            abs(sum(lap.values())) < tol, f"sum = {S(sum(lap.values()), 3)}"))
        csum = sum(c for c, _ in cs.values())
        checks.append(check("sum of cos theta over the ladder = 0 (theta and pi - theta cancel)", abs(csum) < tol, f"{S(csum, 3)}"))
        expect = [n for n in th if (block(n) == "sec/tan" and (n - START) * 2 == END - START) or (block(n) == "csc/cot" and n in (START, END))]
        checks.append(check("circular poles are exactly the steps where cos theta = 0 in a sec/tan block or sin theta = 0 in a csc/cot block",
                            poles == expect, f"poles at steps {poles}"))

        notes = [
            f"The cosine terms cancel (sum of cos theta = 0) but the omega-weighted ones do not: D = {S(Dsum, 12)}, "
            f"{S(100 * Dsum / xi[END], 3)}% of xi({END}). omega falls from 1 to 1/7, so the rising half (theta < pi/2) outweighs the falling half.",
            f"xi({END}) = k S + D: k S = {S(kk * Ssum, 12)} and D = {S(Dsum, 12)}.",
            f"S = sum of (zeta(n) - 1) for n = 5..105 = 4 - zeta(2) - zeta(3) - zeta(4) - (tail past 105), because the sum from n = 2 is exactly 1.",
            f"With omega(105) = 0 the last step adds only k (zeta(105) - 1) = {S(inc[END], 3)}: xi(105) and xi(104) agree to 30 digits.",
            "log_coth = -log_tanh and bijunct_partner = -log_tanh_half by definition: they repeat information and serve as checks.",
            "st_real = theta, and st_imag = sigma omega: the complex point st_real + i st_imag is not used by any column.",
        ]
        rough = sorted(((abs(lap[n]), n) for n in th if n > CYCLE and n < END), reverse=True)[:6]
        out = {
            "rule": "xi(4) = 0; xi(n) = xi(n-1) + k (zeta(n) - 1) + sigma^2 omega(n) cos theta(n), n = 5..105; theta(n) = pi (n - 5)/100; "
                    "omega = (8 - cycle)/7, omega(105) = 0",
            "params": {"sigma2": str(sig2), "csch_target": str(target), "digits": int(digits), "precision": PREC},
            "k": S(kk, 30), "k_closed_form": S(k_closed, 30), "S": S(Ssum, 25), "D": S(Dsum, 25),
            "xi_end": S(xi[END], 25), "xi_max": {"step": max(th, key=lambda n: xi[n]), "value": S(max(xi.values()), 20)},
            "largest_laplacian_after_cycle_1": [{"step": n, "value": S(lap[n], 6), "cycle_end": n % CYCLE == 0} for _, n in rough],
            "rows": rows, "checks": checks, "notes": notes,
            "spectrum": spectrum([float(xi[n]) for n in ns]),
        }
    if cube:
        out["cube"] = cube_map()
        out["checks"] += out["cube"].pop("checks")
    out["all_pass"] = all(c["pass"] for c in out["checks"])
    return out


# ------------------------------------------------------------------ spectrum on the chain (floats suffice)
def spectrum(x):
    """Coefficients of x on the orthonormal eigenvectors of the path Laplacian L = D - A (the DCT-II basis):
    v_k(j) = c_k cos(pi k (j + 1/2) / m), lambda_k = 2 - 2 cos(pi k / m). Energy per mode, Parseval, x'Lx."""
    m = len(x)
    coef, lam = [], []
    for k in range(m):
        ck = math.sqrt((1 if k == 0 else 2) / m)
        coef.append(sum(ck * math.cos(math.pi * k * (j + 0.5) / m) * x[j] for j in range(m)))
        lam.append(2 - 2 * math.cos(math.pi * k / m))
    energy = [c * c for c in coef]
    tot = sum(v * v for v in x)
    xLx = sum((x[j] - x[j + 1]) ** 2 for j in range(m - 1))
    hi = sum(e for e, l in zip(energy, lam) if l > 2)
    return {"nodes": m, "mean_energy_share": energy[0] / tot, "high_half_share": hi / tot,
            "top_modes": sorted(({"k": k, "lambda": lam[k], "energy": energy[k]} for k in range(m)), key=lambda d: -d["energy"])[:6],
            "xLx": xLx, "checks": [
                check("spectrum: Parseval, sum of coefficient^2 = sum of xi^2", abs(sum(energy) - tot) <= 1e-9 * tot, ""),
                check("spectrum: xi' L xi = sum of lambda x energy", abs(sum(l * e for l, e in zip(lam, energy)) - xLx) <= 1e-9 * max(1, xLx), f"{xLx:.6g}")]}


# ------------------------------------------------------------------ steps as cube states
_CUBE = None


def cube_map():
    """Step n -> the cube state (R U)^n. R U has order 105 = 7 x 15: one cycle of 15 steps is (R U)^15, of order 7."""
    global _CUBE
    if _CUBE is None:
        g = ce.apply(CUBE_GENERATOR)
        s, states = ce.CubeState(), []
        for n in range(1, END + 1):
            s = s * g
            states.append(s)
        solved = ce.CubeState()
        orders = []
        for n, st in enumerate(states, 1):
            # order of g^n by repeated multiplication (at most 105 steps)
            t, m = st, 1
            while t != solved:
                t, m = t * st, m + 1
            orders.append(m)
        ok_order = all(orders[n - 1] == END // math.gcd(n, END) for n in range(1, END + 1))
        _CUBE = {
            "generator": CUBE_GENERATOR, "order": orders[0],
            "states": [{"step": n, "index": str(states[n - 1].rank()), "order": orders[n - 1]} for n in range(1, END + 1)],
            "cycle_power": {"steps": CYCLE, "order": orders[CYCLE - 1]},
            "checks_": [
                check(f"(R U)^{END} = solved: the {END}-step ladder is one full period of R U", states[-1] == solved and orders[0] == END, ""),
                check("order of (R U)^n = 105 / gcd(n, 105) for every step", ok_order, ""),
                check(f"(R U)^{CYCLE} has order {END // CYCLE}: the {END // CYCLE} cycles of {CYCLE} steps", orders[CYCLE - 1] == END // CYCLE, ""),
                check("the 105 states are all different", len({s.rank() for s in states}) == END, ""),
            ]}
    out = {k: v for k, v in _CUBE.items() if k != "checks_"}
    out["checks"] = list(_CUBE["checks_"])
    return out


def compare(table_rows, built=None):
    """Compare a supplied table (list of dicts: column -> number or None) with the rebuilt ladder, column by column."""
    built = built or ladder(cube=False)
    by_step = {r["step"]: r for r in built["rows"]}
    report = {}
    for r in table_rows:
        n = r.get("step")
        if n is None:
            continue
        ref = by_step.get(int(n))
        if not ref:
            continue
        for col, v in r.items():
            if col == "step" or v is None or col not in ref or ref[col] is None:
                continue
            try:
                a, b = float(v), float(ref[col])
            except (TypeError, ValueError):
                continue
            rel = abs(a - b) / max(abs(b), 1e-300)
            cur = report.get(col)
            if cur is None or rel > cur["worst_rel"]:
                report[col] = {"worst_rel": rel, "at_step": int(n)}
    return report
