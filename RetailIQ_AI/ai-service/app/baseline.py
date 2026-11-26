import numpy as np


class Baseline:
    """Seasonal-naive: mean of the same weekday over the last 4 weeks (falls back to the 28-day mean)."""
    name = "baseline"
    available = True
    reason = None

    def fit(self, panel, split, h):
        return self

    def predict(self, panel, origin, steps):
        Y, dates = panel["Y"], panel["dates"]
        P = Y.shape[0]
        out = np.zeros((P, steps), dtype=np.float32)
        hist = Y[:, :origin]
        fallback = hist[:, -28:].mean(axis=1)
        for k in range(steps):
            dow = dates[origin + k].weekday()
            idx = [origin - 1 - j for j in range(0, 28) if dates[origin - 1 - j].weekday() == dow] if origin >= 7 else []
            idx = [i for i in idx if i >= 0][:4]
            out[:, k] = hist[:, idx].mean(axis=1) if idx else fallback
        return out, None, None
