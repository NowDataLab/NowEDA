"""Regression cases for header-only chunked delimited reads."""

import gzip
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import pandas as pd

from noweda import read_chunked_eda, read_eda
from noweda.io import _LOADERS


class TestChunkedZeroRows(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "data.csv"
        self.path.write_text("a,b,c\n1,2,3\n4,5,6\n", encoding="utf-8")

    def test_zero_rows_keeps_columns(self):
        actual = read_chunked_eda(self.path, nrows=0)
        self.assertEqual(list(actual.columns), ["a", "b", "c"])
        pd.testing.assert_frame_equal(actual, read_eda(self.path, nrows=0))

    def test_zero_rows_preserves_usecols_and_dtype(self):
        options = {"nrows": 0, "usecols": ["c", "a"], "dtype": {"a": "Int64", "c": "float64"}}
        actual = read_chunked_eda(self.path, **options)
        expected = read_eda(self.path, **options)
        pd.testing.assert_frame_equal(actual, expected)
        self.assertEqual(list(actual.columns), ["a", "c"])

    def test_tsv_and_gzip(self):
        tsv = self.path.with_suffix(".tsv")
        tsv.write_text("a\tb\n1\t2\n", encoding="utf-8")
        compressed = self.path.with_suffix(".csv.gz")
        with gzip.open(compressed, "wt", encoding="utf-8") as handle:
            handle.write("a,b\n1,2\n")
        for path in (tsv, compressed):
            with self.subTest(path=path.suffix):
                pd.testing.assert_frame_equal(
                    read_chunked_eda(path, nrows=0), read_eda(path, nrows=0)
                )

    def test_streaming_stays_lazy(self):
        with patch.dict(_LOADERS, {".csv": Mock(wraps=_LOADERS[".csv"])}):
            loader = _LOADERS[".csv"]
            chunks = read_chunked_eda(self.path, nrows=0, concat=False)
            loader.assert_not_called()
            self.assertEqual(sum(len(chunk) for chunk in chunks), 0)
            loader.assert_called_once()

    def test_positive_row_limit_and_header_only_input(self):
        pd.testing.assert_frame_equal(
            read_chunked_eda(self.path, nrows=1), read_eda(self.path, nrows=1)
        )
        self.path.write_text("a,b\n", encoding="utf-8")
        actual = read_chunked_eda(self.path)
        self.assertTrue(actual.empty)
        self.assertEqual(list(actual.columns), ["a", "b"])

    def test_empty_json_lines_remains_empty(self):
        path = self.path.with_suffix(".jsonl")
        path.write_text("", encoding="utf-8")
        pd.testing.assert_frame_equal(read_chunked_eda(path), pd.DataFrame())
