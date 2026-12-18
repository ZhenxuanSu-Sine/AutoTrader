import unittest
import numpy as np
from autotrader.evaluation.oos_protocol import walk_forward, paired_sharpe_bootstrap

class OOSProtocolTests(unittest.TestCase):
    def test_holdout_and_gap(self):
        splits = list(walk_forward(100, 30, 10, 20, 2))
        self.assertEqual(len(splits), 4)
        for train, test in splits:
            self.assertEqual(train.stop-train.start, 30)
            self.assertEqual(test.start-train.stop, 2)
            self.assertLessEqual(test.stop, 80)
        self.assertTrue(all(a[1].stop == b[1].start for a,b in zip(splits,splits[1:])))

    def test_invalid_split(self):
        with self.assertRaises(ValueError):
            list(walk_forward(20, 30, 10, 5))

    def test_identical_returns(self):
        a = np.arange(100)/10000-.004
        r = paired_sharpe_bootstrap(a,a,draws=100)
        self.assertEqual(r["observed"],0)
        self.assertEqual(r["ci95"],[0,0])
        self.assertEqual(r["valid_draws"],100)

    def test_undefined_cash(self):
        r = paired_sharpe_bootstrap(np.zeros(30),np.arange(30),draws=10)
        self.assertEqual(r["valid_draws"],0)
        self.assertIsNone(r["ci95"])

    def test_reproducibility(self):
        a = np.arange(100)/10000-.004
        b = a[::-1].copy()
        self.assertEqual(paired_sharpe_bootstrap(a,b,draws=50),
                         paired_sharpe_bootstrap(a,b,draws=50))

if __name__ == "__main__":
    unittest.main()
