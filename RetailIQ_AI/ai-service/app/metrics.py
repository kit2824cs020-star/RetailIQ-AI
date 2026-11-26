import numpy as np


def metrics(actual: np.ndarray, pred: np.ndarray) -> dict:
    a, p = np.asarray(actual, float).ravel(), np.asarray(pred, float).ravel()
    err = a - p
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    nz = a > 0
    mape = float(np.mean(np.abs(err[nz]) / a[nz]) * 100) if nz.any() else None
    wape = float(np.abs(err).sum() / a.sum() * 100) if a.sum() > 0 else None
    return {"mae": round(mae, 4), "rmse": round(rmse, 4), "mape": None if mape is None else round(mape, 2),
            "wape": None if wape is None else round(wape, 2), "n": int(a.size), "mape_n": int(nz.sum())}
