"""Research-only gross return primitive; no order execution."""
from decimal import Decimal
import unittest

def gross_return(previous_close, close, share_factor="1", dividend_per_old_share="0"):
    """Return on one pre-event share, ignoring account-level rounding.
    Apply only verified events on their effective trading date.
    Dividend is denominated per OLD share, not post-split share.
    """
    p, c, f, d = map(lambda x: Decimal(str(x)),
                     (previous_close, close, share_factor, dividend_per_old_share))
    if not all(x.is_finite() for x in (p,c,f,d)) or min(p,c,f) <= 0 or d < 0:
        raise ValueError("invalid price or corporate action")
    return (c*f+d)/p-1

class CorporateActionTests(unittest.TestCase):
    def test_split(self):
        self.assertEqual(gross_return(100, 50, 2), 0)
    def test_reverse_split(self):
        self.assertEqual(gross_return(10, 40, ".25"), 0)
    def test_dividend(self):
        self.assertEqual(gross_return(10, 9, 1, 1), 0)
    def test_market_move(self):
        self.assertEqual(gross_return(100, 51, 2), Decimal(".02"))
    def test_invalid(self):
        for args in [(0,1), (1,0), (1,1,0), (1,1,1,-1), ("NaN",1)]:
            with self.assertRaises(ValueError):
                gross_return(*args)

if __name__ == "__main__":
    unittest.main()
