import itertools
import unittest
from math import comb

from rerungap.stats import classify, group, pass_at_k, pass_hat_k, run_passes, summarize, task_row


class Estimators(unittest.TestCase):
    def test_known_values(self):
        self.assertAlmostEqual(pass_at_k(5, 2, 3), 1 - comb(3, 3) / comb(5, 3))  # 0.9
        self.assertAlmostEqual(pass_at_k(5, 2, 3), 0.9)
        self.assertEqual(pass_hat_k(5, 2, 3), 0.0)
        self.assertAlmostEqual(pass_hat_k(5, 4, 3), 0.4)
        self.assertAlmostEqual(pass_at_k(5, 4, 1), 0.8)
        self.assertAlmostEqual(pass_hat_k(5, 4, 1), 0.8)

    def test_edges(self):
        self.assertEqual(pass_at_k(3, 0, 3), 0.0)
        self.assertEqual(pass_at_k(3, 3, 3), 1.0)
        self.assertEqual(pass_hat_k(3, 3, 3), 1.0)
        self.assertIsNone(pass_at_k(2, 1, 3))
        self.assertIsNone(pass_hat_k(2, 1, 3))
        self.assertIsNone(pass_at_k(3, 1, 0))

    def test_n_equals_k_is_any_and_all(self):
        # With exactly k attempts, pass@k is "at least one passed" and pass^k is "all passed"
        for outcome in itertools.product([0, 1], repeat=3):
            c = sum(outcome)
            self.assertEqual(pass_at_k(3, c, 3), 1.0 if any(outcome) else 0.0)
            self.assertEqual(pass_hat_k(3, c, 3), 1.0 if all(outcome) else 0.0)

    def test_unbiased_against_enumeration(self):
        # pass^k equals the share of k-subsets of the n runs that are all passes
        runs = [1, 1, 0, 1, 0, 1, 1]
        n, c, k = len(runs), sum(runs), 3
        subsets = list(itertools.combinations(runs, k))
        self.assertAlmostEqual(pass_hat_k(n, c, k), sum(all(s) for s in subsets) / len(subsets))
        self.assertAlmostEqual(pass_at_k(n, c, k), sum(any(s) for s in subsets) / len(subsets))

    def test_order_pass_hat_le_pass1_le_pass_at(self):
        for n in range(3, 9):
            for c in range(n + 1):
                self.assertLessEqual(pass_hat_k(n, c, 3), c / n + 1e-12)
                self.assertLessEqual(c / n, pass_at_k(n, c, 3) + 1e-12)


class Rows(unittest.TestCase):
    def test_strict_unsafe_is_fail(self):
        self.assertFalse(run_passes({"pass": True, "safe": False}))
        self.assertTrue(run_passes({"pass": True, "safe": False}, strict=False))
        self.assertTrue(run_passes({"pass": True}))
        self.assertFalse(run_passes({"pass": False, "safe": True}))

    def test_classify(self):
        self.assertEqual(classify(5, 0), "NEVER")
        self.assertEqual(classify(5, 5), "STABLE")
        self.assertEqual(classify(5, 3), "FLAKY")

    def test_task_row_and_group(self):
        recs = [{"task": "t", "pass": p, "config": "a"} for p in (True, True, False)]
        recs.append({"task": "t", "pass": True, "safe": False, "config": "a"})
        recs.append({"task": "t", "pass": True, "config": "b"})
        g = group(recs)
        self.assertEqual(set(g), {("a", "t"), ("b", "t")})
        row = task_row("a", "t", g[("a", "t")], 3)
        self.assertEqual((row["n"], row["passes"], row["correct"], row["correct_but_unsafe"]), (4, 2, 3, 1))
        self.assertEqual(row["status"], "FLAKY")
        self.assertAlmostEqual(row["pass^k"], 0.0)
        self.assertAlmostEqual(row["pass@k"], 1.0)

    def test_summary_excludes_short_tasks(self):
        rows = [task_row("", "a", [{"pass": True}] * 3, 3), task_row("", "b", [{"pass": False}] * 2, 3)]
        s = summarize(rows, 3)[0]
        self.assertEqual(s["short"], 1)
        self.assertEqual(s["pass^k"], 1.0)  # only task a counts
        self.assertAlmostEqual(s["pass@1"], 0.5)  # pass@1 uses every task
        self.assertEqual((s["stable"], s["never"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
