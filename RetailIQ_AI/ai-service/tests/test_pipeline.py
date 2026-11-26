import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MODEL_DIR"] = tempfile.mkdtemp()
from datetime import date, timedelta
import numpy as np
from app import pipeline
from app.data import build_panel, make_split
from app.metrics import metrics
from app.baseline import Baseline


def payload(days=150, products=4, seed=3, horizon=30):
    rng = np.random.default_rng(seed)
    start = date(2026, 1, 1)
    prods = []
    for p in range(products):
        base = 8 + 4 * p
        vals = []
        for i in range(days):
            d = start + timedelta(days=i)
            vals.append(max(0, base * (1.4 if d.weekday() >= 5 else 1.0) + rng.normal(0, 1.0)))
        prods.append({"product_id": f"p{p}", "name": f"P{p}", "values": vals})
    fs = [{"date": (start + timedelta(days=i)).isoformat(), "festival_strength": 0.0} for i in range(days + horizon)]
    return {"business_id": "t1", "start": start.isoformat(), "end": (start + timedelta(days=days - 1)).isoformat(),
            "horizon": horizon, "products": prods, "festival_strength": fs}


class Tests(unittest.TestCase):
    def test_split_is_chronological_and_disjoint(self):
        sp = make_split(150, 30)
        self.assertEqual((sp["train_end"], sp["val_end"], sp["test_end"]), (100, 125, 150))
        self.assertLess(sp["train_end"], sp["val_end"]); self.assertIsNone(make_split(60))

    def test_metrics(self):
        m = metrics(np.array([10, 0, 20]), np.array([12, 1, 15]))
        self.assertAlmostEqual(m["mae"], (2 + 1 + 5) / 3, 3); self.assertEqual(m["mape_n"], 2)
        self.assertAlmostEqual(m["mape"], ((2 / 10) + (5 / 20)) / 2 * 100, 2)

    def test_baseline_uses_only_history(self):
        pl = payload(120)
        panel = build_panel(pl)
        Y2 = panel["Y"].copy(); Y2[:, 100:] = 9999            # corrupt everything after the origin
        a, _, _ = Baseline().predict(panel, 100, 14)
        panel2 = {**panel, "Y": Y2}
        b, _, _ = Baseline().predict(panel2, 100, 14)
        np.testing.assert_allclose(a, b)                       # => no leakage of future values

    def test_baseline_learns_weekly_pattern(self):
        panel = build_panel(payload(150)); a, _, _ = Baseline().predict(panel, 120, 14)
        m = metrics(panel["Y"][:, 120:134], a)
        self.assertLess(m["mape"], 15)

    def test_evaluate_and_forecast_end_to_end(self):
        pl = payload(150); pl["epochs"] = 3
        r = pipeline.evaluate(pl)
        self.assertEqual(r["status"], "ok")
        avail = [m["model"] for m in r["models"] if m["available"]]
        self.assertIn("baseline", avail)
        for m in r["models"]:
            if not m["available"]: self.assertIn("reason", m)           # unavailable models carry NO fabricated scores
            else: self.assertTrue(all(k in m["test"] for k in ("mae", "rmse", "mape")))
        self.assertEqual(r["split"]["train_days"] + 2 * r["split"]["test_days"], 150)
        f = pipeline.forecast({**pl, "model": "auto"})
        self.assertEqual(f["status"], "ok"); self.assertEqual(len(f["forecasts"]), 4); self.assertEqual(len(f["forecasts"][0]["daily"]), 30)
        self.assertEqual(f["forecasts"][0]["daily"][0]["date"], "2026-05-31")

    def test_short_history_reports_insufficient(self):
        self.assertEqual(pipeline.evaluate(payload(60))["status"], "insufficient_data")


if __name__ == "__main__":
    unittest.main()
