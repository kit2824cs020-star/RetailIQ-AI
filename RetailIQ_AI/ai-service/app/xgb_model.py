import numpy as np

try:
    import xgboost as xgb
    _OK, _WHY = True, None
except Exception as e:  # pragma: no cover
    xgb, _OK, _WHY = None, False, f"xgboost not installed ({type(e).__name__})"

LAGS = (1, 7, 14, 28)


class XGBModel:
    name = "xgboost"
    available = _OK
    reason = _WHY

    def __init__(self, n_estimators=400, seed=7):
        self.n_estimators, self.seed, self.model, self.best_iteration = n_estimators, seed, None, None

    def _row_features(self, buf, scale, cal_row, t, pidx):
        """Features for predicting day t from buf[:, :t] (all products at once). buf is normalised."""
        P = buf.shape[0]
        lags = [buf[:, t - l] for l in LAGS]
        r7, r28 = buf[:, t - 7:t].mean(axis=1), buf[:, t - 28:t].mean(axis=1)
        X = np.column_stack(lags + [r7, r28, np.tile(cal_row, (P, 1)), pidx, np.log1p(scale)])
        return X

    def fit(self, panel, split, h):
        Y, cal = panel["Y"], panel["cal"]
        P = Y.shape[0]
        te = split["train_end"]
        self.scale = np.maximum(Y[:, :te].mean(axis=1), 1e-3)
        N = Y / self.scale[:, None]
        pidx = np.arange(P, dtype=np.float32)
        def rows(lo, hi):
            Xs, ys = [], []
            for t in range(max(lo, 28), hi):
                Xs.append(self._row_features(N, self.scale, cal[t], t, pidx)); ys.append(N[:, t])
            return np.vstack(Xs), np.concatenate(ys)
        Xtr, ytr = rows(0, te)
        Xva, yva = rows(te, split["val_end"])
        self.model = xgb.XGBRegressor(n_estimators=self.n_estimators, max_depth=5, learning_rate=0.05, subsample=0.85,
                                      colsample_bytree=0.85, min_child_weight=3, reg_lambda=1.0, random_state=self.seed,
                                      early_stopping_rounds=30, n_jobs=2, tree_method="hist")
        self.model.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
        self.best_iteration = int(getattr(self.model, "best_iteration", self.n_estimators - 1)) + 1
        return self

    def fit_full(self, panel, n_estimators):
        """Refit on ALL history for the production forecast with the iteration count found in evaluation."""
        Y, cal = panel["Y"], panel["cal"]
        P, T = Y.shape
        self.scale = np.maximum(Y.mean(axis=1), 1e-3)
        N = Y / self.scale[:, None]
        pidx = np.arange(P, dtype=np.float32)
        Xs, ys = [], []
        for t in range(28, T):
            Xs.append(self._row_features(N, self.scale, cal[t], t, pidx)); ys.append(N[:, t])
        self.model = xgb.XGBRegressor(n_estimators=n_estimators, max_depth=5, learning_rate=0.05, subsample=0.85, colsample_bytree=0.85,
                                      min_child_weight=3, random_state=self.seed, n_jobs=2, tree_method="hist")
        self.model.fit(np.vstack(Xs), np.concatenate(ys), verbose=False)
        return self

    def predict(self, panel, origin, steps):
        Y, cal = panel["Y"], panel["cal"]
        P = Y.shape[0]
        buf = np.concatenate([Y[:, :origin] / self.scale[:, None], np.zeros((P, steps), dtype=np.float32)], axis=1)
        pidx = np.arange(P, dtype=np.float32)
        for k in range(steps):  # recursive multi-step: lags use earlier predictions, never future actuals
            t = origin + k
            buf[:, t] = np.maximum(self.model.predict(self._row_features(buf, self.scale, cal[t], t, pidx)), 0)
        return buf[:, origin:origin + steps] * self.scale[:, None], None, None
