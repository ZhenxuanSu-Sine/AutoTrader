"""Synthetic fixtures verify mechanics; not market performance."""
import unittest
import numpy as np
import pandas as pd
from scripts.backtest_gold_secretary import secretary_backtest


class SecretaryTests(unittest.TestCase):
    def bars(self, prices):
        dates=pd.bdate_range("2024-01-01",periods=len(prices))
        p=np.asarray(prices,dtype=float)
        return pd.DataFrame({"date":dates,"open":p,"close":p,
                             "high":p+1,"low":p-1})

    def test_forced_buy_and_sell_in_flat_market(self):
        _,trades,_=secretary_backtest(self.bars([500]*70),
                                     buy_window=30,sell_window=30)
        self.assertEqual(trades.iloc[0].action,"BUY")
        self.assertEqual(trades.iloc[0].reason,"window_expiry")
        self.assertEqual(trades.iloc[1].action,"SELL")
        self.assertEqual(trades.iloc[1].reason,"window_expiry")
        self.assertEqual(trades.iloc[0].date,"2024-02-09") # last open inside 30-session buy window
        self.assertEqual(trades.iloc[1].date,"2024-03-22") # last open inside 30-session sell window

    def test_record_buy_after_observation(self):
        prices=[500]*12+[499]+[500]*55
        _,trades,_=secretary_backtest(self.bars(prices))
        self.assertEqual(trades.iloc[0].action,"BUY")
        self.assertEqual(trades.iloc[0].reason,"record")
        self.assertEqual(trades.iloc[0].date,"2024-01-18")

    def test_future_prices_do_not_change_past_actions(self):
        a=self.bars([500]*90)
        b=a.copy()
        b.loc[60:,"open"]=1000
        b.loc[60:,"close"]=1000
        _,ta,_=secretary_backtest(a)
        _,tb,_=secretary_backtest(b)
        self.assertEqual(ta.iloc[:2].to_dict("records"),tb.iloc[:2].to_dict("records"))

    def test_cost_reduces_flat_market_equity(self):
        a=self.bars([500]*70)
        _,_,free=secretary_backtest(a,spread_per_gram=0)
        _,_,paid=secretary_backtest(a,spread_per_gram=3.8)
        self.assertLess(paid["final_cny"],free["final_cny"])

    def test_invalid_parameters(self):
        a=self.bars([500]*70)
        for kw in ({"buy_window":1},{"sell_fraction":1},
                   {"buy_fraction":0},{"stop_loss":-0.1}):
            with self.assertRaises(ValueError):
                secretary_backtest(a,**kw)


    def test_four_expiry_modes_flat_market(self):
        for fb, fs in ((True, True), (False, True), (True, False), (False, False)):
            with self.subTest(force_buy=fb, force_sell=fs):
                curve, trades, m = secretary_backtest(
                    self.bars([500]*70), force_buy=fb, force_sell=fs)
                self.assertEqual(curve.grams.iloc[-1], 0)
                if not fb:
                    self.assertEqual(len(trades), 0)
                    self.assertEqual(m["skipped_buy"], 2)
                    self.assertEqual(m["skipped_sell"], 0)
                    self.assertEqual(m["total_return"], 0)
                else:
                    self.assertEqual(list(trades.action), ["BUY", "SELL"])
                    self.assertEqual(trades.iloc[1].reason,
                                     "window_expiry" if fs else "evaluation_end")
                    self.assertEqual(m["skipped_sell"], 0 if fs else 1)

    def test_stop_loss_overrides_expiry_and_holding_limit(self):
        a = self.bars([500]*70)
        a.loc[29, "close"] = 450
        _, trades, _ = secretary_backtest(
            a, stop_loss=.05, max_holding_days=1)
        self.assertEqual(trades.iloc[1].reason, "stop_loss")
        self.assertEqual(trades.iloc[1].date, str(a.date.iloc[30].date()))
        self.assertAlmostEqual(trades.iloc[1].price, 498.1)

    def test_holding_limit_when_sell_can_be_abandoned(self):
        a = self.bars([500]*70)
        _, trades, _ = secretary_backtest(
            a, force_sell=False, max_holding_days=5)
        self.assertEqual(trades.iloc[1].reason, "max_holding_days")
        self.assertEqual(trades.iloc[1].date, str(a.date.iloc[34].date()))

    def test_terminal_open_cannot_open_position(self):
        curve, trades, m = secretary_backtest(self.bars([500]*30))
        self.assertEqual(len(trades), 0)
        self.assertEqual(curve.grams.iloc[-1], 0)
        self.assertEqual(m["terminal_liquidations"], 0)

    def test_terminal_exit_uses_open_not_close(self):
        a = self.bars([500]*40)
        b = a.copy()
        b.loc[39, "close"] = 900
        _, ta, ma = secretary_backtest(a)
        _, tb, mb = secretary_backtest(b)
        self.assertEqual(ta.to_dict("records"), tb.to_dict("records"))
        self.assertEqual(ma["final_cny"], mb["final_cny"])
        self.assertEqual(ma["terminal_liquidations"], 1)



    def test_causal_prefix_all_expiry_modes_and_risk(self):
        # Keep the evaluation horizon fixed: shortening it would change
        # the precommitted terminal liquidation rule.
        rng = np.random.default_rng(20261129)
        a = self.bars(500 * np.exp(np.cumsum(rng.normal(0, .025, 100))))
        a["close"] = a.open * np.exp(rng.normal(0, .015, len(a)))
        for fb in (False, True):
            for fs in (False, True):
                for risk in ({}, {"stop_loss": .05, "take_profit": .10,
                                  "max_holding_days": 15}):
                    kw = dict(force_buy=fb, force_sell=fs, **risk)
                    ca, ta, _ = secretary_backtest(a, **kw)
                    for cut in (12, 28, 29, 30, 45, 59, 75, 98):
                        with self.subTest(fb=fb, fs=fs, risk=risk, cut=cut):
                            b = a.copy()
                            b.loc[cut:, ["open", "close", "high", "low"]] *= 1.8
                            cb, tb, _ = secretary_backtest(b, **kw)
                            pd.testing.assert_frame_equal(
                                ca.iloc[:cut], cb.iloc[:cut])
                            cutoff = str(a.date.iloc[cut].date())
                            pd.testing.assert_frame_equal(
                                ta[ta.date < cutoff].reset_index(drop=True),
                                tb[tb.date < cutoff].reset_index(drop=True))

    def test_same_session_close_cannot_change_open_fill(self):
        a = self.bars([500]*70)
        b = a.copy()
        b.loc[29, "close"] = 400
        _, ta, _ = secretary_backtest(a, stop_loss=.05)
        _, tb, _ = secretary_backtest(b, stop_loss=.05)
        cutoff = str(a.date.iloc[29].date())
        pd.testing.assert_frame_equal(
            ta[ta.date <= cutoff].reset_index(drop=True),
            tb[tb.date <= cutoff].reset_index(drop=True))
        self.assertEqual(tb.iloc[1].reason, "stop_loss")
        self.assertEqual(tb.iloc[1].date, str(a.date.iloc[30].date()))


    def test_buy_open_gap_does_not_change_precommitted_notional(self):
        a = self.bars([500]*70)
        b = a.copy()
        b.loc[29, ["open", "high", "low", "close"]] = [800, 801, 799, 800]
        _, ta, _ = secretary_backtest(a)
        _, tb, _ = secretary_backtest(b)
        for t in (ta, tb):
            self.assertEqual(t.iloc[0].action, "BUY")
            self.assertEqual(t.iloc[0].reason, "window_expiry")
            self.assertAlmostEqual(t.iloc[0].grams * t.iloc[0].price, 16000.)
        self.assertEqual(ta.iloc[0].date, tb.iloc[0].date)
        self.assertNotEqual(ta.iloc[0].grams, tb.iloc[0].grams)

    def test_opening_account_risk_latches_despite_close_recovery(self):
        for fb, fs in ((True, True), (True, False)):
            with self.subTest(force_buy=fb, force_sell=fs):
                a = self.bars([500]*100)
                # Buy at session 29; next opening gap breaches 25% account loss.
                # Recovery by the close must not erase the permanent halt.
                a.loc[30, "open"] = 300
                a.loc[30, "low"] = 299
                curve, trades, metrics = secretary_backtest(
                    a, force_buy=fb, force_sell=fs)
                self.assertEqual(list(trades.action), ["BUY", "SELL"])
                self.assertEqual(trades.iloc[1].reason, "account_risk")
                self.assertEqual(trades.iloc[1].date, str(a.date.iloc[31].date()))
                self.assertAlmostEqual(trades.iloc[1].price, 498.1)
                self.assertTrue(curve.halted.iloc[30:].all())
                self.assertTrue(metrics["halted"])

    def test_opening_twenty_percent_risk_survives_close_recovery(self):
        a = self.bars([500]*45)
        a.loc[30, "open"] = 360
        a.loc[30, "low"] = 359
        curve, trades, metrics = secretary_backtest(a, force_sell=False)
        self.assertEqual(list(trades.action), ["BUY", "SELL"])
        self.assertEqual(trades.iloc[1].reason, "account_risk")
        self.assertEqual(trades.iloc[1].date, str(a.date.iloc[31].date()))
        self.assertFalse(metrics["halted"])
        self.assertEqual(curve.grams.iloc[-1], 0)


if __name__=="__main__":
    unittest.main()
