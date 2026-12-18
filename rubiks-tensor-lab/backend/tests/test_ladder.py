import os, sys, unittest
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import zeta_ladder as zl  # noqa: E402
import columns  # noqa: E402

R = zl.ladder()
ROW = {r["step"]: r for r in R["rows"]}


def table(rows, cols):
    head = "\t".join(cols)
    return head + "\n" + "\n".join("\t".join("" if r.get(c) is None else str(r[c]) for c in cols) for r in rows)


class Ladder(unittest.TestCase):
    def test_all_checks_pass(self):
        bad = [c["check"] for c in R["checks"] if not c["pass"]]
        self.assertEqual(bad, [])
        self.assertTrue(R["all_pass"])

    def test_closed_form_k(self):
        self.assertTrue(R["k"].startswith("19.04068558670625809229602"))
        self.assertEqual(ROW[105]["csch"], "0.52790000000000000000")

    def test_matches_supplied_file(self):
        # values from the user's corrected file (20 significant figures)
        self.assertEqual(ROW[5]["xi"], "0.70562977510778164566")
        self.assertEqual(ROW[6]["xi"], "1.0383523318653499431")
        self.assertEqual(ROW[30]["xi"], "1.3998233961459731591")
        self.assertEqual(ROW[40]["xi"], "1.4100496121284531104")
        self.assertEqual(ROW[15]["laplacian_DminusA"], "6.5290450812662714974e-4")
        self.assertEqual(ROW[1]["eta"], "0.69314718055994530942")
        self.assertAlmostEqual(float(ROW[48]["log2_zeta_m1"]), -48.0, places=6)

    def test_rounded_k_misses_target(self):
        r = zl.ladder(k="19.0406856", cube=False)
        self.assertNotEqual(r["rows"][104]["csch"], "0.52790000000000000000")
        self.assertTrue(r["rows"][104]["csch"].startswith("0.5278999994"))

    def test_zeta_values(self):
        from decimal import localcontext
        with localcontext() as c:
            c.prec = 110
            pi = zl._pi()
            self.assertLess(abs(1 + zl.zeta_m1(2) - pi ** 2 / 6), Decimal("1e-90"))
            self.assertLess(abs(1 + zl.zeta_m1(6) - pi ** 6 / 945), Decimal("1e-90"))

    def test_poles_and_cube(self):
        self.assertEqual([n for n, r in ROW.items() if r.get("f1_circ") is None and n >= 5], [55, 105])
        cube = R["cube"]
        self.assertEqual(cube["order"], 105)
        self.assertEqual(cube["cycle_power"]["order"], 7)
        self.assertEqual(cube["states"][-1]["index"], "0")

    def test_weighted_cosine_does_not_cancel(self):
        self.assertGreater(float(R["D"]), 0.04)
        self.assertEqual(R["xi_max"]["step"], 55)

    def test_bad_inputs(self):
        for kw in ({"sigma2": "-1"}, {"csch_target": "0"}, {"digits": 0}, {"k": "-5"}):
            with self.assertRaises(ValueError):
                zl.ladder(cube=False, **kw)


class Columns(unittest.TestCase):
    COLS = ["step", "cycle", "block", "omega", "theta", "st_real", "st_imag", "dev", "inc", "zeta_m1", "log2_zeta_m1", "eta",
            "one_minus_eta", "log2_one_minus_eta", "xi", "log_tanh", "log_coth", "csch", "log_tanh_half", "bijunct_partner",
            "exp_xi", "log_xi", "laplacian_DminusA", "f1_circ", "f2_circ", "f1_hyp", "f2_hyp", "flag"]

    def test_ladder_table_reduces(self):
        a = columns.analyse(table(R["rows"], self.COLS))
        self.assertIn("xi", a["independent"])
        for c in ("log_tanh", "log_coth", "csch", "bijunct_partner", "exp_xi", "log_xi", "laplacian_DminusA", "inc", "theta", "eta"):
            self.assertIn(c, a["derived"], c)
        self.assertTrue(all(c["pass"] for c in a["checks"]))
        self.assertEqual(a["ladder"]["worst_rel"], 0.0)

    def test_detects_a_wrong_cell(self):
        rows = [dict(r) for r in R["rows"]]
        rows[29]["xi"] = "1.4"
        a = columns.analyse(table(rows, self.COLS))
        self.assertFalse(all(c["pass"] for c in a["checks"]))

    def test_small_table(self):
        t = "n,x,neg,ex,run\n0,1,-1,2.718281828459045,1\n1,4,-4,54.598150033144236,5\n2,2,-2,7.38905609893065,7\n3,3,-3,20.085536923187668,10"
        a = columns.analyse(t)
        self.assertEqual(a["independent"], ["n", "x"])
        self.assertEqual(set(a["derived"]), {"neg", "ex", "run"})
        self.assertIn("y = x + 1", columns.analyse("n,x\n0,1\n1,2\n2,3")["derived"]["x"])

    def test_parse_errors(self):
        for t in ("", "a\tb", "a\ta\n1\t2"):
            with self.assertRaises(ValueError):
                columns.analyse(t)


if __name__ == "__main__":
    unittest.main()
