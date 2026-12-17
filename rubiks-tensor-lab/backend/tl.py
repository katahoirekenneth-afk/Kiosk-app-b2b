#!/usr/bin/env python3
"""Rubik's Tensor Lab data backend (phase 1): a data package in git, validated and built with the standard library.

  python3 backend/tl.py validate          check every table, code list, grouping and alignment rule
  python3 backend/tl.py build             validate, then write data/build/*.json and refresh the data embedded in index.html
  python3 backend/tl.py build --check     fail if the committed build or index.html is out of date (used by CI)
  python3 backend/tl.py release           append a data-release block to data/ledger/releases.jsonl when the data changed
  python3 backend/tl.py fetch-worldbank   refresh data/observations/worldbank.csv from the World Bank API

The data package is data/datapackage.json (Frictionless Data Package; tables follow Table Schema).
Nothing here needs a package from PyPI.
"""
import ast, csv, hashlib, json, math, os, re, sys, urllib.request
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BUILD = os.path.join(DATA, "build")
PAGE = os.path.join(ROOT, "index.html")
RELEASES = os.path.join(DATA, "ledger", "releases.jsonl")
CKK = os.path.join(ROOT, "ledger", "ckk-ledger.jsonl")

canon = lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
sha = lambda b: hashlib.sha256(b).hexdigest()


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


class Report:
    """Collects check results: errors fail the run, warnings and facts are reported."""

    def __init__(self):
        self.errors, self.warnings, self.facts = [], [], []

    def err(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"{where}: {msg}")

    def fact(self, where, msg):
        self.facts.append(f"{where}: {msg}")

    @property
    def ok(self):
        return not self.errors


# ---------------------------------------------------------------- Table Schema (the subset this package uses)
def cast(value, field):
    t = field.get("type", "string")
    if t == "string":
        return value
    if t == "integer":
        if not re.fullmatch(r"[+-]?\d+", value):
            raise ValueError(f"not an integer: {value!r}")
        return int(value)
    if t == "number":
        try:
            v = float(value)
        except ValueError:
            raise ValueError(f"not a number: {value!r}")
        if not math.isfinite(v):
            raise ValueError(f"not finite: {value!r}")
        return int(value) if re.fullmatch(r"[+-]?\d+", value) else v
    if t == "boolean":
        if value not in ("true", "false"):
            raise ValueError(f"not a boolean: {value!r}")
        return value == "true"
    raise ValueError(f"unsupported type {t}")


def load_table(res, rep):
    path = os.path.join(DATA, res["path"])
    schema = res["schema"]
    fields = schema["fields"]
    names = [f["name"] for f in fields]
    missing = schema.get("missingValues", [""])
    rows = []
    if not os.path.exists(path):
        rep.err(res["name"], f"file {res['path']} not found")
        return rows
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.reader(fh)
        header = next(rd, [])
        if header != names:
            rep.err(res["name"], f"header {header} does not match the schema fields {names}")
            return rows
        for n, raw in enumerate(rd, start=2):
            if len(raw) != len(names):
                rep.err(res["name"], f"row {n} has {len(raw)} cells, expected {len(names)}")
                continue
            row = {}
            for f, v in zip(fields, raw):
                c = f.get("constraints", {})
                where = f"{res['name']} row {n} {f['name']}"
                if v in missing:
                    if c.get("required"):
                        rep.err(where, "required value is missing")
                    row[f["name"]] = None
                    continue
                try:
                    x = cast(v, f)
                except ValueError as e:
                    rep.err(where, str(e))
                    row[f["name"]] = None
                    continue
                if "enum" in c and x not in c["enum"]:
                    rep.err(where, f"{x!r} is not one of {c['enum']}")
                if "pattern" in c and not re.fullmatch(c["pattern"], str(v)):
                    rep.err(where, f"{v!r} does not match {c['pattern']}")
                if "minimum" in c and x < c["minimum"]:
                    rep.err(where, f"{x} is below the minimum {c['minimum']}")
                if "maximum" in c and x > c["maximum"]:
                    rep.err(where, f"{x} is above the maximum {c['maximum']}")
                row[f["name"]] = x
            rows.append(row)
    for f in fields:
        if f.get("constraints", {}).get("unique"):
            seen = set()
            for r in rows:
                if r[f["name"]] in seen and r[f["name"]] is not None:
                    rep.err(res["name"], f"{f['name']} {r[f['name']]!r} is not unique")
                seen.add(r[f["name"]])
    pk = schema.get("primaryKey")
    if pk:
        pk = [pk] if isinstance(pk, str) else pk
        seen = set()
        for r in rows:
            k = tuple(r[p] for p in pk)
            if k in seen:
                rep.err(res["name"], f"primary key {k} is repeated")
            seen.add(k)
    return rows


def check_foreign_keys(pkg, tables, rep):
    for res in pkg["resources"]:
        for fk in res["schema"].get("foreignKeys", []):
            ref = fk["reference"]
            target = ref["resource"] or res["name"]
            fs = [fk["fields"]] if isinstance(fk["fields"], str) else fk["fields"]
            rf = [ref["fields"]] if isinstance(ref["fields"], str) else ref["fields"]
            keys = {tuple(r[f] for f in rf) for r in tables[target]}
            for r in tables[res["name"]]:
                k = tuple(r[f] for f in fs)
                if all(v is None for v in k):
                    continue
                if k not in keys:
                    rep.err(res["name"], f"{'/'.join(fs)} {k if len(k) > 1 else k[0]!r} is not in {target}")


# ---------------------------------------------------------------- hierarchical code lists and set algebra
class Codelist:
    """A classification as a tree. A code's leaf set is the set of finest codes under it in this list."""

    def __init__(self, name, rows, spec, rep):
        self.name, self.spec = name, spec
        c, p, lv = spec["code"], spec["parent"], spec.get("level")
        self.order = [r[c] for r in rows]
        self.parent = {r[c]: r[p] for r in rows}
        self.level = {r[c]: r[lv] for r in rows} if lv else {}
        self.row = {r[c]: r for r in rows}
        self.children = {k: [] for k in self.order}
        for k in self.order:
            if self.parent[k]:
                self.children[self.parent[k]].append(k)
        levels = spec.get("levels", [])
        prefix_from = spec.get("prefix_from_level")
        for k in self.order:
            par = self.parent[k]
            if not par:
                if levels and self.level.get(k) != levels[0]:
                    rep.err(name, f"root code {k} has level {self.level.get(k)}, expected {levels[0]}")
                continue
            if levels:
                a, b = levels.index(self.level[par]), levels.index(self.level[k])
                if b != a + 1:
                    rep.err(name, f"{k} ({self.level[k]}) cannot sit directly under {par} ({self.level[par]})")
                if prefix_from and a >= levels.index(prefix_from) and not k.startswith(par):
                    rep.err(name, f"code {k} does not start with its parent's code {par}")
            seen, q = set(), par
            while q:
                if q in seen or q == k:
                    rep.err(name, f"cycle through {k}")
                    break
                seen.add(q)
                q = self.parent.get(q)

    def leaves(self, code):
        if not self.children.get(code):
            return [code]
        out = []
        for ch in self.children[code]:
            out += self.leaves(ch)
        return out

    def universe(self, roots):
        roots = [k for k in self.order if not self.parent[k]] if roots == ["*"] else roots
        out = []
        for r in roots:
            out += self.leaves(r)
        return out

    def ancestors(self, code):
        out, q = [], self.parent.get(code)
        while q:
            out.append(q)
            q = self.parent.get(q)
        return out


def check_grouping(g, tables, codelists, rep):
    """Set algebra on one family of groups: membership, redundancy, disjointness, coverage."""
    cl = codelists[g["codelist"]]
    gid = [r["id"] for r in tables[g["groups"]]]
    members = {k: [] for k in gid}
    for r in tables[g["membership"]]:
        members[r[g["group_field"]]].append(r[g["code_field"]])
    where = f"grouping {g['name']}"
    sets = {}
    for k in gid:
        if not members[k]:
            rep.err(where, f"group {k} has no codes")
        for a in members[k]:
            for b in members[k]:
                if a != b and b in cl.ancestors(a):
                    rep.err(where, f"group {k} lists {a} and its ancestor {b}: a code would be counted twice")
        sets[k] = []
        for c in members[k]:
            sets[k] += cl.leaves(c)
    over = []
    for i, a in enumerate(gid):
        for b in gid[i + 1:]:
            x = sorted(set(sets[a]) & set(sets[b]))
            if x:
                over.append((a, b, x))
                rep.err(where, f"{a} ∩ {b} = {{{', '.join(x)}}}: the groups overlap")
    union = set().union(*map(set, sets.values())) if sets else set()
    total = sum(len(set(s)) for s in sets.values())
    result = {"name": g["name"], "rule": g["rule"], "groups": gid, "leaf_sets": {k: sets[k] for k in gid},
              "sum_of_sizes": total, "union_size": len(union), "pairwise_disjoint": not over}
    if g.get("universe"):
        U = cl.universe(g["universe"])
        result["universe"] = U
        outside = sorted(union - set(U))
        uncovered = [c for c in U if c not in union]
        result["uncovered"] = uncovered
        if outside:
            rep.err(where, f"codes outside the universe {g['universe']}: {', '.join(outside)}")
        if g["rule"] == "partition":
            if uncovered:
                rep.err(where, f"not a partition: leaves not in any group: {', '.join(uncovered)}")
            result["partition"] = not uncovered and not over and not outside and total == len(U)
            if result["partition"]:
                rep.fact(where, f"partition of {'+'.join(g['universe'])}: ∪ = U, pairwise disjoint, Σ|Pᵢ| = {total} = |U|")
        elif uncovered:
            rep.fact(where, f"disjoint; not modelled: {', '.join(uncovered)}")
    elif not over:
        rep.fact(where, f"pairwise disjoint over {len(union)} leaf codes")
    return result


# ---------------------------------------------------------------- periods, expressions, alignment
PERIOD = re.compile(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?")


def period_bounds(p):
    """ISO 8601 year, month, date or interval start/end -> (first day, last day) as comparable tuples."""
    parts = p.split("/")
    if len(parts) > 2:
        raise ValueError(p)
    ms = [PERIOD.fullmatch(x) for x in parts]
    if not all(ms):
        raise ValueError(p)
    for m in ms:
        if m[2] and not 1 <= int(m[2]) <= 12 or m[3] and not 1 <= int(m[3]) <= 31:
            raise ValueError(p)
    lo = lambda m: (int(m[1]), int(m[2] or 1), int(m[3] or 1))
    hi = lambda m: (int(m[1]), int(m[2] or 12), int(m[3] or 31))
    a, b = lo(ms[0]), hi(ms[-1])
    if a > b:
        raise ValueError(f"{p} ends before it starts")
    return a, b


def safe_eval(expr, names):
    """Arithmetic on observation ids: + - * /, unary minus, numbers and round(x[, n])."""

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return Fraction(str(n.value))
        if isinstance(n, ast.Name):
            if n.id not in names:
                raise ValueError(f"unknown observation {n.id}")
            return Fraction(str(names[n.id]))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        if isinstance(n, ast.BinOp) and type(n.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = ev(n.left), ev(n.right)
            return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b, ast.Div: a / b}[type(n.op)]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "round" and 1 <= len(n.args) <= 2:
            x, d = ev(n.args[0]), int(ev(n.args[1])) if len(n.args) == 2 else 0
            q = Fraction(10) ** -d
            return (x / q + Fraction(1, 2)).__floor__() * q  # half up, exact
        raise ValueError(f"not allowed in an expression: {ast.dump(n)[:60]}")

    return ev(ast.parse(expr, mode="eval"))


def close(a, b, rel=1e-12):
    return abs(a - b) <= rel * max(1.0, abs(a), abs(b))


def check_alignment(pkg, tables, rep):
    units = {r["id"]: r for r in tables["units"]}
    measures = {r["id"]: r for r in tables["measures"]}
    obs = {r["id"]: r for r in tables["official"]}
    for r in tables["official"]:
        w = f"official {r['id']}"
        if r["measure"] in measures and r["unit"] != measures[r["measure"]]["unit"]:
            rep.err(w, f"unit {r['unit']} differs from its measure's unit {measures[r['measure']]['unit']}")
        try:
            period_bounds(r["period"])
        except ValueError as e:
            rep.err(w, f"period {r['period']!r} is not ISO 8601 ({e})")
        if r["unit"] == "PCT" and not (-100 <= r["value"] <= 100):
            rep.warn(w, f"percentage {r['value']} is outside ±100")
    seen = {}
    for r in tables["official"]:
        k = (r["measure"], r["ref_area"], r["period"])
        if k in seen:
            rep.err(f"official {r['id']}", f"duplicates {seen[k]} for the same measure, area and period")
        seen[k] = r["id"]
    tl = pkg["tensorlab"]
    d = tables["model_defaults"]
    vals = {r["id"]: r["value"] for r in tables["official"]}
    for r in d:
        w = f"model_defaults {r['model']}.{r['entity']}.{r['variable']}"
        if r["basis"] == "assumption" and r["source_ref"]:
            rep.err(w, "an assumption must not name a source_ref")
        elif r["basis"] == "official":
            o = obs.get(r["source_ref"])
            if not o:
                rep.err(w, f"official source {r['source_ref']!r} is not an observation")
            else:
                if o["unit"] != r["unit"]:
                    rep.err(w, f"unit {r['unit']} differs from {o['id']}'s unit {o['unit']}")
                if not close(float(o["value"]), float(r["value"])):
                    rep.err(w, f"value {r['value']} differs from {o['id']} = {o['value']}")
        elif r["basis"] == "derived":
            try:
                v = safe_eval(r["source_ref"], vals)
                if not close(float(v), float(r["value"])):
                    rep.err(w, f"value {r['value']} differs from {r['source_ref']} = {float(v)}")
            except (ValueError, ZeroDivisionError, SyntaxError) as e:
                rep.err(w, f"expression {r['source_ref']!r}: {e}")
    nb = {k: sum(1 for r in d if r["basis"] == k) for k in ("official", "derived", "assumption")}
    rep.fact("model_defaults", f"{nb['official']} inputs equal their official figure, {nb['derived']} equal their derivation, {nb['assumption']} are assumptions")
    # every model is a complete, dense tensor: each entity has exactly the declared variables
    for m, spec in tl["models"].items():
        rows = [r for r in d if r["model"] == m]
        ents = ["-"] if spec.get("entities") is None else [r["id"] for r in tables[spec["entities"]]]
        varz = spec["variables"]
        got = {(r["entity"], r["variable"]) for r in rows}
        for e in ents:
            for v in varz:
                if (e, v) not in got:
                    rep.err(f"model {m}", f"missing {e}.{v}")
        for e, v in got:
            if e not in ents or v not in varz:
                rep.err(f"model {m}", f"unexpected {e}.{v}")
        units_of = {}
        for r in rows:
            units_of.setdefault(r["variable"], set()).add(r["unit"])
        for v, us in units_of.items():
            if len(us) > 1:
                rep.err(f"model {m}", f"variable {v} mixes units {sorted(us)}")
    for s in tl.get("sums", []):
        rows = [r for r in d if r["model"] == s["model"] and (s.get("variable") in (None, r["variable"]))]
        tot = sum(Fraction(str(r["value"])) for r in rows)
        w = f"sum {s['model']}{'.' + s['variable'] if s.get('variable') else ''}"
        if "equals" in s and tot != s["equals"]:
            rep.err(w, f"adds up to {float(tot)}, expected {s['equals']}")
        if "max" in s and tot > s["max"]:
            rep.err(w, f"adds up to {float(tot)}, above {s['max']}")
        rep.fact(w, f"Σ = {float(tot):g}")


def check_worldbank(tables, rep):
    """Cross-source alignment: a World Bank value for the same measure, area and period must agree."""
    wb = tables.get("worldbank", [])
    mp = {r["indicator"]: r for r in tables.get("worldbank_map", [])}
    off = {(r["measure"], r["ref_area"], r["period"]): r for r in tables["official"]}
    for r in wb:
        m = mp.get(r["indicator"])
        if not m:
            rep.err("worldbank", f"indicator {r['indicator']} has no row in worldbank_map")
            continue
        o = off.get((m["measure"], r["ref_area"], r["period"]))
        if not o:
            continue
        gap = abs(r["value"] - o["value"]) / max(abs(o["value"]), 1e-12) * 100
        msg = f"{r['indicator']} {r['period']} = {r['value']:g} vs {o['id']} = {o['value']:g} ({gap:.2f}% apart)"
        if gap > m["tolerance_pct"]:
            rep.warn("worldbank", msg + f", above the {m['tolerance_pct']}% tolerance")
        else:
            rep.fact("worldbank", msg)


# ---------------------------------------------------------------- package
def load(rep=None):
    rep = rep or Report()
    pkg = json.loads(read_text(os.path.join(DATA, "datapackage.json")))
    tables = {res["name"]: load_table(res, rep) for res in pkg["resources"]}
    if not rep.ok:
        return pkg, tables, {}, rep, []
    check_foreign_keys(pkg, tables, rep)
    codelists = {n: Codelist(n, tables[n], spec, rep) for n, spec in pkg["tensorlab"]["codelists"].items()}
    groupings = [check_grouping(g, tables, codelists, rep) for g in pkg["tensorlab"]["groupings"]]
    check_alignment(pkg, tables, rep)
    check_worldbank(tables, rep)
    check_releases(rep)
    return pkg, tables, codelists, rep, groupings


def source_files(pkg):
    files = ["data/datapackage.json"] + ["data/" + r["path"] for r in pkg["resources"]]
    return sorted(files)


def manifest(pkg):
    files = {f: sha(read_bytes(os.path.join(ROOT, f))) for f in source_files(pkg)}
    return {"files": files, "sha256": sha(canon(files).encode())}


# ---------------------------------------------------------------- JSON-stat 2.0 tensors
def jsonstat(label, dims, value, source, role=None, note=None):
    ds = {"version": "2.0", "class": "dataset", "label": label, "source": source,
          "id": [d["id"] for d in dims], "size": [len(d["codes"]) for d in dims], "dimension": {}, "value": value}
    for d in dims:
        cat = {"index": d["codes"], "label": d["labels"]}
        if d.get("unit"):
            cat["unit"] = d["unit"]
        ds["dimension"][d["id"]] = {"label": d["label"], "category": cat}
    if role:
        ds["role"] = role
    if note:
        ds["note"] = note
    return ds


def tensors(pkg, tables, codelists, groupings):
    T = {}
    units = {r["id"]: r for r in tables["units"]}
    meas = tables["measures"]
    areas = tables["ref_areas"]
    periods = sorted({r["period"] for r in tables["official"]}, key=lambda p: period_bounds(p))
    dims = [{"id": "measure", "label": "Measure", "codes": [m["id"] for m in meas], "labels": {m["id"]: m["label"] for m in meas},
             "unit": {m["id"]: {"label": units[m["unit"]]["label"], "symbol": units[m["unit"]]["code"]} for m in meas}},
            {"id": "ref_area", "label": "Reference area (ISO 3166)", "codes": [a["id"] for a in areas], "labels": {a["id"]: a["title"] for a in areas}},
            {"id": "period", "label": "Period (ISO 8601)", "codes": periods, "labels": {p: p for p in periods}}]
    idx = [{c: i for i, c in enumerate(d["codes"])} for d in dims]
    size = [len(d["codes"]) for d in dims]
    val = {}
    for r in tables["official"]:
        k = (idx[0][r["measure"]] * size[1] + idx[1][r["ref_area"]]) * size[2] + idx[2][r["period"]]
        val[str(k)] = r["value"]
    T["official"] = jsonstat("Official figures", dims, val, "data/observations/official.csv",
                             {"metric": ["measure"], "geo": ["ref_area"], "time": ["period"]})
    for g, spec in zip(groupings, pkg["tensorlab"]["groupings"]):
        cl = codelists[spec["codelist"]]
        groups = tables[spec["groups"]]
        leaves = g.get("universe") or [c for c in cl.order if c in set().union(*map(set, g["leaf_sets"].values()))]
        lab = lambda c: cl.row[c].get("short") or cl.row[c]["title"]
        dense = [1 if c in set(g["leaf_sets"][grp["id"]]) else 0 for grp in groups for c in leaves]
        T[f"{g['name']}_incidence"] = jsonstat(
            f"{g['name']}: incidence of groups on {spec['codelist']} leaf codes", [
                {"id": "group", "label": "Group", "codes": [x["id"] for x in groups], "labels": {x["id"]: x.get("short") or x["name"] for x in groups}},
                {"id": spec["codelist"], "label": spec["codelist"], "codes": leaves, "labels": {c: lab(c) for c in leaves}}],
            dense, f"data/{spec['membership']}.csv",
            note=[f"rule: {g['rule']}; a column sum of 1 everywhere means a partition of the columns"])
    for m, spec in pkg["tensorlab"]["models"].items():
        if spec.get("entities") is None:
            continue
        ents = tables[spec["entities"]]
        rows = {(r["entity"], r["variable"]): r for r in tables["model_defaults"] if r["model"] == m}
        varz = spec["variables"]
        T[f"defaults_{m}"] = jsonstat(
            f"Model defaults: {m}", [
                {"id": "entity", "label": spec["entities"], "codes": [e["id"] for e in ents], "labels": {e["id"]: e.get("short") or e["name"] for e in ents}},
                {"id": "variable", "label": "Variable", "codes": varz, "labels": {v: v for v in varz},
                 "unit": {v: {"label": units[rows[(ents[0]['id'], v)]["unit"]]["label"], "symbol": units[rows[(ents[0]['id'], v)]["unit"]]["code"]} for v in varz}}],
            [rows[(e["id"], v)]["value"] for e in ents for v in varz], "data/inputs/model_defaults.csv", {"metric": ["variable"]})
    return T


def page_data(pkg, tables, codelists):
    """The exact objects the page's script used to hard-code, now generated from the data."""
    t = tables
    loc = {r["key"]: r["value"] for r in t["location"]}
    d = t["model_defaults"]
    get = lambda m, e="-": {r["variable"]: r["value"] for r in d if r["model"] == m and r["entity"] == e}
    hc, bp, mp = t["household_categories"], t["b2b_pillars"], t["manufacturing_pillars"]
    defaults = {"country": loc["country"], "area": loc["area"], "cur": loc["currency"]}
    for m in ["macro", "split", "entry"]:
        defaults[m] = get(m)
    defaults["cats"] = [{"name": c["name"], "type": c["type"], "pillar": c["institution_id"], **get("cats", c["id"])} for c in hc]
    defaults["inst"] = {r["entity"]: r["value"] for r in d if r["model"] == "inst"}
    defaults["instRates"] = get("instRates")
    defaults["biz"] = get("biz")
    defaults["bizInst"] = [get("bizInst", b["id"]) for b in bp]
    defaults["mf"] = get("mf")
    defaults["mfP"] = [get("mfP", p["id"]) for p in mp]
    defaults["goalT"] = get("goalT")
    defaults["cube"] = get("cube")
    disp = {"COUNT": "n", "PCT": "%", "PERSONS_PER_HH": "x", "UGX": "u", "USD": "usd"}
    off = sorted(t["official"], key=lambda r: r["order"])
    isic = codelists["isic_rev4"]
    mem = {}
    for r in t["manufacturing_isic"]:
        mem.setdefault(r["pillar_id"], []).append(r["isic_code"])
    leaves_c = isic.universe(["C"])
    labels = {}
    for codes in mem.values():
        for c in codes:
            labels[c] = isic.row[c]["short"]
    for c in leaves_c:
        labels.setdefault(c, isic.row[c]["short"])
    return {
        "defaults": defaults,
        "official": [{"id": r["id"], "label": r["label"], "value": r["value"], "unit": disp[r["unit"]], "period": r["period_label"],
                      "source": r["source"], "url": r["url"], "role": r["role"]} for r in off],
        "inst": [[r["id"], r["name"], r["what"]] for r in t["institutions"]],
        "biz": [[r["name"], r["need"], r["short"]] for r in bp],
        "isic": labels,
        "isicC": leaves_c,
        "mfp": [[p["name"], p["short"], p["vehicle"], mem[p["id"]], p["hs_chapters"]] for p in mp],
    }


def build(check=False):
    pkg, tables, codelists, rep, groupings = load()
    print_report(rep)
    if not rep.ok:
        return 1
    man = manifest(pkg)
    out = {"name": pkg["name"], "version": pkg["version"], "manifest_sha256": man["sha256"],
           "page": page_data(pkg, tables, codelists),
           "checks": {"groupings": [{k: g[k] for k in g if k not in ("leaf_sets", "universe")} for g in groupings],
                      "facts": rep.facts, "warnings": rep.warnings}}
    full = dict(out, tensors=tensors(pkg, tables, codelists, groupings), manifest=man)
    targets = {os.path.join(BUILD, "tensorlab-data.json"): json.dumps(full, ensure_ascii=False, indent=1) + "\n"}
    page = read_text(PAGE)
    m = re.search(r'(<script type="application/json" id="tlData">)(.*?)(</script>)', page, re.S)
    if not m:
        print("index.html has no <script type=\"application/json\" id=\"tlData\"> element")
        return 1
    embedded = json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    targets[PAGE] = page[:m.start(2)] + embedded + page[m.end(2):]
    stale = []
    for path, text in targets.items():
        old = read_text(path) if os.path.exists(path) else None
        if old != text:
            stale.append(os.path.relpath(path, ROOT))
            if not check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                write_text(path, text)
    if check and stale:
        print("Out of date, run python3 backend/tl.py build:", ", ".join(stale))
        return 1
    print(("Up to date" if not stale else "Wrote " + ", ".join(stale)) + f"; data manifest {man['sha256']}")
    return 0


# ---------------------------------------------------------------- release ledger
def read_chain(path):
    return [json.loads(l) for l in read_text(path).splitlines() if l.strip()] if os.path.exists(path) else []


def block_hash(b):
    return sha(canon({k: v for k, v in b.items() if k != "hash"}).encode())


def check_releases(rep):
    chain = read_chain(RELEASES)
    if not chain:
        return
    ckk = read_chain(CKK)
    for i, b in enumerate(chain):
        w = f"release {i}"
        if b.get("index") != i:
            rep.err(w, "index out of order")
        want_prev = chain[i - 1]["hash"] if i else None
        if i == 0 and b.get("prev") not in {x["hash"] for x in ckk}:
            rep.err(w, "genesis prev is not a block of ledger/ckk-ledger.jsonl")
        if i and b.get("prev") != want_prev:
            rep.err(w, "prev does not match the previous block's hash")
        if block_hash(b) != b.get("hash"):
            rep.err(w, "hash does not match the block's content")
        files = b.get("files", {})
        if sha(canon(files).encode()) != b.get("manifest_sha256"):
            rep.err(w, "manifest_sha256 does not match its files")


def release(as_of, note):
    pkg, tables, codelists, rep, groupings = load()
    print_report(rep)
    if not rep.ok:
        return 1
    man = manifest(pkg)
    chain = read_chain(RELEASES)
    if chain and chain[-1]["manifest_sha256"] == man["sha256"]:
        print(f"No change since release {chain[-1]['index']} ({man['sha256']})")
        return 0
    prev = chain[-1]["hash"] if chain else read_chain(CKK)[-1]["hash"]
    b = {"index": len(chain), "type": "data-release", "as_of": as_of, "note": note, "files": man["files"],
         "manifest_sha256": man["sha256"], "checks": {"errors": 0, "warnings": len(rep.warnings), "facts": len(rep.facts)}, "prev": prev}
    b["hash"] = block_hash(b)
    os.makedirs(os.path.dirname(RELEASES), exist_ok=True)
    with open(RELEASES, "a", encoding="utf-8") as fh:
        fh.write(canon(b) + "\n")
    print(f"Release {b['index']}: {b['hash']} (manifest {man['sha256']})")
    return 0


# ---------------------------------------------------------------- World Bank fetcher
def fetch_worldbank():
    pkg = json.loads(read_text(os.path.join(DATA, "datapackage.json")))
    res = {r["name"]: r for r in pkg["resources"]}
    rep = Report()
    mp = load_table(res["worldbank_map"], rep)
    rows = []
    for m in mp:
        url = f"https://api.worldbank.org/v2/country/{m['wb_country']}/indicator/{m['indicator']}?format=json&per_page=60"
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=60) as fh:
                    data = json.load(fh)
                break
            except Exception as e:  # network or API hiccup: retry with backoff
                if attempt == 3:
                    print(f"{m['indicator']}: failed ({e})")
                    data = None
                import time
                time.sleep(2 ** attempt)
        if not data or len(data) < 2 or not data[1]:
            continue
        for x in data[1]:
            if x["value"] is not None:
                rows.append([m["indicator"], m["ref_area"], x["date"], repr(float(x["value"])), data[0].get("lastupdated", "")])
    if not rows:
        print("No rows fetched; worldbank.csv left as it was")
        return 1
    rows.sort(key=lambda r: (r[0], r[2]))
    with open(os.path.join(DATA, res["worldbank"]["path"]), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([f["name"] for f in res["worldbank"]["schema"]["fields"]])
        w.writerows(rows)
    print(f"Wrote {len(rows)} World Bank observations")
    return 0


# ---------------------------------------------------------------- CLI
def print_report(rep):
    for f in rep.facts:
        print("  ok   ", f)
    for w in rep.warnings:
        print("  warn ", w)
    for e in rep.errors:
        print("  FAIL ", e)
    print(f"{len(rep.errors)} errors, {len(rep.warnings)} warnings, {len(rep.facts)} checks passed")


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "validate"
    if cmd == "validate":
        rep = load()[3]
        print_report(rep)
        return 0 if rep.ok else 1
    if cmd == "build":
        return build(check="--check" in argv)
    if cmd == "release":
        args = dict(a.split("=", 1) for a in argv[2:] if "=" in a)
        if "--as-of" not in args:
            print("usage: tl.py release --as-of=YYYY-MM-DD [--note=text]")
            return 2
        return release(args["--as-of"], args.get("--note", ""))
    if cmd == "fetch-worldbank":
        return fetch_worldbank()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
