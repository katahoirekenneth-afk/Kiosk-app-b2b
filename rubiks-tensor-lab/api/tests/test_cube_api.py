"""API tests for the cube engine endpoints. Run: python3 -m unittest discover -s api/tests"""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from fastapi.testclient import TestClient  # noqa: E402
from api.app import app  # noqa: E402

c = TestClient(app)


class CubeModel(unittest.TestCase):
    def test_defaults(self):
        j = c.get("/v1/models/cube").json()
        self.assertEqual(j["group"]["order"], "43252003274489856000")
        self.assertEqual(j["lattice"]["links"], 54)
        self.assertEqual(j["lattice"]["inner_cells"], 1)
        self.assertEqual(j["growth"]["inputs"], {"base": 54, "price": 100, "years": 10, "rate": 17.4})
        self.assertEqual(j["sequences"]["beatty_beta"][:5], [2, 4, 7, 9, 11])
        self.assertTrue(j["sequences"]["partition"]["covers"])

    def test_overrides(self):
        j = c.get("/v1/models/cube", params={"price": 200, "years": 5, "rate": 10}).json()
        self.assertEqual(len(j["growth"]["rows"]), 5)
        self.assertEqual(j["growth"]["rows"][0]["spectral_revenue"], 54 * 200)
        self.assertEqual(c.get("/v1/models/cube", params={"years": 0}).status_code, 422)


class Lattice(unittest.TestCase):
    def test_diffusion(self):
        j = c.get("/v1/cube/lattice", params={"impulse": "0,0,0", "steps": 30, "h": 0.1}).json()
        self.assertAlmostEqual(j["diffusion"]["total"], 27, places=9)
        self.assertTrue(j["diffusion"]["stable"])
        self.assertEqual(len(j["cells_detail"]), 27)
        self.assertEqual(c.get("/v1/cube/lattice", params={"impulse": "3,0,0"}).status_code, 422)

    def test_other_size(self):
        self.assertEqual(c.get("/v1/cube/lattice", params={"n": 4}).json()["cells"], 64)


class Moves(unittest.TestCase):
    def test_orders(self):
        self.assertEqual(c.get("/v1/cube/moves", params={"seq": "R U"}).json()["order"], 105)
        self.assertEqual(c.get("/v1/cube/moves", params={"seq": "R U2 D' B D'"}).json()["order"], 1260)

    def test_roundtrip(self):
        j = c.get("/v1/cube/moves", params={"seq": "F R U' L2 B D"}).json()
        k = c.get(f"/v1/cube/state/{j['index']}").json()
        self.assertEqual(k["state"], j["state"])
        self.assertEqual(c.post("/v1/cube/index", json=j["state"]).json(), {"reachable": True, "index": j["index"]})

    def test_refusals(self):
        self.assertEqual(c.get("/v1/cube/moves", params={"seq": "R X"}).status_code, 422)
        self.assertEqual(c.get("/v1/cube/state/43252003274489856000").status_code, 422)
        bad = {"cp": list(range(8)), "co": [1] + [0] * 7, "ep": list(range(12)), "eo": [0] * 12}
        self.assertFalse(c.post("/v1/cube/index", json=bad).json()["reachable"])


if __name__ == "__main__":
    unittest.main()
