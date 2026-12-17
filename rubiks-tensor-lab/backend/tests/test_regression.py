"""Tests for the input -> computation -> output pipeline (backend/regression.py).
Run: python3 -m unittest discover -s backend/tests"""
import os, sys, unittest
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import regression as r  # noqa: E402
import cube_engine as ce  # noqa: E402


def passed(res):
    return all(c["pass"] for c in res["checks"])


class Zeration(unittest.TestCase):
    def test_definition(self):
        self.assertEqual((r.zeration(5, 2), r.zeration(2, 5), r.zeration(3, 3)), (6, 6, 5))

    def test_natural_numbers_are_zeration_generated(self):
        res = r.series([0, 1, 2, 3, 4, 5, 6])
        self.assertIn("hyperoperation H0 (zeration)", [m["model"] for m in res["models"]])


class Series(unittest.TestCase):
    def cases(self):
        return [
            ([0, 1, 1, 2, 3, 5, 8, 13, 21], ["34", "55", "89"]),
            ([1, 3, 9, 27, 81], ["243", "729", "2187"]),
            ([1, 4, 9, 16, 25, 36], ["49", "64", "81"]),
            ([5, 5, 5, 5], ["5", "5", "5"]),
            (["1/2", "1/4", "1/8", "1/16"], ["1/32", "1/64", "1/128"]),
            ([2, 3, 6, 18, 108], ["1944", "209952", "408146688"]),
            ([1, 2, 6, 22, 86, 342], ["1366", "5462", "21846"]),   # a(n) = 5a(n-1) - 4a(n-2)
        ]

    def test_rules_and_predictions(self):
        for vals, nxt in self.cases():
            res = r.series(vals, 3)
            self.assertTrue(passed(res), vals)
            self.assertEqual(res["solution"]["next_terms"], nxt, vals)

    def test_every_model_reproduces_input(self):
        for vals, _ in self.cases():
            for m in r.series(vals)["models"]:
                self.assertTrue(m["reproduces_input"], (vals, m["model"]))

    def test_fibonacci_matrix(self):
        res = r.series([0, 1, 1, 2, 3, 5, 8, 13, 21, 34])
        rec = next(m for m in res["models"] if m["model"] == "linear recurrence")
        self.assertEqual(rec["matrix"]["matrix"], [["1", "1"], ["1", "0"]])
        self.assertTrue(rec["matrix"]["verified"])
        self.assertEqual(rec["matrix"]["dominant_named"], "phi")
        self.assertEqual((rec["matrix"]["trace"], rec["matrix"]["determinant"]), ("1", "-1"))

    def test_beatty_of_beta(self):
        vals = [ce.beatty(ce.BETA, n) for n in range(1, 41)]
        res = r.series(vals)
        self.assertEqual(res["solution"]["model"], "Beatty")
        self.assertIn("beta", res["models"][0]["named_constants_in_interval"])
        lo, hi = map(Fraction, res["models"][0]["r_interval"])
        self.assertTrue(lo <= Fraction(str(ce.BETA)) < hi)

    def test_order_three_recurrence(self):
        trib = [0, 0, 1, 1, 2, 4, 7, 13, 24, 44, 81]
        res = r.series(trib)
        rec = next(m for m in res["models"] if m["model"] == "linear recurrence")
        self.assertEqual((rec["order"], rec["coefficients"]), (3, ["1", "1", "1"]))
        self.assertAlmostEqual(rec["matrix"]["growth_rate"], 1.839286755214161, places=9)   # tribonacci constant

    def test_no_rule(self):
        res = r.series([3, 1, 4, 1, 5, 9, 2, 6])
        self.assertIsNone(res["solution"])
        self.assertFalse(passed(res))

    def test_weak_when_unconfirmed(self):
        self.assertTrue(r.series([1, 2, 4])["solution"]["strength"].startswith("weak"))

    def test_bad_input(self):
        for bad in ([1, 2], ["x", 1, 2], [float("inf"), 1, 2]):
            with self.assertRaises(ValueError):
                r.series(bad)

    def test_prediction_stops_before_overflow(self):
        res = r.series([2, 3, 6, 18], 40)
        self.assertIn("prediction_stopped", res["models"][0])


class Matrix2(unittest.TestCase):
    def test_cayley_hamilton(self):
        for M, seed in [([[1, 1], [1, 0]], [1, 0]), ([[2, 1], [1, 3]], [1, 2]), ([[0, -1], [1, 0]], [1, 0]), ([["1/2", 1], [0, "1/3"]], [1, 1])]:
            res = r.matrix2(M, seed)
            self.assertTrue(passed(res), M)
            self.assertTrue(any(c["check"].startswith("Cayley") or c["check"].startswith("the seed") for c in res["checks"]), M)

    def test_rotation_has_complex_eigenvalues(self):
        ev = r.matrix2([[0, -1], [1, 0]])["matrix_facts"]["eigenvalues"]
        self.assertEqual(sorted(round(e["im"], 12) for e in ev), [-1.0, 1.0])

    def test_eigenvector_seed(self):
        res = r.matrix2([[2, 0], [0, 3]], [1, 0])
        self.assertTrue(passed(res))
        self.assertEqual(res["solution"]["rule"], "a(n) = 2·a(n-1)")


class Tensor(unittest.TestCase):
    def test_linear_tensor_exact(self):
        res = r.tensor(3, values=list(range(27)))
        self.assertTrue(passed(res))
        self.assertEqual(res["linear"]["slopes"]["x"]["exact"], "9")
        self.assertEqual(res["linear"]["r2"]["exact"], "1")

    def test_sizes_and_fill(self):
        for n in (1, 2, 3, 4, 5, 7):
            res = r.tensor(n, fill=[0, 1, 1, 2, 3])
            self.assertEqual(res["input"]["cells"], n ** 3)
            self.assertTrue(passed(res), n)

    def test_turns(self):
        res = r.tensor(3, values=list(range(27)), turns="x0 y2' z12")
        self.assertTrue(passed(res))
        whole = r.tensor(4, values=list(range(64)), turns="z0 z1 z2 z3")
        self.assertTrue(whole["turned"]["symmetry_of_block"])
        self.assertTrue(passed(whole))
        self.assertFalse(r.tensor(3, values=list(range(27)), turns="x0")["turned"]["symmetry_of_block"])

    def test_turn_order_four(self):
        v = list(range(27))
        for ax in range(3):
            for ly in range(3):
                self.assertEqual(r.turn(v, 3, ax, ly, 4), v)
                self.assertNotEqual(r.turn(v, 3, ax, ly, 1), v)

    def test_refusals(self):
        with self.assertRaises(ValueError):
            r.tensor(3, values=[1, 2, 3])
        with self.assertRaises(ValueError):
            r.tensor(8, fill=[1, 2, 3])
        with self.assertRaises(ValueError):
            r.tensor(3, values=list(range(27)), turns="x3")
        with self.assertRaises(ValueError):
            r.tensor(7, fill=[2, 3, 6, 18])


class Compute(unittest.TestCase):
    def test_dispatch(self):
        self.assertEqual(r.compute({"kind": "series", "values": [1, 2, 3, 4]})["solution"]["model"], "polynomial")
        with self.assertRaises(ValueError):
            r.compute({"kind": "nope"})


if __name__ == "__main__":
    unittest.main()
