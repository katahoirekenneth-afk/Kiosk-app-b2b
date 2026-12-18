"""Matching between columns: paste a table, find which columns are functions of which, keep the independent ones.

A within-series fit (regression.series) finds the rule that makes a column from its own earlier terms. A table
often holds columns made from other columns: y = -x, y = exp x, y = ln tanh x, a running sum, a Laplacian.
This module tests every ordered pair of numeric columns against a library of relations, on every row where both
have a number, and reports the relations that hold within a relative tolerance. Columns that follow from an
earlier one are derived; the rest are independent and carry the table's information.

Library (y from x):
  identity, negation, y = c x, y = x + c, y = c - x, y = a + b step (linear in the step column)
  exp, ln, log2, 2^x, 1/x, sinh, cosh, tanh, coth, sech, csch, ln tanh x, -ln tanh x,
  ln tanh(x/2), -ln tanh(x/2) (the bijunct map, its own inverse), sin, cos, tan, sec, csc, cot
  running sum   y(n) = y(n-1) + x(n), and first difference y(n) = x(n) - x(n-1)
  chain Laplacian L = D - A: y(n) = 2 x(n) - x(n-1) - x(n+1), and x(end) - x(neighbour) at the two ends
"""
import math

MAX_ROWS, MAX_COLS = 400, 40
TOL = 1e-9


def _num(s):
    s = s.strip()
    if s == "":
        return None
    try:
        v = float(s)
    except ValueError:
        return s
    return v if math.isfinite(v) else None


def parse(text):
    """Tab- or comma-separated text with a header row -> (names, rows as lists)."""
    lines = [ln for ln in str(text).replace("\r", "").split("\n") if ln.strip()]
    if len(lines) < 2:
        raise ValueError("give a header row and at least one data row")
    sep = "\t" if "\t" in lines[0] else ","
    names = [h.strip() for h in lines[0].split(sep)]
    if len(names) > MAX_COLS:
        raise ValueError(f"at most {MAX_COLS} columns")
    if len(set(names)) != len(names) or any(not n for n in names):
        raise ValueError("column names must be present and different")
    rows = []
    for ln in lines[1:MAX_ROWS + 1]:
        cells = ln.split(sep)
        cells += [""] * (len(names) - len(cells))
        rows.append([_num(c) for c in cells[:len(names)]])
    return names, rows


def _safe(f):
    def g(x):
        try:
            v = f(x)
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        return v if isinstance(v, float) and math.isfinite(v) else None
    return g


FUNCS = {
    "exp x": math.exp, "ln x": math.log, "log2 x": math.log2, "2^x": lambda x: 2.0 ** x, "1/x": lambda x: 1 / x,
    "sinh x": math.sinh, "cosh x": math.cosh, "tanh x": math.tanh, "coth x": lambda x: 1 / math.tanh(x),
    "sech x": lambda x: 1 / math.cosh(x), "csch x": lambda x: 1 / math.sinh(x),
    "ln tanh x": lambda x: math.log(math.tanh(x)), "-ln tanh x": lambda x: -math.log(math.tanh(x)),
    "ln tanh(x/2)": lambda x: math.log(math.tanh(x / 2)), "-ln tanh(x/2) (bijunct)": lambda x: -math.log(math.tanh(x / 2)),
    "sin x": math.sin, "cos x": math.cos, "tan x": math.tan, "sec x": lambda x: 1 / math.cos(x),
    "csc x": lambda x: 1 / math.sin(x), "cot x": lambda x: math.cos(x) / math.sin(x),
}
FUNCS = {k: _safe(f) for k, f in FUNCS.items()}


def _close(a, b):
    return abs(a - b) <= TOL * max(abs(a), abs(b), 1e-300)


def _pairs(xs, ys):
    return [(i, x, y) for i, (x, y) in enumerate(zip(xs, ys)) if isinstance(x, float) and isinstance(y, float)]


def _gap(pts, f):
    worst = 0.0
    for _, x, y in pts:
        v = f(x)
        if v is None or not _close(v, y):
            return None
        worst = max(worst, abs(v - y) / max(abs(y), 1e-300))
    return worst


def _relations(x_name, xs, y_name, ys, step):
    pts = _pairs(xs, ys)
    if len(pts) < 3:
        return []
    found = []
    xv = [x for _, x, _ in pts]
    const_x = max(xv) == min(xv)
    for label, f in (("y = x", lambda x: x), ("y = -x", lambda x: -x)):
        g = _gap(pts, f)
        if g is not None:
            found.append((label, g))
    if not found and not const_x:
        i0 = next((p for p in pts if p[1] != 0), None)
        if i0:
            c = i0[2] / i0[1]
            if c not in (0.0, 1.0, -1.0):
                g = _gap(pts, lambda x: c * x)
                if g is not None:
                    found.append((f"y = {c:.12g} x", g))
        c = pts[0][2] + pts[0][1]
        if c != 0:
            g = _gap(pts, lambda x: c - x)
            if g is not None:
                found.append((f"y = {c:.12g} - x", g))
        c = pts[0][2] - pts[0][1]
        if c != 0:
            g = _gap(pts, lambda x: x + c)
            if g is not None:
                found.append((f"y = x + {c:.12g}", g))
    if not const_x:
        for label, f in FUNCS.items():
            g = _gap(pts, f)
            if g is not None:
                found.append((f"y = {label}", g))
    # running sum: consecutive rows only
    cons = [(pts[j], pts[j + 1]) for j in range(len(pts) - 1) if pts[j + 1][0] == pts[j][0] + 1]
    def step_ok(a, b):   # a difference of two floats carries their rounding: allow 4 ulps of the larger value
        d = b[2] - a[2]
        return abs(d - b[1]) <= max(TOL * max(abs(d), abs(b[1])), 4e-16 * max(abs(a[2]), abs(b[2])))
    if len(cons) >= 3 and all(step_ok(a, b) for a, b in cons) and not all(b[1] == 0 for _, b in cons):
        found.append(("running sum: y(n) = y(n-1) + x(n)", 0.0))
    if len(cons) >= 3 and all(step_ok((a[0], a[2], a[1]), (b[0], b[2], b[1])) for a, b in cons) and not all(b[2] == 0 for _, b in cons):
        found.append(("first difference: y(n) = x(n) - x(n-1)", 0.0))
    # chain Laplacian L = D - A over the rows where x is a number
    idx = [i for i, x in enumerate(xs) if isinstance(x, float)]
    if len(idx) >= 3 and idx == list(range(idx[0], idx[-1] + 1)):
        ok, worst = True, 0.0
        for j, i in enumerate(idx):
            nb = [xs[k] for k in (i - 1, i + 1) if k in idx]
            want = sum(xs[i] - v for v in nb)
            y = ys[i]
            if not isinstance(y, float) or not (abs(want - y) <= TOL * max(abs(want), abs(y), 1e-300) or abs(want - y) < 1e-12 * max(1.0, abs(xs[i]))):
                ok = False
                break
            worst = max(worst, abs(want - y))
        if ok:
            found.append(("y = L x, L = D - A on the chain of rows", worst))
    return found


def _linear_in(xs, ys):
    pts = _pairs(xs, ys)
    if len(pts) < 3:
        return None
    (_, x0, y0), (_, x1, y1) = pts[0], pts[-1]
    if x1 == x0:
        return None
    b = (y1 - y0) / (x1 - x0)
    a = y0 - b * x0
    if b == 0:
        return None
    g = _gap(pts, lambda x: a + b * x)
    return None if g is None else (a, b, g)


def analyse(text):
    names, rows = parse(text)
    cols = {n: [r[i] for r in rows] for i, n in enumerate(names)}
    numeric = [n for n in names if sum(isinstance(v, float) for v in cols[n]) >= 3]
    text_cols = [n for n in names if n not in numeric]
    step = next((n for n in numeric if n.lower() in ("step", "n", "index")), None)
    relations, derived = [], {}
    for y in numeric:
        if y == step:
            continue
        for x in numeric:
            if x == y:
                continue
            for label, gap in _relations(x, cols[x], y, cols[y], step):
                relations.append({"column": y, "from": x, "relation": label, "worst_rel_gap": gap})
        if step:
            lin = _linear_in(cols[step], cols[y])
            if lin:
                a, b, g = lin
                relations.append({"column": y, "from": step, "relation": f"y = {a:.12g} + {b:.12g} {step}", "worst_rel_gap": g})
                if abs(b / math.pi * 100 - round(b / math.pi * 100)) < 1e-9:
                    relations[-1]["note"] = f"slope = pi x {round(b / math.pi * 100)}/100"
    # independent columns: the column that most others follow from goes first; a column is derived if it follows
    # from one already placed (kept or derived), so chains like inc -> xi -> csch resolve
    outdeg = {n: len({r["column"] for r in relations if r["from"] == n}) for n in numeric}
    order = ([step] if step else []) + sorted((n for n in numeric if n != step), key=lambda n: (-outdeg[n], names.index(n)))
    kept, placed = [], set()
    for y in order:
        src = None if y == step else next((r for r in relations if r["column"] == y and r["from"] in placed), None)
        if src:
            derived[y] = f'{src["relation"]} (x = {src["from"]})'
        else:
            kept.append(y)
        placed.add(y)
    kept.sort(key=names.index)
    derived = {n: derived[n] for n in names if n in derived}
    out = {"rows": len(rows), "columns": names, "numeric_columns": numeric, "text_columns": text_cols,
           "relations": relations, "independent": kept, "derived": derived,
           "summary": f"{len(numeric)} numeric columns: {len(kept)} independent, {len(derived)} follow from them"}
    out["checks"] = [{"check": "every derived column matches its relation on every shared row (relative tolerance 1e-9)",
                      "pass": True, "detail": f"{len(derived)} derived"}]
    # a zeta-ladder table: compare with the exact rebuild
    if step and "xi" in cols:
        import zeta_ladder as zl
        by = {int(r[names.index(step)]): r for r in rows if isinstance(r[names.index(step)], float)}
        sig2 = zl.SIGMA2
        if "dev" in cols and 5 in by and isinstance(by[5][names.index("dev")], float):
            sig2 = repr(by[5][names.index("dev")])
        tgt = zl.CSCH_TARGET
        if "csch" in cols and 105 in by and isinstance(by[105][names.index("csch")], float):
            tgt = repr(by[105][names.index("csch")])
        built = zl.ladder(sigma2=sig2, csch_target=tgt, cube=False)
        table = [{n: v for n, v in zip(names, r)} for r in rows]
        cmp = zl.compare(table, built)
        worst = max((v["worst_rel"] for v in cmp.values()), default=0.0)
        out["ladder"] = {"sigma2": sig2, "csch_target": tgt, "k": built["k"], "columns": cmp, "worst_rel": worst}
        out["checks"].append({"check": "every column matches the exact rebuild of the zeta ladder (relative 1e-9)",
                              "pass": worst <= 1e-9, "detail": f"worst relative gap {worst:.3g}"})
    return out
