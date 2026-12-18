"""Rubik's Tensor Lab data API (phase 2): a read-only query API over the validated data package, plus server-side models.

Run:   pip install -r api/requirements.txt && uvicorn api.app:app --port 8000
Docs:  /docs (Swagger UI), /redoc, /openapi.json

The data package is validated when the app starts; the app refuses to start on any validation error. Every table is
loaded into an in-memory SQLite database and queried with bound parameters only; field names are checked against the
table's schema. Responses carry the data manifest hash as their ETag.
"""
import json, math, os, sqlite3, subprocess, sys
from typing import Dict, List, Optional, Union

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import tl  # noqa: E402
import models  # noqa: E402
import cube_engine as cube  # noqa: E402
import regression  # noqa: E402
import zeta_ladder  # noqa: E402

API_VERSION = "2.3.0"
MAX_LIMIT = 1000


class Store:
    """The validated package, its code lists and groupings, and a SQLite copy of every table."""

    def __init__(self):
        pkg, tables, codelists, rep, groupings = tl.load()
        if not rep.ok:
            raise RuntimeError("data package does not validate:\n" + "\n".join(rep.errors))
        self.pkg, self.tables, self.codelists, self.report, self.groupings = pkg, tables, codelists, rep, groupings
        self.manifest = tl.manifest(pkg)
        self.page = tl.page_data(pkg, tables, codelists)
        self.tensors = tl.tensors(pkg, tables, codelists, groupings)
        self.releases = tl.read_chain(tl.RELEASES)
        self.schema = {r["name"]: r for r in pkg["resources"]}
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        sqlt = {"integer": "INTEGER", "number": "NUMERIC", "boolean": "INTEGER", "string": "TEXT"}
        for name, res in self.schema.items():
            fields = res["schema"]["fields"]
            extra = ["period_start TEXT", "period_end TEXT"] if name in ("official", "worldbank") else []
            cols = ", ".join([f'"{f["name"]}" {sqlt[f.get("type", "string")]}' for f in fields] + extra)
            self.db.execute(f'CREATE TABLE "{name}" ({cols})')
            for row in tables[name]:
                vals = [row[f["name"]] for f in fields]
                if extra:
                    a, b = tl.period_bounds(str(row["period"]))
                    vals += ["%04d-%02d-%02d" % a, "%04d-%02d-%02d" % b]
                self.db.execute(f'INSERT INTO "{name}" VALUES ({", ".join("?" * len(vals))})', vals)
        self.db.commit()
        self.pillars = [dict(p, codes=[r["isic_code"] for r in tables["manufacturing_isic"] if r["pillar_id"] == p["id"]])
                        for p in tables["manufacturing_pillars"]]
        ckk = subprocess.run([sys.executable, os.path.join(ROOT, "ledger", "verify.py")], capture_output=True, text=True, timeout=120)
        self.ckk = {"verified": ckk.returncode == 0, "summary": (ckk.stdout.strip().splitlines() or [""])[-1]}

    def query(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]


store = Store()
app = FastAPI(
    title="Rubik's Tensor Lab data API",
    version=API_VERSION,
    description="Read-only access to the Tensor Lab data package (UN ISIC Rev.4, UN COICOP 2018, ISO 3166, ISO 4217, UCUM, "
                "ISO 8601) and its JSON-stat 2.0 tensors, set-membership queries over the classifications, and the "
                "manufacturing model run on the server. Numbers that are infinite or undefined are returned as null.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["Content-Type"], allow_credentials=False)


@app.middleware("http")
async def etag(request: Request, call_next):
    """The data only changes with a new deployment, so the manifest hash is a valid ETag for every GET."""
    tag = f'"{store.manifest["sha256"]}"'
    if request.method == "GET" and request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers={"ETag": tag})
    resp = await call_next(request)
    if request.method == "GET" and resp.status_code == 200:
        resp.headers["ETag"] = tag
        resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


def fields_of(resource):
    if resource not in store.schema:
        raise HTTPException(404, f"no table {resource!r}; see /v1/meta")
    return [f["name"] for f in store.schema[resource]["schema"]["fields"]]


# ------------------------------------------------------------------ index and metadata
@app.get("/", summary="Links to everything")
def index():
    return {"name": app.title, "version": API_VERSION, "docs": "/docs", "openapi": "/openapi.json",
            "endpoints": ["/v1/health", "/v1/meta", "/v1/tables/{resource}", "/v1/observations", "/v1/codelists/{name}",
                          "/v1/codelists/{name}/{code}", "/v1/classify", "/v1/groupings", "/v1/groupings/{name}", "/v1/tensors",
                          "/v1/tensors/{name}", "/v1/models/household", "/v1/models/manufacturing", "/v1/models/cube",
                          "/v1/cube/lattice", "/v1/cube/moves", "/v1/cube/state/{index}", "/v1/cube/index", "/v1/compute", "/v1/ladder", "/v1/releases"]}


@app.get("/v1/health", summary="Is the API up, and which data does it serve?")
def health():
    head = store.releases[-1] if store.releases else None
    return {"status": "ok", "data_manifest_sha256": store.manifest["sha256"],
            "released": bool(head and head["manifest_sha256"] == store.manifest["sha256"]),
            "release_head": head and {"index": head["index"], "hash": head["hash"], "as_of": head["as_of"]},
            "checks": {"errors": 0, "warnings": len(store.report.warnings), "passed": len(store.report.facts)}}


@app.get("/v1/meta", summary="The data package: tables, fields, standards and check results")
def meta():
    p = store.pkg
    return {"name": p["name"], "title": p["title"], "version": p["version"], "description": p["description"], "keywords": p["keywords"],
            "sources": p["sources"], "manifest": store.manifest,
            "tables": [{"name": n, "title": r["title"], "rows": len(store.tables[n]), "primaryKey": r["schema"].get("primaryKey"),
                        "fields": r["schema"]["fields"], "foreignKeys": r["schema"].get("foreignKeys", [])} for n, r in store.schema.items()],
            "checks": {"facts": store.report.facts, "warnings": store.report.warnings}}


# ------------------------------------------------------------------ generic table query
@app.get("/v1/tables/{resource}", summary="Query any table: filter on any field, sort, page and pick fields")
def table(resource: str, request: Request, sort: Optional[str] = Query(None, description="field, or -field for descending"),
          fields: Optional[str] = Query(None, description="comma-separated fields to return"),
          limit: int = Query(100, ge=1, le=MAX_LIMIT), offset: int = Query(0, ge=0)):
    """Any other query parameter named after a field filters on it. Repeat it, or separate values with commas, to
    match any of several values: `/v1/tables/official?ref_area=UG-102&unit=COUNT,PCT`."""
    cols = fields_of(resource)
    reserved = {"sort", "fields", "limit", "offset"}
    where, args = [], []
    for key in request.query_params.keys():
        if key in reserved:
            continue
        if key not in cols:
            raise HTTPException(400, f"{resource} has no field {key!r}; fields: {cols}")
        vals = [v for raw in request.query_params.getlist(key) for v in raw.split(",")]
        where.append(f'CAST("{key}" AS TEXT) IN ({", ".join("?" * len(vals))})')
        args += vals
    pick = cols
    if fields:
        pick = [f.strip() for f in fields.split(",") if f.strip()]
        bad = [f for f in pick if f not in cols]
        if bad:
            raise HTTPException(400, f"{resource} has no field(s) {bad}")
    order = ""
    if sort:
        key = sort.lstrip("-")
        if key not in cols:
            raise HTTPException(400, f"cannot sort {resource} by {key!r}")
        order = f' ORDER BY "{key}" {"DESC" if sort.startswith("-") else "ASC"}'
    w = f" WHERE {' AND '.join(where)}" if where else ""
    total = store.query(f'SELECT COUNT(*) AS n FROM "{resource}"{w}', args)[0]["n"]
    sel = ", ".join('"%s"' % c for c in pick)
    rows = store.query(f'SELECT {sel} FROM "{resource}"{w}{order} LIMIT ? OFFSET ?', args + [limit, offset])
    return {"resource": resource, "total": total, "limit": limit, "offset": offset, "rows": rows}


# ------------------------------------------------------------------ observations
@app.get("/v1/observations", summary="Official (and World Bank) figures by measure, area and period")
def observations(measure: Optional[List[str]] = Query(None), ref_area: Optional[List[str]] = Query(None),
                 within: Optional[str] = Query(None, description="ISO 3166 code: include this area and every area under it"),
                 period_from: Optional[str] = Query(None, description="ISO 8601; keep periods that end on or after it"),
                 period_to: Optional[str] = Query(None, description="ISO 8601; keep periods that start on or before it"),
                 source: str = Query("official", pattern="^(official|worldbank|all)$")):
    where, args = [], []
    if measure:
        where.append(f'measure IN ({", ".join("?" * len(measure))})'); args += measure
    areas = list(ref_area or [])
    if within:
        cl = store.codelists["ref_areas"]
        if within not in cl.parent:
            raise HTTPException(404, f"unknown area {within!r}")
        areas += [within] + [c for c in cl.order if within in cl.ancestors(c)]
    if areas:
        where.append(f'ref_area IN ({", ".join("?" * len(areas))})'); args += areas
    try:
        if period_from:
            where.append("period_end >= ?"); args.append("%04d-%02d-%02d" % tl.period_bounds(period_from)[0])
        if period_to:
            where.append("period_start <= ?"); args.append("%04d-%02d-%02d" % tl.period_bounds(period_to)[1])
    except ValueError:
        raise HTTPException(400, "period_from and period_to must be ISO 8601 (YYYY, YYYY-MM, YYYY-MM-DD)")
    w = f" WHERE {' AND '.join(where)}" if where else ""
    units = {u["id"]: u for u in store.tables["units"]}
    out = []
    if source in ("official", "all"):
        for r in store.query(f"SELECT * FROM official{w} ORDER BY \"order\"", args):
            r["source_table"] = "official"
            r["unit_detail"] = units[r["unit"]]
            out.append(r)
    if source in ("worldbank", "all"):
        mp = {m["indicator"]: m for m in store.tables["worldbank_map"]}
        wb_where = [c for c in where if not c.startswith("measure")]
        wb_args = args[len(measure or []):]
        rows = store.query(f"SELECT * FROM worldbank{(' WHERE ' + ' AND '.join(wb_where)) if wb_where else ''}", wb_args)
        meas = {m["id"]: m for m in store.tables["measures"]}
        for r in rows:
            m = mp[r["indicator"]]
            if measure and m["measure"] not in measure:
                continue
            r.update(source_table="worldbank", measure=m["measure"], unit=meas[m["measure"]]["unit"], unit_detail=units[meas[m["measure"]]["unit"]])
            out.append(r)
    return {"count": len(out), "rows": out}


# ------------------------------------------------------------------ classifications and set algebra
def codelist(name):
    if name not in store.codelists:
        raise HTTPException(404, f"no code list {name!r}; code lists: {sorted(store.codelists)}")
    return store.codelists[name]


@app.get("/v1/codelists/{name}", summary="A classification, optionally filtered by parent or level")
def codelist_rows(name: str, parent: Optional[str] = None, level: Optional[str] = None):
    cl = codelist(name)
    rows = [cl.row[c] for c in cl.order]
    if parent is not None:
        rows = [r for r in rows if cl.parent[r[cl.spec["code"]]] == (parent or None)]
    if level:
        rows = [r for r in rows if cl.level.get(r[cl.spec["code"]]) == level]
    return {"codelist": name, "count": len(rows), "rows": rows}


def memberships(name, code):
    """Every grouping over this code list: which groups hold the code's leaves, all of them or only some."""
    cl = store.codelists[name]
    L = set(cl.leaves(code))
    out = []
    for g, spec in zip(store.groupings, store.pkg["tensorlab"]["groupings"]):
        if spec["codelist"] != name:
            continue
        hits = []
        for gid, s in g["leaf_sets"].items():
            x = L & set(s)
            if x:
                hits.append({"group": gid, "relation": "contains" if x == L else "overlaps", "shared_leaves": [c for c in cl.order if c in x]})
        out.append({"grouping": g["name"], "rule": g["rule"], "groups": hits,
                    "unassigned_leaves": [c for c in cl.order if c in L - set().union(*map(set, g["leaf_sets"].values()))]})
    return out


@app.get("/v1/codelists/{name}/{code}", summary="One code: its path to the root, children, leaves and group memberships")
def code_detail(name: str, code: str):
    cl = codelist(name)
    if code not in cl.row:
        raise HTTPException(404, f"{code!r} is not in {name}")
    return {"codelist": name, "code": cl.row[code], "ancestors": [cl.row[a] for a in cl.ancestors(code)],
            "children": [cl.row[c] for c in cl.children[code]], "leaves": cl.leaves(code), "memberships": memberships(name, code)}


@app.get("/v1/classify", summary="Which group holds a code? Set membership across every grouping")
def classify(code: str, codelist_name: str = Query("isic_rev4", alias="codelist")):
    """`contains`: the group holds every leaf under the code. `overlaps`: only some, so the code spans several groups."""
    cl = codelist(codelist_name)
    if code not in cl.row:
        raise HTTPException(404, f"{code!r} is not in {codelist_name}")
    return {"codelist": codelist_name, "code": code, "title": cl.row[code].get("title"), "leaves": cl.leaves(code), "memberships": memberships(codelist_name, code)}


@app.get("/v1/groupings", summary="Every grouping and the result of its set checks")
def groupings():
    return [{k: g[k] for k in g if k not in ("leaf_sets", "universe")} for g in store.groupings]


@app.get("/v1/groupings/{name}", summary="One grouping: its groups, their codes and leaf sets")
def grouping(name: str):
    for g, spec in zip(store.groupings, store.pkg["tensorlab"]["groupings"]):
        if g["name"] == name:
            groups = store.tables[spec["groups"]]
            codes = {}
            for r in store.tables[spec["membership"]]:
                codes.setdefault(r[spec["group_field"]], []).append(r[spec["code_field"]])
            return {**{k: g[k] for k in g if k != "leaf_sets"}, "codelist": spec["codelist"],
                    "members": [{**grp, "codes": codes.get(grp["id"], []), "leaves": g["leaf_sets"][grp["id"]]} for grp in groups]}
    raise HTTPException(404, f"no grouping {name!r}")


# ------------------------------------------------------------------ JSON-stat tensors
@app.get("/v1/tensors", summary="The JSON-stat 2.0 datasets and their shapes")
def tensors():
    return [{"name": n, "label": t["label"], "id": t["id"], "size": t["size"]} for n, t in store.tensors.items()]


@app.get("/v1/tensors/{name}", summary="A JSON-stat 2.0 dataset, whole or sliced")
def tensor(name: str, request: Request):
    """Slice by passing a dimension id with comma-separated codes: `/v1/tensors/official?ref_area=UG-102&measure=households`.
    The result is still a valid JSON-stat 2.0 dataset, with the kept codes in their original order."""
    if name not in store.tensors:
        raise HTTPException(404, f"no tensor {name!r}")
    T = store.tensors[name]
    keep = []
    for d in T["id"]:
        idx = T["dimension"][d]["category"]["index"]
        if d in request.query_params:
            want = {v for raw in request.query_params.getlist(d) for v in raw.split(",")}
            bad = want - set(idx)
            if bad:
                raise HTTPException(400, f"dimension {d} has no code(s) {sorted(bad)}")
            keep.append([i for i, c in enumerate(idx) if c in want])
        else:
            keep.append(list(range(len(idx))))
    extra = set(request.query_params) - set(T["id"])
    if extra:
        raise HTTPException(400, f"unknown dimension(s) {sorted(extra)}; dimensions: {T['id']}")
    size = T["size"]
    stride = [math.prod(size[i + 1:]) for i in range(len(size))]
    new_size = [len(k) for k in keep]
    new_stride = [math.prod(new_size[i + 1:]) for i in range(len(new_size))]
    sparse = isinstance(T["value"], dict)
    out_val = {} if sparse else []

    def walk(level, old, new):
        if level == len(keep):
            if sparse:
                if str(old) in T["value"]:
                    out_val[str(new)] = T["value"][str(old)]
            else:
                out_val.append(T["value"][old])
            return
        for j, i in enumerate(keep[level]):
            walk(level + 1, old + i * stride[level], new + j * new_stride[level])

    walk(0, 0, 0)
    dims = {}
    for d, k in zip(T["id"], keep):
        cat = T["dimension"][d]["category"]
        codes = [cat["index"][i] for i in k]
        nc = {"index": codes, "label": {c: cat["label"][c] for c in codes}}
        if "unit" in cat:
            nc["unit"] = {c: cat["unit"][c] for c in codes if c in cat["unit"]}
        dims[d] = {"label": T["dimension"][d]["label"], "category": nc}
    return {**T, "size": new_size, "dimension": dims, "value": out_val}


# ------------------------------------------------------------------ models
@app.get("/v1/models/household", summary="Local capture and the local multiplier k, now and with the institutions at target")
def household():
    D = store.page["defaults"]
    return {"now": models.household(D, stretched=False), "at_target": models.household(D, stretched=True)}


class Overrides(BaseModel):
    """Change any default for this run only. Scalar groups take {variable: value}; mfP takes {pillar id: {variable: value}};
    inst takes {institution id: target %}. k replaces the multiplier from the household model."""
    macro: Dict[str, float] = Field(default_factory=dict)
    biz: Dict[str, float] = Field(default_factory=dict)
    mf: Dict[str, float] = Field(default_factory=dict)
    inst: Dict[str, float] = Field(default_factory=dict)
    mfP: Dict[str, Dict[str, float]] = Field(default_factory=dict)
    k: Optional[float] = Field(None, gt=0, le=100)

    @field_validator("macro", "biz", "mf", "inst")
    @classmethod
    def finite_scalars(cls, v):
        for key, x in v.items():
            if not math.isfinite(x):
                raise ValueError(f"{key} must be a finite number")
        return v

    @field_validator("mfP")
    @classmethod
    def finite_pillars(cls, v):
        for pid, d in v.items():
            for key, x in d.items():
                if not math.isfinite(x):
                    raise ValueError(f"{pid}.{key} must be a finite number")
        return v


def apply_overrides(o: Overrides):
    D = json.loads(json.dumps(store.page["defaults"]))
    for grp in ("macro", "biz", "mf"):
        for key, x in getattr(o, grp).items():
            if key not in D[grp]:
                raise HTTPException(422, f"{grp} has no variable {key!r}; variables: {sorted(D[grp])}")
            D[grp][key] = x
    for key, x in o.inst.items():
        if key not in D["inst"]:
            raise HTTPException(422, f"no institution {key!r}; institutions: {sorted(D['inst'])}")
        D["inst"][key] = x
    ids = [p["id"] for p in store.pillars]
    for pid, d in o.mfP.items():
        if pid not in ids:
            raise HTTPException(422, f"no manufacturing pillar {pid!r}; pillars: {ids}")
        row = D["mfP"][ids.index(pid)]
        for key, x in d.items():
            if key not in row:
                raise HTTPException(422, f"{pid} has no variable {key!r}; variables: {sorted(row)}")
            row[key] = x
    return D


def run_manufacturing(o: Overrides):
    D = apply_overrides(o)
    res = models.manufacturing(D, store.pillars, k=o.k)
    part = next(g for g in store.groupings if g["name"] == "manufacturing_pillars")
    return models.finite({**res, "inputs": {"macro": D["macro"], "biz": D["biz"], "mf": D["mf"], "mfP": dict(zip([p["id"] for p in store.pillars], D["mfP"]))},
                          "classification": {"standard": "ISIC Rev.4", "partition_of_section_C": part["partition"], "sum_of_sizes": part["sum_of_sizes"]},
                          "data_manifest_sha256": store.manifest["sha256"]})


@app.get("/v1/models/manufacturing", summary="The five manufacturing pillars with the published defaults")
def manufacturing_default():
    return run_manufacturing(Overrides())


@app.post("/v1/models/manufacturing", summary="Run the manufacturing model with your own inputs")
def manufacturing(o: Overrides):
    """Example body: `{"biz": {"rate": 15}, "mfP": {"MP5": {"cap": 8000000000}}}` (the plants discount at the business lending rate, biz.rate). Unknown variables are refused."""
    return run_manufacturing(o)


# ------------------------------------------------------------------ cube engine
LATTICE = cube.Lattice(3).summary()
GROUP = cube.group_summary()
SEQUENCES = cube.sequences()


def cube_inputs(base=None, price=None, years=None, rate=None):
    d = dict(store.page["defaults"]["cube"])
    for k, v in (("base", base), ("price", price), ("years", years), ("rate", rate)):
        if v is not None:
            d[k] = v
    return d


@app.get("/v1/models/cube", summary="The cube engine: 27-cell lattice and its spectrum, the state space, the constants and the growth paths")
def cube_model(base: Optional[float] = Query(None, ge=0, le=1e9, description="Base area (sticker faces); default 54"),
               price: Optional[float] = Query(None, ge=0, le=1e12, description="UGX per area unit; default 100 (assumption)"),
               years: Optional[int] = Query(None, ge=1, le=60), rate: Optional[float] = Query(None, ge=-99, le=1000, description="Discount rate %; default the business lending rate")):
    d = cube_inputs(base, price, years, rate)
    return models.finite({"lattice": LATTICE, "group": GROUP, "sequences": SEQUENCES,
                          "growth": cube.growth(d["base"], d["price"], int(d["years"]), d["rate"]),
                          "basis": {"base": "assumption", "price": "assumption", "years": "assumption", "rate": "official (ug_lending_rate_ugx) unless overridden"},
                          "data_manifest_sha256": store.manifest["sha256"]})


@app.get("/v1/cube/lattice", summary="The n×n×n cell lattice: distances, neighbours, Laplacian spectrum; optionally diffuse values over it")
def cube_lattice(n: int = Query(3, ge=1, le=9), impulse: Optional[str] = Query(None, description="Cell 'x,y,z' that starts with all the value, for a diffusion run"),
                 h: float = Query(0.1, gt=0, le=1, description="Diffusion step size; stable up to 2/λmax"), steps: int = Query(0, ge=0, le=500)):
    L = cube.Lattice(n)
    out = L.summary()
    out["cells_detail"] = [{"index": i, "xyz": L.coord(i), "kind": L.kind(i), "distance2": str(L.d2(i)), "neighbours": L.neighbours(i)} for i in range(L.N)]
    if impulse is not None:
        try:
            xyz = tuple(int(v) for v in impulse.split(","))
            i = L.index(*xyz)
        except (ValueError, TypeError):
            raise HTTPException(422, "impulse must be 'x,y,z' with each between 0 and n-1")
        x = [0.0] * L.N
        x[i] = float(L.N)
        Lm = L.laplacian()
        for _ in range(steps):
            Lx = L.apply(Lm, x)
            x = [a - h * b for a, b in zip(x, Lx)]
        out["diffusion"] = {"impulse": xyz, "h": h, "steps": steps, "stable": h <= out["stable_step_max"] + 1e-12 if out["stable_step_max"] else True,
                            "values": x, "total": sum(x)}
    return models.finite(out)


@app.get("/v1/cube/moves", summary="Apply a move sequence: the resulting state, its index among all 43,252,003,274,489,856,000 states, and its order")
def cube_moves(seq: str = Query(..., max_length=4000, description="Face turns U R F D L B, each optionally followed by ' or 2, e.g. R U R' U'")):
    try:
        return cube.describe(seq)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/v1/cube/state/{index}", summary="The state with a given index (0 = solved)")
def cube_state(index: str):
    if not index.isdigit() or len(index) > 25:
        raise HTTPException(422, "index must be a whole number")
    try:
        s = cube.CubeState.unrank(int(index))
    except ValueError as e:
        raise HTTPException(422, str(e))
    return {"index": index, "state": s.to_dict()}


class CubeStateIn(BaseModel):
    cp: List[int] = Field(..., min_length=8, max_length=8)
    co: List[int] = Field(..., min_length=8, max_length=8)
    ep: List[int] = Field(..., min_length=12, max_length=12)
    eo: List[int] = Field(..., min_length=12, max_length=12)


@app.post("/v1/cube/index", summary="Index a state given as pieces; unreachable states are explained")
def cube_index(s: CubeStateIn):
    st = cube.CubeState(s.cp, s.co, s.ep, s.eo)
    bad = st.problems()
    if bad:
        return {"reachable": False, "problems": bad}
    return {"reachable": True, "index": str(st.rank())}


# ------------------------------------------------------------------ input -> computation -> output
Num = Union[int, float, str]


class ComputeIn(BaseModel):
    """kind 'series': values (3-200 numbers; fractions like "1/3" allowed), predict.
    kind 'matrix2': matrix [[a, b], [c, d]], seed [x0, x1], terms.
    kind 'tensor': n (1-7) and values (n³ numbers) or fill (a series whose rule fills the cells), turns, cutoff.
    kind 'table': table (tab- or comma-separated text with a header row): which columns are functions of which."""
    kind: str = Field(..., pattern="^(series|matrix2|tensor|table)$")
    values: Optional[List[Num]] = Field(None, max_length=343)
    predict: int = Field(5, ge=0, le=50)
    matrix: Optional[List[List[Num]]] = None
    seed: List[Num] = Field(default_factory=lambda: [1, 0], min_length=2, max_length=2)
    terms: int = Field(12, ge=5, le=60)
    n: int = Field(3, ge=1, le=7)
    fill: Optional[List[Num]] = Field(None, max_length=200)
    turns: str = Field("", max_length=1000)
    cutoff: Optional[float] = Field(None, ge=0, le=100)
    table: Optional[str] = Field(None, max_length=400000)


@app.post("/v1/compute", summary="Input -> computation -> output: find a series' rule, match it to a matrix, regress a tensor, and verify every result")
def compute(body: ComputeIn):
    """Examples: `{"kind": "series", "values": [0, 1, 1, 2, 3, 5, 8]}`; `{"kind": "matrix2", "matrix": [[1, 1], [1, 0]]}`;
    `{"kind": "tensor", "n": 3, "fill": [0, 1, 1, 2, 3], "turns": "x0 y2'"}`; `{"kind": "table", "table": "step\tx\tminus_x\n1\t2\t-2\n..."}`. Every result carries `checks`; a failed check
    means the result must not be used."""
    try:
        return models.finite(regression.compute(body.model_dump()))
    except (ValueError, ZeroDivisionError, OverflowError) as e:
        raise HTTPException(422, str(e))


@app.get("/v1/ladder", summary="The zeta ladder xi(n) rebuilt at 110 digits: closed-form k, every column, the cube state (R U)^n of each step, and checks")
def ladder(sigma2: str = Query(zeta_ladder.SIGMA2, max_length=40, description="sigma squared in the cosine term"),
           csch_target: str = Query(zeta_ladder.CSCH_TARGET, max_length=40, description="csch(xi(105)) that fixes k"),
           k: Optional[str] = Query(None, max_length=60, description="give k instead of solving it from the target"),
           digits: int = Query(20, ge=1, le=40, description="significant digits in the output")):
    """xi(4) = 0; xi(n) = xi(n-1) + k (zeta(n) - 1) + sigma² omega(n) cos theta(n), n = 5..105. k solves
    csch(xi(105)) = target in closed form. A failed check means the table must not be used."""
    try:
        for v in (sigma2, csch_target) + ((k,) if k else ()):
            float(v)
        return zeta_ladder.ladder(sigma2=sigma2, csch_target=csch_target, k=k, digits=digits)
    except (ValueError, ArithmeticError) as e:
        raise HTTPException(422, str(e))


# ------------------------------------------------------------------ ledgers
@app.get("/v1/releases", summary="The data-release hash chain and the C(n,k)·k! ledger status")
def releases():
    rep = tl.Report()
    tl.check_releases(rep)
    return {"releases": store.releases, "releases_verified": rep.ok, "errors": rep.errors, "ckk_ledger": store.ckk}
