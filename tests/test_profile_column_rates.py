"""Regression coverage for rates shown in column profiles."""
import io
import unittest
from contextlib import redirect_stdout

import pandas as pd

import noweda  # noqa: F401 - register DataFrame methods


def profile(values):
    output = io.StringIO()
    with redirect_stdout(output):
        pd.DataFrame({"value": values}).profile_column_eda("value")
    return output.getvalue()


class TestProfileColumnRates(unittest.TestCase):
    def test_rare_and_nearly_complete_boolean_shares(self):
        output = profile(pd.Series([False] * 2499 + [True, pd.NA], dtype="boolean"))
        self.assertRegex(output, r"True\s*:\s*1\s*\(\s*<0\.1%\)")
        self.assertRegex(output, r"False\s*:\s*2499\s*\(\s*>99\.9%\)")

    def test_categorical_frequency_and_all_values(self):
        output = profile(["a"] * 2499 + ["b", None])
        self.assertIn("2499 (>99.9% of observed values)", output)
        self.assertRegex(output, r"a\s*:\s*2499\s*\(\s*>99\.9%\)")
        self.assertRegex(output, r"b\s*:\s*1\s*\(\s*<0\.1%\)")

    def test_categorical_top_ten_values(self):
        output = profile(["common"] * 2490 + [f"other {i}" for i in range(10)])
        self.assertIn("Top 10 Values:", output)
        self.assertRegex(output, r"other \d+\s*:\s*1\s*\(\s*<0\.1%\)")

    def test_numeric_indicators_at_both_ends(self):
        for values, expected in [
            ([0] * 2499 + [1, None], "<0.1%"),
            ([1] * 2499 + [0, None], ">99.9%"),
        ]:
            with self.subTest(expected=expected):
                self.assertIn(f"{expected} of observed values are 1", profile(values))

    def test_genuine_zero_and_full_boolean_shares(self):
        output = profile(pd.Series([True, True, pd.NA], dtype="boolean"))
        self.assertRegex(output, r"True\s*:\s*2\s*\(100\.0%\)")
        self.assertRegex(output, r"False\s*:\s*0\s*\(\s*0\.0%\)")
        self.assertIn("2 (100.0% of observed values)", profile(["a", "a", None]))

    def test_missing_values_are_excluded_from_share_denominator(self):
        output = profile(pd.Series([False] * 999 + [True] + [pd.NA] * 2000, dtype="boolean"))
        self.assertRegex(output, r"True\s*:\s*1\s*\(\s*0\.1%\)")
        self.assertRegex(output, r"False\s*:\s*999\s*\(\s*99\.9%\)")
