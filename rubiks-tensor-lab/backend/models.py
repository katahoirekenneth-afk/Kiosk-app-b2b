"""Server-side ports of the page's models. Each formula matches index.html line for line, so the API, the page
and the spreadsheet give the same numbers (backend tests and api tests check the parity)."""
import math

OM = (1 + math.sqrt(5)) / 2   # Ω(√5) = φ
MHO = (math.sqrt(5) - 1) / 2  # ℧(√5) = 1/φ


def js_round(x):
    """JavaScript Math.round: halves round up."""
    return math.floor(x + 0.5)


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def PMT(r, n, pv):
    return pv / n if r == 0 else pv * r / (1 - (1 + r) ** -n)


def NPV(r, cfs):
    return sum(c / (1 + r) ** (t + 1) for t, c in enumerate(cfs))


def IRR(cap, cfs):
    f = lambda r: -cap + NPV(r, cfs)
    lo, hi = -0.99, 10.0
    if f(lo) < 0:
        return math.nan
    if f(hi) > 0:
        return math.inf
    for _ in range(100):
        m = (lo + hi) / 2
        if f(m) > 0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def payback(cap, cfs):
    c = 0.0
    for t, x in enumerate(cfs):
        if c + x >= cap:
            return t + (cap - c) / x
        c += x
    return math.inf


def household(D, stretched=True):
    """Local capture l and multiplier k = 1 / (1 − c·l). With stretched=True each category's capture is raised to
    its institution's target, as the page does before valuing the enterprise and manufacturing pillars."""
    m = D["macro"]
    S = m["hh"] * m["spend"] * 12
    cats = D["cats"]
    if stretched:
        cats = [dict(c, capture=max(c["capture"], min(100, D["inst"][c["pillar"]]))) if c["pillar"] in D["inst"] else c for c in cats]
    captured = sum(c["share"] / 100 * S * c["capture"] / 100 for c in cats)
    l = captured / S if S else 0.0
    k = 1 / max(1e-9, 1 - m["mpc"] * l)
    return {"S": S, "captured": captured, "l": l, "k": k}


def manufacturing(D, pillars, k=None):
    """The five manufacturing pillars (mfPanel in index.html). pillars: rows of manufacturing_pillars with codes."""
    if k is None:
        k = household(D)["k"]
    f, m0, b = D["mf"], D["macro"], D["biz"]
    hh, en, rev, sp = max(0, f["hh"]), max(0, f["ent"]), max(0, f["rev"]), max(0, m0["spend"])
    life = clamp(js_round(f["life"]), 1, 40)
    rr, gg = b["rate"] / 100, m0["pop"] / 100 + MHO * m0["real"] / 100 + m0["inf"] / 100
    H, B = hh * sp * 12, en * rev
    rows = []
    for i, (p, q) in enumerate(zip(pillars, D["mfP"])):
        now = clamp(q["now"] / 100, 0, 1)
        tg = clamp(q["tgt"] / 100, now, 1)
        va = clamp(q["va"] / 100, 0, 1)
        mg = clamp(q["margin"] / 100, 0, va)
        nec = clamp(q["nec"], 0, 1)
        Dh, De = H * q["hh"] / 100, B * q["ent"] / 100
        Dt = Dh + De
        leak, sub = Dt * (1 - now), Dt * (tg - now)
        w = nec * OM + (1 - nec) * MHO
        pl, cap = max(0, js_round(q["plants"])), max(0, q["cap"])
        cfs = [sub / pl * mg * (1 + gg) ** (t + 1) if pl > 0 else 0.0 for t in range(life)]
        pmt = PMT(rr, life, cap)
        R = sub * (1 + gg)
        x, y, z = R * mg - pl * pmt, R * (va - mg), R * va * (k - 1)
        nv = math.sqrt(x * x + y * y + z * z)
        th = math.degrees(math.acos(clamp((x + y + z) / (math.sqrt(3) * nv), -1, 1))) if nv > 0 else math.nan
        h = ((x + y) / 2) / z if z > 0 else math.nan
        rows.append({
            "id": p["id"], "short": p["short"], "vehicle": p["vehicle"], "isic": p["codes"],
            "demand_households": Dh, "demand_enterprises": De, "demand": Dt, "imports_leaving": leak, "substitution": sub,
            "local_value_added_now": Dt * now * va, "weight": w, "open_margin": leak * mg, "weighted_open_margin": leak * mg * w,
            "communal_opportunity_cost": leak * va * k, "local_income_recovered": sub * va * k, "plants": pl, "capital_per_plant": cap,
            "jobs": pl * max(0, q["jobs"]), "cash_flows": cfs, "sales_per_plant_y1": R / pl if pl > 0 else 0.0, "margin_per_plant_y1": cfs[0] if cfs else 0.0,
            "pmt": pmt, "npv": -cap + NPV(rr, cfs), "irr": IRR(cap, cfs) if cap > 0 and pl > 0 else math.nan,
            "payback_years": payback(cap, cfs) if cap > 0 else 0.0, "break_even_plants": R * mg / pmt if pmt > 0 else math.inf,
            "triad": {"R": R, "x": x, "y": y, "z": z, "theta_deg": th, "tilt_h": h, "psi_deg": math.degrees(math.atan(h)) if math.isfinite(h) else math.nan,
                      "margin_now": mg, "balance_margin": (va + pl * pmt / R) / 2 if R > 0 else math.nan},
        })
    tot = lambda key: sum(r[key] for r in rows)
    totals = {key: tot(key) for key in ("demand_households", "demand_enterprises", "demand", "imports_leaving", "substitution", "local_value_added_now",
                                        "weighted_open_margin", "communal_opportunity_cost", "local_income_recovered", "jobs")}
    totals["local_value_added_at_target"] = totals["local_value_added_now"] + sum(r["substitution"] * clamp(q["va"] / 100, 0, 1) for r, q in zip(rows, D["mfP"]))
    return {"k": k, "growth": gg, "rate": rr, "life_years": life, "pillars": rows, "totals": totals}


def finite(o):
    """JSON has no Infinity or NaN: replace them with None (and say so in the API docs)."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: finite(v) for k, v in o.items()}
    if isinstance(o, list):
        return [finite(v) for v in o]
    return o
