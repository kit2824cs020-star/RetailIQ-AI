"""Panel construction: products x days matrix + known-future calendar covariates."""
from __future__ import annotations
from datetime import date, timedelta
import numpy as np

CAL_DIM = 8


def build_panel(payload: dict):
    start = date.fromisoformat(payload["start"])
    H = int(payload.get("horizon", 30))
    prods = payload["products"]
    Y = np.array([p["values"] for p in prods], dtype=np.float32)          # [P, T]
    T = Y.shape[1]
    fs = np.zeros(T + H, dtype=np.float32)
    for i, x in enumerate(payload.get("festival_strength", [])[:T + H]):
        fs[i] = float(x["festival_strength"]) if isinstance(x, dict) else float(x)
    dates = [start + timedelta(days=i) for i in range(T + H)]
    cal = calendar_features(dates, fs)
    return {"ids": [p["product_id"] for p in prods], "names": [p.get("name", "") for p in prods], "Y": Y, "cal": cal,
            "dates": dates, "T": T, "H": H, "festival_strength": fs}


def calendar_features(dates, fs):
    out = np.zeros((len(dates), CAL_DIM), dtype=np.float32)
    for i, d in enumerate(dates):
        dow, dom, mon = d.weekday(), d.day, d.month
        out[i] = [np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7), 1.0 if dow >= 5 else 0.0,
                  np.sin(2 * np.pi * dom / 31), np.cos(2 * np.pi * dom / 31),
                  np.sin(2 * np.pi * mon / 12), np.cos(2 * np.pi * mon / 12), fs[i]]
    return out


MIN_DAYS = 90


def make_split(T: int, horizon: int = 30):
    """Chronological split. h = evaluation window length; test = last h days, validation = the h days before."""
    if T < MIN_DAYS:
        return None
    h = int(min(horizon, max(14, T // 6)))
    return {"h": h, "train_end": T - 2 * h, "val_end": T - h, "test_end": T}
