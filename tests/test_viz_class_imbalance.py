"""Regression coverage for class imbalance observations in viz_eda."""
import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import noweda  # noqa: F401 - register DataFrame methods


class TestVizClassImbalance(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def assert_imbalance(self, values, expected, minority_share):
        result = pd.DataFrame({"target": values}).viz_eda(target="target", max_plots=1)
        self.assertAlmostEqual(result["target_summary"]["minority_share"], minority_share)
        warnings = [
            text for text in result["observations"] if "Class imbalance is visible" in text
        ]
        self.assertEqual(bool(warnings), expected)
        self.assertEqual(result["plots_generated"], 1)

    def test_equal_multiclass(self):
        self.assert_imbalance(list("ABCDEF") * 10, False, 1 / 6)

    def test_rare_class(self):
        self.assert_imbalance(["a"] * 10 + ["b"] * 3, True, 3 / 13)

    def test_equal_binary(self):
        self.assert_imbalance(["a", "b"] * 10, False, 0.5)

    def test_exactly_two_to_one_is_not_imbalanced(self):
        self.assert_imbalance(["a"] * 10 + ["b"] * 5, False, 1 / 3)
