"""Research-only execution simulator. No broker interface."""
from dataclasses import dataclass
from decimal import Decimal
from datetime import date
from research.etf_account import Account, number

@dataclass(frozen=True)
class Rules:
    lot: int = 100
    t_plus_one: bool = True
    commission: Decimal = Decimal("0.0003")
    minimum_fee: Decimal = Decimal("5")
    slippage: Decimal = Decimal("0.0005")

class Simulator:
    def __init__(self, account):
        self.account = account
        self.day = None
        self.locked = {}

    def session(self, day):
        if self.day is not None and day <= self.day:
            raise ValueError("sessions must increase")
        self.day = day
        self.locked.clear()
        self.account.settle(day)

    def fill(self, symbol, quantity, open_price, signal_day, rules=Rules()):
        if self.day is None or signal_day >= self.day:
            raise ValueError("signal must precede execution session")
        if type(quantity) is not int or not quantity or rules.lot <= 0:
            raise ValueError("invalid quantity or lot")
        p = number(open_price)
        slip, rate, minimum = map(number, (rules.slippage, rules.commission, rules.minimum_fee))
        if not p or slip >= 1:
            raise ValueError("invalid price or slippage")
        a = self.account
        old = a.shares.get(symbol, 0)
        if quantity % rules.lot and not (quantity < 0 and -quantity == old):
            raise ValueError("invalid lot")
        if quantity < 0 and -quantity > old - self.locked.get(symbol, 0):
            raise ValueError("insufficient sellable shares")
        price = p * (1 + slip if quantity > 0 else 1 - slip)
        gross = abs(quantity) * price
        fee = max(minimum, gross * rate)
        cash = a.cash - quantity * price - fee
        if cash < 0:
            raise ValueError("insufficient cash")
        a.cash = cash
        a.shares[symbol] = old + quantity
        if quantity > 0 and rules.t_plus_one:
            self.locked[symbol] = self.locked.get(symbol, 0) + quantity
        return {"quantity": quantity, "price": price, "fee": fee, "slippage_cost": abs(quantity)*abs(price-p)}

if __name__ == "__main__":
    import unittest
    class Tests(unittest.TestCase):
        def test_execution(self):
            a = Account(20000)
            s = Simulator(a)
            d0,d1,d2 = [date(2024,1,i) for i in (2,3,4)]
            s.session(d1)
            with self.assertRaises(ValueError):
                s.fill("ETF",100,4,d1)
            with self.assertRaises(ValueError):
                s.fill("ETF",101,4,d0)
            f=s.fill("ETF",100,4,d0)
            self.assertEqual(f["fee"],5)
            self.assertEqual(a.cash,Decimal("19594.8000"))
            with self.assertRaises(ValueError):
                s.fill("ETF",-100,4,d0)
            with self.assertRaises(ValueError):
                s.fill("ETF",100000,4,d0)
            self.assertEqual(a.shares["ETF"],100)
            s.session(d2)
            s.fill("ETF",-100,4,d1)
            self.assertEqual(a.cash,Decimal("19989.6000"))
        def test_t0(self):
            a=Account(20000)
            s=Simulator(a)
            d0,d1=date(2024,1,2),date(2024,1,3)
            s.session(d1)
            rules=Rules(t_plus_one=False)
            s.fill("ETF",100,4,d0,rules)
            s.fill("ETF",-100,4,d0,rules)
            self.assertEqual(a.shares["ETF"],0)
    unittest.main()
