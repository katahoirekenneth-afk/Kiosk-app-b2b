"""Tests for the data backend: the clean package passes, and every class of error is caught.
Run: python3 -m unittest discover -s backend/tests"""
import csv, io, json, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tl  # noqa: E402

REAL_ROOT = tl.ROOT


class Sandbox(unittest.TestCase):
    """Each test works on a copy of data/ and ledger/, so the real files are never touched."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for d in ("data", "ledger"):
            shutil.copytree(os.path.join(REAL_ROOT, d), os.path.join(self.tmp, d))
        self.saved = {k: getattr(tl, k) for k in ("ROOT", "DATA", "BUILD", "RELEASES", "CKK")}
        tl.ROOT, tl.DATA = self.tmp, os.path.join(self.tmp, "data")
        tl.BUILD, tl.RELEASES = os.path.join(tl.DATA, "build"), os.path.join(tl.DATA, "ledger", "releases.jsonl")
        tl.CKK = os.path.join(self.tmp, "ledger", "ckk-ledger.jsonl")

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(tl, k, v)
        shutil.rmtree(self.tmp)

    def path(self, rel):
        return os.path.join(tl.DATA, rel)

    def edit(self, rel, fn):
        p = self.path(rel)
        with open(p, encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        rows = fn(rows)
        with open(p, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh, lineterminator="\n").writerows(rows)

    def errors(self):
        return tl.load()[3].errors

    def assertFails(self, needle):
        errs = self.errors()
        self.assertTrue(any(needle in e for e in errs), f"expected an error containing {needle!r}, got {errs}")


class Clean(Sandbox):
    def test_package_is_valid(self):
        pkg, tables, cls, rep, groupings = tl.load()
        self.assertEqual(rep.errors, [])
        man = {g["name"]: g for g in groupings}["manufacturing_pillars"]
        self.assertTrue(man["partition"])
        self.assertEqual(man["sum_of_sizes"], 33)
        self.assertEqual(len(man["universe"]), 33)

    def test_incidence_tensor_columns_sum_to_one(self):
        pkg, tables, cls, rep, groupings = tl.load()
        T = tl.tensors(pkg, tables, cls, groupings)["manufacturing_pillars_incidence"]
        g, c = T["size"]
        cols = [sum(T["value"][i * c + j] for i in range(g)) for j in range(c)]
        self.assertEqual(cols, [1] * c)

    def test_official_cube_is_addressable(self):
        pkg, tables, cls, rep, groupings = tl.load()
        T = tl.tensors(pkg, tables, cls, groupings)["official"]
        dims = [T["dimension"][d]["category"]["index"] for d in T["id"]]
        k = (dims[0].index("households") * T["size"][1] + dims[1].index("UG-102")) * T["size"][2] + dims[2].index("2024")
        self.assertEqual(T["value"][str(k)], 529057)


class CatchesErrors(Sandbox):
    def test_overlap_between_pillars(self):
        self.edit("groupings/manufacturing_isic.csv", lambda r: r + [["MP5", "2930"]])
        self.assertFails("MP1 ∩ MP5 = {2930}")

    def test_gap_in_partition(self):
        self.edit("groupings/manufacturing_isic.csv", lambda r: [x for x in r if x != ["MP4", "12"]])
        self.assertFails("not a partition: leaves not in any group: 12")

    def test_code_with_its_ancestor(self):
        self.edit("groupings/manufacturing_isic.csv", lambda r: r + [["MP1", "29"]])
        self.assertFails("lists 2930 and its ancestor 29")

    def test_unknown_code(self):
        self.edit("groupings/b2b_isic.csv", lambda r: r + [["BP1", "6499"]])
        self.assertFails("isic_code '6499' is not in isic_rev4")

    def test_child_code_must_extend_parent(self):
        self.edit("codelists/isic_rev4.csv", lambda r: [x if x[0] != "2930" else ["2930", "class", "291", x[3], x[4]] for x in r])
        self.assertFails("does not start with its parent's code 291")

    def test_unit_must_match_measure(self):
        self.edit("observations/official.csv", lambda r: [x if x[0] != "kla_households" else x[:8] + ["PCT"] + x[9:] for x in r])
        self.assertFails("differs from its measure's unit COUNT")

    def test_period_must_be_iso8601(self):
        self.edit("observations/official.csv", lambda r: [x if x[0] != "ug_population" else x[:5] + ["2024-13"] + x[6:] for x in r])
        self.assertFails("is not ISO 8601")

    def test_input_tied_to_official_figure(self):
        self.edit("inputs/model_defaults.csv", lambda r: [x if x[:3] != ["macro", "-", "inf"] else x[:3] + ["6.9"] + x[4:] for x in r])
        self.assertFails("differs from ug_inflation_headline")

    def test_derived_input(self):
        self.edit("inputs/model_defaults.csv", lambda r: [x if x[:3] != ["mf", "-", "ent"] else x[:3] + ["125000"] + x[4:] for x in r])
        self.assertFails("differs from round(")

    def test_tensor_must_be_complete(self):
        self.edit("inputs/model_defaults.csv", lambda r: [x for x in r if x[:3] != ["mfP", "MP3", "va"]])
        self.assertFails("missing MP3.va")

    def test_variable_has_one_unit(self):
        self.edit("inputs/model_defaults.csv", lambda r: [x if x[:3] != ["mfP", "MP2", "cap"] else x[:4] + ["USD"] + x[5:] for x in r])
        self.assertFails("mixes units")

    def test_split_must_add_to_100(self):
        self.edit("inputs/model_defaults.csv", lambda r: [x if x[:3] != ["split", "-", "com"] else x[:3] + ["20"] + x[4:] for x in r])
        self.assertFails("expected 100")

    def test_worldbank_disagreement_is_flagged(self):
        self.edit("observations/worldbank.csv", lambda r: [r[0], ["NV.IND.MANF.ZS", "UG", "2025", "16.0", ""]])
        warns = tl.load()[3].warnings
        self.assertTrue(any("above the 0.5% tolerance" in w for w in warns), warns)

    def test_expression_sandbox(self):
        with self.assertRaises(ValueError):
            tl.safe_eval("__import__('os').getcwd()", {})
        self.assertEqual(tl.safe_eval("round(a * b / 100, -1)", {"a": 156225, "b": 77.1}), 120450)


class Releases(Sandbox):
    def test_release_chain_and_tamper(self):
        before = len(tl.read_chain(tl.RELEASES))
        self.assertEqual(tl.release("2026-12-17", "test"), 0)
        self.assertEqual(tl.release("2026-12-17", "again"), 0)  # no change: no new block
        chain = tl.read_chain(tl.RELEASES)
        self.assertIn(len(chain), (before, before + 1))
        self.assertEqual(self.errors(), [])
        chain[-1]["note"] = "edited"
        tl.write_text(tl.RELEASES, "".join(tl.canon(b) + "\n" for b in chain))
        self.assertFails("hash does not match")


if __name__ == "__main__":
    unittest.main()
