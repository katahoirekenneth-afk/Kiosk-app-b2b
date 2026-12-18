"""API tests. Run: python3 -m unittest discover -s api/tests (needs api/requirements.txt and httpx)."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from fastapi.testclient import TestClient  # noqa: E402
from api.app import app  # noqa: E402

c = TestClient(app)

# The page's own results (window.__tensorLabMf in index.html, default inputs), and the sheet's Manufacturing tab
PAGE_K = 1.987281399046105
PAGE = {"MP1": (5455485131.28894, 0.312339767979971, 35.61798019214012), "MP2": (4369477672.650024, 0.2515865208931173, 38.40003817672819),
        "MP3": (1883543929.5499763, 0.1882115736601332, 51.596511454622096), "MP4": (1615385774.8018894, 0.20978028847364427, 39.58431607278568),
        "MP5": (-4695662042.539278, 0.11636750594267242, 63.5463641391604)}


def rel(a, b):
    return abs(a - b) / max(1.0, abs(b))


class Health(unittest.TestCase):
    def test_health_and_etag(self):
        r = c.get("/v1/health")
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertEqual(j["status"], "ok")
        self.assertEqual(j["checks"]["errors"], 0)
        tag = r.headers["etag"]
        self.assertEqual(tag, f'"{j["data_manifest_sha256"]}"')
        self.assertEqual(c.get("/v1/meta", headers={"If-None-Match": tag}).status_code, 304)

    def test_openapi(self):
        self.assertIn("/v1/models/manufacturing", c.get("/openapi.json").json()["paths"])


class Tables(unittest.TestCase):
    def test_filter_sort_fields(self):
        j = c.get("/v1/tables/official", params={"ref_area": "UG-102", "unit": "COUNT,PCT", "fields": "id,value", "sort": "-value"}).json()
        self.assertEqual(j["total"], 5)
        self.assertEqual(j["rows"][0], {"id": "kla_population", "value": 1797722})
        self.assertIsInstance(j["rows"][0]["value"], int)

    def test_paging(self):
        a = c.get("/v1/tables/isic_rev4", params={"limit": 5}).json()
        b = c.get("/v1/tables/isic_rev4", params={"limit": 5, "offset": 5}).json()
        self.assertEqual(a["total"], b["total"])
        self.assertFalse({r["code"] for r in a["rows"]} & {r["code"] for r in b["rows"]})

    def test_rejects_unknown_fields_and_injection(self):
        self.assertEqual(c.get("/v1/tables/official", params={"bogus": "1"}).status_code, 400)
        self.assertEqual(c.get("/v1/tables/official", params={"sort": "value; DROP TABLE official"}).status_code, 400)
        self.assertEqual(c.get("/v1/tables/official", params={"fields": 'id,"x"'}).status_code, 400)
        r = c.get("/v1/tables/official", params={"id": "x' OR '1'='1"}).json()
        self.assertEqual(r["total"], 0)
        self.assertEqual(c.get("/v1/tables/nope").status_code, 404)
        self.assertEqual(c.get("/v1/tables/official", params={"limit": 5000}).status_code, 422)


class Observations(unittest.TestCase):
    def test_within_and_period_overlap(self):
        j = c.get("/v1/observations", params={"within": "UG", "measure": "inflation_headline", "period_from": "2026"}).json()
        self.assertEqual([r["id"] for r in j["rows"]], ["ug_inflation_headline"])
        j = c.get("/v1/observations", params={"within": "UG-102", "period_to": "2018"}).json()
        self.assertEqual(j["count"], 0)
        j = c.get("/v1/observations", params={"within": "UG-102", "period_to": "2019"}).json()
        self.assertEqual(j["count"], 2)  # COBE 2019-07/2020-06 overlaps 2019
        j = c.get("/v1/observations", params={"within": "UG-102", "period_from": "2020-01", "period_to": "2020-03"}).json()
        self.assertEqual({r["id"] for r in j["rows"]}, {"kla_establishments", "kla_establishments_turnover_10m_share"})

    def test_cross_source(self):
        j = c.get("/v1/observations", params={"measure": "manufacturing_va_gdp_share", "source": "all"}).json()
        self.assertEqual(sorted(r["source_table"] for r in j["rows"]), ["official", "worldbank"])
        self.assertTrue(all(r["unit"] == "PCT" for r in j["rows"]))

    def test_bad_period(self):
        self.assertEqual(c.get("/v1/observations", params={"period_from": "2024-13"}).status_code, 400)


class SetAlgebra(unittest.TestCase):
    def test_leaf_is_contained_in_one_pillar(self):
        m = c.get("/v1/classify", params={"code": "2930"}).json()["memberships"][0]
        self.assertEqual(m["groups"], [{"group": "MP1", "relation": "contains", "shared_leaves": ["2930"]}])

    def test_division_spans_pillars(self):
        m = c.get("/v1/classify", params={"code": "29"}).json()["memberships"][0]
        self.assertEqual({g["group"]: g["relation"] for g in m["groups"]}, {"MP1": "overlaps", "MP5": "overlaps"})

    def test_section_c_is_partitioned(self):
        m = c.get("/v1/classify", params={"code": "C"}).json()["memberships"][0]
        leaves = sorted(x for g in m["groups"] for x in g["shared_leaves"])
        self.assertEqual(len(leaves), 33)
        self.assertEqual(len(set(leaves)), 33)
        self.assertEqual(m["unassigned_leaves"], [])

    def test_coicop_unmodelled(self):
        m = c.get("/v1/classify", params={"codelist": "coicop_2018", "code": "13"}).json()["memberships"][0]
        self.assertEqual(m["unassigned_leaves"], ["13.2", "13.3", "13.9"])

    def test_code_path(self):
        j = c.get("/v1/codelists/isic_rev4/2023").json()
        self.assertEqual([a["code"] for a in j["ancestors"]], ["202", "20", "C"])

    def test_grouping(self):
        j = c.get("/v1/groupings/manufacturing_pillars").json()
        self.assertTrue(j["partition"])
        self.assertEqual(sum(len(m["leaves"]) for m in j["members"]), 33)


class Tensors(unittest.TestCase):
    def test_slice_is_jsonstat(self):
        j = c.get("/v1/tensors/official", params={"ref_area": "UG-102", "measure": "households"}).json()
        self.assertEqual(j["version"], "2.0")
        self.assertEqual(j["size"][:2], [1, 1])
        p = j["dimension"]["period"]["category"]["index"].index("2024")
        self.assertEqual(j["value"][str(p)], 529057)

    def test_dense_slice(self):
        j = c.get("/v1/tensors/manufacturing_pillars_incidence", params={"group": "MP1"}).json()
        self.assertEqual(sum(j["value"]), 4)

    def test_bad_slice(self):
        self.assertEqual(c.get("/v1/tensors/official", params={"ref_area": "KE"}).status_code, 400)
        self.assertEqual(c.get("/v1/tensors/official", params={"colour": "red"}).status_code, 400)


class Models(unittest.TestCase):
    def test_household_k_matches_page(self):
        self.assertAlmostEqual(c.get("/v1/models/household").json()["at_target"]["k"], PAGE_K, places=14)

    def test_manufacturing_matches_page_and_sheet(self):
        j = c.get("/v1/models/manufacturing").json()
        self.assertTrue(j["classification"]["partition_of_section_C"])
        for p in j["pillars"]:
            npv, irr, th = PAGE[p["id"]]
            self.assertLess(rel(p["npv"], npv), 1e-12, p["id"])
            self.assertLess(rel(p["irr"], irr), 1e-12, p["id"])
            self.assertLess(abs(p["triad"]["theta_deg"] - th), 1e-9, p["id"])

    def test_overrides(self):
        j = c.post("/v1/models/manufacturing", json={"mfP": {"MP5": {"cap": 8e9}}}).json()
        mp5 = next(p for p in j["pillars"] if p["id"] == "MP5")
        self.assertGreater(mp5["npv"], 0)
        lower = c.post("/v1/models/manufacturing", json={"biz": {"rate": 12}}).json()
        self.assertGreater(lower["pillars"][0]["npv"], PAGE["MP1"][0])
        k1 = c.post("/v1/models/manufacturing", json={"k": 1}).json()
        self.assertEqual(k1["k"], 1)
        self.assertTrue(all(p["triad"]["z"] == 0 and p["triad"]["tilt_h"] is None for p in k1["pillars"]))

    def test_bad_overrides(self):
        self.assertEqual(c.post("/v1/models/manufacturing", json={"mfP": {"MP9": {"cap": 1}}}).status_code, 422)
        self.assertEqual(c.post("/v1/models/manufacturing", json={"biz": {"colour": 1}}).status_code, 422)
        self.assertEqual(c.post("/v1/models/manufacturing", json={"k": -1}).status_code, 422)
        self.assertEqual(c.post("/v1/models/manufacturing", json={"biz": {"rate": "high"}}).status_code, 422)

    def test_no_infinities_in_json(self):
        j = c.post("/v1/models/manufacturing", json={"mfP": {"MP1": {"cap": 0}}}).json()
        self.assertIsNone(next(p for p in j["pillars"] if p["id"] == "MP1")["break_even_plants"])


class Ledgers(unittest.TestCase):
    def test_release_chain(self):
        j = c.get("/v1/releases").json()
        self.assertTrue(j["releases_verified"])
        self.assertTrue(j["ckk_ledger"]["verified"])
        self.assertGreaterEqual(len(j["releases"]), 1)


if __name__ == "__main__":
    unittest.main()
