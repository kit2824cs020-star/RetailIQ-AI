"""PyTorch forecasters: a compact Temporal Fusion Transformer and an LSTM, trained globally
across all products (product-id embedding as the static input).

TFT components implemented (Lim et al., 2021): Gated Residual Networks, GLU gating, variable-selection
networks for past and known-future inputs, static covariate encoders (context for selection, LSTM
initial states and enrichment), LSTM encoder-decoder, causal interpretable multi-head self-attention,
position-wise GRN with gated skip connections, and quantile (P10/P50/P90) outputs.
Simplification vs. the paper: a single static categorical (product id) and one attention layer."""
from __future__ import annotations
import time
import numpy as np

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    _OK, _WHY = True, None
except Exception as e:  # pragma: no cover
    torch = nn = F = None
    _OK, _WHY = False, f"torch not installed ({type(e).__name__})"

QUANTILES = (0.1, 0.5, 0.9)

if _OK:
    class GLU(nn.Module):
        def __init__(s, d_in, d_out):
            super().__init__(); s.fc = nn.Linear(d_in, 2 * d_out)
        def forward(s, x):
            a, b = s.fc(x).chunk(2, dim=-1); return a * torch.sigmoid(b)

    class GRN(nn.Module):
        def __init__(s, d_in, d_h, d_out, d_ctx=None, dropout=0.1):
            super().__init__()
            s.fc1 = nn.Linear(d_in, d_h); s.ctx = nn.Linear(d_ctx, d_h, bias=False) if d_ctx else None
            s.fc2 = nn.Linear(d_h, d_h); s.glu = GLU(d_h, d_out)
            s.skip = nn.Linear(d_in, d_out) if d_in != d_out else nn.Identity()
            s.norm = nn.LayerNorm(d_out); s.drop = nn.Dropout(dropout)
        def forward(s, x, ctx=None):
            h = s.fc1(x)
            if ctx is not None and s.ctx is not None:
                h = h + s.ctx(ctx)
            h = s.drop(s.fc2(F.elu(h)))
            return s.norm(s.glu(h) + s.skip(x))

    class VSN(nn.Module):
        """Variable selection: softmax weights over input variables, each transformed by its own GRN."""
        def __init__(s, n_vars, d, d_ctx, dropout=0.1):
            super().__init__()
            s.n, s.d = n_vars, d
            s.embed = nn.ModuleList([nn.Linear(1, d) for _ in range(n_vars)])
            s.var_grns = nn.ModuleList([GRN(d, d, d, dropout=dropout) for _ in range(n_vars)])
            s.weights = GRN(n_vars * d, d, n_vars, d_ctx=d_ctx, dropout=dropout)
        def forward(s, x, ctx):                      # x [B,T,n]; ctx [B,d]
            emb = torch.stack([s.embed[i](x[..., i:i + 1]) for i in range(s.n)], dim=-2)     # [B,T,n,d]
            w = F.softmax(s.weights(emb.flatten(-2), ctx.unsqueeze(1).expand(-1, x.shape[1], -1)), dim=-1)  # [B,T,n]
            tr = torch.stack([s.var_grns[i](emb[..., i, :]) for i in range(s.n)], dim=-2)
            return (w.unsqueeze(-1) * tr).sum(-2), w

    class TFTNet(nn.Module):
        def __init__(s, n_products, d_past, d_fut, hidden=32, heads=4, dropout=0.1):
            super().__init__()
            d = hidden
            s.emb = nn.Embedding(n_products, d)
            s.static_enc = GRN(d, d, d, dropout=dropout)
            s.c_sel, s.c_enr, s.c_h, s.c_c = (GRN(d, d, d, dropout=dropout) for _ in range(4))
            s.vsn_past, s.vsn_fut = VSN(d_past, d, d, dropout), VSN(d_fut, d, d, dropout)
            s.enc, s.dec = nn.LSTM(d, d, batch_first=True), nn.LSTM(d, d, batch_first=True)
            s.gate1, s.norm1 = GLU(d, d), nn.LayerNorm(d)
            s.enrich = GRN(d, d, d, d_ctx=d, dropout=dropout)
            s.attn = nn.MultiheadAttention(d, heads, dropout=dropout, batch_first=True)
            s.gate2, s.norm2 = GLU(d, d), nn.LayerNorm(d)
            s.pos = GRN(d, d, d, dropout=dropout)
            s.gate3, s.norm3 = GLU(d, d), nn.LayerNorm(d)
            s.out = nn.Linear(d, len(QUANTILES))
        def forward(s, past, fut, pid):
            L, H = past.shape[1], fut.shape[1]
            st = s.static_enc(s.emb(pid))
            p_sel, _ = s.vsn_past(past, s.c_sel(st)); f_sel, _ = s.vsn_fut(fut, s.c_sel(st))
            h0, c0 = s.c_h(st).unsqueeze(0).contiguous(), s.c_c(st).unsqueeze(0).contiguous()
            e, (h, c) = s.enc(p_sel, (h0, c0)); dd, _ = s.dec(f_sel, (h, c))
            seq = torch.cat([e, dd], 1); inp = torch.cat([p_sel, f_sel], 1)
            seq = s.norm1(s.gate1(seq) + inp)
            enr = s.enrich(seq, s.c_enr(st).unsqueeze(1).expand(-1, L + H, -1))
            mask = torch.triu(torch.ones(L + H, L + H, dtype=torch.bool, device=past.device), 1)   # causal
            a, _ = s.attn(enr, enr, enr, attn_mask=mask)
            x = s.norm2(s.gate2(a) + enr)
            x = s.norm3(s.gate3(s.pos(x)) + seq)
            return s.out(x[:, L:])                    # [B,H,3]

    class LSTMNet(nn.Module):
        def __init__(s, n_products, d_past, d_fut, H, hidden=64):
            super().__init__()
            s.emb = nn.Embedding(n_products, 8); s.lstm = nn.LSTM(d_past, hidden, batch_first=True, num_layers=1)
            s.head = nn.Sequential(nn.Linear(hidden + 8 + H * d_fut, 128), nn.ReLU(), nn.Dropout(0.1), nn.Linear(128, H))
        def forward(s, past, fut, pid):
            _, (h, _) = s.lstm(past)
            return s.head(torch.cat([h[-1], s.emb(pid), fut.flatten(1)], dim=-1))   # [B,H]


class NNForecaster:
    kind = "tft"
    available = _OK
    reason = _WHY

    def __init__(self, epochs=40, lr=2e-3, batch=128, seed=7, hidden=32):
        self.epochs, self.lr, self.batch, self.seed, self.hidden = epochs, lr, batch, seed, hidden
        self.best_epoch = None

    # ---- data windows ----
    def _windows(self, N, cal, origins, Hn, limit):
        P, C = N.shape[0], cal.shape[1]
        L = self.L
        past, fut, tgt, mask, pid = [], [], [], [], []
        for t in origins:
            p = np.concatenate([N[:, t - L:t, None], np.broadcast_to(cal[t - L:t], (P, L, C))], axis=2)
            f = np.broadcast_to(cal[t:t + Hn], (P, Hn, C))
            y = np.zeros((P, Hn), dtype=np.float32); m = np.zeros((P, Hn), dtype=np.float32)
            k = max(0, min(Hn, limit - t))
            if k > 0:
                y[:, :k] = N[:, t:t + k]; m[:, :k] = 1
            past.append(p); fut.append(f); tgt.append(y); mask.append(m); pid.append(np.arange(P))
        return [torch.tensor(np.concatenate(a, 0), dtype=torch.float32 if i < 4 else torch.long)
                for i, a in enumerate([past, fut, tgt, mask, pid])]

    def _net(self, P, C, Hn):
        torch.manual_seed(self.seed)
        if self.kind == "tft":
            return TFTNet(P, 1 + C, C, hidden=self.hidden)
        return LSTMNet(P, 1 + C, C, Hn)

    def _loss(self, out, y, m):
        if self.kind == "tft":
            q = torch.tensor(QUANTILES).view(1, 1, -1)
            e = y.unsqueeze(-1) - out
            l = torch.maximum(q * e, (q - 1) * e).mean(-1)
        else:
            l = F.smooth_l1_loss(out, y, reduction="none")
        return (l * m).sum() / m.sum().clamp(min=1)

    def _train(self, panel, train_end, val_window, epochs, early_stop):
        Y, cal = panel["Y"], panel["cal"]
        P, C = Y.shape[0], cal.shape[1]
        Hn = panel["H"]
        self.Hn, self.P, self.C = Hn, P, C
        self.L = int(min(56, max(21, train_end // 3)))
        self.scale = np.maximum(Y[:, :train_end].mean(axis=1), 1e-3)
        N = np.clip(Y / self.scale[:, None], 0, 12).astype(np.float32)
        origins = list(range(self.L, train_end))
        stride = max(1, int(np.ceil(len(origins) * P / 24000)))
        data = self._windows(N, cal, origins[::stride], Hn, train_end)
        self.net = self._net(P, C, Hn)
        opt = torch.optim.AdamW(self.net.parameters(), lr=self.lr, weight_decay=1e-4)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(epochs, 1))
        n = data[0].shape[0]; g = torch.Generator().manual_seed(self.seed)
        best, best_state, bad = 1e9, None, 0
        for ep in range(epochs):
            self.net.train(); perm = torch.randperm(n, generator=g)
            for i in range(0, n, self.batch):
                b = perm[i:i + self.batch]
                out = self.net(data[0][b], data[1][b], data[4][b])
                loss = self._loss(out, data[2][b], data[3][b])
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(self.net.parameters(), 1.0); opt.step()
            sched.step()
            if early_stop and val_window:
                vo, vh = val_window
                pred, _, _ = self.predict(panel, vo, vh)
                v = float(np.mean(np.abs(pred - Y[:, vo:vo + vh]) / self.scale[:, None]))
                if v < best - 1e-5:
                    best, bad, self.best_epoch = v, 0, ep + 1
                    best_state = {k: x.clone() for k, x in self.net.state_dict().items()}
                else:
                    bad += 1
                    if bad >= 8:
                        break
        if best_state is not None:
            self.net.load_state_dict(best_state)
        return self

    def fit(self, panel, split, h):
        torch.manual_seed(self.seed); np.random.seed(self.seed)
        return self._train(panel, split["train_end"], (split["train_end"], h), self.epochs, True)

    def fit_full(self, panel, epochs):
        return self._train(panel, panel["T"], None, max(int(epochs), 5), False)

    @torch.no_grad() if _OK else (lambda f: f)
    def predict(self, panel, origin, steps):
        self.net.eval()
        Y, cal = panel["Y"], panel["cal"]
        P, C, L, Hn = Y.shape[0], cal.shape[1], self.L, self.Hn
        N = np.clip(Y / self.scale[:, None], 0, 12).astype(np.float32)
        past = np.concatenate([N[:, origin - L:origin, None], np.broadcast_to(cal[origin - L:origin], (P, L, C))], axis=2)
        fut = np.broadcast_to(cal[origin:origin + Hn], (P, Hn, C))
        out = self.net(torch.tensor(past, dtype=torch.float32), torch.tensor(np.ascontiguousarray(fut), dtype=torch.float32),
                       torch.arange(P)).numpy()
        sc = self.scale[:, None]
        if self.kind == "tft":
            q10, q50, q90 = (np.maximum(out[:, :steps, i], 0) * sc for i in range(3))
            return q50, np.minimum(q10, q50), np.maximum(q90, q50)
        return np.maximum(out[:, :steps], 0) * sc, None, None


class TFTModel(NNForecaster):
    name, kind = "tft", "tft"


class LSTMModel(NNForecaster):
    name, kind = "lstm", "lstm"
