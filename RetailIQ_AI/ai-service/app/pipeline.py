"""Time-based evaluation and forecasting. No random splits; no peeking at the test window."""
from __future__ import annotations
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from app.baseline import Baseline
from app.data import build_panel, make_split, MIN_DAYS
from app.metrics import metrics
from app.nn_models import TFTModel, LSTMModel
from app.xgb_model import XGBModel

STORE = Path(os.getenv("MODEL_DIR", Path(__file__).resolve().parents[1] / "saved_models"))
ORDER = ["baseline", "xgboost", "lstm", "tft"]
LABELS = {"baseline": "Baseline (weekday seasonal-naive)", "xgboost": "XGBoost", "lstm": "LSTM", "tft": "Temporal Fusion Transformer"}


def _factory(name, epochs):
    return {"baseline": lambda: Baseline(), "xgboost": lambda: XGBModel(),
            "lstm": lambda: LSTMModel(epochs=epochs or 40), "tft": lambda: TFTModel(epochs=epochs or 40)}[name]()


def _path(bid):
    STORE.mkdir(parents=True, exist_ok=True)
    return STORE / f"{''.join(c for c in bid if c.isalnum())}.json"


def evaluate(payload: dict) -> dict:
    panel = build_panel(payload)
    T, Y = panel["T"], panel["Y"]
    sp = make_split(T, panel["H"])
    if sp is None:
        return {"status": "insufficient_data", "message": f"Need at least {MIN_DAYS} days of sales history to evaluate models fairly "
                f"(have {T}). Keep recording bills — until then the statistical fallback is used.", "days_available": T, "days_required": MIN_DAYS}
    h, te, ve = sp["h"], sp["train_end"], sp["val_end"]
    epochs = payload.get("epochs")
    results, preds_test, fit_params, sigma = [], {}, {}, {}
    for name in ORDER:
        m = _factory(name, epochs)
        if not m.available:
            results.append({"model": name, "label": LABELS[name], "available": False, "reason": m.reason})
            continue
        t0 = time.time()
        try:
            m.fit(panel, sp, h)
            pv, _, _ = m.predict(panel, te, h)       # validation window: origin = end of train
            pt, _, _ = m.predict(panel, ve, h)       # test window: origin = end of validation (history only)
        except Exception as e:                       # one failing model must not kill the comparison
            results.append({"model": name, "label": LABELS[name], "available": False, "reason": f"training failed: {type(e).__name__}: {e}"})
            continue
        val = metrics(Y[:, te:ve], pv); test = metrics(Y[:, ve:ve + h], pt)
        results.append({"model": name, "label": LABELS[name], "available": True, "validation": val, "test": test,
                        "train_seconds": round(time.time() - t0, 1)})
        preds_test[name] = pt
        fit_params[name] = {"epochs": getattr(m, "best_epoch", None), "n_estimators": getattr(m, "best_iteration", None)}
        sigma[name] = np.std(Y[:, ve:ve + h] - pt, axis=1)
    ok = [r for r in results if r["available"]]
    if not ok:
        return {"status": "error", "message": "No model could be trained.", "models": results}
    best = min(ok, key=lambda r: r["validation"]["rmse"])["model"]          # selected on VALIDATION only
    base = next((r for r in ok if r["model"] == "baseline"), None)
    bt = next(r for r in ok if r["model"] == best)
    lines = [f"Selected {LABELS[best]} because it had the lowest validation RMSE ({bt['validation']['rmse']}).",
             f"On the untouched test window ({h} days) its MAE is {bt['test']['mae']}, RMSE {bt['test']['rmse']}"
             + (f", MAPE {bt['test']['mape']}%." if bt['test']['mape'] is not None else ".")]
    if base and best != "baseline":
        d = (base["test"]["rmse"] - bt["test"]["rmse"]) / base["test"]["rmse"] * 100 if base["test"]["rmse"] else 0
        lines.append(f"Versus the baseline, test RMSE is {'lower' if d >= 0 else 'higher'} by {abs(d):.1f}%.")
        if d < 0:
            lines.append("Note: it did not beat the baseline on the test window — the baseline may be the safer choice with this little history.")
    if best == "baseline":
        lines.append("No learned model beat the simple weekday baseline on validation, which is common with limited data.")
    dates = [d.isoformat() for d in panel["dates"][ve:ve + h]]
    out = {"status": "ok", "best_model": best, "best_label": LABELS[best], "selection_metric": "validation RMSE",
           "split": {"train_days": te, "validation_days": h, "test_days": h, "total_days": T,
                     "train_range": [panel["dates"][0].isoformat(), panel["dates"][te - 1].isoformat()],
                     "validation_range": [panel["dates"][te].isoformat(), panel["dates"][ve - 1].isoformat()],
                     "test_range": [dates[0], dates[-1]], "products": len(panel["ids"])},
           "models": results, "explanation": " ".join(lines),
           "mape_note": "MAPE is computed only on product-days with non-zero actual sales (zero days would divide by zero).",
           "test_series": {"dates": dates, "actual": Y[:, ve:ve + h].sum(0).round(3).tolist(),
                           **{n: p.sum(0).round(3).tolist() for n, p in preds_test.items()}},
           "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    per = {pid: {n: float(sigma[n][i]) for n in sigma} for i, pid in enumerate(panel["ids"])}
    _path(payload.get("business_id", "default")).write_text(json.dumps(
        {"best_model": best, "fit_params": fit_params, "created_at": out["created_at"], "sigma": per, "result": out}))
    return out


def forecast(payload: dict) -> dict:
    panel = build_panel(payload)
    T, H = panel["T"], panel["H"]
    if T < MIN_DAYS:
        return {"status": "insufficient_data", "message": f"AI models need >= {MIN_DAYS} days of history (have {T}).", "days_available": T}
    bid = payload.get("business_id", "default")
    want = payload.get("model", "auto")
    meta = None
    p = _path(bid)
    if p.exists():
        meta = json.loads(p.read_text())
    if want == "auto":
        if meta is None:
            evaluate({**payload, "epochs": payload.get("epochs")})
            meta = json.loads(p.read_text()) if p.exists() else None
        if meta is None:
            return {"status": "error", "message": "Evaluation failed; no model available."}
        name = meta["best_model"]
    else:
        name = want
    m = _factory(name, (meta or {}).get("fit_params", {}).get(name, {}).get("epochs"))
    if not m.available:
        return {"status": "error", "message": f"Model '{name}' unavailable: {m.reason}"}
    fp = (meta or {}).get("fit_params", {}).get(name, {})
    if name == "xgboost":
        m.fit_full(panel, fp.get("n_estimators") or 200)
    elif name in ("lstm", "tft"):
        m.fit_full(panel, fp.get("epochs") or 30)
    pred, lo, hi = m.predict(panel, T, H)
    sig = (meta or {}).get("sigma", {})
    out = []
    for i, pid in enumerate(panel["ids"]):
        s = (sig.get(pid, {}) or {}).get(name)
        if s is None:
            s = float(np.std(panel["Y"][i, -28:]))
        l = lo[i] if lo is not None else np.maximum(pred[i] - 1.28 * s, 0)
        u = hi[i] if hi is not None else pred[i] + 1.28 * s
        out.append({"product_id": pid, "daily": [{"date": panel["dates"][T + k].isoformat(), "qty": round(float(pred[i, k]), 4),
                                                   "low": round(float(l[k]), 4), "high": round(float(u[k]), 4)} for k in range(H)]})
    return {"status": "ok", "model": name, "forecasts": out, "trained_on_days": T,
            "evaluation_id": (meta or {}).get("created_at"),
            "note": f"{LABELS[name]} — selected by time-based validation ({(meta or {}).get('created_at', 'n/a')}); refit on all {T} days of history."}
