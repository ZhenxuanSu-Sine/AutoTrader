"""Research-only account ledger; no broker connectivity."""
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING
from datetime import date
import unittest

def number(x):
    v = Decimal(str(x))
    if not v.is_finite() or v < 0:
        raise ValueError("invalid nonnegative amount")
    return v

class Account:
    def __init__(self, cash):
        self.cash = number(cash)
        self.shares = {}
        self.receivables = {}
        self.applied = set()

    def corporate_action(self, event_id, symbol, factor, rounding, dividend, pay_date, effective_date):
        if event_id in self.applied:
            raise ValueError("duplicate event")
        f, d = number(factor), number(dividend)
        if f == 0 or rounding not in ("floor", "ceil") or pay_date < effective_date:
            raise ValueError("invalid event")
        old = self.shares.get(symbol, 0)
        new = int((old*f).to_integral_value(rounding=ROUND_FLOOR if rounding == "floor" else ROUND_CEILING))
        self.shares[symbol] = new
        if old*d:
            self.receivables[event_id] = (pay_date, old*d)
        self.applied.add(event_id)

    def settle(self, day):
        for key, (due, amount) in list(self.receivables.items()):
            if due <= day:
                self.cash += amount
                del self.receivables[key]

    def nav(self, prices):
        return self.cash + sum(n*number(prices[s]) for s,n in self.shares.items() if n) + sum(v for _,v in self.receivables.values())

class AccountTests(unittest.TestCase):
    def test_dividend(self):
        a = Account(1000)
        a.shares["ETF"] = 100
        ex, pay = date(2024,5,17), date(2024,5,22)
        a.corporate_action("d","ETF",1,"floor",1,pay,ex)
        self.assertEqual(a.nav({"ETF":9}), 2000)
        a.settle(ex)
        self.assertEqual(a.cash,1000)
        a.settle(pay)
        a.settle(pay)
        self.assertEqual(a.cash,1100)
        self.assertEqual(a.nav({"ETF":9}),2000)
        with self.assertRaises(ValueError):
            a.corporate_action("d","ETF",1,"floor",1,pay,ex)

    def test_rounding(self):
        day = date(2024,1,1)
        for rule, expected in [("floor",28),("ceil",29)]:
            a = Account(0)
            a.shares["ETF"] = 101
            a.corporate_action("s","ETF",".28",rule,0,day,day)
            self.assertEqual(a.shares["ETF"],expected)

    def test_invalid_atomic(self):
        a = Account(0)
        a.shares["ETF"] = 100
        day = date(2024,1,1)
        with self.assertRaises(ValueError):
            a.corporate_action("s","ETF",0,"floor",0,day,day)
        self.assertEqual(a.shares["ETF"],100)
        self.assertFalse(a.applied)

if __name__ == "__main__":
    unittest.main()
