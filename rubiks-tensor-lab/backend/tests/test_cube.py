"""Tests for the cube engine. Each bug found in the September 2026 prototype has a test here, so it cannot come back.
Run: python3 -m unittest discover -s backend/tests"""
import math, os, random, sys, unittest
from decimal import Decimal
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cube_engine as c  # noqa: E402


class Constants(unittest.TestCase):
    def test_kappa_phi_beta(self):
        self.assertEqual(c.dec(c.ZETA3, 30), "1.202056903159594285399738161511")   # Apery's constant
        self.assertEqual(c.dec(c.PI, 30), "3.141592653589793238462643383280")
        self.assertAlmostEqual(float(c.KAPPA), 0.7307629694014385, places=15)
        self.assertAlmostEqual(float(c.BETA), 2.3487969581513334, places=15)
        self.assertAlmostEqual(float(1 / c.BETA + 1 / c.GAMMA), 1.0, places=15)
        self.assertLess(abs(1 / c.BETA + 1 / c.GAMMA - 1), Decimal(10) ** -50)

    def test_doubling_time(self):
        # prototype said ~0.7 periods; ln 2 / ln beta = 0.81
        self.assertAlmostEqual(c.sequences()["beta_doubling_periods"], 0.8117, places=4)


class Sequences(unittest.TestCase):
    def test_fibonacci(self):
        self.assertEqual([c.fibonacci(n) for n in range(11)], [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55])

    def test_one_beatty_definition(self):
        # prototype: LogTables used floor(phi n) and ExponentialGrowth floor(beta n) under the same name
        s = c.sequences()
        self.assertEqual(s["beatty_beta"][:10], [2, 4, 7, 9, 11, 14, 16, 18, 21, 23])
        self.assertEqual(s["beatty_phi"][:10], [1, 3, 4, 6, 8, 9, 11, 12, 14, 16])
        self.assertNotEqual(s["beatty_beta"], s["beatty_phi"])

    def test_beatty_is_linear(self):
        for n in range(1, 500):
            self.assertLessEqual(abs(c.beatty(c.BETA, n) - float(c.BETA) * n), 1)

    def test_rayleigh_partition(self):
        p = c.beatty_partition(5000)
        self.assertTrue(p["disjoint"] and p["covers"])
        self.assertEqual(p["beta_terms"] + p["gamma_terms"], 5000)

    def test_floor_is_exact_against_fractions(self):
        # beta to 60 digits: compare with a Fraction of the same digits for large n
        bf = Fraction(str(c.BETA))
        for n in [10 ** k + 7 for k in range(1, 30)]:
            self.assertEqual(c.beatty(c.BETA, n), math.floor(bf * n))


class LatticeTests(unittest.TestCase):
    def setUp(self):
        self.L = c.Lattice(3)

    def test_one_ordering(self):
        # prototype: cell_index was z-first while the coordinate list was x-first (18 of 27 cells mismatched)
        for i, xyz in enumerate(self.L.coords):
            self.assertEqual(self.L.index(*xyz), i)
            self.assertEqual(self.L.coord(i), xyz)

    def test_cell_counts(self):
        # prototype: internal_cells = 27 - 54 = -27
        s = self.L.summary()
        self.assertEqual((s["cells"], s["outer_cells"], s["inner_cells"], s["sticker_faces"]), (27, 26, 1, 54))
        self.assertAlmostEqual(s["space_diagonal"], 3 * math.sqrt(3))

    def test_distances_and_neighbours(self):
        # prototype docs: face centres at sqrt 3 and corners at 3; each non-corner cell with 6 neighbours
        got = {k["kind"]: (k["cells"], k["distance2"], k["neighbours"]) for k in self.L.summary()["classes"]}
        self.assertEqual(got, {"corner": (8, "3", 3), "edge": (12, "2", 4), "face": (6, "1", 5), "interior": (1, "0", 6)})
        self.assertEqual(self.L.links(), 54)
        self.assertAlmostEqual(self.L.weights()[self.L.index(0, 0, 0)], 1 / math.sqrt(3))

    def test_adjacency_symmetric(self):
        A = self.L.adjacency()
        self.assertTrue(all(A[i][j] == A[j][i] for i in range(27) for j in range(27)))
        self.assertTrue(all(A[i][i] == 0 for i in range(27)))

    def test_spectrum_exact(self):
        self.assertEqual(self.L.spectrum(), [(0.0, 1), (1.0, 3), (2.0, 3), (3.0, 4), (4.0, 6), (5.0, 3), (6.0, 3), (7.0, 3), (9.0, 1)])
        self.assertEqual(sum(v * m for v, m in self.L.spectrum()), self.L.summary()["laplacian_trace"])
        # integer eigenvectors of the 3-cell path: (1,1,1) -> 0, (1,0,-1) -> 1, (1,-2,1) -> 3
        P = {0: [1, 1, 1], 1: [1, 0, -1], 3: [1, -2, 1]}
        Lm = self.L.laplacian()
        for (a, va), (b, vb), (d, vd) in [(x, y, z) for x in P.items() for y in P.items() for z in P.items()]:
            v = [va[x] * vb[y] * vd[z] for x, y, z in self.L.coords]
            self.assertEqual(self.L.apply(Lm, v), [(a + b + d) * t for t in v])

    def test_spectrum_other_sizes(self):
        for n in (2, 4, 5):
            L = c.Lattice(n)
            Lm = L.laplacian()
            vals = [round(v, 9) for v, m in L.spectrum() for _ in range(m)]
            self.assertEqual(len(vals), n ** 3)
            self.assertAlmostEqual(sum(vals), sum(L.degrees()), places=6)
            pe = L.path_eigen()
            v = L.eigvec(1, 0, n - 1)
            lv = L.apply(Lm, v)
            lam = pe[1] + pe[0] + pe[n - 1]
            for a, b in zip(lv, v):
                self.assertAlmostEqual(a, lam * b, places=9)

    def test_adjacency_max_eigen(self):
        self.assertAlmostEqual(self.L.adjacency_max_eigen(), 3 * math.sqrt(2))

    def test_diffusion_conserves_and_smooths(self):
        x = [0] * 27
        x[self.L.index(0, 0, 0)] = 27
        y = self.L.diffuse(x, Fraction(1, 10), 40)
        self.assertEqual(sum(y), 27)
        self.assertLess(max(y) - min(y), Fraction(1, 2))
        self.assertTrue(all(isinstance(v, Fraction) for v in y))


class Group(unittest.TestCase):
    def test_order(self):
        # prototype docs: 8! x 12! x 3^7 x 2^11 / 12 (= 7.2e18, wrong)
        self.assertEqual(c.GROUP_ORDER, 43252003274489856000)
        self.assertEqual(c.GROUP_ORDER, math.factorial(8) * math.factorial(12) * 3 ** 8 * 2 ** 12 // 12)
        self.assertEqual(c.ASSEMBLIES // c.GROUP_ORDER, 12)
        self.assertAlmostEqual(math.log(c.GROUP_ORDER), 45.2136, places=4)   # prototype comment: 44.4

    def test_known_element_orders(self):
        for seq, m in [("R", 4), ("U", 4), ("F", 4), ("D", 4), ("L", 4), ("B", 4), ("R U", 105),
                       ("R U R' U'", 6), ("R2 U2", 6), ("R U2 D' B D'", 1260)]:
            self.assertEqual(c.order(seq), m, seq)

    def test_superflip(self):
        s = c.apply("U R2 F B R B2 R U2 L B2 R U' D' R2 F R' L B2 U2 F2")
        self.assertEqual(s.to_dict(), {"cp": list(range(8)), "co": [0] * 8, "ep": list(range(12)), "eo": [1] * 12})
        self.assertEqual(c.order("U R2 F B R B2 R U2 L B2 R U' D' R2 F R' L B2 U2 F2"), 2)

    def test_inverse(self):
        seq = c.parse("R U F' D2 L B' R2 U")
        inv = [(f, 4 - q) for f, q in reversed(seq)]
        self.assertNotEqual(c.apply(seq), c.CubeState())
        self.assertEqual(c.apply(seq + inv), c.CubeState())

    def test_rank_is_one_to_one(self):
        # prototype: state_hash gave 36 values for the 720 orderings of 6 items
        self.assertEqual(c.CubeState().rank(), 0)
        self.assertEqual(c.CubeState.unrank(c.GROUP_ORDER - 1).rank(), c.GROUP_ORDER - 1)
        rng = random.Random(2026)
        seen = set()
        for _ in range(300):
            r = rng.randrange(c.GROUP_ORDER)
            s = c.CubeState.unrank(r)
            self.assertEqual(s.problems(), [])
            self.assertEqual(s.rank(), r)
            seen.add(tuple(s.cp + s.co + s.ep + s.eo))
        self.assertEqual(len(seen), 300)

    def test_reachable_states_rank(self):
        rng = random.Random(7)
        for _ in range(100):
            seq = " ".join(rng.choice("URFDLB") + rng.choice(["", "'", "2"]) for _ in range(25))
            s = c.apply(seq)
            self.assertEqual(c.CubeState.unrank(s.rank()), s)

    def test_unreachable_states_refused(self):
        s = c.CubeState(co=[1] + [0] * 7)
        self.assertIn("corner twists must add up to a multiple of 3", s.problems())
        s = c.CubeState(eo=[1] + [0] * 11)
        self.assertIn("edge flips must add up to an even number", s.problems())
        s = c.CubeState(cp=[1, 0, 2, 3, 4, 5, 6, 7])
        self.assertIn("corner and edge permutations must have the same parity", s.problems())
        with self.assertRaises(ValueError):
            s.rank()

    def test_parse(self):
        self.assertEqual(c.parse("R U' F2"), [("R", 1), ("U", 3), ("F", 2)])
        self.assertEqual(c.parse("RU'F2"), [("R", 1), ("U", 3), ("F", 2)])
        with self.assertRaises(ValueError):
            c.parse("R X")


class Growth(unittest.TestCase):
    def test_paths(self):
        g = c.growth(54, 100, 10, 17.4)
        self.assertEqual([r["spectral_area"] for r in g["rows"]], [54 * f for f in [1, 2, 3, 5, 8, 13, 21, 34, 55, 89]])
        self.assertAlmostEqual(g["rows"][9]["exponential_area"], 54 * float(c.BETA) ** 9)
        self.assertAlmostEqual(g["npv"]["mean_revenue"], sum(r["mean_revenue"] / 1.174 ** r["year"] for r in g["rows"]))
        self.assertAlmostEqual(g["implied_growth"]["spectral_limit"], 0.6180339887, places=9)

    def test_years_bounds(self):
        with self.assertRaises(ValueError):
            c.growth(years=0)


if __name__ == "__main__":
    unittest.main()
