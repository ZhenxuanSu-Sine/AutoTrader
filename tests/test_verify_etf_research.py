"""Offline regression tests for raw ETF artifact validation."""
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.verify_etf_research import verify


class VerifyETFTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.rows = [
            ["2020-01-02", "510300", 3, 4, 2, 3.5, 100],
            ["2020-01-03", "510300", 3.5, 4, 3, 3.8, 200],
        ]

    def fixture(self):
        path = self.root / "510300.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "symbol", "open", "high", "low", "close", "volume"])
            writer.writerows(self.rows)
        manifest = {"universe": ["510300"], "files": {"510300": {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "rows": len(self.rows), "first": "2020-01-02", "last": "2020-01-03",
        }}}
        (self.root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_valid(self):
        self.fixture()
        self.assertEqual(verify(self.root)["510300"]["rows"], 2)

    def test_tamper(self):
        self.fixture()
        with (self.root / "510300.csv").open("a") as f:
            f.write("tampered")
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify(self.root)

    def test_duplicate(self):
        self.rows[1][0] = self.rows[0][0]
        self.fixture()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify(self.root)

    def test_bad_ohlc(self):
        self.rows[0][3] = 1
        self.fixture()
        with self.assertRaisesRegex(ValueError, "OHLCV"):
            verify(self.root)

    def test_nonfinite(self):
        self.rows[0][6] = "nan"
        self.fixture()
        with self.assertRaisesRegex(ValueError, "invalid row"):
            verify(self.root)


if __name__ == "__main__":
    unittest.main()
