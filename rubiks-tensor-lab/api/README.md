# Data API (phase 2)

A read-only query API over the validated data package in `data/`, plus the manufacturing model run on the server. It is built with FastAPI, and every table sits in an in-memory SQLite database.

```
pip install -r api/requirements.txt
uvicorn api.app:app --port 8000          # then open http://localhost:8000/docs
docker build -t tensorlab-api . && docker run -p 8000:8000 tensorlab-api
```

The app validates the data package when it starts and refuses to start on any error. The data changes only when you deploy again, so every GET response carries the data manifest hash as its `ETag`, and `If-None-Match` returns 304. CORS allows GET and POST from any origin, with no credentials: the data is public and read-only. The full description is in `openapi.json`; CI fails if that file is out of date.

## Endpoints

| Endpoint | What it answers |
|---|---|
| `GET /v1/health` | Status, data manifest hash, whether this data is the latest release, and check counts |
| `GET /v1/meta` | Tables, fields, keys, standards, sources and check results |
| `GET /v1/tables/{resource}` | Any table. Filter on any field (`?ref_area=UG-102&unit=COUNT,PCT`), plus `sort=-value`, `fields=id,value`, `limit` (≤ 1000) and `offset`. Unknown fields are refused, and values are bound parameters. |
| `GET /v1/observations` | Figures by `measure`, `ref_area`, `within=UG` (an area and every area under it), `period_from` and `period_to` (ISO 8601; keeps every period that overlaps), and `source=official\|worldbank\|all` |
| `GET /v1/codelists/{name}` | A classification, filtered by `parent` or `level` |
| `GET /v1/codelists/{name}/{code}` | A code's path to the root, its children and leaves, and its group in every grouping |
| `GET /v1/classify?code=29` | Set membership. `contains`: the group holds every leaf under the code. `overlaps`: the code spans several groups. ISIC `29` overlaps manufacturing pillars MP1 (2930) and MP5 (2910, 2920). |
| `GET /v1/groupings`, `/v1/groupings/{name}` | Each grouping's groups, codes and leaf sets, with its partition or disjointness result |
| `GET /v1/tensors`, `/v1/tensors/{name}` | JSON-stat 2.0 datasets. Slice by dimension: `/v1/tensors/official?ref_area=UG-102&measure=households`. A slice is still valid JSON-stat. |
| `GET /v1/models/household` | Local capture and the multiplier k, now and with the institutions at target |
| `GET`/`POST /v1/models/manufacturing` | The five manufacturing pillars. POST takes overrides, for example `{"biz": {"rate": 15}, "mfP": {"MP5": {"cap": 8000000000}}, "k": 2}`. Unknown variables and non-finite values are refused with 422. |
| `GET /v1/releases` | The data-release hash chain, whether it verifies, and whether the C(n,k)·k! ledger verifies |

Infinite or undefined results, such as an IRR with no sign change or break-even plants with zero capital, are returned as `null`.

## Parity

`backend/models.py` follows `index.html` line for line, and the tests hold the API to the page's own numbers:
- **Multiplier:** k = 1.987281399046105.
- **Manufacturing pillars:** each pillar's NPV, IRR and θ agree to 1e-12 relative error.

The same numbers appear in the spreadsheet's Manufacturing tab.

## Deploying

GitHub Pages serves only the static site, so the API needs a host that runs a container or a Python process. Any of these can run the `Dockerfile` as it is: Render, Fly.io, Google Cloud Run, Railway or a small VM. It needs no secrets and no database server.

## Cube engine (API 2.1)

| Endpoint | What it returns |
|---|---|
| `GET /v1/models/cube?price=&years=&rate=&base=` | lattice summary and spectrum, state-space facts, constants and sequences, growth paths with NPV |
| `GET /v1/cube/lattice?n=3&impulse=0,0,0&h=0.1&steps=20` | every cell (index, coordinates, kind, distance², neighbours); optional diffusion run |
| `GET /v1/cube/moves?seq=R U R' U'` | the state, its number (0 … 43,252,003,274,489,855,999) and its order |
| `GET /v1/cube/state/{index}` | the state with that number |
| `POST /v1/cube/index` | number a state given as `{cp, co, ep, eo}`; unreachable states are explained |

State numbers are returned as strings because they exceed JavaScript's safe integer range.

## Compute (API 2.2)

`POST /v1/compute` runs input → computation → output with verification: `{"kind": "series", "values": [...]}`,
`{"kind": "matrix2", "matrix": [[a, b], [c, d]], "seed": [x0, x1]}` or `{"kind": "tensor", "n": 3, "fill": [...], "turns": "x0 y2'"}`.
See [`docs/compute-pipeline.md`](../docs/compute-pipeline.md).

### ζ ladder and tables

- `GET /v1/ladder?sigma2=0.0025&csch_target=0.52790&digits=20`: all 105 rows to 20 digits, k in closed form, the (R U)ⁿ cube state of every step, the chain spectrum and every check. Give `k=` to use a fixed k instead.
- `POST /v1/compute` with `{"kind": "table", "table": "<tab- or comma-separated text with a header>"}`: which columns are functions of which, the independent columns, and, for a ζ-ladder table, a column-by-column comparison with the exact rebuild.
