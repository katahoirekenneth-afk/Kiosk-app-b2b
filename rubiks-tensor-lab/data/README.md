# Data package

Every number the economics pages use comes from this folder. `backend/tl.py` validates it and builds what the page reads, using only the Python standard library.

```
python3 backend/tl.py validate                 # check everything
python3 backend/tl.py build                    # validate, then write data/build/ and the data embedded in index.html
python3 backend/tl.py build --check            # fail if the build is out of date (CI)
python3 backend/tl.py release --as-of=YYYY-MM-DD --note="..."   # add a data-release block when the data changed
python3 backend/tl.py fetch-worldbank          # refresh observations/worldbank.csv
python3 -m unittest discover -s backend/tests  # tests
```

To change a figure or an assumption, edit the CSV, then run `build`. The page never holds its own copy of the data.

## Layout

| Folder | What it holds |
|---|---|
| `datapackage.json` | The descriptor: a [Frictionless Data Package](https://specs.frictionlessdata.io/data-package/). Each table has a [Table Schema](https://specs.frictionlessdata.io/table-schema/) giving field types, constraints, primary keys and foreign keys. The `tensorlab` block declares the hierarchy, grouping and model rules. |
| `codelists/` | Classifications and dictionaries: UN ISIC Rev.4, UN COICOP 2018, ISO 3166 areas, units (ISO 4217 currencies, UCUM units) and measures (the variable dictionary). |
| `groupings/` | Each family of groups is a table of groups plus a membership table that maps each group to classification codes. |
| `observations/` | Official figures, one row per measure × area × period, each with its source URL, plus World Bank values fetched for cross-checking. |
| `inputs/` | The model's inputs. Each row has a value, a unit and a basis: `assumption`, `official` (must equal a named figure) or `derived` (must equal an expression over figures). |
| `sources/` | How each fetched source maps to a measure, with a tolerance. |
| `build/` | Generated output, never edited by hand: `tensorlab-data.json`. |
| `ledger/` | `releases.jsonl`: a hash chain of data releases. Its first block links to the head of `ledger/ckk-ledger.jsonl`. |

## Standards

| Axis | Standard | Where |
|---|---|---|
| Industry | UN ISIC Rev.4 (section → division → group → class) | `codelists/isic_rev4.csv` |
| Household spending | UN COICOP 2018 (division → group) | `codelists/coicop_2018.csv` |
| Place | ISO 3166-1 and ISO 3166-2 (UG, UG-102 Kampala) | `codelists/ref_areas.csv` |
| Money | ISO 4217 (UGX, USD) | `codelists/units.csv` |
| Other units | UCUM (`%`, `{count}`, `a`, `mo`, `1`) | `codelists/units.csv` |
| Time | ISO 8601 dates, months, years and intervals (`2023-07/2024-06`) | `period` columns |
| Tables | Frictionless Table Schema | `datapackage.json` |
| Arrays | JSON-stat 2.0 datasets | `build/tensorlab-data.json` → `tensors` |

The ISIC and COICOP files list only the codes the model uses. Each listed code carries its full parent chain. Where a code is split into children, all of its children are listed, so the leaf sets are exact. Titles follow the UN publications; `short` is the label shown on the page.

## What `validate` checks

1. **Tables**: header = schema fields. Every value parses as its type and meets `required`, `enum`, `pattern`, `minimum` and `maximum`. Unique fields and primary keys hold.
2. **Foreign keys**: every unit, measure, area, classification code, group and parent exists in the table it points to.
3. **Hierarchies**:
   - Each code sits one level below its parent.
   - From the division level down, a code starts with its parent's code (for example `2930` under `293`).
   - There are no cycles.
4. **Set algebra on every grouping.** A group's set is the union of the leaves under its codes. Then:
   - **No redundancy**: a group never lists a code together with one of its ancestors.
   - **Pairwise disjoint**: Pᵢ ∩ Pⱼ = ∅ for every pair, so totals across groups never double-count.
   - **Partition** (manufacturing pillars over ISIC Section C): P₁ ∪ … ∪ P₅ = U and Σ|Pᵢ| = |U| = 33.
   - **Disjoint** families (B2B pillars, institutions, household categories) list the codes they leave unmodelled. For households these are COICOP 02, 04, 13.2, 13.3 and 13.9.
5. **Alignment**:
   - Each figure's unit equals its measure's unit.
   - Periods are valid ISO 8601, and an interval does not end before it starts.
   - No two figures share a measure × area × period.
   - Inputs marked `official` equal their figure exactly, with the same unit.
   - Inputs marked `derived` equal their expression, computed exactly with fractions.
6. **Tensors**:
   - Every model is complete and dense: each entity has every declared variable exactly once.
   - Each variable has one unit.
   - The declared sums hold (the margin split adds up to 100; household shares are at most 100).
7. **Cross-source**: a World Bank value for the same measure, area and period must fall within the tolerance in `sources/worldbank_map.csv`. A value outside it is a warning.
8. **Release ledger**: indexes run in order, each `prev` links to the block before it, every hash recomputes, and each manifest hash matches its file list.

## Build output

`build/tensorlab-data.json` holds:
- `page`: the objects the page reads (defaults, official figures, pillars, classification labels).
- `checks`: the check report.
- `manifest`: the SHA-256 of every source file and of the whole set.
- `tensors`: JSON-stat 2.0 datasets:
  - `official`: measure × ref_area × period, sparse.
  - `<grouping>_incidence`: group × classification leaf, 0/1. A column sum of 1 everywhere means a partition.
  - `defaults_<model>`: entity × variable, with the unit of each variable.

The page embeds `page` and `checks` in `<script type="application/json" id="tlData">`, and exposes them to scripts as `window.__tensorLabData`.

## Data releases

`release` hashes every source file into a manifest. When the manifest changed, it appends a block to `ledger/releases.jsonl` holding the file hashes, the manifest hash, the check counts and `prev`. The first block's `prev` is the head of the C(n,k)·k! ledger, so both chains form one history. To timestamp a release on Bitcoin: `ots stamp data/ledger/releases.jsonl`, which sends only the file's SHA-256.
